"""
Plant Disease Detection API Routes for AgriGuardian AI (Andhra Pradesh).
Connects directly to the trained EfficientNetB2 disease service (no mock/random logic).
"""
import hashlib
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.ml.predictor import get_model_status
from app.services.disease_service import (
    detect_disease as run_disease_detection,
    get_all_disease_classes,
    get_disease_evaluation_report,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Disease Detection"])

MAX_FILE_SIZE = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


@router.get("/")
async def get_disease_info():
    """Return supported AP disease classes, model status, and upload constraints."""
    classes = get_all_disease_classes()
    model_status = get_model_status()
    crops = sorted({c["crop"] for c in classes})
    return {
        "message": "AgriGuardian AI - Andhra Pradesh Plant Disease Detection API",
        "architecture": "EfficientNetB2 (260x260x3, ImageNet Transfer Learning)",
        "model_status": model_status,
        "supported_crops": crops,
        "total_classes": len(classes),
        "classes": classes,
        "max_file_size_mb": MAX_FILE_SIZE // (1024 * 1024),
        "allowed_formats": sorted(ext.lstrip(".").upper() for ext in ALLOWED_EXTENSIONS),
    }


@router.get("/model-status")
async def disease_model_status():
    return {
        "model": get_model_status(),
        "evaluation": get_disease_evaluation_report(),
    }


@router.get("/classes")
async def list_disease_classes(crop: Optional[str] = None):
    classes = get_all_disease_classes()
    if crop:
        classes = [c for c in classes if c["crop"].lower() == crop.strip().lower()]
    return {"total": len(classes), "classes": classes}


@router.post("/detect")
async def detect_disease(
    file: UploadFile = File(..., description="Plant leaf image (JPG/PNG/WEBP/BMP, max 5MB)"),
    crop_type: str = Form("unknown", description="Optional crop name (e.g., Blackgram)"),
):
    """Detect plant leaf disease using the trained EfficientNetB2 model."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a valid filename.")

    if file.content_type and not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Image too large ({len(contents) / (1024 * 1024):.1f}MB). Maximum allowed size is 5MB.",
        )

    await file.seek(0)
    # Attach size attribute on file.file wrapper cleanly via SpooledTemporaryFile or BytesIO
    import io

    class UploadedImageBuffer(io.BytesIO):
        def __init__(self, data: bytes, filename: str):
            super().__init__(data)
            self.filename = filename
            self.size = len(data)

    img_buf = UploadedImageBuffer(contents, file.filename)

    try:
        result = run_disease_detection(img_buf, crop_type=None if crop_type in ("unknown", "") else crop_type)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        logger.exception("Disease detection failed")
        raise HTTPException(status_code=500, detail=f"Error processing image: {exc}")

    if not result.get("success", False):
        raise HTTPException(status_code=503, detail=result.get("message", "Disease model unavailable"))

    result["filename"] = file.filename
    result["file_size_kb"] = round(len(contents) / 1024, 2)
    result["image_hash"] = hashlib.md5(contents).hexdigest()[:10]
    return result
