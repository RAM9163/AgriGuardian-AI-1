"""
AI Farming Assistant Service for AgriGuardian AI (Andhra Pradesh).
Powered strictly by a real multi-turn LLM (Google Gemini, OpenAI/Groq-compatible API,
or local Ollama) grounded with verified Andhra Pradesh SQLite datasets.
No if/else rule-based canned chatbot answers are used.
"""
import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import requests
from dotenv import dotenv_values

from app.core.config import BACKEND_DIR, PROJECT_ROOT
from app.db.database import db_session, get_connection
from app.services.weather_service import resolve_ap_district

logger = logging.getLogger(__name__)


class LLMNotConfiguredError(RuntimeError):
    """Raised when no LLM API key or local Ollama model is available."""


class LLMRequestError(RuntimeError):
    """Raised when the configured LLM provider fails to generate a response."""


def _read_env_setting(key: str, default: str = "") -> str:
    """Read env dynamically from process env or .env files so key updates take effect immediately."""
    val = os.getenv(key)
    if val is not None and val.strip():
        return val.strip()
    for env_path in (BACKEND_DIR / ".env", PROJECT_ROOT / ".env"):
        if env_path.exists():
            parsed = dotenv_values(env_path)
            file_val = parsed.get(key)
            if file_val and str(file_val).strip():
                return str(file_val).strip()
    return default


def _build_ap_context(district_name: Optional[str]) -> Dict[str, Any]:
    dist = resolve_ap_district(district_name or "Guntur")
    if not dist:
        return {"district": None}

    conn = get_connection()
    try:
        soil = conn.execute(
            """
            SELECT soil_type, ph, organic_carbon_pct, nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, source_name
            FROM soil_records WHERE district_name = ?
            ORDER BY (ph IS NOT NULL) DESC, id DESC LIMIT 1
            """,
            (dist["name"],),
        ).fetchone()

        crops = conn.execute(
            """
            SELECT crop, season, ROUND(AVG(area_ha), 1) AS avg_area_ha, ROUND(AVG(yield_t_per_ha), 2) AS avg_yield
            FROM crop_production WHERE erstwhile_district = ? AND area_ha > 0
            GROUP BY crop, season ORDER BY avg_area_ha DESC LIMIT 8
            """,
            (dist["parent_district"],),
        ).fetchall()

        climate = conn.execute(
            """
            SELECT season, ROUND(AVG(temp_mean_c), 1) AS avg_temp_c,
                   ROUND(AVG(rainfall_total_mm), 1) AS avg_rain_mm,
                   ROUND(AVG(humidity_mean_pct), 1) AS avg_humidity_pct
            FROM historical_weather_seasonal WHERE district_name = ?
            GROUP BY season
            """,
            (dist["name"],),
        ).fetchall()

        mandi = conn.execute(
            """
            SELECT market_name, commodity, modal_price_inr, arrival_date
            FROM market_prices WHERE LOWER(district_name) = LOWER(?)
            ORDER BY arrival_date DESC LIMIT 8
            """,
            (dist["name"],),
        ).fetchall()

        diseases = conn.execute(
            "SELECT crop, disease_name, scientific_name, chemical_treatment, organic_treatment, prevention FROM disease_classes"
        ).fetchall()

        live_weather = None
        try:
            from app.services.weather_service import _weather_cache
            cached_wx = _weather_cache.get(f"om_live_{dist['name']}_3") or _weather_cache.get(f"om_live_{dist['name']}_7")
            if cached_wx:
                wx = cached_wx[0]
                if wx.get("live_weather_available"):
                    live_weather = {
                        "temperature_c": wx.get("temperature"),
                        "humidity_pct": wx.get("humidity"),
                        "condition": wx.get("condition"),
                        "rain_chance_pct": wx.get("rain_chance"),
                        "advice": wx.get("advice"),
                    }
        except Exception:
            live_weather = None

        return {
            "district": dist,
            "soil": dict(soil) if soil else None,
            "top_crops": [dict(r) for r in crops],
            "seasonal_climate": [dict(r) for r in climate],
            "live_weather": live_weather,
            "market_prices": [dict(r) for r in mandi],
            "diseases": [dict(r) for r in diseases],
        }
    finally:
        conn.close()


def _detect_topic_label(question: str) -> str:
    q = question.lower()
    if any(w in q for w in ("disease", "leaf", "spot", "mildew", "mosaic", "crinkle", "anthracnose", "pest", "fungus", "virus", "blight")):
        return "disease"
    if any(w in q for w in ("soil", "ph", "nitrogen", "phosphorus", "potassium", "npk", "fertilizer", "urea", "dap", "gypsum", "lime", "organic carbon")):
        return "soil"
    if any(w in q for w in ("irriga", "water", "rain", "weather", "forecast", "heat", "humidity", "drought", "cyclone", "temperature")):
        return "weather_irrigation"
    if any(w in q for w in ("price", "mandi", "market", "sell", "rate", "msp", "apmc", "quintal")):
        return "market"
    if any(w in q for w in ("crop", "grow", "sow", "kharif", "rabi", "variety", "recommend", "plant", "harvest")):
        return "crops"
    return "general"


def _parse_llm_json(raw_text: str, dist_name: str) -> tuple[str, List[str], List[str]]:
    text = (raw_text or "").strip()
    if not text:
        raise LLMRequestError("LLM returned an empty response.")

    # Try extracting JSON block if model wrapped output in ```json ... ```
    json_match = re.search(r"\{[\s\S]*\}", text)
    if json_match:
        try:
            parsed = json.loads(json_match.group(0))
            if isinstance(parsed, dict) and isinstance(parsed.get("answer"), str) and parsed["answer"].strip():
                follow_ups = [str(x).strip() for x in (parsed.get("follow_up_questions") or []) if str(x).strip()][:3]
                actions = [str(x).strip() for x in (parsed.get("action_items") or []) if str(x).strip()][:4]
                return parsed["answer"].strip(), follow_ups, actions
        except json.JSONDecodeError:
            pass

    return (
        text,
        [f"Best Kharif crops for {dist_name}?", f"Soil profile of {dist_name}", f"Mandi prices in {dist_name}"],
        [],
    )


class AgriAdvisorService:
    def _detect_provider(self) -> Optional[Dict[str, str]]:
        gemini_key = _read_env_setting("GEMINI_API_KEY")
        if gemini_key and gemini_key not in ("YOUR_GEMINI_API_KEY", "your-gemini-api-key"):
            return {
                "provider": "gemini",
                "api_key": gemini_key,
                "model": _read_env_setting("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            }

        groq_key = _read_env_setting("GROQ_API_KEY")
        if groq_key:
            return {
                "provider": "openai_compatible",
                "api_key": groq_key,
                "base_url": _read_env_setting("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
                "model": _read_env_setting("LLM_MODEL", "llama-3.3-70b-versatile"),
                "label": "Groq LLM",
            }

        openai_key = _read_env_setting("OPENAI_API_KEY") or _read_env_setting("LLM_API_KEY")
        if openai_key:
            return {
                "provider": "openai_compatible",
                "api_key": openai_key,
                "base_url": _read_env_setting("LLM_BASE_URL", "https://api.openai.com/v1"),
                "model": _read_env_setting("LLM_MODEL", "gpt-4o-mini"),
                "label": "OpenAI-Compatible LLM",
            }

        ollama_url = _read_env_setting("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        ollama_model = _read_env_setting("OLLAMA_MODEL")
        try:
            resp = requests.get(f"{ollama_url}/api/tags", timeout=1.5)
            if resp.status_code == 200:
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                chosen = ollama_model or (models[0] if models else "")
                if chosen:
                    return {
                        "provider": "ollama",
                        "base_url": ollama_url,
                        "model": chosen,
                        "label": f"Ollama ({chosen})",
                    }
        except Exception:
            pass

        return None

    def get_llm_status(self) -> Dict[str, Any]:
        cfg = self._detect_provider()
        if not cfg:
            return {
                "llm_configured": False,
                "provider": None,
                "model": None,
                "setup_hint": (
                    "No LLM provider is configured. Add GEMINI_API_KEY (or GROQ_API_KEY / OPENAI_API_KEY) "
                    "to backend/.env, or run Ollama locally on http://127.0.0.1:11434."
                ),
            }
        return {
            "llm_configured": True,
            "provider": cfg.get("label") or cfg["provider"],
            "model": cfg["model"],
            "setup_hint": None,
        }

    def _load_session_history(self, session_id: str, client_history: Optional[List[Dict[str, Any]]]) -> List[Dict[str, str]]:
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT role, content FROM chat_messages WHERE session_id = ? ORDER BY id DESC LIMIT 10",
                (session_id,),
            ).fetchall()
            db_hist = [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]
        finally:
            conn.close()

        if db_hist:
            return db_hist
        cleaned = []
        for item in (client_history or [])[-10:]:
            role = (item.get("role") or "user").strip().lower()
            content = (item.get("content") or "").strip()
            if content:
                cleaned.append({"role": "assistant" if role in ("bot", "assistant", "model") else "user", "content": content})
        return cleaned

    def _build_system_instruction(self, dist_name: str, ctx: Dict[str, Any], language: str) -> str:
        context_json = json.dumps(ctx, default=str)[:5500]
        return (
            "You are AgriGuardian AI, an intelligent precision agriculture assistant for farmers in Andhra Pradesh, India.\n"
            "INSTRUCTIONS:\n"
            "1. Respond naturally and helpfully as a conversational AI advisor (including greetings, follow-up clarifications, and detailed agronomic reasoning).\n"
            "2. Ground district facts (top crops, soil profiles, climate normals, live weather, mandi prices, and disease treatments) in the verified Andhra Pradesh database context below.\n"
            "3. Never fabricate local statistics, Soil Health Card lab numbers, or mandi prices not present in the context; if missing, state that transparently and offer practical ANGRAU/ICAR guidance.\n"
            "4. If the user asks about regions outside Andhra Pradesh, clarify your AP dataset specialization while still helping thoughtfully.\n"
            f"5. Always write the entire 'answer', 'action_items', and 'follow_up_questions' in {language} "
            "(if telugu, write in natural Telugu script తెలుగు; if hindi, write in natural Devanagari Hindi हिन्दी; if english, write in clear English).\n"
            "6. Return valid JSON ONLY with keys:\n"
            '   {"answer": "<markdown string>", "action_items": ["<short action>"], "follow_up_questions": ["<short follow-up>"]}\n\n'
            f"VERIFIED AP DATABASE CONTEXT FOR {dist_name}:\n{context_json}"
        )

    def _call_gemini(self, cfg: Dict[str, str], system_prompt: str, history: List[Dict[str, str]], message: str) -> tuple[str, str]:
        api_key = cfg["api_key"]
        candidates = []
        for m in (cfg["model"], "gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.6-flash"):
            if m and m not in candidates:
                candidates.append(m)

        contents = []
        for h in history:
            role = "model" if h["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": h["content"]}]})
        contents.append({"role": "user", "parts": [{"text": message}]})

        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 1024,
                "responseMimeType": "application/json",
            },
        }

        last_err = None
        for model_name in candidates:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            try:
                resp = requests.post(url, params={"key": api_key}, json=payload, timeout=15)
                if resp.status_code in (404, 429, 500, 502, 503, 504):
                    try:
                        msg = resp.json().get("error", {}).get("message", resp.text[:180])
                    except Exception:
                        msg = resp.text[:180]
                    last_err = f"Model '{model_name}' unavailable ({resp.status_code}): {msg}"
                    logger.warning("%s — trying next Gemini model", last_err)
                    continue
                if resp.status_code >= 400:
                    err_msg = resp.json().get("error", {}).get("message", resp.text[:250])
                    raise LLMRequestError(f"Gemini API error ({resp.status_code}): {err_msg}")
                data = resp.json()
                cands = data.get("candidates") or []
                if not cands:
                    raise LLMRequestError("Gemini returned no candidates.")
                parts = cands[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                return text, f"Gemini LLM ({model_name}) + AP SQLite Grounding"
            except LLMRequestError:
                raise
            except Exception as exc:
                last_err = str(exc)

        raise LLMRequestError(f"Failed to reach Gemini LLM: {last_err}")

    def _call_openai_compatible(self, cfg: Dict[str, str], system_prompt: str, history: List[Dict[str, str]], message: str) -> tuple[str, str]:
        url = f"{cfg['base_url'].rstrip('/')}/chat/completions"
        messages = [{"role": "system", "content": system_prompt}]
        for h in history:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})

        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"},
            json={"model": cfg["model"], "messages": messages, "temperature": 0.4},
            timeout=30,
        )
        if resp.status_code >= 400:
            raise LLMRequestError(f"{cfg['label']} error ({resp.status_code}): {resp.text[:250]}")
        data = resp.json()
        text = data["choices"][0]["message"]["content"]
        return text, f"{cfg['label']} ({cfg['model']}) + AP SQLite Grounding"

    def _call_ollama(self, cfg: Dict[str, str], system_prompt: str, history: List[Dict[str, str]], message: str) -> tuple[str, str]:
        url = f"{cfg['base_url'].rstrip('/')}/api/chat"
        messages = [{"role": "system", "content": system_prompt}]
        for h in history:
            messages.append({"role": h["role"], "content": h["content"]})
        messages.append({"role": "user", "content": message})

        resp = requests.post(
            url,
            json={"model": cfg["model"], "messages": messages, "stream": False},
            timeout=60,
        )
        if resp.status_code >= 400:
            raise LLMRequestError(f"Ollama error ({resp.status_code}): {resp.text[:250]}")
        data = resp.json()
        text = data.get("message", {}).get("content", "")
        return text, f"Ollama Local LLM ({cfg['model']}) + AP SQLite Grounding"

    def _save_turn(self, session_id: str, district: Optional[str], user_msg: str, bot_msg: str, category: str, confidence: float):
        now = datetime.now(timezone.utc).isoformat()
        with db_session() as conn:
            conn.execute(
                """
                INSERT INTO chat_sessions (session_id, district_name, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    district_name=COALESCE(excluded.district_name, chat_sessions.district_name),
                    updated_at=excluded.updated_at
                """,
                (session_id, district, now, now),
            )
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, category, confidence, timestamp) VALUES (?, 'user', ?, ?, NULL, ?)",
                (session_id, user_msg, category, now),
            )
            conn.execute(
                "INSERT INTO chat_messages (session_id, role, content, category, confidence, timestamp) VALUES (?, 'assistant', ?, ?, ?, ?)",
                (session_id, bot_msg, category, confidence, now),
            )

    def ask(
        self,
        message: str,
        session_id: str,
        district: Optional[str] = "Guntur",
        history: Optional[List[Dict[str, Any]]] = None,
        language: str = "english",
    ) -> Dict[str, Any]:
        cfg = self._detect_provider()
        if not cfg:
            raise LLMNotConfiguredError(
                "No LLM provider is configured. Set GEMINI_API_KEY (or GROQ_API_KEY / OPENAI_API_KEY) "
                "in backend/.env, or start Ollama locally, then send your message again."
            )

        ctx = _build_ap_context(district)
        dist_name = ctx["district"]["name"] if ctx.get("district") else (district or "Andhra Pradesh")
        topic = _detect_topic_label(message)
        prior_history = self._load_session_history(session_id, history)
        system_prompt = self._build_system_instruction(dist_name, ctx, language)

        if cfg["provider"] == "gemini":
            raw_text, mode = self._call_gemini(cfg, system_prompt, prior_history, message)
        elif cfg["provider"] == "openai_compatible":
            raw_text, mode = self._call_openai_compatible(cfg, system_prompt, prior_history, message)
        else:
            raw_text, mode = self._call_ollama(cfg, system_prompt, prior_history, message)

        answer, follow_up, action_items = _parse_llm_json(raw_text, dist_name)
        confidence = 0.92
        self._save_turn(session_id, dist_name, message, answer, topic, confidence)

        return {
            "response": answer,
            "suggestions": follow_up,
            "follow_up_questions": follow_up,
            "action_items": action_items,
            "session_id": session_id,
            "district": dist_name,
            "confidence": confidence,
            "category": topic,
            "mode": mode,
            "timestamp": datetime.now(timezone.utc),
        }

    def translate_texts(self, texts: List[str], target_language: str) -> List[str]:
        clean_texts = [str(t or "").strip() for t in texts]
        if not clean_texts:
            return []
        lang_norm = (target_language or "english").strip().lower()
        if lang_norm in ("en", "english"):
            return clean_texts

        cfg = self._detect_provider()
        if not cfg:
            raise LLMNotConfiguredError(
                "No LLM provider is configured for translation. Add GEMINI_API_KEY in backend/.env."
            )

        lang_label = {"te": "Telugu (తెలుగు)", "telugu": "Telugu (తెలుగు)", "hi": "Hindi (हिन्दी)", "hindi": "Hindi (हिन्दी)"}.get(
            lang_norm, target_language
        )
        system_prompt = (
            f"You are an agricultural translator for Andhra Pradesh farmers. Translate each string in the JSON array "
            f"into clear, farmer-friendly {lang_label}. Preserve numbers, units (kg/ha, °C, mm, %), and chemical names accurately. "
            f'Return valid JSON ONLY: {{"translations": ["...", "..."]}} with exact same array length ({len(clean_texts)}).'
        )
        user_msg = json.dumps({"texts": clean_texts}, ensure_ascii=False)

        if cfg["provider"] == "gemini":
            raw_text, _ = self._call_gemini(cfg, system_prompt, [], user_msg)
        elif cfg["provider"] == "openai_compatible":
            raw_text, _ = self._call_openai_compatible(cfg, system_prompt, [], user_msg)
        else:
            raw_text, _ = self._call_ollama(cfg, system_prompt, [], user_msg)

        match = re.search(r"\{[\s\S]*\}", raw_text or "")
        if match:
            try:
                parsed = json.loads(match.group(0))
                arr = parsed.get("translations")
                if isinstance(arr, list) and len(arr) == len(clean_texts):
                    return [str(x) for x in arr]
            except json.JSONDecodeError:
                pass
        return clean_texts

    def get_session_history(self, session_id: str) -> Dict[str, Any]:
        conn = get_connection()
        try:
            sess = conn.execute("SELECT * FROM chat_sessions WHERE session_id = ?", (session_id,)).fetchone()
            msgs = conn.execute(
                "SELECT role, content, category, confidence, timestamp FROM chat_messages WHERE session_id = ? ORDER BY id",
                (session_id,),
            ).fetchall()
            topics = sorted({m["category"] for m in msgs if m["category"]})
            return {
                "session_id": session_id,
                "district": sess["district_name"] if sess else None,
                "message_count": len(msgs),
                "topics_discussed": topics,
                "messages": [dict(m) for m in msgs],
            }
        finally:
            conn.close()


_advisor_instance: Optional[AgriAdvisorService] = None


def get_advisor_service() -> AgriAdvisorService:
    global _advisor_instance
    if _advisor_instance is None:
        _advisor_instance = AgriAdvisorService()
    return _advisor_instance
