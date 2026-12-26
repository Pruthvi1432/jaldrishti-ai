from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import Depends, Header, HTTPException
from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, RAZORPAY_KEY_SECRET, SECRET_KEY


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 150_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, salt, expected = stored.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 150_000)
        return hmac.compare_digest(dk.hex(), expected)
    except ValueError:
        return False


def create_access_token(user_id: str, customer_id: str, email: str, role: str) -> str:
    now_ts = int(datetime.now(timezone.utc).timestamp())
    payload = {
        "sub": user_id,
        "cid": customer_id,
        "email": email,
        "role": role,
        "iat": now_ts,
        "exp": now_ts + ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }
    header_b64 = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').rstrip(b"=").decode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).rstrip(b"=").decode("utf-8")
    signing_input = f"{header_b64}.{payload_b64}"
    sig = base64.urlsafe_b64encode(
        hmac.new(SECRET_KEY.encode("utf-8"), signing_input.encode("utf-8"), hashlib.sha256).digest()
    ).rstrip(b"=").decode("utf-8")
    return f"{signing_input}.{sig}"


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        signing_input = f"{parts[0]}.{parts[1]}"
        expected_sig = base64.urlsafe_b64encode(
            hmac.new(SECRET_KEY.encode("utf-8"), signing_input.encode("utf-8"), hashlib.sha256).digest()
        ).rstrip(b"=").decode("utf-8")
        if not hmac.compare_digest(parts[2], expected_sig):
            return None
        pad = "=" * (-len(parts[1]) % 4)
        payload = json.loads(base64.urlsafe_b64decode(parts[1] + pad).decode("utf-8"))
        if payload.get("exp", 0) < int(datetime.now(timezone.utc).timestamp()):
            return None
        return payload
    except Exception:
        return None


def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    """Standard Razorpay HMAC-SHA256 payment verification."""
    body = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(RAZORPAY_KEY_SECRET.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def get_current_user(authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header.")
    token = authorization.split(" ", 1)[1].strip()
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Expired or invalid access token.")
    return payload


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user.get("role") not in ("admin", "hydrogeologist"):
        raise HTTPException(status_code=403, detail="Admin or Hydrogeologist privilege required.")
    return user
