"""
Acquire and validate verified Andhra Pradesh datasets for AgriGuardian AI.
Sources:
1. Plant Disease (AP-specific, CC BY 4.0):
   - Blackgram Plant Leaf Disease Dataset (Krishna Dist, AP) - DOI: 10.17632/zfcv9fmrgv.3
   - Chili Leaf Diseases in Krishna River Basin (Guntur/Prakasam/Krishna/Kurnool, AP) - DOI: 10.17632/ymt8k9bjkn.3
2. Historical Weather (All 26 AP Districts, CC BY 4.0):
   - Open-Meteo Historical Weather Archive API (2019-2025 daily measurements)
3. Crop Production (AP Districts):
   - Historical DES/ICRISAT India_agri dataset filtered strictly to Andhra Pradesh districts (excluding Telangana)
4. Soil Probe:
   - Probes public repositories to check availability of verified AP soil records (never fabricates data)
"""
import csv
import hashlib
import json
import time
import zipfile
from pathlib import Path
import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AgriGuardianAI/1.0"})
_retry = Retry(total=4, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
SESSION.mount("https://", HTTPAdapter(max_retries=_retry))
SESSION.mount("http://", HTTPAdapter(max_retries=_retry))

PROJECT_ROOT = Path(__file__).resolve().parent.parent
AP_DIR = PROJECT_ROOT / "dataset" / "andhra_pradesh"
RAW_DIR = AP_DIR / "raw"
PLANT_DIR = AP_DIR / "plant_disease"
CROP_DIR = AP_DIR / "crop_production"
WEATHER_DIR = AP_DIR / "historical_weather"
SOIL_DIR = AP_DIR / "soil"

for d in (RAW_DIR, PLANT_DIR, CROP_DIR, WEATHER_DIR, SOIL_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Official 26 Districts of Andhra Pradesh (post-2022 reorganization) with verified headquarters coordinates
# and erstwhile (pre-2022) parent district mapping for historical DES/ICRISAT data linkage.
AP_DISTRICTS = [
    {"district": "Srikakulam", "hq": "Srikakulam", "lat": 18.2949, "lon": 83.8938, "zone": "North Coastal", "parent_district": "Srikakulam"},
    {"district": "Parvathipuram Manyam", "hq": "Parvathipuram", "lat": 18.7833, "lon": 83.4256, "zone": "North Coastal", "parent_district": "Vizianagaram"},
    {"district": "Vizianagaram", "hq": "Vizianagaram", "lat": 18.1067, "lon": 83.3956, "zone": "North Coastal", "parent_district": "Vizianagaram"},
    {"district": "Visakhapatnam", "hq": "Visakhapatnam", "lat": 17.6868, "lon": 83.2185, "zone": "North Coastal", "parent_district": "Visakhapatnam"},
    {"district": "Alluri Sitharama Raju", "hq": "Paderu", "lat": 18.0819, "lon": 82.6619, "zone": "High Altitude & Tribal", "parent_district": "Visakhapatnam"},
    {"district": "Anakapalli", "hq": "Anakapalli", "lat": 17.6913, "lon": 83.0039, "zone": "North Coastal", "parent_district": "Visakhapatnam"},
    {"district": "Kakinada", "hq": "Kakinada", "lat": 16.9891, "lon": 82.2475, "zone": "Godavari", "parent_district": "East Godavari"},
    {"district": "East Godavari", "hq": "Rajamahendravaram", "lat": 17.0005, "lon": 81.8040, "zone": "Godavari", "parent_district": "East Godavari"},
    {"district": "Dr. B.R. Ambedkar Konaseema", "hq": "Amalapuram", "lat": 16.5787, "lon": 82.0061, "zone": "Godavari", "parent_district": "East Godavari"},
    {"district": "Eluru", "hq": "Eluru", "lat": 16.7107, "lon": 81.0952, "zone": "Godavari", "parent_district": "West Godavari"},
    {"district": "West Godavari", "hq": "Bhimavaram", "lat": 16.5449, "lon": 81.5212, "zone": "Godavari", "parent_district": "West Godavari"},
    {"district": "NTR", "hq": "Vijayawada", "lat": 16.5062, "lon": 80.6480, "zone": "Krishna", "parent_district": "Krishna"},
    {"district": "Krishna", "hq": "Machilipatnam", "lat": 16.1875, "lon": 81.1389, "zone": "Krishna", "parent_district": "Krishna"},
    {"district": "Palnadu", "hq": "Narasaraopet", "lat": 16.2358, "lon": 80.0493, "zone": "Krishna", "parent_district": "Guntur"},
    {"district": "Guntur", "hq": "Guntur", "lat": 16.3067, "lon": 80.4365, "zone": "Krishna", "parent_district": "Guntur"},
    {"district": "Bapatla", "hq": "Bapatla", "lat": 15.9044, "lon": 80.4675, "zone": "Krishna", "parent_district": "Guntur"},
    {"district": "Prakasam", "hq": "Ongole", "lat": 15.5057, "lon": 80.0499, "zone": "Southern", "parent_district": "Prakasam"},
    {"district": "Sri Potti Sriramulu Nellore", "hq": "Nellore", "lat": 14.4426, "lon": 79.9865, "zone": "Southern", "parent_district": "SPSR Nellore"},
    {"district": "Kurnool", "hq": "Kurnool", "lat": 15.8281, "lon": 78.0373, "zone": "Scarce Rainfall", "parent_district": "Kurnool"},
    {"district": "Nandyal", "hq": "Nandyal", "lat": 15.4786, "lon": 78.4836, "zone": "Scarce Rainfall", "parent_district": "Kurnool"},
    {"district": "Ananthapuramu", "hq": "Ananthapuramu", "lat": 14.6819, "lon": 77.6006, "zone": "Scarce Rainfall", "parent_district": "Ananthapuramu"},
    {"district": "Sri Sathya Sai", "hq": "Puttaparthi", "lat": 14.1652, "lon": 77.8117, "zone": "Scarce Rainfall", "parent_district": "Ananthapuramu"},
    {"district": "YSR Kadapa", "hq": "Kadapa", "lat": 14.4673, "lon": 78.8242, "zone": "Southern", "parent_district": "YSR Kadapa"},
    {"district": "Annamayya", "hq": "Rayachoti", "lat": 14.0587, "lon": 78.7517, "zone": "Southern", "parent_district": "YSR Kadapa"},
    {"district": "Chittoor", "hq": "Chittoor", "lat": 13.2172, "lon": 79.1003, "zone": "Southern", "parent_district": "Chittoor"},
    {"district": "Tirupati", "hq": "Tirupati", "lat": 13.6288, "lon": 79.4192, "zone": "Southern", "parent_district": "Chittoor"},
]

# Strictly Andhra Pradesh (Seemandhra 13 erstwhile districts) vs Telangana (10 erstwhile districts)
AP_13_ERSTWHILE_UPPER = {
    "ANANTAPUR": "Ananthapuramu",
    "ANANTPUR": "Ananthapuramu",
    "ANANTHAPURAMU": "Ananthapuramu",
    "CHITTOOR": "Chittoor",
    "EAST GODAVARI": "East Godavari",
    "GUNTUR": "Guntur",
    "KADAPA": "YSR Kadapa",
    "YSR": "YSR Kadapa",
    "Y.S.R.": "YSR Kadapa",
    "CUDDAPAH": "YSR Kadapa",
    "KRISHNA": "Krishna",
    "KURNOOL": "Kurnool",
    "NELLORE": "SPSR Nellore",
    "SPSR NELLORE": "SPSR Nellore",
    "SRI POTTI SRIRAMULU NELLORE": "SPSR Nellore",
    "PRAKASAM": "Prakasam",
    "SRIKAKULAM": "Srikakulam",
    "VISAKHAPATNAM": "Visakhapatnam",
    "VISAKHAPATANAM": "Visakhapatnam",
    "VIZIANAGARAM": "Vizianagaram",
    "VIZIANAGARM": "Vizianagaram",
    "WEST GODAVARI": "West Godavari",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path, expected_sha256: str = None) -> Path:
    if dest.exists():
        if expected_sha256:
            actual = sha256_file(dest)
            if actual == expected_sha256:
                print(f"[SKIP] {dest.name} already downloaded and sha256 verified.")
                return dest
            print(f"[RE-DOWNLOAD] {dest.name} sha256 mismatch.")
        else:
            print(f"[SKIP] {dest.name} already exists.")
            return dest

    print(f"[DOWNLOADING] {dest.name} from {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    with SESSION.get(url, stream=True, timeout=(30, 600)) as r:
        r.raise_for_status()
        total = int(r.headers.get("content-length", 0))
        done = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
                    done += len(chunk)
                    if total and done % (50 * 1024 * 1024) < 1024 * 1024:
                        print(f"  ... {done / (1024*1024):.1f} / {total / (1024*1024):.1f} MB", flush=True)
    if expected_sha256:
        actual = sha256_file(tmp)
        if actual != expected_sha256:
            tmp.unlink(missing_ok=True)
            raise ValueError(f"SHA256 mismatch for {dest.name}: expected {expected_sha256}, got {actual}")
    tmp.replace(dest)
    print(f"[OK] Saved {dest.name} ({dest.stat().st_size / (1024*1024):.2f} MB)")
    return dest


def safe_extract_zip(zip_path: Path, target_dir: Path):
    target_dir.mkdir(parents=True, exist_ok=True)
    existing_imgs = list(target_dir.rglob("*.jpg")) + list(target_dir.rglob("*.JPG")) + list(target_dir.rglob("*.png")) + list(target_dir.rglob("*.jpeg"))
    if existing_imgs:
        print(f"[SKIP] {target_dir} already contains {len(existing_imgs)} extracted images.")
        return
    print(f"[EXTRACTING] {zip_path.name} -> {target_dir}")
    dest_resolved = target_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            member_path = (target_dir / member.filename).resolve()
            if not member_path.is_relative_to(dest_resolved):
                raise ValueError(f"Unsafe zip path: {member.filename}")
        zf.extractall(target_dir)
    print(f"[OK] Extracted {zip_path.name}")


def acquire_plant_disease_datasets():
    # 1. Blackgram Plant Leaf Disease Dataset (Krishna Dist, AP)
    bpld_meta_path = RAW_DIR / "mendeley_zfcv9fmrgv_meta.json"
    if not bpld_meta_path.exists():
        r = requests.get("https://data.mendeley.com/public-api/datasets/zfcv9fmrgv", timeout=30)
        r.raise_for_status()
        bpld_meta_path.write_text(r.text, encoding="utf-8")
    bpld_meta = json.loads(bpld_meta_path.read_text(encoding="utf-8"))
    bpld_file = bpld_meta["files"][0]
    bpld_zip = download_file(
        bpld_file["content_details"]["download_url"],
        RAW_DIR / "BPLD_Dataset.zip",
        bpld_file["content_details"].get("sha256_hash"),
    )
    safe_extract_zip(bpld_zip, PLANT_DIR / "blackgram")

    # 2. Chili Leaf Disease Original Dataset (Krishna River Basin / Guntur, Prakasam, Krishna, Kurnool, AP)
    chili_meta_path = RAW_DIR / "mendeley_ymt8k9bjkn_meta.json"
    if not chili_meta_path.exists():
        r = requests.get("https://data.mendeley.com/public-api/datasets/ymt8k9bjkn", timeout=30)
        r.raise_for_status()
        chili_meta_path.write_text(r.text, encoding="utf-8")
    chili_meta = json.loads(chili_meta_path.read_text(encoding="utf-8"))
    for f in chili_meta["files"]:
        if f["filename"] == "Chili Leaf Disease Original Dataset.zip":
            chili_zip = download_file(
                f["content_details"]["download_url"],
                RAW_DIR / "Chili_Leaf_Disease_Original.zip",
                f["content_details"].get("sha256_hash"),
            )
            safe_extract_zip(chili_zip, PLANT_DIR / "chili")
        elif f["filename"] == "Metadata.csv":
            download_file(
                f["content_details"]["download_url"],
                PLANT_DIR / "chili_metadata.csv",
                f["content_details"].get("sha256_hash"),
            )


def acquire_ap_historical_weather():
    daily_csv = WEATHER_DIR / "ap_historical_weather_daily.csv"
    seasonal_csv = WEATHER_DIR / "ap_historical_weather_seasonal.csv"
    if daily_csv.exists() and seasonal_csv.exists():
        print("[SKIP] AP historical weather CSVs already exist.")
        return

    print("\n[FETCHING] Open-Meteo Historical Weather Archive for all 26 AP districts (2019-2025)...", flush=True)
    cache_dir = RAW_DIR / "open_meteo_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for idx, d in enumerate(AP_DISTRICTS, 1):
        slug = d["district"].lower().replace(" ", "_").replace(".", "")
        cache_file = cache_dir / f"{slug}.json"
        if cache_file.exists():
            payload = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            url = "https://archive-api.open-meteo.com/v1/archive"
            params = {
                "latitude": d["lat"],
                "longitude": d["lon"],
                "start_date": "2019-01-01",
                "end_date": "2025-12-31",
                "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum,relative_humidity_2m_mean,wind_speed_10m_max",
                "timezone": "Asia/Kolkata",
            }
            r = SESSION.get(url, params=params, timeout=90)
            r.raise_for_status()
            payload = r.json()
            cache_file.write_text(json.dumps(payload), encoding="utf-8")
            time.sleep(0.25)
        daily = payload["daily"]
        times = daily["time"]
        for i, dt in enumerate(times):
            all_rows.append({
                "district": d["district"],
                "hq": d["hq"],
                "agro_climatic_zone": d["zone"],
                "latitude": d["lat"],
                "longitude": d["lon"],
                "date": dt,
                "year": int(dt[:4]),
                "month": int(dt[5:7]),
                "temp_max_c": daily["temperature_2m_max"][i],
                "temp_min_c": daily["temperature_2m_min"][i],
                "temp_mean_c": daily["temperature_2m_mean"][i],
                "precipitation_mm": daily["precipitation_sum"][i],
                "humidity_mean_pct": daily["relative_humidity_2m_mean"][i],
                "wind_speed_max_kmh": daily["wind_speed_10m_max"][i],
            })
        print(f"  [{idx}/26] {d['district']}: {len(times)} days", flush=True)

    df = pd.DataFrame(all_rows)
    df.to_csv(daily_csv, index=False)
    print(f"[OK] Saved {daily_csv} ({len(df)} rows)")

    def map_season(month: int) -> str:
        # Indian agricultural seasons in AP: Kharif (Jun-Oct), Rabi (Nov-Feb), Summer/Zaid (Mar-May)
        if 6 <= month <= 10:
            return "Kharif"
        if month >= 11 or month <= 2:
            return "Rabi"
        return "Summer"

    df["season"] = df["month"].apply(map_season)
    seasonal = (
        df.groupby(["district", "year", "season"], as_index=False)
        .agg(
            temp_mean_c=("temp_mean_c", "mean"),
            temp_max_c=("temp_max_c", "max"),
            temp_min_c=("temp_min_c", "min"),
            rainfall_total_mm=("precipitation_mm", "sum"),
            humidity_mean_pct=("humidity_mean_pct", "mean"),
            wind_speed_max_kmh=("wind_speed_max_kmh", "max"),
            days_recorded=("date", "count"),
        )
    )
    for col in ("temp_mean_c", "temp_max_c", "temp_min_c", "rainfall_total_mm", "humidity_mean_pct", "wind_speed_max_kmh"):
        seasonal[col] = seasonal[col].round(2)
    seasonal.to_csv(seasonal_csv, index=False)
    print(f"[OK] Saved {seasonal_csv} ({len(seasonal)} rows)")


def acquire_ap_crop_production():
    raw_csv = RAW_DIR / "india_agri_agridata.csv"
    out_csv = CROP_DIR / "ap_crop_production.csv"
    url = "https://raw.githubusercontent.com/karnsaurabhkumar/India_agri/master/agridata.csv"
    download_file(url, raw_csv)
    df = pd.read_csv(raw_csv)
    ap_raw = df[df["state"].astype(str).str.strip().str.upper() == "ANDHRA PRADESH"].copy()
    ap_raw["district_upper"] = ap_raw["district"].astype(str).str.strip().str.upper()
    # Strictly keep ONLY the 13 Seemandhra (present Andhra Pradesh) erstwhile districts; drop Telangana districts
    ap_only = ap_raw[ap_raw["district_upper"].isin(AP_13_ERSTWHILE_UPPER)].copy()
    ap_only["erstwhile_district"] = ap_only["district_upper"].map(AP_13_ERSTWHILE_UPPER)
    ap_only = ap_only.drop(columns=["district_upper"])
    ap_only.to_csv(out_csv, index=False)
    print(f"[OK] Saved {out_csv}: {len(ap_only)} rows (filtered from {len(ap_raw)} combined pre-bifurcation rows)")
    print("  Districts:", sorted(ap_only["erstwhile_district"].unique()))
    print("  Years:", sorted(ap_only["year"].astype(str).unique())[:5], "...", sorted(ap_only["year"].astype(str).unique())[-5:])


def probe_soil_sources():
    print("\n--- Probing AP soil data availability ---")
    # Check mchittineni/india-village-finder repo structure
    try:
        r = requests.get("https://api.github.com/repos/mchittineni/india-village-finder/contents", timeout=15)
        print("india-village-finder root status:", r.status_code)
        if r.status_code == 200:
            print("  Items:", [i["name"] for i in r.json()])
    except Exception as exc:
        print("GitHub probe error:", exc)


if __name__ == "__main__":
    districts_csv = AP_DIR / "ap_districts.csv"
    pd.DataFrame(AP_DISTRICTS).to_csv(districts_csv, index=False)
    print(f"[OK] Saved {districts_csv} (26 AP districts)")
    acquire_plant_disease_datasets()
    acquire_ap_historical_weather()
    acquire_ap_crop_production()
    probe_soil_sources()
