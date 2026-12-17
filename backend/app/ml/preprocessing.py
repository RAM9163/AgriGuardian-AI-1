"""
Image validation and preprocessing for EfficientNetB2 (260x260x3) plant disease detection.
Uses TensorFlow EfficientNet preprocessing (float32 RGB in [0, 255] matching training).
"""
import hashlib
import io
import logging
from typing import Tuple

import numpy as np
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger(__name__)

EFFICIENTNET_B2_SIZE: Tuple[int, int] = (260, 260)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "bmp"}


def _read_pil_image(image_file) -> Image.Image:
    if isinstance(image_file, (str, bytes)):
        if isinstance(image_file, bytes):
            return Image.open(io.BytesIO(image_file))
        return Image.open(image_file)
    if hasattr(image_file, "seek"):
        image_file.seek(0)
    raw = image_file.read()
    if hasattr(image_file, "seek"):
        image_file.seek(0)
    return Image.open(io.BytesIO(raw))


def validate_image(image_file, max_size_mb: int = 5) -> bool:
    """Validate uploaded image size, extension, format, and non-trivial pixel content."""
    if hasattr(image_file, "size") and image_file.size and image_file.size > max_size_mb * 1024 * 1024:
        raise ValueError(f"Image too large. Maximum size is {max_size_mb}MB")

    if hasattr(image_file, "filename") and image_file.filename:
        ext = image_file.filename.rsplit(".", 1)[-1].lower() if "." in image_file.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file format '.{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}")

    try:
        img = _read_pil_image(image_file)
        img.verify()
        # Re-open after verify() to inspect dimensions and variance
        img2 = _read_pil_image(image_file).convert("RGB")
        w, h = img2.size
        if w < 32 or h < 32:
            raise ValueError("Image resolution is too small (minimum 32x32 pixels).")
        arr = np.asarray(img2, dtype=np.float32)
        if float(np.std(arr)) < 2.0:
            raise ValueError("Image appears blank or uniform; please upload a clear leaf photo.")
        logger.info("Image validation passed: %s, %dx%d", img.format, w, h)
        return True
    except UnidentifiedImageError as exc:
        raise ValueError("Invalid or corrupted image file.") from exc
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Invalid image file: {exc}") from exc


def preprocess_image(image_file, target_size: Tuple[int, int] = EFFICIENTNET_B2_SIZE) -> np.ndarray:
    """
    Preprocess image to match EfficientNetB2 training pipeline:
    RGB resize to (260, 260) -> float32 [0, 255] -> efficientnet.preprocess_input -> batch dim.
    """
    try:
        image = _read_pil_image(image_file)
        if image.mode != "RGB":
            image = image.convert("RGB")
        image = image.resize(target_size, Image.Resampling.BILINEAR)
        arr = np.asarray(image, dtype=np.float32)
        # tf.keras.applications.efficientnet.preprocess_input expects [0, 255] float32
        arr = np.expand_dims(arr, axis=0)
        return arr
    except Exception as exc:
        logger.error("Error preprocessing image: %s", exc)
        raise ValueError(f"Error preprocessing image: {exc}") from exc


def get_image_hash(image_array: np.ndarray) -> str:
    return hashlib.md5(image_array.tobytes()).hexdigest()


def get_image_info(image_file) -> dict:
    try:
        image = _read_pil_image(image_file)
        info = {
            "format": image.format or "unknown",
            "mode": image.mode,
            "size": list(image.size),
            "width": image.width,
            "height": image.height,
        }
        if hasattr(image_file, "filename") and image_file.filename:
            info["filename"] = image_file.filename
        if hasattr(image_file, "size") and image_file.size is not None:
            info["file_size_kb"] = round(image_file.size / 1024, 2)
        return info
    except Exception as exc:
        logger.error("Error getting image info: %s", exc)
        return {"error": str(exc), "format": "unknown", "size": [0, 0], "width": 0, "height": 0}
