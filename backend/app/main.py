import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    auth_routes,
    chat_routes,
    crop_routes,
    disease_routes,
    district_routes,
    market_routes,
    soil_routes,
    weather_routes,
)
from app.core.config import print_config, settings
from app.db.database import init_db

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format=settings.LOG_FORMAT,
)
logger = logging.getLogger(__name__)

init_db()
print_config()

app = FastAPI(
    title=settings.APP_NAME,
    description=settings.DESCRIPTION,
    version=settings.VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
)


@app.get("/")
async def home():
    return {
        "message": f"Welcome to {settings.APP_NAME} Backend",
        "region": settings.REGION_FOCUS,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "status": "Running",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "region": settings.REGION_FOCUS,
        "environment": settings.ENVIRONMENT,
        "features": {
            "disease_detection": settings.ENABLE_DISEASE_DETECTION,
            "crop_recommendation": settings.ENABLE_CROP_RECOMMENDATION,
            "soil_analysis": settings.ENABLE_SOIL_ANALYSIS,
            "weather": settings.ENABLE_WEATHER,
            "market": settings.ENABLE_MARKET,
            "chat": settings.ENABLE_CHAT,
        },
    }


app.include_router(district_routes.router, prefix="/api/districts", tags=["Districts & Metadata"])
app.include_router(disease_routes.router, prefix="/api/disease", tags=["Disease Detection"])
app.include_router(crop_routes.router, prefix="/api/crops", tags=["Crop Recommendation"])
app.include_router(soil_routes.router, prefix="/api/soil", tags=["Soil Analysis"])
app.include_router(weather_routes.router, prefix="/api/weather", tags=["Weather"])
app.include_router(market_routes.router, prefix="/api/market", tags=["Crop Market"])
app.include_router(chat_routes.router, prefix="/api/chat", tags=["AI Advisor"])
app.include_router(auth_routes.router, prefix="/api/auth", tags=["Authentication"])


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled application exception")
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred"})


logger.info("%s application initialized (%s)", settings.APP_NAME, settings.REGION_FOCUS)
