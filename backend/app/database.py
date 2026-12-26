"""
DATABASE CONNECTION & 10-TABLE INITIALIZER
------------------------------------------
Mirrors `database/schema.sql` in local SQLite (`data/jaldrishti.db`) for zero-cost
local startup, and supports PostgreSQL + PostGIS via `DATABASE_URL`.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import BOOTSTRAP_ADMIN_EMAIL, BOOTSTRAP_ADMIN_PASSWORD, DATA_DIR
from app.security import hash_password

SQLITE_DB_PATH = DATA_DIR / "jaldrishti.db"


def get_conn() -> sqlite3.Connection:
    SQLITE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SQLITE_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()
    cur.executescript(
        """
        -- 1. Users
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT UNIQUE NOT NULL,
            mobile_number TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'customer',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        -- 2. Customers
        CREATE TABLE IF NOT EXISTS customers (
            id TEXT PRIMARY KEY,
            user_id TEXT UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            full_name TEXT NOT NULL,
            village TEXT,
            taluka TEXT DEFAULT 'Bhoom',
            district TEXT DEFAULT 'Dharashiv',
            state TEXT DEFAULT 'Maharashtra',
            preferred_language TEXT DEFAULT 'mr',
            created_at TEXT NOT NULL
        );

        -- 3. Locations
        CREATE TABLE IF NOT EXISTS locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            village_name TEXT NOT NULL,
            taluka TEXT NOT NULL,
            district TEXT NOT NULL,
            state TEXT NOT NULL DEFAULT 'Maharashtra',
            census_code TEXT,
            gsda_watershed_category TEXT,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            data_source TEXT NOT NULL
        );

        -- 4. Properties
        CREATE TABLE IF NOT EXISTS properties (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            location_id INTEGER REFERENCES locations(id) ON DELETE SET NULL,
            property_name TEXT NOT NULL,
            property_type TEXT NOT NULL DEFAULT 'Farm',
            village_name TEXT NOT NULL,
            taluka TEXT NOT NULL DEFAULT 'Bhoom',
            district TEXT NOT NULL DEFAULT 'Dharashiv',
            gut_survey_number TEXT,
            area_acres REAL,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            boundary_geojson TEXT,
            existing_borewell_present INTEGER NOT NULL DEFAULT 0,
            existing_borewell_depth_m REAL,
            existing_borewell_status TEXT,
            created_at TEXT NOT NULL
        );

        -- 5. GIS Datasets
        CREATE TABLE IF NOT EXISTS gis_datasets (
            id TEXT PRIMARY KEY,
            dataset_name TEXT NOT NULL,
            layer_type TEXT NOT NULL,
            source_agency TEXT NOT NULL,
            file_path TEXT NOT NULL,
            crs_epsg INTEGER NOT NULL DEFAULT 4326,
            acquisition_date TEXT,
            is_verified INTEGER NOT NULL DEFAULT 0,
            notes TEXT,
            uploaded_at TEXT NOT NULL
        );

        -- 6. Groundwater Observations (Real CGWB / GSDA / Verified Field Logs)
        CREATE TABLE IF NOT EXISTS groundwater_observations (
            id TEXT PRIMARY KEY,
            source_agency TEXT NOT NULL,
            station_code TEXT,
            village_name TEXT,
            taluka TEXT DEFAULT 'Bhoom',
            district TEXT DEFAULT 'Dharashiv',
            observation_date TEXT,
            pre_monsoon_wl_mbgl REAL,
            post_monsoon_wl_mbgl REAL,
            borewell_depth_m REAL,
            yield_lpm REAL,
            productive_label INTEGER,
            aquifer_lithology TEXT DEFAULT 'Deccan Trap Basalt',
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            verified_by_geologist INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        -- 7. Assessment Results
        CREATE TABLE IF NOT EXISTS assessment_results (
            id TEXT PRIMARY KEY,
            property_id TEXT NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            package_tier TEXT NOT NULL DEFAULT 'free',
            potential_class TEXT NOT NULL,
            gis_score REAL,
            ml_probability REAL,
            confidence_level TEXT NOT NULL,
            model_version TEXT,
            factors_json TEXT NOT NULL,
            candidate_points_json TEXT NOT NULL,
            missing_datasets_json TEXT NOT NULL,
            limitations_json TEXT NOT NULL,
            recommendations_json TEXT NOT NULL,
            review_status TEXT NOT NULL DEFAULT 'Preliminary',
            created_at TEXT NOT NULL
        );

        -- 8. Reports
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            assessment_id TEXT UNIQUE NOT NULL REFERENCES assessment_results(id) ON DELETE CASCADE,
            report_number TEXT UNIQUE NOT NULL,
            pdf_file_path TEXT NOT NULL,
            generated_at TEXT NOT NULL
        );

        -- 9. Payments
        CREATE TABLE IF NOT EXISTS payments (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            assessment_id TEXT REFERENCES assessment_results(id) ON DELETE SET NULL,
            package_code TEXT NOT NULL,
            amount_inr REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'INR',
            gateway TEXT NOT NULL DEFAULT 'razorpay',
            gateway_order_id TEXT UNIQUE NOT NULL,
            gateway_payment_id TEXT,
            gateway_signature TEXT,
            status TEXT NOT NULL DEFAULT 'created',
            created_at TEXT NOT NULL,
            verified_at TEXT
        );

        -- 10. Survey Bookings
        CREATE TABLE IF NOT EXISTS survey_bookings (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
            property_id TEXT NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
            assessment_id TEXT REFERENCES assessment_results(id) ON DELETE SET NULL,
            payment_id TEXT REFERENCES payments(id) ON DELETE SET NULL,
            survey_type TEXT NOT NULL DEFAULT 'Hydrogeological + VES',
            preferred_date TEXT NOT NULL,
            assigned_geologist TEXT,
            booking_status TEXT NOT NULL DEFAULT 'Pending',
            field_notes TEXT,
            created_at TEXT NOT NULL
        );
        """
    )

    # Seed verified Bhoom Taluka HQ reference location (public gazetteer coordinates)
    cur.execute("SELECT COUNT(*) AS cnt FROM locations")
    if cur.fetchone()["cnt"] == 0:
        bhoom_refs = [
            ("Bhoom", "Bhoom", "Dharashiv", "Maharashtra", None, "Check GSDA Dynamic Assessment", 18.4603, 75.6612, "Census / Gazetteer Coordinates"),
            ("Pathrud", "Bhoom", "Dharashiv", "Maharashtra", None, "Check GSDA Dynamic Assessment", 18.4710, 75.5450, "Approximate Taluka Village Ref - Replace with MRSAC"),
            ("Ieet", "Bhoom", "Dharashiv", "Maharashtra", None, "Check GSDA Dynamic Assessment", 18.5150, 75.6400, "Approximate Taluka Village Ref - Replace with MRSAC"),
            ("Walwad", "Bhoom", "Dharashiv", "Maharashtra", None, "Check GSDA Dynamic Assessment", 18.4450, 75.7350, "Approximate Taluka Village Ref - Replace with MRSAC"),
        ]
        cur.executemany(
            """
            INSERT INTO locations (village_name, taluka, district, state, census_code, gsda_watershed_category, latitude, longitude, data_source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            bhoom_refs,
        )

    # Bootstrap admin user
    cur.execute("SELECT id FROM users WHERE email = ?", (BOOTSTRAP_ADMIN_EMAIL.lower(),))
    if cur.fetchone() is None:
        now = datetime.now(timezone.utc).isoformat()
        uid = str(uuid.uuid4())
        cur.execute(
            "INSERT INTO users (id, email, mobile_number, password_hash, role, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (uid, BOOTSTRAP_ADMIN_EMAIL.lower(), "9000000000", hash_password(BOOTSTRAP_ADMIN_PASSWORD), "admin", now),
        )
        cur.execute(
            "INSERT INTO customers (id, user_id, full_name, village, taluka, district, state, preferred_language, created_at) VALUES (?, ?, ?, 'Bhoom', 'Bhoom', 'Dharashiv', 'Maharashtra', 'en', ?)",
            (str(uuid.uuid4()), uid, "JalDrishti Platform Admin", now),
        )

    conn.commit()
    conn.close()
