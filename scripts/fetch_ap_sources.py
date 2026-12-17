"""
Inspect and fetch verified Andhra Pradesh agricultural datasets from public APIs/repositories.
Logs provenance, licenses, and downloaded artifact details without fabricating any data.
"""
import json
import os
from pathlib import Path
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "dataset" / "andhra_pradesh" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def check_mendeley_dataset(dataset_id: str, name: str):
    url = f"https://data.mendeley.com/public-api/datasets/{dataset_id}"
    print(f"\n--- Checking Mendeley dataset: {name} ({dataset_id}) ---")
    try:
        r = requests.get(url, timeout=20)
        print("Status:", r.status_code)
        if r.status_code != 200:
            # Try v1/v2 API format
            r = requests.get(f"https://data.mendeley.com/api/datasets/{dataset_id}", timeout=20)
            print("Alt Status:", r.status_code)
        if r.status_code == 200:
            data = r.json()
            print("Name:", data.get("name"))
            print("DOI:", data.get("doi", {}).get("id") if isinstance(data.get("doi"), dict) else data.get("doi"))
            print("License:", data.get("license"))
            files = data.get("files", [])
            print(f"Files count: {len(files)}")
            for f in files[:15]:
                print("  -", f.get("filename"), "| size:", f.get("size"), "| id:", f.get("id"))
                cd = f.get("content_details", {})
                if cd:
                    print("    download_url:", cd.get("download_url"))
            out_meta = RAW_DIR / f"mendeley_{dataset_id}_meta.json"
            out_meta.write_text(json.dumps(data, indent=2), encoding="utf-8")
        else:
            print("Response:", r.text[:300])
    except Exception as exc:
        print("Error:", exc)


def check_url(url: str, label: str):
    print(f"\n--- Checking {label}: {url} ---")
    try:
        r = requests.get(url, timeout=20, stream=True)
        print("Status:", r.status_code, "Content-Type:", r.headers.get("content-type"), "Content-Length:", r.headers.get("content-length"))
        chunk = next(r.iter_content(chunk_size=512), b"")
        print("Preview:", chunk[:250])
        r.close()
    except Exception as exc:
        print("Error:", exc)


if __name__ == "__main__":
    check_mendeley_dataset("zfcv9fmrgv", "Blackgram Plant Leaf Disease (Krishna, AP)")
    check_mendeley_dataset("ymt8k9bjkn", "Chili Leaf Diseases (Krishna River Basin, AP)")
    check_url("https://archive-api.open-meteo.com/v1/archive?latitude=16.30&longitude=80.43&start_date=2024-01-01&end_date=2024-01-05&daily=temperature_2m_max,temperature_2m_min,precipitation_sum,relative_humidity_2m_mean", "Open-Meteo Archive (Guntur, AP)")
    check_url("https://raw.githubusercontent.com/karnsaurabhkumar/India_agri/master/agridata.csv", "India_agri agridata.csv")
    check_url("https://soilhealth.dac.gov.in/joomla-api/index.php/v1/nutrient/state", "Soil Health Card API probe")
