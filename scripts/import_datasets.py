"""
Import and validate all Andhra Pradesh datasets into the SQLite database.
Also supports importing user-supplied Soil Health Card (SHC) CSVs for AP districts.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import db_session, init_db, get_db_path
from app.db.ap_reference_data import (
    AP_DISTRICTS_SEED,
    VERIFIED_AP_SOIL_SEED,
    AP_CROPS_SEED,
    DISEASE_CLASSES_SEED,
)

AP_DATA_DIR = PROJECT_ROOT / "dataset" / "andhra_pradesh"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_district_name(raw_name: str, valid_names: set[str], parent_to_current: dict[str, list[str]]) -> str | None:
    if not raw_name:
        return None
    cleaned = raw_name.strip()
    lower_map = {n.lower(): n for n in valid_names}
    if cleaned.lower() in lower_map:
        return lower_map[cleaned.lower()]
    aliases = {
        "chittor": "Chittoor",
        "tirupathi": "Tirupati",
        "anantapur": "Ananthapuramu",
        "ananthapur": "Ananthapuramu",
        "kadapa": "YSR Kadapa",
        "ysr": "YSR Kadapa",
        "y.s.r.": "YSR Kadapa",
        "cuddapah": "YSR Kadapa",
        "nellore": "Sri Potti Sriramulu Nellore",
        "spsr nellore": "Sri Potti Sriramulu Nellore",
        "konaseema": "Dr. B.R. Ambedkar Konaseema",
        "visakhapatanam": "Visakhapatnam",
        "alluri sitharama raju": "Alluri Sitharama Raju",
        "parvathipuram manyam": "Parvathipuram Manyam",
    }
    if cleaned.lower() in aliases:
        return aliases[cleaned.lower()]
    return None


def import_districts_and_crops() -> tuple[int, int]:
    with db_session() as conn:
        for d in AP_DISTRICTS_SEED:
            conn.execute(
                """
                INSERT INTO districts (name, headquarters, latitude, longitude, agro_climatic_zone, parent_district, state)
                VALUES (?, ?, ?, ?, ?, ?, 'Andhra Pradesh')
                ON CONFLICT(name) DO UPDATE SET
                    headquarters=excluded.headquarters,
                    latitude=excluded.latitude,
                    longitude=excluded.longitude,
                    agro_climatic_zone=excluded.agro_climatic_zone,
                    parent_district=excluded.parent_district
                """,
                (d["name"], d["headquarters"], d["latitude"], d["lon"], d["zone"], d["parent"]),
            )
        for c in AP_CROPS_SEED:
            conn.execute(
                """
                INSERT INTO crops (name, category, seasons, msp_inr_per_quintal, suitable_soil_types,
                                   ph_min, ph_max, temp_min_c, temp_max_c, rainfall_min_mm, rainfall_max_mm, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    category=excluded.category,
                    seasons=excluded.seasons,
                    msp_inr_per_quintal=excluded.msp_inr_per_quintal,
                    suitable_soil_types=excluded.suitable_soil_types,
                    ph_min=excluded.ph_min,
                    ph_max=excluded.ph_max,
                    temp_min_c=excluded.temp_min_c,
                    temp_max_c=excluded.temp_max_c,
                    rainfall_min_mm=excluded.rainfall_min_mm,
                    rainfall_max_mm=excluded.rainfall_max_mm,
                    notes=excluded.notes
                """,
                (
                    c["name"], c["category"], c["seasons"], c["msp_inr_per_quintal"],
                    c["suitable_soil_types"], c["ph_min"], c["ph_max"], c["temp_min_c"],
                    c["temp_max_c"], c["rainfall_min_mm"], c["rainfall_max_mm"], c["notes"],
                ),
            )
    return len(AP_DISTRICTS_SEED), len(AP_CROPS_SEED)


def import_soil_seed() -> int:
    with db_session() as conn:
        conn.execute("DELETE FROM soil_records WHERE source_name LIKE 'ICAR-CRIDA%' OR source_name LIKE 'Peer-reviewed%' OR source_name LIKE 'Published%'")
        for s in VERIFIED_AP_SOIL_SEED:
            conn.execute(
                """
                INSERT INTO soil_records (
                    district_name, mandal_or_zone, soil_type, ph, organic_carbon_pct,
                    nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, sample_year,
                    source_name, source_url, is_verified, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    s["district_name"], s.get("mandal_or_zone"), s.get("soil_type"),
                    s.get("ph"), s.get("organic_carbon_pct"),
                    s.get("nitrogen_kg_ha"), s.get("phosphorus_kg_ha"), s.get("potassium_kg_ha"),
                    s.get("sample_year"), s["source_name"], s.get("source_url"), s.get("notes"),
                ),
            )
    return len(VERIFIED_AP_SOIL_SEED)


def import_soil_csv(csv_path: Path, source_name: str, source_url: str = "") -> int:
    """Import external verified Soil Health Card CSV into soil_records."""
    if not csv_path.exists():
        raise FileNotFoundError(f"Soil CSV not found: {csv_path}")
    df = pd.read_csv(csv_path)
    required = {"district_name"}
    if not required.issubset(set(df.columns)):
        raise ValueError(f"Soil CSV must contain at least columns: {required}")
    valid_names = {d["name"] for d in AP_DISTRICTS_SEED}
    inserted = 0
    with db_session() as conn:
        for _, row in df.iterrows():
            dist = normalize_district_name(str(row["district_name"]), valid_names, {})
            if not dist:
                continue
            conn.execute(
                """
                INSERT INTO soil_records (
                    district_name, mandal_or_zone, soil_type, ph, ec_ds_m, organic_carbon_pct,
                    nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, sulfur_ppm, zinc_ppm,
                    iron_ppm, boron_ppm, sample_year, source_name, source_url, is_verified, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    dist,
                    row.get("mandal_or_zone"),
                    row.get("soil_type"),
                    None if pd.isna(row.get("ph")) else float(row["ph"]),
                    None if pd.isna(row.get("ec_ds_m")) else float(row["ec_ds_m"]),
                    None if pd.isna(row.get("organic_carbon_pct")) else float(row["organic_carbon_pct"]),
                    None if pd.isna(row.get("nitrogen_kg_ha")) else float(row["nitrogen_kg_ha"]),
                    None if pd.isna(row.get("phosphorus_kg_ha")) else float(row["phosphorus_kg_ha"]),
                    None if pd.isna(row.get("potassium_kg_ha")) else float(row["potassium_kg_ha"]),
                    None if pd.isna(row.get("sulfur_ppm")) else float(row["sulfur_ppm"]),
                    None if pd.isna(row.get("zinc_ppm")) else float(row["zinc_ppm"]),
                    None if pd.isna(row.get("iron_ppm")) else float(row["iron_ppm"]),
                    None if pd.isna(row.get("boron_ppm")) else float(row["boron_ppm"]),
                    str(row.get("sample_year", "Imported")),
                    source_name,
                    source_url,
                    row.get("notes", "Imported from verified SHC CSV"),
                ),
            )
            inserted += 1
    return inserted


def import_crop_production() -> int:
    csv_path = AP_DATA_DIR / "crop_production" / "ap_crop_production.csv"
    if not csv_path.exists():
        print(f"[WARN] Crop production CSV not found yet: {csv_path}")
        return 0
    df = pd.read_csv(csv_path)
    # Map erstwhile district to current 26 AP districts (each erstwhile maps cleanly to primary district + sub-districts via parent_district)
    erstwhile_primary = {
        "SPSR Nellore": "Sri Potti Sriramulu Nellore",
    }
    rows = []
    for _, r in df.iterrows():
        ed = str(r["erstwhile_district"]).strip()
        dist = erstwhile_primary.get(ed, ed)
        rows.append((
            dist,
            ed,
            str(r["crop"]).strip(),
            str(r["year"]).strip(),
            str(r["season"]).strip(),
            None if pd.isna(r.get("area")) else float(r["area"]),
            None if pd.isna(r.get("production")) else float(r["production"]),
            None if pd.isna(r.get("yield")) else float(r["yield"]),
            "DES / ICRISAT India_agri AP Subset (1998-2012, strictly 13 erstwhile AP districts)",
        ))
    with db_session() as conn:
        conn.execute("DELETE FROM crop_production")
        conn.executemany(
            """
            INSERT INTO crop_production (
                district_name, erstwhile_district, crop, year, season,
                area_ha, production_tonnes, yield_t_per_ha, dataset_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


def import_historical_weather() -> tuple[int, int]:
    daily_path = AP_DATA_DIR / "historical_weather" / "ap_historical_weather_daily.csv"
    seasonal_path = AP_DATA_DIR / "historical_weather" / "ap_historical_weather_seasonal.csv"
    if not daily_path.exists() or not seasonal_path.exists():
        print("[WARN] Historical weather CSVs not found yet.")
        return 0, 0

    def map_season(m: int) -> str:
        if 6 <= m <= 10:
            return "Kharif"
        if m >= 11 or m <= 2:
            return "Rabi"
        return "Summer"

    daily_df = pd.read_csv(daily_path)
    daily_rows = [
        (
            r["district"], r["date"], int(r["year"]), int(r["month"]), map_season(int(r["month"])),
            None if pd.isna(r["temp_max_c"]) else float(r["temp_max_c"]),
            None if pd.isna(r["temp_min_c"]) else float(r["temp_min_c"]),
            None if pd.isna(r["temp_mean_c"]) else float(r["temp_mean_c"]),
            None if pd.isna(r["precipitation_mm"]) else float(r["precipitation_mm"]),
            None if pd.isna(r["humidity_mean_pct"]) else float(r["humidity_mean_pct"]),
            None if pd.isna(r["wind_speed_max_kmh"]) else float(r["wind_speed_max_kmh"]),
            "Open-Meteo Historical Weather Archive (CC BY 4.0)",
        )
        for _, r in daily_df.iterrows()
    ]

    seasonal_df = pd.read_csv(seasonal_path)
    seasonal_rows = [
        (
            r["district"], int(r["year"]), r["season"],
            None if pd.isna(r["temp_mean_c"]) else float(r["temp_mean_c"]),
            None if pd.isna(r["temp_max_c"]) else float(r["temp_max_c"]),
            None if pd.isna(r["temp_min_c"]) else float(r["temp_min_c"]),
            None if pd.isna(r["rainfall_total_mm"]) else float(r["rainfall_total_mm"]),
            None if pd.isna(r["humidity_mean_pct"]) else float(r["humidity_mean_pct"]),
            None if pd.isna(r["wind_speed_max_kmh"]) else float(r["wind_speed_max_kmh"]),
            int(r["days_recorded"]),
            "Open-Meteo Historical Weather Archive (CC BY 4.0)",
        )
        for _, r in seasonal_df.iterrows()
    ]

    with db_session() as conn:
        conn.execute("DELETE FROM historical_weather")
        conn.executemany(
            """
            INSERT INTO historical_weather (
                district_name, date, year, month, season, temp_max_c, temp_min_c, temp_mean_c,
                precipitation_mm, humidity_mean_pct, wind_speed_max_kmh, source_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            daily_rows,
        )
        conn.execute("DELETE FROM historical_weather_seasonal")
        conn.executemany(
            """
            INSERT INTO historical_weather_seasonal (
                district_name, year, season, temp_mean_c, temp_max_c, temp_min_c,
                rainfall_total_mm, humidity_mean_pct, wind_speed_max_kmh, days_recorded, source_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            seasonal_rows,
        )
    return len(daily_rows), len(seasonal_rows)


def import_market_prices() -> int:
    json_path = AP_DATA_DIR / "market" / "ap_mandi_prices.json"
    if not json_path.exists():
        print(f"[WARN] Market JSON not found: {json_path}")
        return 0
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    valid_names = {d["name"] for d in AP_DISTRICTS_SEED}
    rows_out = []
    for row in payload.get("rows", []):
        # columns: ["district","market","commodity","variety","grade","arrival_date","min_price","max_price","modal_price"]
        raw_dist = str(row[0]).strip()
        dist = normalize_district_name(raw_dist, valid_names, {}) or raw_dist
        rows_out.append((
            dist,
            str(row[1]).strip(),
            str(row[2]).strip(),
            str(row[3]).strip() if row[3] else None,
            str(row[5]).strip(),
            float(row[6]) if row[6] is not None else None,
            float(row[7]) if row[7] is not None else None,
            float(row[8]) if row[8] is not None else None,
            "INR/Quintal",
            None,
            f"AGMARKNET / data.gov.in Andhra Pradesh APMC Feed (updated {payload.get('updated', 'N/A')})",
        ))
    with db_session() as conn:
        conn.execute("DELETE FROM market_prices")
        conn.executemany(
            """
            INSERT INTO market_prices (
                district_name, market_name, commodity, variety, arrival_date,
                min_price_inr, max_price_inr, modal_price_inr, unit, arrivals_tonnes, source_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows_out,
        )
    return len(rows_out)


def import_disease_classes() -> int:
    bpld_root = AP_DATA_DIR / "plant_disease" / "blackgram" / "BPLD Dataset"
    folder_map = {
        "Blackgram___Anthracnose": "Anthracnose 230",
        "Blackgram___Healthy": "Healthy 220",
        "Blackgram___Leaf_Crinkle": "Leaf Crinckle 150",
        "Blackgram___Powdery_Mildew": "Powdery Mildew 180",
        "Blackgram___Yellow_Mosaic": "Yellow Mosaic 220",
    }
    with db_session() as conn:
        for d in DISEASE_CLASSES_SEED:
            img_count = 0
            folder_name = folder_map.get(d["class_key"])
            if folder_name and (bpld_root / folder_name).exists():
                img_count = len([p for p in (bpld_root / folder_name).iterdir() if p.is_file()])
            conn.execute(
                """
                INSERT INTO disease_classes (
                    class_key, crop, disease_name, scientific_name, severity_default,
                    symptoms_json, chemical_treatment, organic_treatment, prevention,
                    ap_relevance_notes, dataset_source, license, image_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(class_key) DO UPDATE SET
                    crop=excluded.crop,
                    disease_name=excluded.disease_name,
                    scientific_name=excluded.scientific_name,
                    severity_default=excluded.severity_default,
                    symptoms_json=excluded.symptoms_json,
                    chemical_treatment=excluded.chemical_treatment,
                    organic_treatment=excluded.organic_treatment,
                    prevention=excluded.prevention,
                    ap_relevance_notes=excluded.ap_relevance_notes,
                    dataset_source=excluded.dataset_source,
                    license=excluded.license,
                    image_count=excluded.image_count
                """,
                (
                    d["class_key"], d["crop"], d["disease_name"], d["scientific_name"],
                    d["severity_default"], json.dumps(d["symptoms"]),
                    d["chemical_treatment"], d["organic_treatment"], d["prevention"],
                    d["ap_relevance_notes"], d["dataset_source"], d["license"], img_count,
                ),
            )
    return len(DISEASE_CLASSES_SEED)


def record_dataset_metadata(counts: dict[str, int]):
    entries = [
        (
            "ap_plant_disease_bpld",
            "Blackgram Plant Leaf Disease Dataset (BPLD)",
            "Plant Disease Images",
            "Talasila et al. / Nagayalanka Field Collection, Krishna District, AP",
            "https://doi.org/10.17632/zfcv9fmrgv.3",
            "Nagayalanka, Krishna District, Andhra Pradesh, India",
            "2021-2022",
            "CC BY 4.0",
            counts.get("bpld_images", 0),
            "verified_imported" if counts.get("bpld_images", 0) > 0 else "missing",
            "5 classes (Anthracnose, Healthy, Leaf Crinkle, Powdery Mildew, Yellow Mosaic) captured in AP cultivation fields.",
        ),
        (
            "ap_plant_disease_chili_pending",
            "Image Dataset on Chili Leaf Diseases in the Krishna River Basin",
            "Plant Disease Images",
            "Malghan et al. / Guntur, Prakasam, Krishna & Kurnool, AP",
            "https://doi.org/10.17632/ymt8k9bjkn.3",
            "Krishna River Basin (Guntur, Prakasam, Krishna, Kurnool in AP)",
            "Oct 2024 - Feb 2025",
            "CC BY 4.0",
            0,
            "manual_import_available",
            "Direct CDN download gated by anti-bot challenge; place extracted folder in dataset/andhra_pradesh/plant_disease/chili and re-run training.",
        ),
        (
            "ap_crop_production",
            "Andhra Pradesh District-Wise Crop Production (DES / ICRISAT Subset)",
            "Crop Production",
            "Directorate of Economics and Statistics (DES) / India_agri Repository",
            "https://raw.githubusercontent.com/karnsaurabhkumar/India_agri/master/agridata.csv",
            "13 Erstwhile Andhra Pradesh Districts (Telangana excluded)",
            "1998-2012 (agricultural years)",
            "Government Open Data / Public Research",
            counts.get("crop_production", 0),
            "verified_imported" if counts.get("crop_production", 0) > 0 else "missing",
            "Filtered strictly to Seemandhra/Andhra Pradesh districts; mapped to 26 reorganized AP districts via parent_district.",
        ),
        (
            "ap_historical_weather",
            "Andhra Pradesh 26-District Historical Weather Archive",
            "Historical Weather",
            "Open-Meteo Historical Weather Archive API",
            "https://archive-api.open-meteo.com/v1/archive",
            "All 26 Districts of Andhra Pradesh",
            "2019-01-01 to 2025-12-31",
            "CC BY 4.0",
            counts.get("weather_daily", 0),
            "verified_imported" if counts.get("weather_daily", 0) > 0 else "missing",
            "Daily temperature (min/max/mean), precipitation, relative humidity, and max wind speed at district HQ coordinates.",
        ),
        (
            "ap_soil_records",
            "Andhra Pradesh District Soil Profiles & Published SHC Records",
            "Soil Analysis",
            "ICAR-CRIDA Contingency Plans & Published District Soil Fertility Studies",
            "https://soilhealth.dac.gov.in",
            "26 Districts of Andhra Pradesh (numeric lab averages for 5 districts; qualitative profiles for all 26)",
            "Published Studies / Cycle-II Reference",
            "Public / Academic Attribution",
            counts.get("soil_records", 0),
            "partial_verified_importer_ready",
            "Bulk Soil Health Card village CSVs require portal login; missing district numeric NPK/pH values are kept NULL (never fabricated). Use --soil-csv to import SHC exports.",
        ),
        (
            "ap_mandi_prices",
            "Andhra Pradesh APMC Daily Mandi Market Prices",
            "Market Prices",
            "AGMARKNET / data.gov.in via india-village-finder AP feed",
            "https://raw.githubusercontent.com/mchittineni/india-village-finder/data/mandi-prices/andhra_pradesh.json",
            "Andhra Pradesh APMC Mandis across AP Districts",
            "2026-09-25 snapshot + optional live data.gov.in API",
            "GODL-India",
            counts.get("market_prices", 0),
            "verified_imported" if counts.get("market_prices", 0) > 0 else "missing",
            "Real APMC modal/min/max prices per quintal; live updates also supported via DATA_GOV_API_KEY.",
        ),
    ]
    now = utc_now()
    with db_session() as conn:
        for e in entries:
            conn.execute(
                """
                INSERT INTO dataset_metadata (
                    dataset_key, name, category, source_institution, source_url_or_doi,
                    geographic_coverage, date_year_range, license, record_count, status, notes, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dataset_key) DO UPDATE SET
                    record_count=excluded.record_count,
                    status=excluded.status,
                    notes=excluded.notes,
                    imported_at=excluded.imported_at
                """,
                (*e, now),
            )


def main():
    parser = argparse.ArgumentParser(description="Import and validate Andhra Pradesh datasets into SQLite.")
    parser.add_argument("--soil-csv", type=str, help="Optional path to verified AP Soil Health Card CSV to import.")
    parser.add_argument("--soil-source", type=str, default="Imported AP Soil Health Card CSV", help="Source attribution for --soil-csv.")
    args = parser.parse_args()

    init_db()
    n_dist, n_crops = import_districts_and_crops()
    n_soil = import_soil_seed()
    if args.soil_csv:
        n_soil += import_soil_csv(Path(args.soil_csv), args.soil_source)
    n_prod = import_crop_production()
    n_daily, n_seasonal = import_historical_weather()
    n_market = import_market_prices()
    n_dis = import_disease_classes()

    with db_session() as conn:
        bpld_imgs = conn.execute("SELECT COALESCE(SUM(image_count), 0) FROM disease_classes").fetchone()[0]

    counts = {
        "districts": n_dist,
        "crops": n_crops,
        "soil_records": n_soil,
        "crop_production": n_prod,
        "weather_daily": n_daily,
        "weather_seasonal": n_seasonal,
        "market_prices": n_market,
        "disease_classes": n_dis,
        "bpld_images": bpld_imgs,
    }
    record_dataset_metadata(counts)
    print(f"Database initialized at: {get_db_path()}")
    print("Import summary:", json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
