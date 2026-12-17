
"""
AgriGuardian AI - Plant Disease Detection Training
MobileNetV2 transfer learning for 39 image classes.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import tensorflow as tf

from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight

from keras import layers, models
from keras.applications import MobileNetV2
from keras.applications.mobilenet_v2 import preprocess_input
from keras.callbacks import EarlyStopping, ModelCheckpoint, ReduceLROnPlateau
from keras.src.legacy.preprocessing.image import ImageDataGenerator

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

IMG_SIZE = 224
BATCH_SIZE = 16
EPOCHS = 5
SEED = 42

PROJECT_DIR = Path(__file__).resolve().parent.parent

DATASET_PATH = (
    PROJECT_DIR
    / "dataset"
    / "plantdisease"
    / "Plant_leave_diseases_dataset_without_augmentation"
)

MODEL_SAVE_PATH = (
    PROJECT_DIR
    / "backend"
    / "app"
    / "ml"
    / "models"
    / "plant_disease_model"
)

MODEL_SAVE_PATH.mkdir(parents=True, exist_ok=True)

MODEL_FILE = MODEL_SAVE_PATH / "model.keras"
LABELS_FILE = MODEL_SAVE_PATH / "labels.json"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}

print("=" * 65)
print("AgriGuardian AI - Disease Detection Training")
print("=" * 65)

print("TensorFlow:", tf.__version__)
print("Training device: CPU/GPU automatically selected")
print("Dataset:", DATASET_PATH)
print("Model output:", MODEL_SAVE_PATH)

# --------------------------------------------------
# VERIFY DATASET
# --------------------------------------------------

if not DATASET_PATH.exists():
    raise FileNotFoundError(
        f"Dataset folder not found: {DATASET_PATH}"
    )

class_names = sorted(
    folder.name
    for folder in DATASET_PATH.iterdir()
    if folder.is_dir()
)

if len(class_names) < 2:
    raise ValueError("Not enough class folders found.")

print("\nClasses found:", len(class_names))

# --------------------------------------------------
# COLLECT IMAGE PATHS
# --------------------------------------------------

image_paths = []
image_labels = []

for class_index, class_name in enumerate(class_names):
    class_folder = DATASET_PATH / class_name

    class_images = [
        path for path in class_folder.rglob("*")
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTENSIONS
    ]

    print(f"{class_name}: {len(class_images)} images")

    for image_path in class_images:
        image_paths.append(str(image_path))
        image_labels.append(class_index)

image_paths = np.array(image_paths)
image_labels = np.array(image_labels)

if len(image_paths) == 0:
    raise ValueError("No valid images found.")

print("\nTotal images:", len(image_paths))

# --------------------------------------------------
# STRATIFIED TRAIN / VALIDATION SPLIT
# --------------------------------------------------

train_paths, val_paths, train_labels, val_labels = train_test_split(
    image_paths,
    image_labels,
    test_size=0.20,
    random_state=SEED,
    stratify=image_labels
)

print("\nTraining images:", len(train_paths))
print("Validation images:", len(val_paths))

# --------------------------------------------------
# CLASS WEIGHTS
# --------------------------------------------------

weights = compute_class_weight(
    class_weight="balanced",
    classes=np.unique(train_labels),
    y=train_labels
)

class_weights = {
    int(class_index): float(weight)
    for class_index, weight in zip(
        np.unique(train_labels), weights
    )
}

# --------------------------------------------------
# DATA GENERATORS
# --------------------------------------------------

train_datagen = ImageDataGenerator(
    preprocessing_function=preprocess_input,
    rotation_range=20,
    width_shift_range=0.1,
    height_shift_range=0.1,
    zoom_range=0.15,
    horizontal_flip=True
)

val_datagen = ImageDataGenerator(
    preprocessing_function=preprocess_input
)

train_generator = train_datagen.flow_from_dataframe(
    dataframe=pd.DataFrame({
        "filename": train_paths,
        "class": [class_names[i] for i in train_labels]
    }),
    x_col="filename",
    y_col="class",
    classes=class_names,
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    shuffle=True,
    seed=SEED
)

validation_generator = val_datagen.flow_from_dataframe(
    dataframe=pd.DataFrame({
        "filename": val_paths,
        "class": [class_names[i] for i in val_labels]
    }),
    x_col="filename",
    y_col="class",
    classes=class_names,
    target_size=(IMG_SIZE, IMG_SIZE),
    batch_size=BATCH_SIZE,
    class_mode="categorical",
    shuffle=False
)

# --------------------------------------------------
# BUILD MOBILENETV2 MODEL
# --------------------------------------------------

print("\nBuilding MobileNetV2 model...")

base_model = MobileNetV2(
    weights="imagenet",
    include_top=False,
    input_shape=(IMG_SIZE, IMG_SIZE, 3)
)

base_model.trainable = False

inputs = layers.Input(shape=(IMG_SIZE, IMG_SIZE, 3))

x = base_model(inputs, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dropout(0.3)(x)
x = layers.Dense(256, activation="relu")(x)
x = layers.Dropout(0.3)(x)

outputs = layers.Dense(
    len(class_names),
    activation="softmax"
)(x)

model = models.Model(inputs, outputs)

model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=0.001),
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

model.summary()

# --------------------------------------------------
# CALLBACKS
# --------------------------------------------------

callbacks = [
    EarlyStopping(
        monitor="val_loss",
        patience=3,
        restore_best_weights=True
    ),
    ReduceLROnPlateau(
        monitor="val_loss",
        factor=0.2,
        patience=2,
        min_lr=1e-6
    ),
    ModelCheckpoint(
        filepath=str(MODEL_FILE),
        monitor="val_loss",
        save_best_only=True,
        verbose=1
    )
]

# --------------------------------------------------
# TRAIN
# --------------------------------------------------

print("\nStarting training...")

history = model.fit(
    train_generator,
    epochs=EPOCHS,
    validation_data=validation_generator,
    class_weight=class_weights,
    callbacks=callbacks,
    verbose=1
)

# --------------------------------------------------
# EVALUATE
# --------------------------------------------------

print("\nEvaluating model...")

val_loss, val_accuracy = model.evaluate(
    validation_generator,
    verbose=1
)

print(f"\nValidation Loss: {val_loss:.4f}")
print(f"Validation Accuracy: {val_accuracy:.4f}")

# --------------------------------------------------
# SAVE MODEL AND LABELS
# --------------------------------------------------

print("\nSaving final model...")

model.save(str(MODEL_FILE))

with open(LABELS_FILE, "w", encoding="utf-8") as file:
    json.dump(
        {str(i): name for i, name in enumerate(class_names)},
        file,
        indent=4,
        ensure_ascii=False
    )

print("\n" + "=" * 65)
print("TRAINING COMPLETED")
print("=" * 65)

print("Model:", MODEL_FILE)
print("Labels:", LABELS_FILE)
print("Classes:", len(class_names))
print(f"Validation Accuracy: {val_accuracy:.2%}")
