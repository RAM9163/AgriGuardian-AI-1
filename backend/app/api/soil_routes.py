"""
Soil Analysis & Soil Health Card Routes for AgriGuardian AI (Andhra Pradesh).
Uses verified AP soil records in SQLite (with transparent NULL handling where bulk SHC CSVs are absent)
and evaluates Soil Health Card parameters against ICAR/ANGRAU rating thresholds.
"""
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.db.database import db_session, get_connection
from app.services.weather_service import resolve_ap_district

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Soil Analysis"])


class SoilAnalysisRequest(BaseModel):
    district: str = Field(..., description="Andhra Pradesh district name")
    ph: float = Field(..., ge=3.0, le=10.5, description="Soil pH")
    nitrogen_kg_ha: Optional[float] = Field(None, ge=0.0, le=1500.0, description="Available Nitrogen (kg/ha)")
    phosphorus_kg_ha: Optional[float] = Field(None, ge=0.0, le=500.0, description="Available Phosphorus (kg/ha)")
    potassium_kg_ha: Optional[float] = Field(None, ge=0.0, le=1500.0, description="Available Potassium (kg/ha)")
    organic_carbon_pct: Optional[float] = Field(None, ge=0.0, le=5.0, description="Organic Carbon (%)")
    ec_ds_m: Optional[float] = Field(None, ge=0.0, le=20.0, description="Electrical Conductivity (dS/m)")
    target_crop: Optional[str] = Field(None, description="Optional intended AP crop")


class SoilRecordImport(BaseModel):
    district: str
    mandal_or_zone: Optional[str] = None
    soil_type: Optional[str] = None
    ph: Optional[float] = Field(None, ge=3.0, le=10.5)
    ec_ds_m: Optional[float] = Field(None, ge=0.0, le=20.0)
    organic_carbon_pct: Optional[float] = Field(None, ge=0.0, le=5.0)
    nitrogen_kg_ha: Optional[float] = Field(None, ge=0.0, le=1500.0)
    phosphorus_kg_ha: Optional[float] = Field(None, ge=0.0, le=500.0)
    potassium_kg_ha: Optional[float] = Field(None, ge=0.0, le=1500.0)
    sample_year: str = "User Soil Health Card"
    source_name: str = "Farmer / Lab Soil Health Card Entry"


def _classify_ph(ph: float) -> tuple[str, str]:
    if ph <= 5.5:
        return "Strongly/Moderately Acidic", "Apply agricultural lime based on soil buffer pH; incorporate FYM."
    if ph <= 6.5:
        return "Slightly Acidic", "Suitable for most coastal/tribal crops; light lime only if pH < 5.8."
    if ph <= 7.5:
        return "Neutral / Optimal", "Ideal soil reaction for nutrient availability across major AP crops."
    if ph <= 8.5:
        return "Moderately Alkaline", "Incorporate green manure (Dhaincha/Sunhemp) and gypsum if sodicity is present."
    return "Strongly Alkaline / Sodic", "Apply gypsum as per gypsum requirement test + green manuring + ensure drainage."


def _classify_npk(val: Optional[float], low: float, high: float, unit: str = "kg/ha") -> Optional[Dict[str, Any]]:
    if val is None:
        return None
    if val < low:
        rating = "Low"
    elif val <= high:
        rating = "Medium"
    else:
        rating = "High"
    return {"value": round(val, 2), "unit": unit, "rating": rating, "thresholds": {"low_below": low, "high_above": high}}


@router.get("/")
async def get_district_soil(district: str = Query("Guntur", description="Andhra Pradesh district name")):
    dist = resolve_ap_district(district)
    if not dist:
        raise HTTPException(status_code=404, detail=f"District '{district}' not found in Andhra Pradesh.")

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT * FROM soil_records
            WHERE district_name = ?
            ORDER BY (ph IS NOT NULL) DESC, (nitrogen_kg_ha IS NOT NULL) DESC, id DESC
            """,
            (dist["name"],),
        ).fetchall()
        records = [dict(r) for r in rows]
        primary = records[0] if records else None
        has_numeric_lab = bool(
            primary
            and any(primary.get(k) is not None for k in ("ph", "nitrogen_kg_ha", "phosphorus_kg_ha", "potassium_kg_ha"))
        )
        return {
            "district": dist["name"],
            "agro_climatic_zone": dist["agro_climatic_zone"],
            "has_verified_numeric_lab_data": has_numeric_lab,
            "primary_profile": primary,
            "records": records,
            "icra_shc_thresholds": {
                "ph": {"acidic": "<= 6.5", "neutral": "6.5 - 7.5", "alkaline": "> 7.5"},
                "nitrogen_kg_ha": {"low": "< 280", "medium": "280 - 560", "high": "> 560"},
                "phosphorus_kg_ha": {"low": "< 10", "medium": "10 - 25", "high": "> 25"},
                "potassium_kg_ha": {"low": "< 120", "medium": "120 - 280", "high": "> 280"},
                "organic_carbon_pct": {"low": "< 0.50", "medium": "0.50 - 0.75", "high": "> 0.75"},
            },
        }
    finally:
        conn.close()


@router.post("/analyze")
async def analyze_soil(req: SoilAnalysisRequest):
    dist = resolve_ap_district(req.district)
    if not dist:
        raise HTTPException(status_code=404, detail=f"District '{req.district}' not found in Andhra Pradesh.")

    ph_status, ph_advice = _classify_ph(req.ph)
    n_eval = _classify_npk(req.nitrogen_kg_ha, 280, 560)
    p_eval = _classify_npk(req.phosphorus_kg_ha, 10, 25)
    k_eval = _classify_npk(req.potassium_kg_ha, 120, 280)
    oc_eval = _classify_npk(req.organic_carbon_pct, 0.5, 0.75, "%")

    recommendations: List[str] = [f"pH ({req.ph:.2f} — {ph_status}): {ph_advice}"]
    if n_eval:
        if n_eval["rating"] == "Low":
            recommendations.append("Available Nitrogen is Low (<280 kg/ha): apply recommended Urea in 2–3 split doses and incorporate green manure/FYM.")
        elif n_eval["rating"] == "High":
            recommendations.append("Available Nitrogen is High (>560 kg/ha): reduce basal Urea dose by 20–25% to avoid lodging and pest buildup.")
        else:
            recommendations.append("Available Nitrogen is Medium (280–560 kg/ha): follow standard ANGRAU crop-specific split N dose.")

    if p_eval:
        if p_eval["rating"] == "Low":
            recommendations.append("Available Phosphorus is Low (<10 kg/ha): apply full basal SSP/DAP near root zone; use PSB biofertilizer.")
        elif p_eval["rating"] == "High":
            recommendations.append("Available Phosphorus is High (>25 kg/ha): reduce phosphatic fertilizer by 25% to save cost.")
        else:
            recommendations.append("Available Phosphorus is Medium (10–25 kg/ha): apply standard basal dose.")

    if k_eval:
        if k_eval["rating"] == "Low":
            recommendations.append("Available Potassium is Low (<120 kg/ha): apply Muriate of Potash (MOP) at basal/active growth stage.")
        elif k_eval["rating"] == "High":
            recommendations.append("Available Potassium is High (>280 kg/ha): maintenance potassium dose is sufficient.")
        else:
            recommendations.append("Available Potassium is Medium (120–280 kg/ha): apply standard crop K schedule.")

    if oc_eval and oc_eval["rating"] == "Low":
        recommendations.append("Organic Carbon is Low (<0.50%): apply 5–10 t/ha FYM/compost or raise green manure before sowing.")

    if req.ec_ds_m is not None and req.ec_ds_m > 1.0:
        recommendations.append(f"Electrical Conductivity ({req.ec_ds_m:.2f} dS/m) indicates salinity stress: leach salts with good drainage and prefer salt-tolerant varieties.")

    # Find suitable AP crops from SQLite matching this pH
    conn = get_connection()
    try:
        suitable_crops = conn.execute(
            """
            SELECT name, category, seasons, ph_min, ph_max, suitable_soil_types
            FROM crops
            WHERE ph_min <= ? AND ph_max >= ?
            ORDER BY name
            """,
            (req.ph, req.ph),
        ).fetchall()
    finally:
        conn.close()

    return {
        "success": True,
        "district": dist["name"],
        "agro_climatic_zone": dist["agro_climatic_zone"],
        "evaluation": {
            "ph": {"value": req.ph, "status": ph_status, "advice": ph_advice},
            "nitrogen": n_eval,
            "phosphorus": p_eval,
            "potassium": k_eval,
            "organic_carbon": oc_eval,
            "ec_ds_m": req.ec_ds_m,
        },
        "fertilizer_and_management_advice": recommendations,
        "ph_compatible_ap_crops": [dict(c) for c in suitable_crops],
        "reference_standard": "ICAR / ANGRAU / Soil Health Card (SHC) Rating Standards",
    }


@router.post("/import-record")
async def import_soil_record(rec: SoilRecordImport):
    dist = resolve_ap_district(rec.district)
    if not dist:
        raise HTTPException(status_code=404, detail=f"District '{rec.district}' not found in Andhra Pradesh.")
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO soil_records (
                district_name, mandal_or_zone, soil_type, ph, ec_ds_m, organic_carbon_pct,
                nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, sample_year, source_name, is_verified, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'Imported via Soil Analysis API')
            """,
            (
                dist["name"], rec.mandal_or_zone, rec.soil_type, rec.ph, rec.ec_ds_m,
                rec.organic_carbon_pct, rec.nitrogen_kg_ha, rec.phosphorus_kg_ha,
                rec.potassium_kg_ha, rec.sample_year, rec.source_name,
            ),
        )
    return {"success": True, "message": f"Saved soil record for {dist['name']}."}
