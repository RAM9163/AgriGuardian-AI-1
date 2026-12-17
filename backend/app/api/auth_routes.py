"""
Authentication Routes for AgriGuardian AI (SQLite + bcrypt + JWT).
"""
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.security import SecurityUtils, get_current_user
from app.db.database import db_session, get_connection

router = APIRouter(tags=["Authentication"])


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str
    password: str = Field(..., min_length=6, max_length=72)
    district_name: Optional[str] = "Guntur"
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/register")
async def register(req: RegisterRequest):
    if not SecurityUtils.validate_email(req.email):
        raise HTTPException(status_code=400, detail="Invalid email format.")

    conn = get_connection()
    try:
        existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = LOWER(?)", (req.email.strip(),)).fetchone()
        if existing:
            raise HTTPException(status_code=409, detail="Email is already registered.")
    finally:
        conn.close()

    pw_hash = SecurityUtils.hash_password_bcrypt(req.password)
    now = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, email, password_hash, district_name, phone, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (req.name.strip(), req.email.strip().lower(), pw_hash, req.district_name, req.phone, now),
        )
        user_id = cur.lastrowid

    token = SecurityUtils.create_access_token({"user_id": user_id, "email": req.email.strip().lower(), "name": req.name.strip()})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user_id,
            "name": req.name.strip(),
            "email": req.email.strip().lower(),
            "district": req.district_name,
        },
    }


@router.post("/login")
async def login(req: LoginRequest):
    conn = get_connection()
    try:
        user = conn.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (req.email.strip(),)).fetchone()
    finally:
        conn.close()

    if not user or not SecurityUtils.verify_password_bcrypt(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = SecurityUtils.create_access_token({"user_id": user["id"], "email": user["email"], "name": user["name"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "district": user["district_name"],
        },
    }


@router.get("/me")
async def get_profile(payload: dict = Depends(get_current_user)):
    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT id, name, email, district_name, phone, created_at FROM users WHERE id = ?",
            (payload["user_id"],),
        ).fetchone()
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        return dict(user)
    finally:
        conn.close()
