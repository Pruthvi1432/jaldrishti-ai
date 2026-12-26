from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_conn
from app.schemas import AdminSurveyUpdateRequest, GisDatasetCreateRequest, ObservationCreateRequest
from app.security import require_admin
from gis.data_manifest import audit_raw_datasets

router = APIRouter(prefix="/api/v1/admin", tags=["Admin Dashboard"])


@router.get("/stats")
def dashboard_stats(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    stats = {}
    for tbl, key in [
        ("customers", "total_customers"),
        ("properties", "total_properties"),
        ("assessment_results", "total_assessments"),
        ("reports", "total_reports"),
        ("groundwater_observations", "total_observations"),
        ("survey_bookings", "total_survey_bookings"),
    ]:
        cur.execute(f"SELECT COUNT(*) AS cnt FROM {tbl}")
        stats[key] = cur.fetchone()["cnt"]

    cur.execute("SELECT COALESCE(SUM(amount_inr), 0) AS rev FROM payments WHERE status = 'verified'")
    stats["verified_revenue_inr"] = float(cur.fetchone()["rev"])
    conn.close()

    stats["gis_audit"] = audit_raw_datasets()
    return stats


@router.get("/customers")
def list_customers(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT c.*, u.email, u.mobile_number, u.role
        FROM customers c
        JOIN users u ON u.id = c.user_id
        ORDER BY c.created_at DESC
        """
    )
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}


@router.get("/assessments")
def list_all_assessments(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.id, a.potential_class, a.gis_score, a.confidence_level, a.package_tier, a.review_status, a.created_at,
               c.full_name AS customer_name, p.property_name, p.village_name, p.latitude, p.longitude,
               r.id AS report_id, r.report_number
        FROM assessment_results a
        JOIN customers c ON c.id = a.customer_id
        JOIN properties p ON p.id = a.property_id
        LEFT JOIN reports r ON r.assessment_id = a.id
        ORDER BY a.created_at DESC
        LIMIT 200
        """
    )
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}


@router.get("/datasets")
def list_datasets(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM gis_datasets ORDER BY uploaded_at DESC")
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"registered_datasets": items, "filesystem_audit": audit_raw_datasets()}


@router.post("/datasets")
def register_dataset(req: GisDatasetCreateRequest, _admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    ds_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO gis_datasets (id, dataset_name, layer_type, source_agency, file_path, crs_epsg, acquisition_date, is_verified, notes, uploaded_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (ds_id, req.dataset_name, req.layer_type, req.source_agency, req.file_path, req.crs_epsg, req.acquisition_date, 1 if req.is_verified else 0, req.notes, now),
    )
    conn.commit()
    conn.close()
    return {"id": ds_id, "status": "registered"}


@router.get("/observations")
def list_observations(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM groundwater_observations ORDER BY created_at DESC LIMIT 500")
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}


@router.post("/observations")
def add_real_observation(req: ObservationCreateRequest, _admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    obs_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    cur.execute(
        """
        INSERT INTO groundwater_observations (
            id, source_agency, station_code, village_name, observation_date,
            pre_monsoon_wl_mbgl, post_monsoon_wl_mbgl, borewell_depth_m, yield_lpm,
            productive_label, latitude, longitude, verified_by_geologist, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            obs_id, req.source_agency, req.station_code, req.village_name, req.observation_date,
            req.pre_monsoon_wl_mbgl, req.post_monsoon_wl_mbgl, req.borewell_depth_m, req.yield_lpm,
            req.productive_label, req.latitude, req.longitude, 1 if req.verified_by_geologist else 0, now,
        ),
    )
    conn.commit()
    conn.close()
    return {"id": obs_id, "status": "saved"}


@router.get("/surveys")
def list_all_surveys(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT sb.*, c.full_name AS customer_name, u.mobile_number, p.property_name, p.village_name, p.latitude, p.longitude
        FROM survey_bookings sb
        JOIN customers c ON c.id = sb.customer_id
        JOIN users u ON u.id = c.user_id
        JOIN properties p ON p.id = sb.property_id
        ORDER BY sb.created_at DESC
        """
    )
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}


@router.patch("/surveys/{booking_id}")
def update_survey(booking_id: str, req: AdminSurveyUpdateRequest, _admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE survey_bookings SET booking_status = ?, assigned_geologist = ?, field_notes = ? WHERE id = ?",
        (req.booking_status, req.assigned_geologist, req.field_notes, booking_id),
    )
    if cur.rowcount == 0:
        conn.close()
        raise HTTPException(status_code=404, detail="Survey booking not found.")
    conn.commit()
    conn.close()
    return {"status": "updated"}


@router.get("/payments")
def list_payments(_admin: dict = Depends(require_admin)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT pay.*, c.full_name AS customer_name
        FROM payments pay
        JOIN customers c ON c.id = pay.customer_id
        ORDER BY pay.created_at DESC
        """
    )
    items = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": items}
