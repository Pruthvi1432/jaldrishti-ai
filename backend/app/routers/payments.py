from __future__ import annotations

import uuid
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.config import RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET
from app.database import get_conn
from app.schemas import PaymentOrderRequest, PaymentVerifyRequest
from app.security import get_current_user, verify_razorpay_signature

router = APIRouter(prefix="/api/v1/payments", tags=["Payments (Razorpay INR)"])

PACKAGES = {
    "free": {"name": "Preliminary Desk Screening", "amount_inr": 0.0, "description": "GIS status check, terrain screening, limitations report"},
    "standard_desk": {"name": "Detailed GIS + Geologist Review", "amount_inr": 799.0, "description": "Full GIS analysis + PDF report + Hydrogeologist desk review"},
    "field_ves": {"name": "On-Site Hydrogeologist + VES Survey", "amount_inr": 5999.0, "description": "On-site visit + Schlumberger VES resistivity test + PDF report"},
}


@router.get("/packages")
def list_packages() -> dict:
    return {"currency": "INR", "packages": PACKAGES}


@router.post("/orders")
def create_razorpay_order(req: PaymentOrderRequest, user: dict = Depends(get_current_user)) -> dict:
    pkg = PACKAGES.get(req.package_code)
    if not pkg:
        raise HTTPException(status_code=400, detail="Unknown package code.")

    amount_paise = int(pkg["amount_inr"] * 100)
    receipt = f"jdai_{uuid.uuid4().hex[:12]}"
    is_live_key = RAZORPAY_KEY_ID.startswith("rzp_") and "replace" not in RAZORPAY_KEY_ID and "demo" not in RAZORPAY_KEY_ID

    if is_live_key:
        resp = httpx.post(
            "https://api.razorpay.com/v1/orders",
            auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET),
            json={"amount": amount_paise, "currency": "INR", "receipt": receipt},
            timeout=15.0,
        )
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"Razorpay order creation failed: {resp.text}")
        order_id = resp.json()["id"]
        mode = "razorpay_api"
    else:
        order_id = f"order_sandbox_{uuid.uuid4().hex[:14]}"
        mode = "sandbox_local"

    conn = get_conn()
    cur = conn.cursor()
    payment_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO payments (id, customer_id, assessment_id, package_code, amount_inr, currency, gateway, gateway_order_id, status, created_at)
        VALUES (?, ?, ?, ?, ?, 'INR', 'razorpay', ?, 'created', ?)
        """,
        (payment_id, user["cid"], req.assessment_id, req.package_code, pkg["amount_inr"], order_id, now),
    )
    conn.commit()
    conn.close()

    return {
        "payment_record_id": payment_id,
        "gateway_order_id": order_id,
        "razorpay_key_id": RAZORPAY_KEY_ID,
        "amount_inr": pkg["amount_inr"],
        "amount_paise": amount_paise,
        "currency": "INR",
        "mode": mode,
    }


@router.post("/verify")
def verify_payment(req: PaymentVerifyRequest, user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM payments WHERE gateway_order_id = ? AND customer_id = ?", (req.gateway_order_id, user["cid"]))
    row = cur.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found.")

    if not verify_razorpay_signature(req.gateway_order_id, req.gateway_payment_id, req.gateway_signature):
        cur.execute("UPDATE payments SET status = 'failed' WHERE id = ?", (row["id"],))
        conn.commit()
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature.")

    now = datetime.now(timezone.utc).isoformat()
    cur.execute(
        "UPDATE payments SET gateway_payment_id = ?, gateway_signature = ?, status = 'verified', verified_at = ? WHERE id = ?",
        (req.gateway_payment_id, req.gateway_signature, now, row["id"]),
    )
    conn.commit()
    conn.close()
    return {"status": "verified", "payment_record_id": row["id"], "package_code": row["package_code"]}
