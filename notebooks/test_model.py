import json
from pathlib import Path

import numpy as np
import tensorflow as tf
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = PROJECT_ROOT / "backend" / "app" / "ml" / "models" / "plant_disease_model"

print("=" * 50)
print("Testing Plant Disease Detection Model")
print("=" * 50)

# Load model
model_path = MODEL_DIR / "model.keras"
if not model_path.exists():
    model_path = MODEL_DIR / "model.h5"
labels_path = MODEL_DIR / "labels.json"

print(f"\nLoading model from: {model_path}")
model = tf.keras.models.load_model(str(model_path))

print(f"Loading labels from: {labels_path}")
with open(labels_path, "r", encoding="utf-8") as f:
    labels = json.load(f)

print("Model loaded successfully!")
print(f"Number of classes: {len(labels)}")


def predict_image(image_path):
    """Predict disease from an image file"""
    print(f"\nAnalyzing: {image_path}")

    # Load and preprocess image for EfficientNetB2 (260x260 RGB float32 [0, 255])
    img = Image.open(image_path).convert("RGB").resize((260, 260))
    img_array = np.asarray(img, dtype=np.float32)
    img_array = np.expand_dims(img_array, axis=0)

    # Predict
    predictions = model.predict(img_array, verbose=0)
    class_idx = int(np.argmax(predictions[0]))
    confidence = float(predictions[0][class_idx])
    label = labels.get(str(class_idx), f"Class_{class_idx}")

    print(f"Predicted: {label}")
    print(f"Confidence: {confidence:.2%}")

    # Show top 3 predictions
    print("\nTop 3 predictions:")
    top3 = np.argsort(predictions[0])[-3:][::-1]
    for i, idx in enumerate(top3):
        idx_int = int(idx)
        print(f"   {i + 1}. {labels.get(str(idx_int), f'Class_{idx_int}')}: {predictions[0][idx_int]:.2%}")

    return label, confidence


print("\n" + "=" * 50)
print("Test script ready!")
print("=" * 50)
print("\nTo test with an image, call:")
print('predict_image("path/to/your/test/image.jpg")')
