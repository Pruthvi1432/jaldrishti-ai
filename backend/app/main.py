from __future__ import annotations

import sys
from pathlib import Path

# Ensure repo root is importable for `gis` and `ml` packages when running from `backend/`
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import ADMIN_WEB_DIR
from app.database import init_db
from app.routers import admin, assessments, auth, payments, properties, reports, surveys
from gis.data_manifest import audit_raw_datasets

init_db()

app = FastAPI(
    title="JalDrishti AI – Groundwater Intelligence & Borewell Assessment API",
    version="1.0.0",
    description=(
        "REST API powering the JalDrishti AI Android app and Admin Dashboard for Bhoom, "
        "Dharashiv, Maharashtra. Evaluates multi-source geological/GIS factors without fabricating "
        "unverified subsurface detections."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(properties.router)
app.include_router(assessments.router)
app.include_router(reports.router)
app.include_router(payments.router)
app.include_router(surveys.router)
app.include_router(admin.router)


@app.get("/api/v1/health")
def health_check() -> dict:
    audit = audit_raw_datasets()
    return {
        "status": "ok",
        "platform": "JalDrishti AI",
        "study_area": "Bhoom, Dharashiv, Maharashtra",
        "gis_datasets_available": audit["available_count"],
        "gis_datasets_missing": audit["missing_count"],
    }


if ADMIN_WEB_DIR.exists():
    app.mount("/admin-static", StaticFiles(directory=str(ADMIN_WEB_DIR)), name="admin-static")

    @app.get("/admin")
    def admin_dashboard_index() -> FileResponse:
        return FileResponse(str(ADMIN_WEB_DIR / "index.html"))
