"""
INTEGRATION & SECURITY TEST SUITE FOR JALDRISHTI AI BACKEND
Run with:
    pytest tests/test_backend.py -v
"""

from __future__ import annotations

import hashlib
import hmac
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "backend"))
sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient
from app.config import BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD, RAZORPAY_KEY_SECRET
from app.main import app

client = TestClient(app)


def test_health_and_honest_missing_data_reporting() -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["platform"] == "JalDrishti AI"
    assert "gis_datasets_missing" in body


def test_full_customer_flow_property_assessment_pdf_payment_survey() -> None:
    # 1. Register customer
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Suresh Patil",
            "email": "suresh.bhoom@example.com",
            "mobile_number": "9823012345",
            "password": "StrongPassword@123",
            "village": "Bhoom",
        },
    )
    assert reg.status_code in (200, 400)
    if reg.status_code == 200:
        token = reg.json()["access_token"]
    else:
        login = client.post(
            "/api/v1/auth/login",
            json={"email_or_mobile": "suresh.bhoom@example.com", "password": "StrongPassword@123"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

    headers = {"Authorization": f"Bearer {token}"}

    # 2. Verify customer is blocked from Admin endpoint (RBAC)
    rbac = client.get("/api/v1/admin/stats", headers=headers)
    assert rbac.status_code == 403

    # 3. Search Bhoom location
    loc = client.get("/api/v1/properties/locations/search?q=Bhoom")
    assert loc.status_code == 200
    assert len(loc.json()["items"]) >= 1

    # 4. Create property with polygon boundary
    prop = client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "property_name": "Patil Farm Gut 142",
            "property_type": "Farm",
            "village_name": "Bhoom",
            "gut_survey_number": "142",
            "area_acres": 3.5,
            "latitude": 18.4603,
            "longitude": 75.6612,
            "boundary_geojson": {
                "type": "Polygon",
                "coordinates": [[[75.660, 18.459], [75.662, 18.459], [75.662, 18.461], [75.660, 18.461], [75.660, 18.459]]],
            },
            "existing_borewell_present": True,
            "existing_borewell_depth_m": 85.0,
            "existing_borewell_status": "Seasonal",
        },
    )
    assert prop.status_code == 200
    prop_id = prop.json()["id"]

    # 5. Run free assessment & verify honest limitations + PDF generation
    assess = client.post(
        "/api/v1/assessments",
        headers=headers,
        json={"property_id": prop_id, "package_tier": "free"},
    )
    assert assess.status_code == 200
    a_body = assess.json()
    assert len(a_body["result"]["candidate_points"]) >= 1
    assert len(a_body["result"]["limitations"]) >= 1

    pdf_res = client.get(f"/api/v1/reports/{a_body['report_id']}/download", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    # 6. Razorpay payment order + HMAC-SHA256 verification
    order = client.post(
        "/api/v1/payments/orders",
        headers=headers,
        json={"package_code": "standard_desk", "assessment_id": a_body["assessment_id"]},
    )
    assert order.status_code == 200
    order_id = order.json()["gateway_order_id"]
    payment_id = "pay_test_999888"

    # Tampered signature must fail
    bad_ver = client.post(
        "/api/v1/payments/verify",
        headers=headers,
        json={"gateway_order_id": order_id, "gateway_payment_id": payment_id, "gateway_signature": "tampered"},
    )
    assert bad_ver.status_code == 400

    # Valid signature must succeed
    valid_sig = hmac.new(
        RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    good_ver = client.post(
        "/api/v1/payments/verify",
        headers=headers,
        json={"gateway_order_id": order_id, "gateway_payment_id": payment_id, "gateway_signature": valid_sig},
    )
    assert good_ver.status_code == 200
    assert good_ver.json()["status"] == "verified"

    # 7. Book field survey
    bk = client.post(
        "/api/v1/surveys",
        headers=headers,
        json={
            "property_id": prop_id,
            "assessment_id": a_body["assessment_id"],
            "survey_type": "Hydrogeological + VES",
            "preferred_date": "2027-01-15",
            "field_notes": "Near south boundary",
        },
    )
    assert bk.status_code == 200
    assert bk.json()["booking_status"] == "Pending"


def test_admin_login_and_stats() -> None:
    login = client.post(
        "/api/v1/auth/login",
        json={"email_or_mobile": BOOTSTRAP_ADMIN_EMAIL, "password": BOOTSTRAP_ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    admin_token = login.json()["access_token"]
    stats = client.get("/api/v1/admin/stats", headers={"Authorization": f"Bearer {admin_token}"})
    assert stats.status_code == 200
    assert "total_customers" in stats.json()
