
import requests
import zipfile
from pathlib import Path
from tqdm import tqdm

# Project paths
PROJECT_DIR = Path(__file__).resolve().parent
DATASET_DIR = PROJECT_DIR / "dataset" / "plantdisease"
ZIP_PATH = PROJECT_DIR / "plantvillage.zip"
TEMP_PATH = PROJECT_DIR / "plantvillage.zip.part"

# Verified PlantVillage download URL
URL = (
    "https://data.mendeley.com/public-files/datasets/"
    "tywbtsjrjv/files/"
    "d5652a28-c1d8-4b76-97f3-72fb80f94efc/file_downloaded"
)

EXPECTED_CLASSES = 38

def download_dataset():
    print("=" * 60)
    print("Downloading PlantVillage Dataset")
    print("=" * 60)

    if DATASET_DIR.exists():
        existing_classes = list(DATASET_DIR.rglob("*.jpg"))
        if existing_classes:
            print("Dataset files already exist. Check before downloading again.")
            return

    try:
        with requests.get(URL, stream=True, timeout=(30, 120)) as response:
            response.raise_for_status()

            total_size = int(response.headers.get("content-length", 0))

            with open(TEMP_PATH, "wb") as file:
                with tqdm(
                    total=total_size or None,
                    unit="B",
                    unit_scale=True,
                    desc="Downloading"
                ) as progress:
                    for chunk in response.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            file.write(chunk)
                            progress.update(len(chunk))

        TEMP_PATH.replace(ZIP_PATH)
        print("\nDownload completed.")

    except Exception as error:
        TEMP_PATH.unlink(missing_ok=True)
        raise RuntimeError(f"Download failed: {error}")

def extract_dataset():
    print("\nValidating ZIP file...")

    if not ZIP_PATH.exists():
        raise FileNotFoundError("Dataset ZIP file not found.")

    if not zipfile.is_zipfile(ZIP_PATH):
        raise ValueError("Downloaded file is not a valid ZIP archive.")

    DATASET_DIR.mkdir(parents=True, exist_ok=True)

    print("Extracting dataset...")

    with zipfile.ZipFile(ZIP_PATH, "r") as archive:
        bad_file = archive.testzip()

        if bad_file:
            raise ValueError(f"Corrupted ZIP member: {bad_file}")

        # Prevent ZIP path traversal
        destination = DATASET_DIR.resolve()

        for member in archive.infolist():
            target = (DATASET_DIR / member.filename).resolve()

            if not target.is_relative_to(destination):
                raise ValueError("Unsafe ZIP file path detected.")

        archive.extractall(DATASET_DIR)

    # Locate the actual 38-class directory
    expected_root = (
        DATASET_DIR /
        "Plant_leave_diseases_dataset_without_augmentation"
    )

    if expected_root.exists():
        class_root = expected_root
    else:
        class_root = DATASET_DIR

    class_folders = [
        folder for folder in class_root.iterdir()
        if folder.is_dir()
    ]

    image_count = sum(
        1 for extension in ("*.jpg", "*.JPG", "*.jpeg", "*.png")
        for _ in class_root.rglob(extension)
    )

    print("\nExtraction completed.")
    print(f"Class folders found: {len(class_folders)}")
    print(f"Images found: {image_count}")
    print(f"Dataset location: {class_root}")

    if len(class_folders) != EXPECTED_CLASSES:
        print("WARNING: Expected 38 class folders.")
        print("Check the extracted folder structure before training.")
    else:
        print("All 38 class folders found successfully.")

    print("\nZIP file retained for backup:", ZIP_PATH)

if __name__ == "__main__":
    download_dataset()
    extract_dataset()