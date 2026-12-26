# JalDrishti AI – Groundwater Intelligence & Borewell Site Assessment Platform

**Founder & Developer:** Pruthviraj Ramesh Ware  
**Study Area:** Bhoom, Dharashiv (formerly Osmanabad), Maharashtra, India (`18.4603° N, 75.6612° E`)  
**Aquifer Setting:** Deccan Trap Basalt (Weathered, Vesicular & Fractured Zones)

## Scientific Integrity Policy
- **Satellites and Google Earth Pro CANNOT directly detect underground water.**
- JalDrishti AI performs multi-source hydrogeological, topographic, structural (lineament), and hydrological desk screening.
- **No Fake Data & No Fake Accuracy:** This repository contains **zero fabricated groundwater records**. If real datasets (SRTM DEM, Sentinel-2, GSI Bhukosh lineaments, GSDA/CGWB observation wells) have not yet been placed in `data/raw/`, the backend and GIS/ML pipelines explicitly report which datasets are missing and lower assessment confidence accordingly.
- **Mandatory Field Validation:** All digital outputs are preliminary assessments only and recommend on-site hydrogeological inspection + Vertical Electrical Sounding (VES) or 2D Electrical Resistivity Tomography (ERT) prior to drilling.

## Project Structure
- `database/schema.sql` — Complete 10-table PostgreSQL + PostGIS schema
- `backend/` — Python FastAPI REST API (Auth, Properties, Assessments, Reports, Razorpay Payments, Survey Bookings, Admin)
- `gis/` — Real-data manifest checker and Rasterio/GDAL/GeoPandas processor
- `ml/` — Scikit-learn Random Forest trainer (requires real verified borewell logs)
- `admin-web/` — Web-based Admin Dashboard
- `android/` — Complete Android Studio project (Kotlin, Material Design 3, OSMDroid, Retrofit)
- `tests/` — Pytest integration & security tests
- `docs/` — Phases 1–12 implementation, signed APK/AAB, Play Store, and Business Roadmap

## Quick Start (Backend + Admin Web)
1. Copy `.env.example` to `.env` and configure secrets (and `DATABASE_URL` when using PostgreSQL + PostGIS; defaults to local SQLite `data/jaldrishti.db` for low-budget local testing).
2. Install Python dependencies:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Run FastAPI:
   ```powershell
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
4. Open API docs at `http://127.0.0.1:8000/docs` and Admin Dashboard at `http://127.0.0.1:8000/admin`.
5. Run tests: `pytest ../tests/test_backend.py`

## Quick Start (Android App)
1. Open `android/` in **Android Studio (Ladybug / Jellyfish or newer)**.
2. Sync Gradle (requires internet on first build to download AndroidX, Material 3, OSMDroid, Retrofit).
3. Update `BASE_URL` in `android/app/build.gradle.kts` (`http://10.0.2.2:8000/` for Android Emulator, or your PC's LAN IP / HTTPS domain for a physical phone).
4. Click **Run** or **Build -> Generate Signed Bundle / APK**.
