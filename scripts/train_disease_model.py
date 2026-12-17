"""
AgriGuardian AI - Plant Disease Detection Model Training (EfficientNetB2)
Trains strictly on verified Andhra Pradesh plant leaf disease datasets.
Architecture:
  - EfficientNetB2 (ImageNet pretrained, include_top=False, input 260x260x3)
  - GlobalAveragePooling2D -> Dropout(0.3) -> Dense(256, ReLU) -> Dropout(0.3) -> Softmax
Produces saved model (.keras), label mapping, and full test-set evaluation report.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from tensorflow.keras import layers, models
from tensorflow.keras.applications import EfficientNetB2
from tensorflow.keras.applications.efficientnet import preprocess_input
from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from tensorflow.keras.preprocessing.image import ImageDataGenerator

IMG_SIZE = 260
BATCH_SIZE = 16
SEED = 42
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AP_DISEASE_DIR = PROJECT_ROOT / "dataset" / "andhra_pradesh" / "plant_disease"
MODEL_DIR = PROJECT_ROOT / "backend" / "app" / "ml" / "models" / "plant_disease_model"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

BPLD_FOLDER_TO_CLASS = {
    "Anthracnose 230": "Blackgram___Anthracnose",
    "Healthy 220": "Blackgram___Healthy",
    "Leaf Crinckle 150": "Blackgram___Leaf_Crinkle",
    "Powdery Mildew 180": "Blackgram___Powdery_Mildew",
    "Yellow Mosaic 220": "Blackgram___Yellow_Mosaic",
}


def collect_verified_ap_images() -> tuple[list[str], list[str], list[dict]]:
    """Collect image paths and canonical class keys from verified AP datasets."""
    paths: list[str] = []
    labels: list[str] = []
    sources: list[dict] = []

    bpld_root = AP_DISEASE_DIR / "blackgram" / "BPLD Dataset"
    if bpld_root.exists():
        bpld_count = 0
        for folder_name, class_key in BPLD_FOLDER_TO_CLASS.items():
            folder = bpld_root / folder_name
            if not folder.exists():
                continue
            for img_path in sorted(folder.rglob("*")):
                if img_path.is_file() and img_path.suffix.lower() in IMAGE_EXTENSIONS:
                    paths.append(str(img_path))
                    labels.append(class_key)
                    bpld_count += 1
        sources.append({
            "name": "Blackgram Plant Leaf Disease Dataset (BPLD)",
            "doi": "10.17632/zfcv9fmrgv.3",
            "origin": "Nagayalanka, Krishna District, Andhra Pradesh",
            "license": "CC BY 4.0",
            "images": bpld_count,
        })

    # Optional additional AP chili dataset if manually extracted into dataset/andhra_pradesh/plant_disease/chili
    chili_root = AP_DISEASE_DIR / "chili"
    if chili_root.exists():
        chili_count = 0
        for subdir in sorted(chili_root.rglob("*")):
            if subdir.is_dir():
                direct_imgs = [
                    p for p in subdir.iterdir()
                    if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
                ]
                if direct_imgs:
                    clean_name = subdir.name.strip().replace(" ", "_")
                    class_key = f"Chili___{clean_name}"
                    for p in direct_imgs:
                        paths.append(str(p))
                        labels.append(class_key)
                        chili_count += 1
        if chili_count > 0:
            sources.append({
                "name": "Image Dataset on Chili Leaf Diseases in the Krishna River Basin",
                "doi": "10.17632/ymt8k9bjkn.3",
                "origin": "Guntur, Prakasam, Krishna & Kurnool, Andhra Pradesh (Krishna River Basin)",
                "license": "CC BY 4.0",
                "images": chili_count,
            })

    if not paths:
        raise FileNotFoundError(
            f"No verified Andhra Pradesh plant disease images found in {AP_DISEASE_DIR}. "
            "Run scripts/acquire_ap_datasets.py first."
        )
    return paths, labels, sources


def build_efficientnet_b2(num_classes: int) -> tf.keras.Model:
    base_model = EfficientNetB2(
        weights="imagenet",
        include_top=False,
        input_shape=(IMG_SIZE, IMG_SIZE, 3),
    )
    base_model.trainable = False

    inputs = layers.Input(shape=(IMG_SIZE, IMG_SIZE, 3), name="leaf_image_input")
    x = base_model(inputs, training=False)
    x = layers.GlobalAveragePooling2D(name="global_avg_pool")(x)
    x = layers.Dropout(0.3, name="head_dropout_1")(x)
    x = layers.Dense(256, activation="relu", name="head_dense_256")(x)
    x = layers.Dropout(0.3, name="head_dropout_2")(x)
    outputs = layers.Dense(num_classes, activation="softmax", name="disease_softmax")(x)

    model = models.Model(inputs=inputs, outputs=outputs, name="AgriGuardian_EfficientNetB2")
    return model, base_model


def main():
    parser = argparse.ArgumentParser(description="Train EfficientNetB2 on AP Plant Disease Dataset")
    parser.add_argument("--epochs", type=int, default=12, help="Initial frozen-backbone epochs")
    parser.add_argument("--fine-tune-epochs", type=int, default=8, help="Fine-tuning epochs on top EfficientNetB2 layers")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--resume-checkpoint", action="store_true", help="Resume from saved model.keras checkpoint and run fine-tuning + test evaluation")
    args = parser.parse_args()

    tf.keras.utils.set_random_seed(SEED)
    print("=" * 70)
    print("AgriGuardian AI - EfficientNetB2 Plant Disease Training (Andhra Pradesh)")
    print("=" * 70)
    print("TensorFlow:", tf.__version__, "| Devices:", tf.config.list_physical_devices())

    paths, str_labels, sources = collect_verified_ap_images()
    class_names = sorted(set(str_labels))
    class_to_idx = {c: i for i, c in enumerate(class_names)}
    y_all = np.array([class_to_idx[l] for l in str_labels])
    paths_arr = np.array(paths)

    print(f"Total verified AP images: {len(paths_arr)} across {len(class_names)} classes:")
    for c in class_names:
        print(f"  - {c}: {sum(1 for l in str_labels if l == c)}")

    # Stratified 70% train / 15% val / 15% test split BEFORE any augmentation
    train_paths, temp_paths, train_y, temp_y = train_test_split(
        paths_arr, y_all, test_size=0.30, random_state=SEED, stratify=y_all
    )
    val_paths, test_paths, val_y, test_y = train_test_split(
        temp_paths, temp_y, test_size=0.50, random_state=SEED, stratify=temp_y
    )
    print(f"Split -> Train: {len(train_paths)}, Val: {len(val_paths)}, Test: {len(test_paths)}")

    weights = compute_class_weight("balanced", classes=np.unique(train_y), y=train_y)
    class_weights = {int(c): float(w) for c, w in zip(np.unique(train_y), weights)}

    train_datagen = ImageDataGenerator(
        preprocessing_function=preprocess_input,
        rotation_range=25,
        width_shift_range=0.12,
        height_shift_range=0.12,
        zoom_range=0.15,
        shear_range=0.1,
        brightness_range=(0.85, 1.15),
        horizontal_flip=True,
        vertical_flip=True,
        fill_mode="nearest",
    )
    eval_datagen = ImageDataGenerator(preprocessing_function=preprocess_input)

    def make_df(p_arr, y_arr):
        return pd.DataFrame({"filename": p_arr, "class": [class_names[i] for i in y_arr]})

    train_gen = train_datagen.flow_from_dataframe(
        make_df(train_paths, train_y),
        x_col="filename", y_col="class", classes=class_names,
        target_size=(IMG_SIZE, IMG_SIZE), batch_size=args.batch_size,
        class_mode="categorical", shuffle=True, seed=SEED,
    )
    val_gen = eval_datagen.flow_from_dataframe(
        make_df(val_paths, val_y),
        x_col="filename", y_col="class", classes=class_names,
        target_size=(IMG_SIZE, IMG_SIZE), batch_size=args.batch_size,
        class_mode="categorical", shuffle=False,
    )
    test_gen = eval_datagen.flow_from_dataframe(
        make_df(test_paths, test_y),
        x_col="filename", y_col="class", classes=class_names,
        target_size=(IMG_SIZE, IMG_SIZE), batch_size=args.batch_size,
        class_mode="categorical", shuffle=False,
    )

    model_file = MODEL_DIR / "model.keras"
    callbacks = [
        EarlyStopping(monitor="val_loss", patience=4, restore_best_weights=True, verbose=1),
        ReduceLROnPlateau(monitor="val_loss", factor=0.3, patience=2, min_lr=1e-6, verbose=1),
        ModelCheckpoint(filepath=str(model_file), monitor="val_loss", save_best_only=True, verbose=1),
    ]

    if args.resume_checkpoint and model_file.exists():
        print(f"\n--- Resuming from saved checkpoint {model_file} ---")
        model = tf.keras.models.load_model(str(model_file))
        base_model = next((l for l in model.layers if "efficientnet" in l.name.lower()), None)
    else:
        model, base_model = build_efficientnet_b2(len(class_names))
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
            loss="categorical_crossentropy",
            metrics=["accuracy"],
        )
        model.summary()

        print("\n--- Stage 1: Training Classification Head (Frozen EfficientNetB2 Backbone) ---")
        model.fit(
            train_gen,
            epochs=args.epochs,
            validation_data=val_gen,
            class_weight=class_weights,
            callbacks=callbacks,
            verbose=1,
        )

    if args.fine_tune_epochs > 0 and base_model is not None:
        print("\n--- Stage 2: Fine-tuning Top 30 EfficientNetB2 Layers ---")
        base_model.trainable = True
        for layer in base_model.layers[:-30]:
            layer.trainable = False
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=1e-4),
            loss="categorical_crossentropy",
            metrics=["accuracy"],
        )
        model.fit(
            train_gen,
            epochs=args.fine_tune_epochs,
            validation_data=val_gen,
            class_weight=class_weights,
            callbacks=callbacks,
            verbose=1,
        )

    # Load best checkpoint saved by ModelCheckpoint
    best_model = tf.keras.models.load_model(str(model_file))

    # Evaluate on held-out Test Set
    print("\n--- Evaluating on Held-Out Test Set ---")
    test_gen.reset()
    probs = best_model.predict(test_gen, verbose=1)
    y_pred = np.argmax(probs, axis=1)
    y_true = test_gen.classes

    test_acc = float(accuracy_score(y_true, y_pred))
    prec_macro, rec_macro, f1_macro, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    prec_weighted, rec_weighted, f1_weighted, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
    cm = confusion_matrix(y_true, y_pred).tolist()
    per_class = classification_report(y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0)

    print(f"Test Accuracy:          {test_acc:.4f}")
    print(f"Test Precision (Macro): {prec_macro:.4f}")
    print(f"Test Recall (Macro):    {rec_macro:.4f}")
    print(f"Test F1-Score (Macro):  {f1_macro:.4f}")
    print("\nClassification Report:\n", classification_report(y_true, y_pred, target_names=class_names, zero_division=0))
    print("Confusion Matrix:\n", np.array(cm))

    labels_payload = {str(i): name for i, name in enumerate(class_names)}
    (MODEL_DIR / "labels.json").write_text(json.dumps(labels_payload, indent=2), encoding="utf-8")

    # Save also H5 copy for legacy reference if needed, while primary is model.keras
    try:
        best_model.save(str(MODEL_DIR / "model.h5"))
    except Exception as exc:
        print(f"[WARN] Could not export legacy .h5 copy: {exc}")

    eval_report = {
        "model_architecture": "EfficientNetB2",
        "pretrained_weights": "imagenet",
        "input_shape": [IMG_SIZE, IMG_SIZE, 3],
        "head_layers": ["GlobalAveragePooling2D", "Dropout(0.3)", "Dense(256, relu)", "Dropout(0.3)", f"Dense({len(class_names)}, softmax)"],
        "preprocessing": "tensorflow.keras.applications.efficientnet.preprocess_input (expects [0, 255] float32 RGB)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "datasets": sources,
        "split_counts": {"train": int(len(train_paths)), "validation": int(len(val_paths)), "test": int(len(test_paths))},
        "classes": class_names,
        "test_metrics": {
            "accuracy": round(test_acc, 4),
            "precision_macro": round(float(prec_macro), 4),
            "recall_macro": round(float(rec_macro), 4),
            "f1_macro": round(float(f1_macro), 4),
            "precision_weighted": round(float(prec_weighted), 4),
            "recall_weighted": round(float(rec_weighted), 4),
            "f1_weighted": round(float(f1_weighted), 4),
        },
        "confusion_matrix": cm,
        "per_class_metrics": per_class,
        "confidence_thresholds": {
            "accepted_min_confidence": 0.65,
            "high_confidence": 0.85,
            "max_normalized_entropy": 0.72,
            "rejection_policy": "Reject predictions below 0.65 confidence or above 0.72 normalized Shannon entropy as unknown/unsupported.",
        },
    }
    (MODEL_DIR / "evaluation_report.json").write_text(json.dumps(eval_report, indent=2), encoding="utf-8")
    (MODEL_DIR / "model_metadata.json").write_text(
        json.dumps({
            "architecture": "EfficientNetB2",
            "input_size": [IMG_SIZE, IMG_SIZE],
            "num_classes": len(class_names),
            "labels": labels_payload,
            "model_file": "model.keras",
            "preprocessing": "efficientnet",
        }, indent=2),
        encoding="utf-8",
    )
    print(f"\n[SAVED] Model, labels, and evaluation report in {MODEL_DIR}")


if __name__ == "__main__":
    main()
