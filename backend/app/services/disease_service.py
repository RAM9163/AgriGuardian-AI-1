"""
Plant Disease Detection Service for AgriGuardian AI (Andhra Pradesh).
Connects EfficientNetB2 inference with verified AP treatment knowledge in SQLite.
"""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.db.database import get_connection
from app.ml.predictor import get_model_status, predict_disease
from app.ml.preprocessing import get_image_info, validate_image
from app.utils.helpers import generate_image_id

logger = logging.getLogger(__name__)

EVAL_REPORT_PATH = (
    Path(__file__).resolve().parent.parent
    / "ml"
    / "models"
    / "plant_disease_model"
    / "evaluation_report.json"
)


def _lookup_disease_metadata(class_key: str) -> Dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM disease_classes WHERE LOWER(class_key) = LOWER(?)",
            (class_key.strip(),),
        ).fetchone()
        if not row:
            row = conn.execute(
                "SELECT * FROM disease_classes WHERE LOWER(disease_name) LIKE LOWER(?)",
                (f"%{class_key.replace('___', ' ').replace('_', ' ')}%",),
            ).fetchone()
        if row:
            data = dict(row)
            data["symptoms"] = json.loads(data.get("symptoms_json") or "[]")
            return data
    finally:
        conn.close()

    return {
        "class_key": class_key,
        "crop": class_key.split("___")[0] if "___" in class_key else "Unknown",
        "disease_name": class_key.replace("___", " - ").replace("_", " "),
        "scientific_name": "Not specified in local registry",
        "severity_default": "Moderate",
        "symptoms": ["Verify leaf lesions visually with local ANGRAU / Rythu Bharosa Kendra officer."],
        "chemical_treatment": "Consult local Rythu Bharosa Kendra (RBK) / ANGRAU extension officer before applying pesticides.",
        "organic_treatment": "Remove heavily affected leaves and apply standard neem oil (3 ml/L) only if advised for the crop.",
        "prevention": "Use certified disease-free seed, proper spacing, and field sanitation.",
        "ap_relevance_notes": "",
        "dataset_source": "AgriGuardian AP Verified Registry",
        "license": "CC BY 4.0",
    }


def get_all_disease_classes() -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT * FROM disease_classes ORDER BY crop, disease_name").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["symptoms"] = json.loads(d.pop("symptoms_json", "[]") or "[]")
            result.append(d)
        return result
    finally:
        conn.close()


def get_disease_evaluation_report() -> Optional[Dict[str, Any]]:
    if EVAL_REPORT_PATH.exists():
        return json.loads(EVAL_REPORT_PATH.read_text(encoding="utf-8"))
    return None


def detect_disease(image_file, crop_type: Optional[str] = None) -> Dict[str, Any]:
    """Run EfficientNetB2 disease detection and attach verified AP treatment guidance."""
    validate_image(image_file)
    image_info = get_image_info(image_file)
    image_id = generate_image_id()

    pred = predict_disease(image_file, crop_type=crop_type)
    if not pred.get("success", False):
        return {
            "success": False,
            "status": "error",
            "image_id": image_id,
            "message": pred.get("error", "Disease model inference failed"),
        }

    is_rejected = pred.get("is_unknown_or_unsupported", False)
    is_reliable = pred.get("is_reliable", False)
    class_key = pred.get("class_key", "Unknown")

    if is_rejected:
        return {
            "success": True,
            "status": "rejected_uncertain",
            "image_id": image_id,
            "image_info": image_info,
            "crop_type": crop_type or "Not specified",
            "is_unknown_or_unsupported": True,
            "prediction_status": pred["prediction_status"],
            "model_used": pred["model_used"],
            "detection": {
                "disease": pred["disease"],
                "class_key": "Unknown",
                "scientific_name": "Unconfirmed / Out-of-scope sample",
                "confidence": pred["confidence"],
                "confidence_pct": round(pred["confidence"] * 100, 1),
                "normalized_entropy": pred["normalized_entropy"],
                "severity": "unknown",
                "is_reliable": False,
                "reliability_message": pred.get("rejection_reason"),
                "symptoms": [
                    "The uploaded image could not be reliably matched to a supported Andhra Pradesh crop leaf disease class."
                ],
                "alternatives": pred.get("top_candidates", []),
            },
            "treatment": {
                "chemical": "No chemical treatment recommended because the diagnosis is unconfirmed.",
                "organic": "Please retake a well-lit close-up of a single leaf of a supported AP crop (currently Blackgram; Chili optional).",
                "prevention": "Consult your nearest Rythu Bharosa Kendra (RBK) or ANGRAU KVK specialist for manual inspection.",
            },
            "recommendations": [
                "Retake photo in natural daylight focusing clearly on a single affected leaf",
                "Ensure the crop belongs to the trained Andhra Pradesh model classes",
                "Do not apply fungicides or insecticides without confirmed diagnosis",
            ],
            "warning": pred.get("rejection_reason"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "disclaimer": "Uncertain prediction rejected to prevent misdiagnosis. Consult local agricultural expert.",
        }

    meta = _lookup_disease_metadata(class_key)
    is_healthy = "healthy" in class_key.lower()
    severity = "None" if is_healthy else (meta.get("severity_default") or pred.get("severity", "Moderate").title())

    warnings = []
    if not is_reliable:
        warnings.append(
            f"Moderate/low confidence ({pred['confidence']:.1%}). Verify symptoms with an RBK/ANGRAU specialist before spraying."
        )
    if pred.get("crop_mismatch_warning"):
        warnings.append(
            f"Selected crop '{crop_type}' differs from the detected class '{meta['crop']}'. Confirm leaf crop identity."
        )

    recommendations = (
        [
            "Crop leaf appears healthy; continue routine scouting and balanced fertilization.",
            meta["prevention"],
        ]
        if is_healthy
        else [
            f"Chemical: {meta['chemical_treatment']}",
            f"Organic/Bio: {meta['organic_treatment']}",
            f"Prevention: {meta['prevention']}",
        ]
    )

    return {
        "success": True,
        "status": "success",
        "image_id": image_id,
        "image_info": image_info,
        "crop_type": crop_type or meta["crop"],
        "is_unknown_or_unsupported": False,
        "prediction_status": pred["prediction_status"],
        "model_used": pred["model_used"],
        "detection": {
            "disease": meta["disease_name"],
            "class_key": class_key,
            "crop": meta["crop"],
            "scientific_name": meta.get("scientific_name"),
            "confidence": pred["confidence"],
            "confidence_pct": round(pred["confidence"] * 100, 1),
            "normalized_entropy": pred["normalized_entropy"],
            "severity": severity,
            "is_reliable": is_reliable,
            "reliability_message": (
                "High-confidence AP EfficientNetB2 diagnosis"
                if pred["confidence"] >= 0.85
                else "Reliable detection" if is_reliable else "Advisory only - verify with expert"
            ),
            "symptoms": meta.get("symptoms", []),
            "alternatives": pred.get("alternatives", []),
        },
        "treatment": {
            "chemical": meta["chemical_treatment"],
            "organic": meta["organic_treatment"],
            "prevention": meta["prevention"],
        },
        "ap_relevance_notes": meta.get("ap_relevance_notes"),
        "dataset_source": meta.get("dataset_source"),
        "license": meta.get("license"),
        "recommendations": recommendations,
        "warning": " ".join(warnings) if warnings else None,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "AI-assisted decision support based on verified Andhra Pradesh leaf disease data. Confirm severe outbreaks with local ANGRAU/RBK experts.",
    }
