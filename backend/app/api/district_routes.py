"""
Andhra Pradesh Districts & Dataset Provenance API Routes.
"""
from fastapi import APIRouter, HTTPException

from app.db.database import get_connection
from app.services.weather_service import resolve_ap_district

router = APIRouter(tags=["Districts & Metadata"])


@router.get("/")
async def list_districts():
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT id, name, headquarters, latitude, longitude, agro_climatic_zone, parent_district, state FROM districts ORDER BY name"
        ).fetchall()
        return {
            "state": "Andhra Pradesh",
            "total": len(rows),
            "districts": [dict(r) for r in rows],
        }
    finally:
        conn.close()


@router.get("/datasets/provenance")
async def dataset_provenance():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM dataset_metadata ORDER BY id").fetchall()
        return {
            "region": "Andhra Pradesh, India",
            "datasets": [dict(r) for r in rows],
        }
    finally:
        conn.close()


@router.get("/{district_name}")
async def get_district_summary(district_name: str):
    dist = resolve_ap_district(district_name)
    if not dist:
        raise HTTPException(status_code=404, detail=f"District '{district_name}' not found in Andhra Pradesh.")

    conn = get_connection()
    try:
        soil = conn.execute(
            """
            SELECT soil_type, ph, organic_carbon_pct, nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, source_name, notes
            FROM soil_records
            WHERE district_name = ?
            ORDER BY (ph IS NOT NULL) DESC, id DESC LIMIT 1
            """,
            (dist["name"],),
        ).fetchone()

        top_crops = conn.execute(
            """
            SELECT crop, season, ROUND(AVG(area_ha), 1) AS avg_area_ha,
                   ROUND(AVG(production_tonnes), 1) AS avg_production_tonnes,
                   ROUND(AVG(yield_t_per_ha), 2) AS avg_yield_t_ha
            FROM crop_production
            WHERE erstwhile_district = ? AND area_ha > 0
            GROUP BY crop, season
            ORDER BY avg_area_ha DESC
            LIMIT 8
            """,
            (dist["parent_district"],),
        ).fetchall()

        climate = conn.execute(
            """
            SELECT season, ROUND(AVG(temp_mean_c), 2) AS avg_temp_c,
                   ROUND(AVG(rainfall_total_mm), 2) AS avg_rainfall_mm,
                   ROUND(AVG(humidity_mean_pct), 2) AS avg_humidity_pct
            FROM historical_weather_seasonal
            WHERE district_name = ?
            GROUP BY season
            """,
            (dist["name"],),
        ).fetchall()

        market_count = conn.execute(
            "SELECT COUNT(*) FROM market_prices WHERE LOWER(district_name) = LOWER(?)",
            (dist["name"],),
        ).fetchone()[0]

        return {
            "district": dist,
            "soil_profile": dict(soil) if soil else None,
            "top_historical_crops": [dict(r) for r in top_crops],
            "seasonal_climate_averages": [dict(r) for r in climate],
            "market_records_count": market_count,
        }
    finally:
        conn.close()
