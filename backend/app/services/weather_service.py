"""
Weather Service for AgriGuardian AI (Andhra Pradesh).
- Live Weather & 7-Day Forecast: Open-Meteo Forecast API (CC BY 4.0) using exact AP district coordinates.
- Historical Weather Analysis: Verified 2019-2025 daily & seasonal AP district archive in SQLite.
No random/mock weather numbers are ever generated.
"""
import logging
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests

from app.core.config import settings
from app.db.database import get_connection

logger = logging.getLogger(__name__)

CACHE_DURATION = 20 * 60
_weather_cache: Dict[str, tuple[Dict[str, Any], float]] = {}

WMO_WEATHER_CODES = {
    0: ("Clear", "☀️"),
    1: ("Mainly Clear", "🌤️"),
    2: ("Partly Cloudy", "⛅"),
    3: ("Cloudy", "☁️"),
    45: ("Foggy", "🌫️"),
    48: ("Foggy", "🌫️"),
    51: ("Light Drizzle", "🌦️"),
    53: ("Moderate Drizzle", "🌦️"),
    55: ("Dense Drizzle", "🌧️"),
    61: ("Light Rain", "🌧️"),
    63: ("Moderate Rain", "🌧️"),
    65: ("Heavy Rain", "🌧️"),
    80: ("Rain Showers", "🌦️"),
    81: ("Heavy Showers", "🌧️"),
    82: ("Violent Showers", "⛈️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with Hail", "⛈️"),
    99: ("Severe Thunderstorm", "⛈️"),
}


def resolve_ap_district(district_or_query: Optional[str]) -> Optional[Dict[str, Any]]:
    """Resolve an Andhra Pradesh district (by name or HQ) from SQLite."""
    conn = get_connection()
    try:
        if not district_or_query:
            row = conn.execute("SELECT * FROM districts WHERE name = 'Guntur'").fetchone()
            return dict(row) if row else None

        q = district_or_query.strip()
        aliases = {
            "vijayawada": "NTR",
            "amaravati": "Guntur",
            "rajahmundry": "East Godavari",
            "rajamahendravaram": "East Godavari",
            "nellore": "Sri Potti Sriramulu Nellore",
            "kadapa": "YSR Kadapa",
            "anantapur": "Ananthapuramu",
            "vizag": "Visakhapatnam",
            "paderu": "Alluri Sitharama Raju",
            "ongole": "Prakasam",
            "machilipatnam": "Krishna",
            "narasaraopet": "Palnadu",
            "amalapuram": "Dr. B.R. Ambedkar Konaseema",
            "bhimavaram": "West Godavari",
            "rayachoti": "Annamayya",
            "puttaparthi": "Sri Sathya Sai",
        }
        mapped = aliases.get(q.lower(), q)
        row = conn.execute(
            "SELECT * FROM districts WHERE LOWER(name) = LOWER(?) OR LOWER(headquarters) = LOWER(?)",
            (mapped, q),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _map_wmo(code: Optional[int]) -> tuple[str, str]:
    if code is None:
        return "Partly Cloudy", "🌤️"
    return WMO_WEATHER_CODES.get(int(code), ("Partly Cloudy", "🌤️"))


def generate_farming_advice(temp: float, humidity: float, rain_mm: float, wind_kmh: float, rain_prob: float = 0) -> str:
    parts = []
    if rain_mm >= 15 or rain_prob >= 70:
        parts.append("Heavy rain expected: ensure field drainage, delay pesticide spraying, and protect harvested produce.")
    elif rain_mm > 1 or rain_prob >= 40:
        parts.append("Light-to-moderate rain likely: avoid unnecessary irrigation.")
    elif temp >= 38:
        parts.append("High heat stress risk: schedule irrigation in early morning/evening and use mulching.")
    elif temp <= 16:
        parts.append("Cool night conditions: monitor pulses for powdery mildew and protect tender seedlings.")
    else:
        parts.append("Favorable temperature for routine field operations.")

    if humidity >= 80:
        parts.append("High humidity increases fungal/foliar disease risk (monitor Blackgram, Chilli, and Paddy).")
    elif humidity < 35:
        parts.append("Low humidity: check soil moisture closely and maintain irrigation intervals.")

    if wind_kmh >= 25:
        parts.append("Strong winds: avoid foliar spraying to prevent drift.")
    return " ".join(parts)


def get_live_weather_and_forecast(district_query: Optional[str] = "Guntur", days: int = 7) -> Dict[str, Any]:
    """Fetch live current weather + N-day forecast from Open-Meteo for an AP district."""
    days = min(max(int(days), 1), 7)
    dist = resolve_ap_district(district_query)
    if not dist:
        raise ValueError(f"District '{district_query}' was not found among the 26 districts of Andhra Pradesh.")

    cache_key = f"om_live_{dist['name']}_{days}"
    cached = _weather_cache.get(cache_key)
    if cached and (time.time() - cached[1] < CACHE_DURATION):
        return cached[0]

    params = {
        "latitude": dist["latitude"],
        "longitude": dist["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,rain,weather_code,wind_speed_10m,wind_direction_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,wind_speed_10m_max,relative_humidity_2m_mean",
        "forecast_days": days,
        "timezone": "Asia/Kolkata",
    }

    try:
        resp = requests.get(settings.OPEN_METEO_FORECAST_URL, params=params, timeout=12)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.warning("Open-Meteo live forecast unavailable for %s: %s", dist["name"], exc)
        baseline = get_historical_weather_summary(dist["name"])
        return {
            "live_weather_available": False,
            "error": "Live Open-Meteo weather service is currently unreachable.",
            "district": dist["name"],
            "headquarters": dist["headquarters"],
            "agro_climatic_zone": dist["agro_climatic_zone"],
            "coordinates": {"lat": dist["latitude"], "lon": dist["longitude"]},
            "historical_baseline": baseline.get("seasonal_averages", []),
            "source": "Open-Meteo (Unavailable) / Local AP Historical Archive",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    cur = payload.get("current", {})
    cur_cond, cur_icon = _map_wmo(cur.get("weather_code"))
    cur_temp = float(cur.get("temperature_2m", 0.0))
    cur_hum = float(cur.get("relative_humidity_2m", 0.0))
    cur_rain = float(cur.get("precipitation", 0.0))
    cur_wind = float(cur.get("wind_speed_10m", 0.0))

    daily = payload.get("daily", {})
    dates = daily.get("time", [])
    forecast_list: List[Dict[str, Any]] = []
    for i, dt in enumerate(dates):
        w_code = daily.get("weather_code", [None] * len(dates))[i]
        cond, icon = _map_wmo(w_code)
        tmax = daily.get("temperature_2m_max", [None] * len(dates))[i]
        tmin = daily.get("temperature_2m_min", [None] * len(dates))[i]
        rain_sum = daily.get("precipitation_sum", [0.0] * len(dates))[i] or 0.0
        rain_prob = daily.get("precipitation_probability_max", [0] * len(dates))[i] or 0
        wind_max = daily.get("wind_speed_10m_max", [0.0] * len(dates))[i] or 0.0
        hum_mean = daily.get("relative_humidity_2m_mean", [cur_hum] * len(dates))[i] or cur_hum
        avg_t = ((tmax or cur_temp) + (tmin or cur_temp)) / 2.0

        forecast_list.append({
            "date": dt,
            "day": datetime.strptime(dt, "%Y-%m-%d").strftime("%A"),
            "max_temp": round(float(tmax), 1) if tmax is not None else None,
            "min_temp": round(float(tmin), 1) if tmin is not None else None,
            "avg_temp": round(avg_t, 1),
            "humidity": round(float(hum_mean)),
            "rainfall_mm": round(float(rain_sum), 1),
            "rain_chance": int(rain_prob),
            "wind_speed": round(float(wind_max), 1),
            "condition": cond,
            "icon": icon,
            "advice": generate_farming_advice(avg_t, float(hum_mean), float(rain_sum), float(wind_max), float(rain_prob)),
        })

    result = {
        "live_weather_available": True,
        "district": dist["name"],
        "location": f"{dist['name']}, Andhra Pradesh",
        "headquarters": dist["headquarters"],
        "agro_climatic_zone": dist["agro_climatic_zone"],
        "coordinates": {"lat": dist["latitude"], "lon": dist["longitude"]},
        "current": {
            "temperature": round(cur_temp, 1),
            "feels_like": round(float(cur.get("apparent_temperature", cur_temp)), 1),
            "humidity": round(cur_hum),
            "rainfall": round(cur_rain, 1),
            "wind_speed": round(cur_wind, 1),
            "wind_direction": cur.get("wind_direction_10m", 0),
            "condition": cur_cond,
            "icon": cur_icon,
            "rain_chance": forecast_list[0]["rain_chance"] if forecast_list else 0,
            "advice": generate_farming_advice(cur_temp, cur_hum, cur_rain, cur_wind),
        },
        "temperature": round(cur_temp, 1),
        "humidity": round(cur_hum),
        "rainfall": round(cur_rain, 1),
        "wind_speed": round(cur_wind, 1),
        "condition": cur_cond,
        "icon": cur_icon,
        "rain_chance": forecast_list[0]["rain_chance"] if forecast_list else 0,
        "advice": generate_farming_advice(cur_temp, cur_hum, cur_rain, cur_wind),
        "forecast": forecast_list,
        "source": "Open-Meteo Forecast API (CC BY 4.0)",
        "attribution": "Weather data by Open-Meteo.com",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _weather_cache[cache_key] = (result, time.time())
    return result


def get_historical_weather_summary(
    district_query: Optional[str] = "Guntur",
    year: Optional[int] = None,
    season: Optional[str] = None,
) -> Dict[str, Any]:
    """Query verified 2019-2025 Andhra Pradesh historical weather data from SQLite."""
    dist = resolve_ap_district(district_query)
    if not dist:
        raise ValueError(f"District '{district_query}' is not a valid Andhra Pradesh district.")

    conn = get_connection()
    try:
        seasonal_rows = conn.execute(
            """
            SELECT season,
                   ROUND(AVG(temp_mean_c), 2) AS avg_temp_c,
                   ROUND(MAX(temp_max_c), 2) AS peak_max_temp_c,
                   ROUND(MIN(temp_min_c), 2) AS lowest_min_temp_c,
                   ROUND(AVG(rainfall_total_mm), 2) AS avg_seasonal_rainfall_mm,
                   ROUND(AVG(humidity_mean_pct), 2) AS avg_humidity_pct,
                   COUNT(*) AS years_recorded
            FROM historical_weather_seasonal
            WHERE district_name = ?
            GROUP BY season
            ORDER BY CASE season WHEN 'Kharif' THEN 1 WHEN 'Rabi' THEN 2 ELSE 3 END
            """,
            (dist["name"],),
        ).fetchall()

        yearly_rows = conn.execute(
            """
            SELECT year,
                   ROUND(AVG(temp_mean_c), 2) AS avg_temp_c,
                   ROUND(MAX(temp_max_c), 2) AS max_temp_c,
                   ROUND(MIN(temp_min_c), 2) AS min_temp_c,
                   ROUND(SUM(precipitation_mm), 2) AS total_rainfall_mm,
                   ROUND(AVG(humidity_mean_pct), 2) AS avg_humidity_pct,
                   SUM(CASE WHEN precipitation_mm >= 20 THEN 1 ELSE 0 END) AS heavy_rain_days,
                   SUM(CASE WHEN temp_max_c >= 40 THEN 1 ELSE 0 END) AS heatwave_days
            FROM historical_weather
            WHERE district_name = ?
            GROUP BY year
            ORDER BY year
            """,
            (dist["name"],),
        ).fetchall()

        monthly_query = """
            SELECT month,
                   ROUND(AVG(temp_mean_c), 2) AS avg_temp_c,
                   ROUND(AVG(temp_max_c), 2) AS avg_max_temp_c,
                   ROUND(AVG(temp_min_c), 2) AS avg_min_temp_c,
                   ROUND(AVG(precipitation_mm) * 30, 1) AS est_monthly_rainfall_mm,
                   ROUND(AVG(humidity_mean_pct), 2) AS avg_humidity_pct
            FROM historical_weather
            WHERE district_name = ?
        """
        params: list[Any] = [dist["name"]]
        if year is not None:
            monthly_query += " AND year = ?"
            params.append(year)
        if season:
            monthly_query += " AND LOWER(season) = LOWER(?)"
            params.append(season)
        monthly_query += " GROUP BY month ORDER BY month"

        monthly_rows = conn.execute(monthly_query, tuple(params)).fetchall()

        return {
            "district": dist["name"],
            "headquarters": dist["headquarters"],
            "agro_climatic_zone": dist["agro_climatic_zone"],
            "coverage_period": "2019-01-01 to 2025-12-31",
            "source": "Open-Meteo Historical Weather Archive (CC BY 4.0)",
            "seasonal_averages": [dict(r) for r in seasonal_rows],
            "yearly_trends": [dict(r) for r in yearly_rows],
            "monthly_climatology": [dict(r) for r in monthly_rows],
        }
    finally:
        conn.close()


def get_daily_advisory(district_query: Optional[str] = "Guntur") -> Dict[str, Any]:
    """Generate actionable daily farming advisory grounded in live/historical AP district weather."""
    live = get_live_weather_and_forecast(district_query, days=3)
    if not live.get("live_weather_available"):
        return {
            "date": datetime.now(timezone.utc).date().isoformat(),
            "district": live["district"],
            "live_weather_available": False,
            "weather_summary": "Live weather unavailable; refer to seasonal historical averages.",
            "farming_tasks": ["Verify field moisture manually before irrigation."],
            "cautions": ["Live Open-Meteo connection unavailable."],
        }

    temp = live["temperature"]
    humidity = live["humidity"]
    rain = live["rainfall"]
    wind = live["wind_speed"]
    condition = live["condition"]

    tasks = []
    cautions = []
    if rain >= 5 or live.get("rain_chance", 0) >= 60:
        tasks.extend(["Check field bunds and drainage channels", "Postpone fertilizer top-dressing and spraying"])
        cautions.extend(["Avoid waterlogging in Blackgram, Chilli, and Cotton fields", "Monitor for fungal leaf spots after rain"])
    else:
        tasks.extend(["Good window for scheduled weeding and scouting", "Plan irrigation during early morning or late evening"])
        if wind < 18:
            tasks.append("Wind speed suitable for targeted foliar sprays if required")
        else:
            cautions.append("Avoid spraying due to moderate/high wind speed")

    if temp >= 36:
        cautions.append("High temperature: conserve soil moisture with inter-cultivation or mulching")
    if humidity >= 80:
        cautions.append("High humidity: inspect leaves for Anthracnose, Powdery Mildew, or Blast")

    return {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "district": live["district"],
        "live_weather_available": True,
        "weather_summary": f"{condition}, {temp}°C, {humidity}% humidity, wind {wind} km/h",
        "farming_tasks": tasks,
        "cautions": cautions,
    }
