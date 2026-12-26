from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.config import REPORTS_DIR
from app.database import get_conn
from app.schemas import AssessmentCreateRequest
from app.security import get_current_user
from app.services.assessment_engine import evaluate_property
from app.services.pdf_service import generate_assessment_pdf

router = APIRouter(prefix="/api/v1/assessments", tags=["Groundwater Assessments"])


@router.post("")
def run_assessment(req: AssessmentCreateRequest, user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM properties WHERE id = ? AND customer_id = ?", (req.property_id, user["cid"]))
    prop_row = cur.fetchone()
    if not prop_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Property not found for current customer.")
    prop = dict(prop_row)

    cur.execute("SELECT * FROM customers WHERE id = ?", (user["cid"],))
    customer = dict(cur.fetchone())

    # If paid tier selected, require verified payment in production (free tier always allowed)
    if req.package_tier != "free":
        cur.execute(
            "SELECT id FROM payments WHERE customer_id = ? AND package_code = ? AND status = 'verified' ORDER BY verified_at DESC LIMIT 1",
            (user["cid"], req.package_tier),
        )
        if not cur.fetchone():
            conn.close()
            raise HTTPException(status_code=402, detail=f"Verified payment required for package '{req.package_tier}'.")

    eval_out = evaluate_property(conn, prop)
    assessment_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    cur.execute(
        """
        INSERT INTO assessment_results (
            id, property_id, customer_id, package_tier, potential_class, gis_score, ml_probability,
            confidence_level, model_version, factors_json, candidate_points_json,
            missing_datasets_json, limitations_json, recommendations_json, review_status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Preliminary', ?)
        """,
        (
            assessment_id,
            prop["id"],
            user["cid"],
            req.package_tier,
            eval_out["potential_class"],
            eval_out["gis_score"],
            eval_out["ml_probability"],
            eval_out["confidence_level"],
            eval_out["model_version"],
            json.dumps(eval_out["factors"]),
            json.dumps(eval_out["candidate_points"]),
            json.dumps(eval_out["missing_datasets"]),
            json.dumps(eval_out["limitations"]),
            json.dumps(eval_out["recommendations"]),
            now,
        ),
    )
    conn.commit()

    cur.execute("SELECT * FROM assessment_results WHERE id = ?", (assessment_id,))
    assessment_row = dict(cur.fetchone())

    # Generate PDF report record automatically
    report_id = str(uuid.uuid4())
    report_number = f"JDAI-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{assessment_id[:6].upper()}"
    pdf_path = REPORTS_DIR / f"{report_number}.pdf"
    generate_assessment_pdf(pdf_path, report_number, customer, prop, assessment_row)

    cur.execute(
        "INSERT INTO reports (id, assessment_id, report_number, pdf_file_path, generated_at) VALUES (?, ?, ?, ?, ?)",
        (report_id, assessment_id, report_number, str(pdf_path), now),
    )
    conn.commit()
    conn.close()

    return {
        "assessment_id": assessment_id,
        "report_id": report_id,
        "report_number": report_number,
        "property": prop,
        "result": eval_out,
        "created_at": now,
    }


@router.get("")
def list_my_assessments(user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.*, p.property_name, p.village_name, p.latitude, p.longitude, r.id AS report_id, r.report_number
        FROM assessment_results a
        JOIN properties p ON p.id = a.property_id
        LEFT JOIN reports r ON r.assessment_id = a.id
        WHERE a.customer_id = ?
        ORDER BY a.created_at DESC
        """,
        (user["cid"],),
    )
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}
