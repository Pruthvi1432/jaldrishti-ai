from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_conn
from app.schemas import SurveyBookingCreateRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/v1/surveys", tags=["Field Survey Bookings"])


@router.post("")
def book_survey(req: SurveyBookingCreateRequest, user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT id FROM properties WHERE id = ? AND customer_id = ?", (req.property_id, user["cid"]))
    if not cur.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Property not found.")

    booking_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO survey_bookings (id, customer_id, property_id, assessment_id, payment_id, survey_type, preferred_date, booking_status, field_notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?, ?)
        """,
        (booking_id, user["cid"], req.property_id, req.assessment_id, req.payment_id, req.survey_type, req.preferred_date, req.field_notes, now),
    )
    conn.commit()
    conn.close()
    return {"booking_id": booking_id, "booking_status": "Pending", "preferred_date": req.preferred_date}


@router.get("")
def list_my_bookings(user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT sb.*, p.property_name, p.village_name
        FROM survey_bookings sb
        JOIN properties p ON p.id = sb.property_id
        WHERE sb.customer_id = ?
        ORDER BY sb.created_at DESC
        """,
        (user["cid"],),
    )
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": rows}
