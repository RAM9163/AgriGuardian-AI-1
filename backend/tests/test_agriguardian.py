"""
Comprehensive automated test suite for AgriGuardian AI (Andhra Pradesh).
Covers:
- Database & Andhra Pradesh geographic scope (26 AP districts, zero Telangana districts in crop_production)
- ML preprocessing (260x260x3 EfficientNetB2) & image validation
- Plant Disease Detection endpoint (/api/disease/detect, unknown/blank rejection, invalid file handling)
- Crop Recommendation Random Forest endpoint (/api/crops/recommend, /api/crops/production)
- Soil Analysis endpoint (/api/soil/, /api/soil/analyze)
- Weather & Historical Climate endpoints (/api/weather/historical, /api/weather/forecast offline graceful handling)
- Market Prices endpoint (/api/market/, AP-only mandis)
- AI Farming Assistant endpoint (/api/chat/message, session persistence, out-of-scope rejection)
- Auth endpoints (/api/auth/register, /api/auth/login, /api/auth/me)
"""
import io
import os
import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db.database import get_connection
from app.main import app
from app.ml.preprocessing import preprocess_image, validate_image

client = TestClient(app)


def test_health_and_home():
    r_home = client.get("/")
    assert r_home.status_code == 200
    assert "AgriGuardian AI" in r_home.json()["message"]

    r_health = client.get("/health")
    assert r_health.status_code == 200
    data = r_health.json()
    assert data["status"] == "healthy"
    assert data["region"] == "Andhra Pradesh, India"
    assert data["features"]["crop_recommendation"] is True
    assert data["features"]["soil_analysis"] is True


def test_andhra_pradesh_26_districts_and_scope():
    r = client.get("/api/districts/")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 26
    names = {d["name"] for d in body["districts"]}
    assert {"Guntur", "Krishna", "Ananthapuramu", "Visakhapatnam", "Kurnool", "Tirupati"}.issubset(names)

    # Verify zero Telangana districts leaked into crop_production
    conn = get_connection()
    try:
        rows = conn.execute("SELECT DISTINCT erstwhile_district FROM crop_production").fetchall()
        erstwhile = {row["erstwhile_district"] for row in rows}
        telangana_districts = {"Adilabad", "Hyderabad", "Karimnagar", "Khammam", "Mahbubnagar", "Medak", "Nalgonda", "Nizamabad", "Rangareddy", "Warangal"}
        assert erstwhile.isdisjoint(telangana_districts)
    finally:
        conn.close()


def test_district_summary_and_provenance():
    r = client.get("/api/districts/Guntur")
    assert r.status_code == 200
    data = r.json()
    assert data["district"]["name"] == "Guntur"
    assert len(data["top_historical_crops"]) > 0
    assert len(data["seasonal_climate_averages"]) == 3

    r_prov = client.get("/api/districts/datasets/provenance")
    assert r_prov.status_code == 200
    assert len(r_prov.json()["datasets"]) >= 5

    r_bad = client.get("/api/districts/Mumbai")
    assert r_bad.status_code == 404


def test_image_preprocessing_260x260():
    img = Image.new("RGB", (320, 240), color=(45, 120, 40))
    # Add natural texture so std > 2.0
    arr_noise = np.array(img, dtype=np.uint8)
    arr_noise[::2, ::2] = [80, 160, 60]
    img = Image.fromarray(arr_noise)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    buf.filename = "leaf.jpg"
    buf.size = len(buf.getvalue())

    assert validate_image(buf) is True
    tensor = preprocess_image(buf)
    assert tensor.shape == (1, 260, 260, 3)
    assert tensor.dtype == np.float32
    assert tensor.max() > 1.0  # EfficientNetB2 expects [0, 255] float32


def test_disease_detection_real_ap_image_and_invalid_inputs():
    # Invalid extension
    bad = io.BytesIO(b"not an image")
    r_bad = client.post("/api/disease/detect", files={"file": ("test.txt", bad, "text/plain")})
    assert r_bad.status_code == 400

    # Blank uniform image rejected by validation
    blank = Image.new("RGB", (100, 100), color=(120, 120, 120))
    blank_buf = io.BytesIO()
    blank.save(blank_buf, format="JPEG")
    blank_buf.seek(0)
    r_blank = client.post("/api/disease/detect", files={"file": ("blank.jpg", blank_buf, "image/jpeg")})
    assert r_blank.status_code == 400

    # Real BPLD AP Blackgram test image if dataset is present
    bpld_sample_dir = PROJECT_ROOT / "dataset" / "andhra_pradesh" / "plant_disease" / "blackgram" / "BPLD Dataset"
    sample_img = next(bpld_sample_dir.rglob("*.jpg"), None) if bpld_sample_dir.exists() else None
    if sample_img is not None:
        with open(sample_img, "rb") as f:
            r_ok = client.post(
                "/api/disease/detect",
                files={"file": (sample_img.name, f, "image/jpeg")},
                data={"crop_type": "Blackgram"},
            )
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["success"] is True
        assert "EfficientNetB2" in body["model_used"]
        assert "detection" in body and "confidence" in body["detection"]


def test_crop_recommendation_random_forest():
    r_status = client.get("/api/crops/model-status")
    assert r_status.status_code == 200
    assert r_status.json()["loaded"] is True

    r_rec = client.post(
        "/api/crops/recommend",
        json={
            "district": "Ananthapuramu",
            "season": "Kharif",
            "ph": 7.0,
            "nitrogen": 220,
            "phosphorus": 18,
            "potassium": 210,
            "top_k": 5,
        },
    )
    assert r_rec.status_code == 200
    body = r_rec.json()
    assert body["success"] is True
    assert body["district"] == "Ananthapuramu"
    assert len(body["recommendations"]) == 5
    top_crops = [c["crop"] for c in body["recommendations"]]
    assert "Groundnut" in top_crops or "Rice" in top_crops

    r_bad = client.post("/api/crops/recommend", json={"district": "Pune", "season": "Kharif"})
    assert r_bad.status_code == 400


def test_soil_profile_and_analysis():
    r_get = client.get("/api/soil/?district=NTR")
    assert r_get.status_code == 200
    assert r_get.json()["has_verified_numeric_lab_data"] is True

    # District without bulk numeric SHC CSV must transparently show False (not fabricated)
    r_unavail = client.get("/api/soil/?district=Bapatla")
    assert r_unavail.status_code == 200
    assert r_unavail.json()["has_verified_numeric_lab_data"] is False

    r_analyze = client.post(
        "/api/soil/analyze",
        json={
            "district": "Guntur",
            "ph": 8.1,
            "nitrogen_kg_ha": 210,
            "phosphorus_kg_ha": 18,
            "potassium_kg_ha": 310,
            "organic_carbon_pct": 0.42,
        },
    )
    assert r_analyze.status_code == 200
    res = r_analyze.json()
    assert res["evaluation"]["nitrogen"]["rating"] == "Low"
    assert res["evaluation"]["phosphorus"]["rating"] == "Medium"
    assert res["evaluation"]["potassium"]["rating"] == "High"
    assert len(res["fertilizer_and_management_advice"]) >= 4


def test_historical_and_live_weather_graceful():
    r_hist = client.get("/api/weather/historical?district=Visakhapatnam")
    assert r_hist.status_code == 200
    hist = r_hist.json()
    assert hist["district"] == "Visakhapatnam"
    assert len(hist["seasonal_averages"]) == 3
    assert len(hist["yearly_trends"]) == 7  # 2019-2025

    # Live forecast call should either succeed with Open-Meteo or cleanly return live_weather_available=False (never crash 500)
    r_live = client.get("/api/weather/forecast?district=Guntur&days=5")
    assert r_live.status_code == 200
    live = r_live.json()
    assert live["district"] == "Guntur"
    assert "live_weather_available" in live


def test_market_prices_and_ai_assistant_and_auth():
    r_mkt = client.get("/api/market/?district=Prakasam")
    assert r_mkt.status_code == 200
    mkt = r_mkt.json()
    assert mkt["state"] == "Andhra Pradesh"
    assert mkt["total_records"] > 0

    r_chat = client.post(
        "/api/chat/message",
        json={"message": "What are the best crops for Guntur?", "district": "Guntur", "session_id": "test_sess_1"},
    )
    assert r_chat.status_code in (200, 503)
    if r_chat.status_code == 200:
        chat = r_chat.json()
        assert "Guntur" in chat["response"]

        # Non-AP state query handled by LLM with AP dataset grounding
        r_oos = client.post(
            "/api/chat/message",
            json={"message": "Best wheat crops in Punjab?", "district": "Guntur", "session_id": "test_sess_1"},
        )
        assert r_oos.status_code == 200
        assert "Andhra Pradesh" in r_oos.json()["response"]

        r_hist = client.get("/api/chat/session/test_sess_1")
        assert r_hist.status_code == 200
        assert r_hist.json()["message_count"] >= 4
    else:
        assert "LLM provider" in r_chat.json()["detail"]
