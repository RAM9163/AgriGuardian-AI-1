"""
Crop Recommendation & AP Crop Production API Routes.
Uses the trained RandomForestClassifier (app.ml.crop_predictor) and SQLite AP crop records.
"""
import json
import logging
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.db.database import get_connection
from app.ml.crop_predictor import get_crop_predictor
from app.services.weather_service import resolve_ap_district

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Crop Recommendation"])

CROP_EVAL_PATH = (
    Path(__file__).resolve().parent.parent
    / "ml"
    / "models"
    / "crop_recommendation_model"
    / "evaluation_report.json"
)


class CropRecommendationRequest(BaseModel):
    district: str = Field(..., description="Andhra Pradesh district name")
    season: str = Field("Kharif", description="Season: Kharif, Rabi, or Summer")
    temperature: Optional[float] = Field(None, ge=5.0, le=50.0, description="Mean temperature (°C)")
    humidity: Optional[float] = Field(None, ge=5.0, le=100.0, description="Relative humidity (%)")
    rainfall: Optional[float] = Field(None, ge=0.0, le=3500.0, description="Seasonal rainfall (mm)")
    ph: Optional[float] = Field(None, ge=3.0, le=10.5, description="Soil pH from Soil Health Card")
    nitrogen: Optional[float] = Field(None, ge=0.0, le=1500.0, description="Available Nitrogen (kg/ha)")
    phosphorus: Optional[float] = Field(None, ge=0.0, le=500.0, description="Available Phosphorus (kg/ha)")
    potassium: Optional[float] = Field(None, ge=0.0, le=1500.0, description="Available Potassium (kg/ha)")
    top_k: int = Field(5, ge=1, le=10)


@router.get("/model-status")
async def crop_model_status():
    predictor = get_crop_predictor()
    eval_data = json.loads(CROP_EVAL_PATH.read_text(encoding="utf-8")) if CROP_EVAL_PATH.exists() else None
    return {
        "loaded": predictor.model_loaded,
        "classes": list(predictor.labels.values()),
        "evaluation": eval_data,
    }


@router.post("/recommend")
async def recommend_crops(req: CropRecommendationRequest):
    predictor = get_crop_predictor()
    try:
        res = predictor.recommend(
            district=req.district,
            season=req.season,
            temperature=req.temperature,
            humidity=req.humidity,
            rainfall=req.rainfall,
            ph=req.ph,
            nitrogen=req.nitrogen,
            phosphorus=req.phosphorus,
            potassium=req.potassium,
            top_k=req.top_k,
        )
        if not res.get("success"):
            raise HTTPException(status_code=503, detail=res.get("error", "Crop model unavailable"))
        return res
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        logger.exception("Crop recommendation failed")
        raise HTTPException(status_code=500, detail=f"Crop recommendation error: {exc}")


@router.get("/production")
async def get_ap_crop_production(
    district: str = Query("Guntur", description="Andhra Pradesh district name"),
    season: Optional[str] = Query(None, description="Optional season filter (Kharif, Rabi, Whole year)"),
    crop: Optional[str] = Query(None, description="Optional crop name"),
    limit: int = Query(100, ge=1, le=500),
):
    dist = resolve_ap_district(district)
    if not dist:
        raise HTTPException(status_code=404, detail=f"District '{district}' not found in Andhra Pradesh.")

    conn = get_connection()
    try:
        sql = """
            SELECT district_name, erstwhile_district, crop, year, season,
                   area_ha, production_tonnes, yield_t_per_ha, dataset_source
            FROM crop_production
            WHERE erstwhile_district = ?
        """
        params: list = [dist["parent_district"]]
        if season:
            sql += " AND LOWER(season) = LOWER(?)"
            params.append(season)
        if crop:
            sql += " AND LOWER(crop) LIKE LOWER(?)"
            params.append(f"%{crop.strip()}%")
        sql += " ORDER BY year DESC, area_ha DESC LIMIT ?"
        params.append(limit)
        records = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

        top_summary = conn.execute(
            """
            SELECT crop, season,
                   ROUND(AVG(area_ha), 1) AS avg_area_ha,
                   ROUND(AVG(production_tonnes), 1) AS avg_production_tonnes,
                   ROUND(AVG(yield_t_per_ha), 2) AS avg_yield_t_ha,
                   COUNT(*) AS years_reported
            FROM crop_production
            WHERE erstwhile_district = ? AND area_ha > 0
            GROUP BY crop, season
            ORDER BY avg_area_ha DESC
            LIMIT 12
            """,
            (dist["parent_district"],),
        ).fetchall()

        return {
            "district": dist["name"],
            "erstwhile_district": dist["parent_district"],
            "agro_climatic_zone": dist["agro_climatic_zone"],
            "total_records": len(records),
            "top_crops_summary": [dict(r) for r in top_summary],
            "records": records,
            "source": "DES / ICRISAT India_agri Andhra Pradesh Subset (1998-2012, Telangana excluded)",
        }
    finally:
        conn.close()


@router.get("/catalog")
async def list_ap_crops():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM crops ORDER BY category, name").fetchall()
        return {"total": len(rows), "crops": [dict(r) for r in rows]}
    finally:
        conn.close()
