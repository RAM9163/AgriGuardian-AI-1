"""
Plant Disease Prediction Handler (EfficientNetB2).
Loads trained TensorFlow/Keras EfficientNetB2 model (.keras primary, .h5 fallback),
validates inputs, and applies confidence + entropy rejection for unknown/unsupported images.
No random/mock predictions are generated.
"""
import json
import logging
import math
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np

from .preprocessing import EFFICIENTNET_B2_SIZE, preprocess_image, validate_image

logger = logging.getLogger(__name__)

MODEL_DIR = Path(__file__).resolve().parent / "models" / "plant_disease_model"
MODEL_KERAS_PATH = MODEL_DIR / "model.keras"
MODEL_H5_PATH = MODEL_DIR / "model.h5"
LABELS_PATH = MODEL_DIR / "labels.json"
METADATA_PATH = MODEL_DIR / "model_metadata.json"

CONFIDENCE_THRESHOLDS = {
    "rejected": 0.65,
    "reliable": 0.75,
    "high": 0.85,
    "max_normalized_entropy": 0.72,
}


class DiseasePredictor:
    """EfficientNetB2 Plant Disease Prediction Handler."""

    def __init__(self):
        self.model = None
        self.labels: Dict[str, str] = {}
        self.model_loaded = False
        self.model_path_used: Optional[str] = None
        self.architecture = "EfficientNetB2"
        self.input_size = EFFICIENTNET_B2_SIZE
        self._load_model()

    def _load_model(self) -> bool:
        try:
            chosen_path = MODEL_KERAS_PATH if MODEL_KERAS_PATH.exists() else (MODEL_H5_PATH if MODEL_H5_PATH.exists() else None)
            if chosen_path is None:
                logger.error("Trained disease model not found at %s or %s", MODEL_KERAS_PATH, MODEL_H5_PATH)
                self.model_loaded = False
                return False

            if not LABELS_PATH.exists():
                logger.error("Labels mapping file not found at %s", LABELS_PATH)
                self.model_loaded = False
                return False

            import tensorflow as tf

            logger.info("Loading EfficientNetB2 disease model from %s", chosen_path)
            self.model = tf.keras.models.load_model(str(chosen_path))
            self.model_path_used = str(chosen_path)

            with open(LABELS_PATH, "r", encoding="utf-8") as f:
                self.labels = json.load(f)

            if METADATA_PATH.exists():
                meta = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
                self.architecture = meta.get("architecture", "EfficientNetB2")
                sz = meta.get("input_size", [260, 260])
                self.input_size = (int(sz[0]), int(sz[1]))

            self.model_loaded = True
            logger.info("Disease model loaded (%s, %d classes)", self.architecture, len(self.labels))
            return True
        except Exception as exc:
            logger.exception("Failed to load plant disease model: %s", exc)
            self.model_loaded = False
            return False

    def reload(self) -> bool:
        return self._load_model()

    def predict(self, image_file, crop_type: Optional[str] = None) -> Dict[str, Any]:
        if not self.model_loaded or self.model is None:
            return {
                "success": False,
                "error": "Plant disease model is not loaded. Train the EfficientNetB2 model first.",
                "model_loaded": False,
            }

        validate_image(image_file)
        image_tensor = preprocess_image(image_file, target_size=self.input_size)
        probs = self.model.predict(image_tensor, verbose=0)[0]
        num_classes = len(probs)

        sorted_indices = np.argsort(probs)[::-1]
        primary_idx = int(sorted_indices[0])
        primary_conf = float(probs[primary_idx])
        primary_key = self.labels.get(str(primary_idx), f"Class_{primary_idx}")

        # Normalized Shannon entropy in [0, 1] to detect out-of-distribution / flat uncertainty
        probs_clipped = np.clip(probs, 1e-12, 1.0)
        entropy = float(-np.sum(probs_clipped * np.log(probs_clipped)))
        max_entropy = math.log(max(num_classes, 2))
        normalized_entropy = round(entropy / max_entropy, 4)

        top_candidates = []
        for idx in sorted_indices[:3]:
            key = self.labels.get(str(int(idx)), f"Class_{int(idx)}")
            top_candidates.append({
                "class_key": key,
                "disease": key.replace("___", " - ").replace("_", " "),
                "confidence": round(float(probs[int(idx)]), 4),
            })

        is_rejected = (
            primary_conf < CONFIDENCE_THRESHOLDS["rejected"]
            or normalized_entropy > CONFIDENCE_THRESHOLDS["max_normalized_entropy"]
        )

        # Check optional crop mismatch warning (e.g., farmer selected another crop not in trained model)
        crop_mismatch = False
        trained_crop = primary_key.split("___")[0] if "___" in primary_key else "Unknown"
        if crop_type and crop_type.lower() not in ("unknown", "not specified", "", trained_crop.lower()):
            crop_mismatch = True

        if is_rejected:
            status = "rejected_uncertain"
            is_reliable = False
            severity = "unknown"
            rejection_reason = (
                f"Model confidence ({primary_conf:.1%}) is below {CONFIDENCE_THRESHOLDS['rejected']:.0%} "
                f"or prediction uncertainty is too high (entropy={normalized_entropy:.2f}). "
                "The image may not be a clear leaf of a supported Andhra Pradesh crop."
            )
        elif primary_conf < CONFIDENCE_THRESHOLDS["reliable"]:
            status = "low_confidence_advisory"
            is_reliable = False
            severity = "moderate"
            rejection_reason = None
        else:
            status = "confirmed"
            is_reliable = True
            severity = "high" if primary_conf >= CONFIDENCE_THRESHOLDS["high"] else "moderate"
            rejection_reason = None

        return {
            "success": True,
            "prediction_status": status,
            "is_unknown_or_unsupported": is_rejected,
            "is_reliable": is_reliable,
            "rejection_reason": rejection_reason,
            "crop_mismatch_warning": crop_mismatch,
            "requested_crop_type": crop_type,
            "class_key": "Unknown" if is_rejected else primary_key,
            "disease": "Unknown / Unsupported Leaf Image" if is_rejected else primary_key.replace("___", " - ").replace("_", " "),
            "confidence": round(primary_conf, 4),
            "normalized_entropy": normalized_entropy,
            "severity": severity,
            "alternatives": top_candidates[1:] if not is_rejected else top_candidates,
            "top_candidates": top_candidates,
            "model_used": f"{self.architecture} (AP Verified Dataset)",
        }

    def get_model_info(self) -> Dict[str, Any]:
        if self.model_loaded and self.model is not None:
            return {
                "loaded": True,
                "architecture": self.architecture,
                "model_path": self.model_path_used,
                "input_shape": list(self.model.input_shape),
                "output_shape": list(self.model.output_shape),
                "num_classes": len(self.labels),
                "classes": list(self.labels.values()),
            }
        return {
            "loaded": False,
            "architecture": self.architecture,
            "message": "Model not loaded. Train EfficientNetB2 using scripts/train_disease_model.py.",
        }


_predictor_instance: Optional[DiseasePredictor] = None


def get_predictor() -> DiseasePredictor:
    global _predictor_instance
    if _predictor_instance is None:
        _predictor_instance = DiseasePredictor()
    return _predictor_instance


def predict_disease(image_file, crop_type: Optional[str] = None) -> Dict[str, Any]:
    return get_predictor().predict(image_file, crop_type=crop_type)


def get_model_status() -> Dict[str, Any]:
    return get_predictor().get_model_info()
