import logging
import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(PROJECT_ROOT / ".env")


def get_bool(name: str, default: bool = True) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in ("true", "1", "yes", "on")


class Settings:
    APP_NAME = os.getenv("APP_NAME", "AgriGuardian AI")
    DESCRIPTION = os.getenv(
        "APP_DESCRIPTION",
        "An Integrated AI-Based Decision Support System for Smart and Precision Agriculture (Andhra Pradesh)",
    )
    VERSION = os.getenv("APP_VERSION", "2.0.0")
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    REGION_FOCUS = "Andhra Pradesh, India"

    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    SECRET_KEY = os.getenv("SECRET_KEY", "development-only-change-this-secret-key")
    ALGORITHM = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    DATABASE_PATH = os.getenv("DATABASE_PATH", str(BACKEND_DIR / "agriguardian_ap.db"))

    # External LLM / API keys
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
    LLM_API_KEY = os.getenv("LLM_API_KEY", "")
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "")
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "")
    DATA_GOV_API_KEY = os.getenv("DATA_GOV_API_KEY", os.getenv("MANDI_API_KEY", ""))
    OPEN_METEO_FORECAST_URL = os.getenv("OPEN_METEO_FORECAST_URL", "https://api.open-meteo.com/v1/forecast")
    OPEN_METEO_ARCHIVE_URL = os.getenv("OPEN_METEO_ARCHIVE_URL", "https://archive-api.open-meteo.com/v1/archive")

    CORS_ALLOW_CREDENTIALS = True
    CORS_ALLOW_METHODS = ["*"]
    CORS_ALLOW_HEADERS = ["*"]

    @property
    def cors_origins_list(self):
        origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:3000,http://127.0.0.1:3000",
        )
        return [x.strip() for x in origins.split(",") if x.strip()]

    @property
    def cors_origin_regex(self):
        custom = os.getenv("CORS_ORIGIN_REGEX", "").strip()
        if custom:
            return custom
        if self.ENVIRONMENT == "development":
            return r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        return r"^https://[a-zA-Z0-9-]+\.onrender\.com$"

    ENABLE_DISEASE_DETECTION = get_bool("ENABLE_DISEASE_DETECTION", True)
    ENABLE_CROP_RECOMMENDATION = get_bool("ENABLE_CROP_RECOMMENDATION", True)
    ENABLE_SOIL_ANALYSIS = get_bool("ENABLE_SOIL_ANALYSIS", True)
    ENABLE_WEATHER = get_bool("ENABLE_WEATHER", True)
    ENABLE_MARKET = get_bool("ENABLE_MARKET", True)
    ENABLE_CHAT = get_bool("ENABLE_CHAT", True)


settings = Settings()


def print_config():
    logging.info("Application: %s (%s)", settings.APP_NAME, settings.REGION_FOCUS)
    logging.info("Environment: %s | Version: %s", settings.ENVIRONMENT, settings.VERSION)
    logging.info(
        "Gemini configured: %s | data.gov.in key configured: %s",
        bool(settings.GEMINI_API_KEY),
        bool(settings.DATA_GOV_API_KEY),
    )
