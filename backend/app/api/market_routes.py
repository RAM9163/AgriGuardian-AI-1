"""
Agricultural Market Price API Routes for AgriGuardian AI (Andhra Pradesh).
Serves verified Andhra Pradesh APMC mandi price data from SQLite / AGMARKNET.
"""
import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.services.market_service import (
    get_ap_mandis,
    get_crop_price_details,
    get_market_prices,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Crop Market"])


@router.get("/")
async def list_market_prices(
    district: Optional[str] = Query(None, description="Filter by Andhra Pradesh district"),
    commodity: Optional[str] = Query(None, description="Search commodity/crop name"),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    sort_by: Optional[str] = Query(None, pattern="^(price|crop)$"),
    limit: int = Query(250, ge=1, le=1000),
):
    return get_market_prices(
        district=district,
        commodity=commodity,
        min_price=min_price,
        max_price=max_price,
        sort_by=sort_by,
        limit=limit,
    )


@router.get("/mandis")
async def list_ap_mandis(district: Optional[str] = Query(None)):
    mandis = get_ap_mandis(district)
    return {"state": "Andhra Pradesh", "total": len(mandis), "mandis": mandis}


@router.get("/{crop_name}")
async def crop_market_detail(
    crop_name: str,
    district: Optional[str] = Query(None),
):
    result = get_crop_price_details(crop_name, district=district)
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result["message"])
    return result
