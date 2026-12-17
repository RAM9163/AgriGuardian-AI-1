"""
Agricultural Market Price Service for AgriGuardian AI (Andhra Pradesh).
Uses verified AP APMC mandi records stored in SQLite (sourced from AGMARKNET / data.gov.in)
and optionally queries live data.gov.in AGMARKNET API when DATA_GOV_API_KEY is configured.
Never fabricates or randomizes market prices.
"""
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

from app.core.config import settings
from app.db.database import get_connection
from app.services.weather_service import resolve_ap_district

logger = logging.getLogger(__name__)

AGMARKNET_RESOURCE_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
CACHE_DURATION = 15 * 60
_market_cache: Dict[str, tuple[Dict[str, Any], float]] = {}


def _get_msp_map() -> Dict[str, float]:
    conn = get_connection()
    try:
        rows = conn.execute("SELECT name, msp_inr_per_quintal FROM crops WHERE msp_inr_per_quintal IS NOT NULL").fetchall()
        msp = {r["name"].lower(): float(r["msp_inr_per_quintal"]) for r in rows}
        # Common AGMARKNET commodity name aliases
        if "rice" in msp:
            msp["paddy(common)"] = msp["rice"]
            msp["paddy(dhan)(common)"] = msp["rice"]
        if "blackgram" in msp:
            msp["black gram (urd beans)(whole)"] = msp["blackgram"]
        if "arhar/tur" in msp:
            msp["arhar (tur/red gram)(whole)"] = msp["arhar/tur"]
        if "bengal gram" in msp:
            msp["bengal gram(gram)(whole)"] = msp["bengal gram"]
        if "cotton(lint)" in msp:
            msp["cotton"] = msp["cotton(lint)"]
        if "moong(green gram)" in msp:
            msp["green gram (moong)(whole)"] = msp["moong(green gram)"]
        return msp
    finally:
        conn.close()


def _fetch_live_ap_agmarknet(district: Optional[str] = None, commodity: Optional[str] = None) -> Optional[List[Dict[str, Any]]]:
    api_key = settings.DATA_GOV_API_KEY
    if not api_key or api_key == "YOUR_API_KEY":
        return None

    params = {
        "api-key": api_key,
        "format": "json",
        "limit": 200,
        "filters[state.keyword]": "Andhra Pradesh",
    }
    if district:
        params["filters[district.keyword]"] = district
    if commodity:
        params["filters[commodity.keyword]"] = commodity

    try:
        r = requests.get(AGMARKNET_RESOURCE_URL, params=params, timeout=12)
        r.raise_for_status()
        records = r.json().get("records", [])
        out = []
        for rec in records:
            try:
                modal_p = float(rec.get("modal_price", 0))
                min_p = float(rec.get("min_price", modal_p))
                max_p = float(rec.get("max_price", modal_p))
            except (TypeError, ValueError):
                continue
            out.append({
                "district": rec.get("district", "Andhra Pradesh"),
                "market": rec.get("market", "APMC"),
                "crop": rec.get("commodity", "Unknown"),
                "variety": rec.get("variety", ""),
                "arrival_date": rec.get("arrival_date", ""),
                "min_price": min_p,
                "max_price": max_p,
                "price": modal_p,
                "unit": "INR/Quintal",
                "state": "Andhra Pradesh",
                "source": "Live AGMARKNET API (data.gov.in)",
            })
        return out if out else None
    except Exception as exc:
        logger.warning("Live AGMARKNET fetch failed (falling back to local AP dataset): %s", exc)
        return None


def get_market_prices(
    district: Optional[str] = None,
    commodity: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    sort_by: Optional[str] = None,
    limit: int = 250,
) -> Dict[str, Any]:
    resolved_dist = None
    if district and district.lower() not in ("all", ""):
        d_obj = resolve_ap_district(district)
        resolved_dist = d_obj["name"] if d_obj else district.strip()

    cache_key = f"mkt_{resolved_dist}_{commodity}_{min_price}_{max_price}_{sort_by}_{limit}"
    cached = _market_cache.get(cache_key)
    if cached and (time.time() - cached[1] < CACHE_DURATION):
        return cached[0]

    # Try live API only if DATA_GOV_API_KEY is configured
    live_rows = _fetch_live_ap_agmarknet(resolved_dist, commodity)
    data_mode = "live_api" if live_rows else "verified_local_ap_snapshot"

    if live_rows:
        rows = live_rows
    else:
        conn = get_connection()
        try:
            sql = """
                SELECT district_name AS district, market_name AS market, commodity AS crop,
                       variety, arrival_date, min_price_inr AS min_price, max_price_inr AS max_price,
                       modal_price_inr AS price, unit, source_name AS source
                FROM market_prices
                WHERE 1=1
            """
            params: List[Any] = []
            if resolved_dist:
                sql += " AND LOWER(district_name) = LOWER(?)"
                params.append(resolved_dist)
            if commodity:
                sql += " AND LOWER(commodity) LIKE LOWER(?)"
                params.append(f"%{commodity.strip()}%")
            if min_price is not None:
                sql += " AND modal_price_inr >= ?"
                params.append(min_price)
            if max_price is not None:
                sql += " AND modal_price_inr <= ?"
                params.append(max_price)
            sql += " ORDER BY arrival_date DESC, modal_price_inr DESC LIMIT ?"
            params.append(limit)
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
            for r in rows:
                r["state"] = "Andhra Pradesh"
        finally:
            conn.close()

    msp_map = _get_msp_map()
    for r in rows:
        crop_lower = str(r.get("crop", "")).lower()
        matched_msp = None
        for k, v in msp_map.items():
            if k == crop_lower or k in crop_lower or crop_lower in k:
                matched_msp = v
                break
        r["msp"] = matched_msp
        if matched_msp and r.get("price"):
            r["vs_msp_pct"] = round(((float(r["price"]) / matched_msp) - 1.0) * 100, 1)
        else:
            r["vs_msp_pct"] = None

    if sort_by == "price":
        rows.sort(key=lambda x: x.get("price") or 0, reverse=True)
    elif sort_by == "crop":
        rows.sort(key=lambda x: str(x.get("crop") or ""))

    prices_vals = [float(r["price"]) for r in rows if r.get("price") is not None]
    summary = {
        "average_price": round(sum(prices_vals) / len(prices_vals), 2) if prices_vals else 0,
        "highest_price": round(max(prices_vals), 2) if prices_vals else 0,
        "lowest_price": round(min(prices_vals), 2) if prices_vals else 0,
        "total_mandis": len({r["market"] for r in rows}),
        "total_commodities": len({r["crop"] for r in rows}),
    }

    result = {
        "success": True,
        "state": "Andhra Pradesh",
        "district": resolved_dist or "All Districts",
        "data_mode": data_mode,
        "live_api_configured": bool(settings.DATA_GOV_API_KEY),
        "total_records": len(rows),
        "prices": rows,
        "summary": summary,
        "source": rows[0]["source"] if rows else "No AP market records matched the filter",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    _market_cache[cache_key] = (result, time.time())
    return result


def get_crop_price_details(commodity: str, district: Optional[str] = None) -> Dict[str, Any]:
    data = get_market_prices(district=district, commodity=commodity, limit=200)
    rows = data["prices"]
    if not rows:
        return {
            "success": False,
            "commodity": commodity,
            "district": district or "All Districts",
            "message": f"No verified Andhra Pradesh mandi records found for '{commodity}'.",
        }
    best = max(rows, key=lambda x: x.get("price") or 0)
    return {
        "success": True,
        "commodity": commodity,
        "state": "Andhra Pradesh",
        "district": district or "All Districts",
        "data_mode": data["data_mode"],
        "total_mandis": len(rows),
        "summary": data["summary"],
        "best_mandi": best,
        "prices": rows,
    }


def get_ap_mandis(district: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        if district:
            d_obj = resolve_ap_district(district)
            d_name = d_obj["name"] if d_obj else district
            rows = conn.execute(
                """
                SELECT district_name AS district, market_name AS market, COUNT(*) AS records,
                       MAX(arrival_date) AS latest_date
                FROM market_prices
                WHERE LOWER(district_name) = LOWER(?)
                GROUP BY district_name, market_name
                ORDER BY market_name
                """,
                (d_name,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT district_name AS district, market_name AS market, COUNT(*) AS records,
                       MAX(arrival_date) AS latest_date
                FROM market_prices
                GROUP BY district_name, market_name
                ORDER BY district_name, market_name
                """
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
