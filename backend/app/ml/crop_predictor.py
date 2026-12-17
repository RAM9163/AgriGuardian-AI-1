"""
Crop Recommendation Predictor (Random Forest Classifier) for Andhra Pradesh.
Combines trained scikit-learn RandomForestClassifier probabilities with verified
AP district production history and optional Soil Health Card suitability checks.
"""
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd

from app.db.database import get_connection

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent / "models" / "crop_recommendation_model"
MODEL_PATH = MODEL_DIR / "crop_rf_pipeline.joblib"
LABELS_PATH = MODEL_DIR / "labels.json"
DEFAULTS_PATH = MODEL_DIR / "district_climate_defaults.json"


class CropPredictor:
    def __init__(self):
        self.pipeline = None
        self.labels: Dict[str, str] = {}
        self.climate_defaults: List[Dict[str, Any]] = []
        self.model_loaded = False
        self._load_model()

    def _load_model(self) -> bool:
        try:
            if not MODEL_PATH.exists() or not LABELS_PATH.exists():
                logger.error("Crop RF model or labels missing in %s", MODEL_DIR)
                self.model_loaded = False
                return False
            self.pipeline = joblib.load(MODEL_PATH)
            self.labels = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
            if DEFAULTS_PATH.exists():
                self.climate_defaults = json.loads(DEFAULTS_PATH.read_text(encoding="utf-8"))
            self.model_loaded = True
            logger.info("Crop recommendation Random Forest loaded (%d crop classes)", len(self.labels))
            return True
        except Exception as exc:
            logger.exception("Failed to load Crop RF model: %s", exc)
            self.model_loaded = False
            return False

    def get_district_context(self, district_name: str, season: str) -> Optional[Dict[str, Any]]:
        conn = get_connection()
        try:
            dist_row = conn.execute(
                "SELECT name, headquarters, agro_climatic_zone, parent_district, latitude, longitude FROM districts WHERE LOWER(name)=LOWER(?)",
                (district_name.strip(),),
            ).fetchone()
            if not dist_row:
                return None

            weather_row = conn.execute(
                """
                SELECT ROUND(AVG(temp_mean_c), 2) AS temp_mean_c,
                       ROUND(AVG(temp_max_c), 2) AS temp_max_c,
                       ROUND(AVG(temp_min_c), 2) AS temp_min_c,
                       ROUND(AVG(humidity_mean_pct), 2) AS humidity_mean_pct,
                       ROUND(AVG(rainfall_total_mm), 2) AS rainfall_total_mm
                FROM historical_weather_seasonal
                WHERE district_name = ? AND LOWER(season) = LOWER(?)
                """,
                (dist_row["name"], season),
            ).fetchone()

            soil_row = conn.execute(
                """
                SELECT soil_type, ph, organic_carbon_pct, nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, source_name
                FROM soil_records
                WHERE district_name = ?
                ORDER BY (ph IS NOT NULL) DESC, (nitrogen_kg_ha IS NOT NULL) DESC, id DESC
                LIMIT 1
                """,
                (dist_row["name"],),
            ).fetchone()

            return {
                "district": dict(dist_row),
                "climate_defaults": dict(weather_row) if weather_row else {},
                "soil_defaults": dict(soil_row) if soil_row else {},
            }
        finally:
            conn.close()

    def _soil_suitability_score(
        self,
        crop_meta: Dict[str, Any],
        ph: Optional[float],
        nitrogen: Optional[float],
        phosphorus: Optional[float],
        potassium: Optional[float],
    ) -> tuple[float, List[str]]:
        """Evaluate ICAR/ANGRAU agronomic soil compatibility without inventing missing soil inputs."""
        if ph is None and nitrogen is None and phosphorus is None and potassium is None:
            return 1.0, []

        score = 1.0
        notes: List[str] = []

        if ph is not None and crop_meta.get("ph_min") is not None and crop_meta.get("ph_max") is not None:
            ph_min = float(crop_meta["ph_min"])
            ph_max = float(crop_meta["ph_max"])
            if ph_min <= ph <= ph_max:
                notes.append(f"Soil pH ({ph:.1f}) is within optimal range ({ph_min:.1f}–{ph_max:.1f})")
                score += 0.15
            else:
                diff = min(abs(ph - ph_min), abs(ph - ph_max))
                penalty = min(0.45, diff * 0.25)
                score -= penalty
                notes.append(f"Soil pH ({ph:.1f}) is outside optimal range ({ph_min:.1f}–{ph_max:.1f}); soil amendment advised")

        if nitrogen is not None:
            if nitrogen < 280:
                if crop_meta.get("category") == "Pulses":
                    score += 0.08
                    notes.append("Nitrogen-fixing pulse suits low available N (<280 kg/ha)")
                else:
                    notes.append("Low soil Nitrogen (<280 kg/ha): split Urea/FYM application needed")
            elif nitrogen >= 280:
                score += 0.05

        if phosphorus is not None and phosphorus < 10:
            notes.append("Low Phosphorus (<10 kg/ha): apply basal SSP/DAP per Soil Health Card")

        if potassium is not None and potassium < 120:
            notes.append("Low Potassium (<120 kg/ha): supplement MOP at basal stage")

        return max(0.25, round(score, 3)), notes

    def recommend(
        self,
        district: str,
        season: str = "Kharif",
        temperature: Optional[float] = None,
        humidity: Optional[float] = None,
        rainfall: Optional[float] = None,
        ph: Optional[float] = None,
        nitrogen: Optional[float] = None,
        phosphorus: Optional[float] = None,
        potassium: Optional[float] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        if not self.model_loaded or self.pipeline is None:
            return {
                "success": False,
                "error": "Crop recommendation model is not loaded. Run scripts/train_crop_model.py first.",
            }

        ctx = self.get_district_context(district, season)
        if not ctx:
            raise ValueError(f"District '{district}' is not a valid Andhra Pradesh district.")

        dist_info = ctx["district"]
        clim = ctx["climate_defaults"]

        temp_mean = float(temperature) if temperature is not None else float(clim.get("temp_mean_c") or 28.0)
        temp_max = float(clim.get("temp_max_c") or (temp_mean + 6.0))
        temp_min = float(clim.get("temp_min_c") or (temp_mean - 5.0))
        hum_val = float(humidity) if humidity is not None else float(clim.get("humidity_mean_pct") or 70.0)
        rain_val = float(rainfall) if rainfall is not None else float(clim.get("rainfall_total_mm") or 550.0)

        season_clean = season.strip().title()
        if season_clean not in ("Kharif", "Rabi", "Summer"):
            season_clean = "Kharif"

        X_input = pd.DataFrame([{
            "district_name": dist_info["name"],
            "agro_climatic_zone": dist_info["agro_climatic_zone"],
            "season": "Kharif" if season_clean == "Summer" else season_clean,
            "temp_mean_c": temp_mean,
            "temp_max_c": temp_max,
            "temp_min_c": temp_min,
            "humidity_mean_pct": hum_val,
            "rainfall_total_mm": rain_val,
        }])

        probs = self.pipeline.predict_proba(X_input)[0]

        conn = get_connection()
        try:
            crops_meta = {
                r["name"]: dict(r)
                for r in conn.execute("SELECT * FROM crops").fetchall()
            }
            hist_rows = conn.execute(
                """
                SELECT crop, ROUND(AVG(area_ha), 1) AS avg_area_ha,
                       ROUND(AVG(production_tonnes), 1) AS avg_prod_tonnes,
                       ROUND(AVG(yield_t_per_ha), 2) AS avg_yield
                FROM crop_production
                WHERE erstwhile_district = ? AND LOWER(REPLACE(season, 'Whole year', 'Kharif')) = LOWER(?)
                GROUP BY crop
                """,
                (dist_info["parent_district"], "Kharif" if season_clean == "Summer" else season_clean),
            ).fetchall()
            hist_map = {r["crop"]: dict(r) for r in hist_rows}
        finally:
            conn.close()

        reverse_alias = {
            "Blackgram": "Urad",
            "Moong(Green Gram)": "Moong",
            "Arhar/Tur": "Arhar (Tur)",
            "Chilli": "Dry chillies",
            "Bengal Gram": "Gram",
        }

        ranked = []
        for idx, prob in enumerate(probs):
            crop_name = self.labels.get(str(idx), f"Crop_{idx}")
            meta = crops_meta.get(crop_name, {})
            soil_factor, soil_notes = self._soil_suitability_score(meta, ph, nitrogen, phosphorus, potassium)
            combined_score = float(prob) * soil_factor

            des_name = reverse_alias.get(crop_name, crop_name)
            hist_info = hist_map.get(des_name, {})

            ranked.append({
                "crop": crop_name,
                "category": meta.get("category", "Agricultural Crop"),
                "rf_probability": round(float(prob), 4),
                "soil_suitability_factor": soil_factor,
                "combined_score": round(combined_score, 4),
                "confidence_pct": round(min(99.0, float(prob) * 100), 1),
                "msp_inr_per_quintal": meta.get("msp_inr_per_quintal"),
                "suitable_soil_types": meta.get("suitable_soil_types"),
                "optimal_ph_range": f"{meta['ph_min']}–{meta['ph_max']}" if meta.get("ph_min") else None,
                "historical_avg_area_ha": hist_info.get("avg_area_ha"),
                "historical_avg_yield_t_ha": hist_info.get("avg_yield"),
                "agronomic_notes": soil_notes if soil_notes else ([meta["notes"]] if meta.get("notes") else []),
            })

        ranked.sort(key=lambda x: x["combined_score"], reverse=True)
        top_recommendations = ranked[:top_k]

        return {
            "success": True,
            "district": dist_info["name"],
            "agro_climatic_zone": dist_info["agro_climatic_zone"],
            "parent_district": dist_info["parent_district"],
            "season": season_clean,
            "model_used": "RandomForestClassifier (Andhra Pradesh Crop Production + Open-Meteo Climate)",
            "inputs_used": {
                "temperature_c": round(temp_mean, 2),
                "humidity_pct": round(hum_val, 2),
                "rainfall_mm": round(rain_val, 2),
                "ph": ph,
                "nitrogen_kg_ha": nitrogen,
                "phosphorus_kg_ha": phosphorus,
                "potassium_kg_ha": potassium,
                "climate_source": "user_input" if (temperature is not None or humidity is not None or rainfall is not None) else "AP Historical Seasonal Mean (Open-Meteo)",
            },
            "district_soil_reference": ctx["soil_defaults"],
            "recommendations": top_recommendations,
        }


_crop_predictor: Optional[CropPredictor] = None


def get_crop_predictor() -> CropPredictor:
    global _crop_predictor
    if _crop_predictor is None:
        _crop_predictor = CropPredictor()
    return _crop_predictor
