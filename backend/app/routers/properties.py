from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import get_conn
from app.schemas import PropertyCreateRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/v1/properties", tags=["Properties & Locations"])


@router.get("/locations/search")
def search_locations(q: str = Query(default="", max_length=80)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    if q.strip():
        like = f"%{q.strip()}%"
        cur.execute(
            "SELECT * FROM locations WHERE village_name LIKE ? OR taluka LIKE ? OR district LIKE ? LIMIT 25",
            (like, like, like),
        )
    else:
        cur.execute("SELECT * FROM locations LIMIT 25")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": rows}


@router.post("")
def create_property(req: PropertyCreateRequest, user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    prop_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    cur.execute(
        """
        INSERT INTO properties (
            id, customer_id, property_name, property_type, village_name, taluka, district,
            gut_survey_number, area_acres, latitude, longitude, boundary_geojson,
            existing_borewell_present, existing_borewell_depth_m, existing_borewell_status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            prop_id,
            user["cid"],
            req.property_name.strip(),
            req.property_type,
            req.village_name.strip(),
            req.taluka.strip(),
            req.district.strip(),
            req.gut_survey_number,
            req.area_acres,
            req.latitude,
            req.longitude,
            json.dumps(req.boundary_geojson) if req.boundary_geojson else None,
            1 if req.existing_borewell_present else 0,
            req.existing_borewell_depth_m,
            req.existing_borewell_status,
            now,
        ),
    )
    conn.commit()
    cur.execute("SELECT * FROM properties WHERE id = ?", (prop_id,))
    prop = dict(cur.fetchone())
    conn.close()
    return prop


@router.get("")
def list_my_properties(user: dict = Depends(get_current_user)) -> dict:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM properties WHERE customer_id = ? ORDER BY created_at DESC", (user["cid"],))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {"items": rows}
