"""
Weather & Historical Climate API Routes for AgriGuardian AI (Andhra Pradesh).
Uses Open-Meteo live forecasts by AP district coordinates and SQLite historical archives.
"""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.services.weather_service import (
    get_daily_advisory,
    get_historical_weather_summary,
    get_live_weather_and_forecast,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Weather"])


@router.get("/")
async def get_weather(
    location: Optional[str] = Query("Guntur", description="Andhra Pradesh district or headquarters name"),
    district: Optional[str] = Query(None, description="Andhra Pradesh district name (preferred)"),
):
    target = district or location or "Guntur"
    try:
        return get_live_weather_and_forecast(target, days=5)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as exc:
        logger.exception("Weather lookup failed")
        raise HTTPException(status_code=500, detail=f"Weather service error: {exc}")


@router.get("/forecast")
async def get_forecast(
    days: int = Query(7, ge=1, le=7, description="Number of forecast days (1-7)"),
    location: Optional[str] = Query("Guntur", description="Andhra Pradesh district or headquarters name"),
    district: Optional[str] = Query(None, description="Andhra Pradesh district name"),
):
    target = district or location or "Guntur"
    try:
        return get_live_weather_and_forecast(target, days=days)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as exc:
        logger.exception("Forecast lookup failed")
        raise HTTPException(status_code=500, detail=f"Forecast error: {exc}")


@router.get("/location/{city}")
async def get_weather_by_location(city: str, days: int = Query(5, ge=1, le=7)):
    try:
        return get_live_weather_and_forecast(city, days=days)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))


@router.get("/historical")
async def get_historical_weather(
    district: str = Query("Guntur", description="Andhra Pradesh district name"),
    year: Optional[int] = Query(None, ge=2019, le=2025, description="Filter monthly climatology by year"),
    season: Optional[str] = Query(None, description="Optional season filter: Kharif, Rabi, Summer"),
):
    try:
        return get_historical_weather_summary(district, year=year, season=season)
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as exc:
        logger.exception("Historical weather lookup failed")
        raise HTTPException(status_code=500, detail=f"Historical weather error: {exc}")


@router.get("/advisory/daily")
async def daily_advisory(
    district: Optional[str] = Query("Guntur", description="Andhra Pradesh district name"),
):
    try:
        return get_daily_advisory(district or "Guntur")
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
