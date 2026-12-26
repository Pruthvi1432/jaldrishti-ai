from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_conn
from app.schemas import LoginRequest, RegisterRequest
from app.security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register")
def register(req: RegisterRequest) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    email = req.email.strip().lower()

    cur.execute("SELECT id FROM users WHERE email = ? OR mobile_number = ?", (email, req.mobile_number))
    if cur.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail="Email or mobile number already registered.")

    now = datetime.now(timezone.utc).isoformat()
    user_id = str(uuid.uuid4())
    customer_id = str(uuid.uuid4())

    cur.execute(
        "INSERT INTO users (id, email, mobile_number, password_hash, role, is_active, created_at) VALUES (?, ?, ?, ?, 'customer', 1, ?)",
        (user_id, email, req.mobile_number, hash_password(req.password), now),
    )
    cur.execute(
        """
        INSERT INTO customers (id, user_id, full_name, village, taluka, district, state, preferred_language, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'Maharashtra', ?, ?)
        """,
        (customer_id, user_id, req.full_name.strip(), req.village, req.taluka, req.district, req.preferred_language, now),
    )
    conn.commit()
    conn.close()

    token = create_access_token(user_id, customer_id, email, "customer")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"id": user_id, "customer_id": customer_id, "email": email, "mobile_number": req.mobile_number, "role": "customer", "full_name": req.full_name.strip()},
    }


@router.post("/login")
def login(req: LoginRequest) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    ident = req.email_or_mobile.strip().lower()
    cur.execute(
        """
        SELECT u.*, c.id AS customer_id, c.full_name, c.village, c.taluka, c.district
        FROM users u
        JOIN customers c ON c.user_id = u.id
        WHERE LOWER(u.email) = ? OR u.mobile_number = ?
        """,
        (ident, ident),
    )
    row = cur.fetchone()
    conn.close()

    if not row or not verify_password(req.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    if not row["is_active"]:
        raise HTTPException(status_code=403, detail="Account disabled.")

    token = create_access_token(row["id"], row["customer_id"], row["email"], row["role"])
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": row["id"],
            "customer_id": row["customer_id"],
            "email": row["email"],
            "mobile_number": row["mobile_number"],
            "role": row["role"],
            "full_name": row["full_name"],
            "village": row["village"],
            "taluka": row["taluka"],
            "district": row["district"],
        },
    }


@router.get("/profile")
def get_profile(user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT u.id AS user_id, u.email, u.mobile_number, u.role, u.created_at,
               c.id AS customer_id, c.full_name, c.village, c.taluka, c.district, c.state, c.preferred_language
        FROM users u
        JOIN customers c ON c.user_id = u.id
        WHERE u.id = ?
        """,
        (user["sub"],),
    )
    row = cur.fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Profile not found.")
    return dict(row)
