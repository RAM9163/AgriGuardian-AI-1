import json
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = PROJECT_ROOT / "backend" / "app" / "ml" / "models" / "plant_disease_model"

# Load model and labels
model_path = MODEL_DIR / "model.keras"
if not model_path.exists():
    model_path = MODEL_DIR / "model.h5"

model = tf.keras.models.load_model(str(model_path))

with open(MODEL_DIR / "labels.json", "r", encoding="utf-8") as f:
    labels = json.load(f)


def predict_image(image_path):
    print(f"Analyzing: {image_path}")
    img = Image.open(image_path).convert("RGB").resize((260, 260))
    img_array = np.asarray(img, dtype=np.float32)
    img_array = np.expand_dims(img_array, axis=0)

    predictions = model.predict(img_array, verbose=0)
    class_idx = int(np.argmax(predictions[0]))
    confidence = float(predictions[0][class_idx])

    print(f"Predicted: {labels.get(str(class_idx), f'Class_{class_idx}')}")
    print(f"Confidence: {confidence:.2%}")


if __name__ == "__main__":
    sample_dir = PROJECT_ROOT / "dataset" / "andhra_pradesh" / "plant_disease" / "blackgram" / "BPLD Dataset"
    sample_img = next(sample_dir.rglob("*.jpg"), None) if sample_dir.exists() else None
    if sample_img:
        predict_image(str(sample_img))
    else:
        print("No sample image found. Pass an image path to predict_image(path).")
