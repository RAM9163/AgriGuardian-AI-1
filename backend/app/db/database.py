"""
SQLite database layer for AgriGuardian AI (Andhra Pradesh Smart Agriculture DSS).
Manages schema creation, connections, and verified dataset provenance metadata.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "backend" / "agriguardian_ap.db"


def get_db_path() -> Path:
    env_path = os.getenv("DATABASE_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session() -> Generator[sqlite3.Connection, None, None]:
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS districts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    headquarters TEXT NOT NULL,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    agro_climatic_zone TEXT NOT NULL,
    parent_district TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'Andhra Pradesh'
);

CREATE TABLE IF NOT EXISTS crops (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    seasons TEXT NOT NULL,
    msp_inr_per_quintal REAL,
    suitable_soil_types TEXT,
    ph_min REAL,
    ph_max REAL,
    temp_min_c REAL,
    temp_max_c REAL,
    rainfall_min_mm REAL,
    rainfall_max_mm REAL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS crop_production (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL,
    erstwhile_district TEXT NOT NULL,
    crop TEXT NOT NULL,
    year TEXT NOT NULL,
    season TEXT NOT NULL,
    area_ha REAL,
    production_tonnes REAL,
    yield_t_per_ha REAL,
    dataset_source TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_crop_prod_district ON crop_production(district_name);
CREATE INDEX IF NOT EXISTS idx_crop_prod_erstwhile ON crop_production(erstwhile_district);
CREATE INDEX IF NOT EXISTS idx_crop_prod_crop ON crop_production(crop);

CREATE TABLE IF NOT EXISTS soil_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL,
    mandal_or_zone TEXT,
    soil_type TEXT,
    ph REAL,
    ec_ds_m REAL,
    organic_carbon_pct REAL,
    nitrogen_kg_ha REAL,
    phosphorus_kg_ha REAL,
    potassium_kg_ha REAL,
    sulfur_ppm REAL,
    zinc_ppm REAL,
    iron_ppm REAL,
    boron_ppm REAL,
    sample_year TEXT,
    source_name TEXT NOT NULL,
    source_url TEXT,
    is_verified INTEGER NOT NULL DEFAULT 1,
    notes TEXT
);

CREATE INDEX IF NOT EXISTS idx_soil_district ON soil_records(district_name);

CREATE TABLE IF NOT EXISTS historical_weather (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL,
    date TEXT NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    season TEXT NOT NULL,
    temp_max_c REAL,
    temp_min_c REAL,
    temp_mean_c REAL,
    precipitation_mm REAL,
    humidity_mean_pct REAL,
    wind_speed_max_kmh REAL,
    source_name TEXT NOT NULL,
    UNIQUE(district_name, date)
);

CREATE INDEX IF NOT EXISTS idx_weather_district_date ON historical_weather(district_name, date);
CREATE INDEX IF NOT EXISTS idx_weather_district_season ON historical_weather(district_name, year, season);

CREATE TABLE IF NOT EXISTS historical_weather_seasonal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL,
    year INTEGER NOT NULL,
    season TEXT NOT NULL,
    temp_mean_c REAL,
    temp_max_c REAL,
    temp_min_c REAL,
    rainfall_total_mm REAL,
    humidity_mean_pct REAL,
    wind_speed_max_kmh REAL,
    days_recorded INTEGER,
    source_name TEXT NOT NULL,
    UNIQUE(district_name, year, season)
);

CREATE TABLE IF NOT EXISTS market_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    district_name TEXT NOT NULL,
    market_name TEXT NOT NULL,
    commodity TEXT NOT NULL,
    variety TEXT,
    arrival_date TEXT NOT NULL,
    min_price_inr REAL,
    max_price_inr REAL,
    modal_price_inr REAL,
    unit TEXT NOT NULL DEFAULT 'INR/Quintal',
    arrivals_tonnes REAL,
    source_name TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_market_district_commodity ON market_prices(district_name, commodity);

CREATE TABLE IF NOT EXISTS disease_classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_key TEXT NOT NULL UNIQUE,
    crop TEXT NOT NULL,
    disease_name TEXT NOT NULL,
    scientific_name TEXT,
    severity_default TEXT,
    symptoms_json TEXT,
    chemical_treatment TEXT,
    organic_treatment TEXT,
    prevention TEXT,
    ap_relevance_notes TEXT,
    dataset_source TEXT NOT NULL,
    license TEXT NOT NULL,
    image_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    district_name TEXT,
    phone TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id TEXT PRIMARY KEY,
    district_name TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    category TEXT,
    confidence REAL,
    timestamp TEXT NOT NULL,
    FOREIGN KEY(session_id) REFERENCES chat_sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dataset_metadata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    source_institution TEXT NOT NULL,
    source_url_or_doi TEXT NOT NULL,
    geographic_coverage TEXT NOT NULL,
    date_year_range TEXT NOT NULL,
    license TEXT NOT NULL,
    record_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    notes TEXT,
    imported_at TEXT NOT NULL
);
"""


def init_db() -> None:
    with db_session() as conn:
        conn.executescript(SCHEMA_SQL)
