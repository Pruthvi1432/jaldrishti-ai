# JalDrishti AI – Complete Architecture & Phases 1–12 Engineering Guide

## 1. System Architecture
```text
+--------------------------+       HTTPS / REST JSON        +-------------------------------+
|  Android App (Kotlin)    | <----------------------------> |  Python FastAPI Backend       |
|  Material 3 + OSMDroid   |                                |  JWT + RBAC + Razorpay Verify |
+--------------------------+                                +---------------+---------------+
                                                                            |
+--------------------------+       HTTPS / REST JSON                        |
|  Admin Web Dashboard     | <----------------------------------------------+
|  HTML / CSS / JS         |                                                |
+--------------------------+                                                v
                                                            +-------------------------------+
                                                            | PostgreSQL + PostGIS (10 tbls)|
                                                            | (or SQLite local prototype)   |
                                                            +---------------+---------------+
                                                                            |
                                                            +---------------+---------------+
                                                            | GIS (Rasterio/GDAL/QGIS)      |
                                                            | ML (Scikit-learn RandomForest)|
                                                            +-------------------------------+
```

---

## 2. Phase-by-Phase Execution Checklist

### Phase 1–2: Environment Setup
- **Backend:** Python 3.11+, PostgreSQL 16 + PostGIS (`docker compose up -d` via `docker-compose.yml`), QGIS LTR.
- **Android:** Install **Android Studio**, SDK Platform 35, Android SDK Build-Tools 35, and an Android Emulator (Pixel API 34/35) or physical Android device with USB Debugging.

### Phase 3–4: Database & Backend APIs
- Production schema: `database/schema.sql` (10 tables: `users`, `customers`, `locations`, `properties`, `gis_datasets`, `groundwater_observations`, `assessment_results`, `reports`, `payments`, `survey_bookings`).
- Local quick-start: `uvicorn app.main:app --reload --host 0.0.0.0 --port 8000` inside `backend/`.
- OpenAPI Swagger interactive documentation is auto-generated at `http://127.0.0.1:8000/docs`.

### Phase 5–6: Real GIS Datasets & ML Model (No Fake Data)
1. Download real files for Bhoom, Dharashiv (`18.4603° N, 75.6612° E`) and place them in `data/raw/`:
   - SRTM 30m DEM -> `data/raw/dem/bhoom_srtm_30m.tif` (USGS EarthExplorer / OpenTopography)
   - Sentinel-2 B4 & B8 -> `data/raw/sentinel2/bhoom_s2_b4.tif` & `bhoom_s2_b8.tif` (Copernicus Data Space)
   - GSI Bhukosh Lineaments & Geomorphology -> `data/raw/geology/`
   - Real GSDA / CGWB / field borewell logs -> `data/raw/wells/gsda_cgwb_bhoom_wells.csv` (must include `verified_real=true` and >=50 labeled productive/dry rows).
2. Run:
   ```powershell
   python -m gis.data_manifest
   python -m gis.process_real_gis
   python -m ml.train_rf
   ```

### Phase 7–9: Android Studio & Admin Dashboard
1. Open `android/` in Android Studio and wait for Gradle sync.
2. In `android/app/build.gradle.kts`:
   - Keep `http://10.0.2.2:8000/` when testing on Android Emulator.
   - Change `BASE_URL` to `https://api.yourdomain.in/` before building a production release.
3. Click **Run** to install on Emulator or USB-connected Android phone.
4. Open `http://127.0.0.1:8000/admin` in browser to manage customers, assessments, datasets, GSDA well logs, payments, and field survey bookings.

### Phase 10: Testing & Field Validation
- Run automated backend tests:
  ```powershell
  pytest tests/test_backend.py -v
  ```
- Field validation protocol: On your first 20–30 real customer assessments in Bhoom, record VES apparent resistivity curves, actual drilling depths, strike depths, and pump-test yields into `groundwater_observations` via `/admin` to calibrate the ML model.

---

## 3. Phase 11: Generate Signed Android APK & AAB

### Step A: Create Release Keystore (Keep Safe & Backed Up!)
Run in Android Studio Terminal (or `keytool` from JDK 17):
```powershell
keytool -genkey -v -keystore jaldrishti-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias jaldrishti_key
```
*(Never commit `.jks` or passwords into Git!)*

### Step B: Build in Android Studio
1. Update `BASE_URL` in `android/app/build.gradle.kts` to your live HTTPS API domain (e.g., `https://api.jaldrishtiai.in/`).
2. Menu: **Build -> Generate Signed App Bundle / APK...**
   - Choose **APK** to distribute directly for field testing / sideloading (`app-release.apk`).
   - Choose **Android App Bundle (AAB)** for Google Play Store upload (`app-release.aab`).
3. Select `jaldrishti-release.jks`, enter alias `jaldrishti_key` and passwords, choose **release** build variant, and click **Create**.

### Step C: Command-Line Gradle Equivalent
```powershell
cd android
.\gradlew assembleRelease   # Builds APK -> app/build/outputs/apk/release/app-release.apk
.\gradlew bundleRelease     # Builds AAB -> app/build/outputs/bundle/release/app-release.aab
```

---

## 4. Phase 12: Google Play Store Publishing Checklist
1. **Google Play Console Account:** Register ($25 one-time fee), complete D-U-N-S / identity verification for organization or individual.
2. **Play App Signing:** Opt into Google Play App Signing when uploading your `.aab`.
3. **Store Listing Assets:**
   - App icon (512x512 PNG), Feature graphic (1024x500 PNG), 4+ phone screenshots (Map, Assessment Report, PDF preview, Survey Booking).
   - **Honest Description:** Explicitly state that JalDrishti AI provides *preliminary GIS & hydrogeological desk assessments* and *does not guarantee borewell water or replace geophysical field testing*.
4. **Data Safety & Permissions:**
   - Declare collection of Name, Email, Mobile Number, Approximate/Precise Location (for property pin & GPS), and Payment metadata (via Razorpay).
   - Publish a clear **Privacy Policy URL** and account-deletion request URL (mandatory on Play Store).
5. **Closed Testing (12/20 Testers Rule for new personal accounts):** Run a 14-day closed test track with beta farmers/hydrogeologists in Bhoom before requesting production access.

---

## 5. Production Backend Deployment (Low-Budget Cloud)
- Rent a 2 vCPU / 4 GB RAM VPS in Mumbai (`ap-south-1` / DigitalOcean Bengaluru / Hetzner / AWS Lightsail ~₹600–₹1,200/month).
- Point domain `api.jaldrishtiai.in` -> VPS IP, run Nginx + Certbot (free HTTPS SSL) in front of `docker compose up -d`.
- Set strong `SECRET_KEY` and live `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` in `.env`.
