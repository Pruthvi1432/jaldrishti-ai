"""
HONEST GROUNDWATER SITE ASSESSMENT ENGINE
-----------------------------------------
Strict Rules:
1. NO fake groundwater values, NO fake GIS rasters, NO fabricated ML accuracy.
2. Reads real GIS layers (when uploaded/processed) and real GSDA/CGWB observations
   stored in `groundwater_observations`.
3. Clearly identifies missing datasets and lowers confidence accordingly.
4. Never guarantees water availability or borewell yield.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path
from typing import Any, Optional

from gis.data_manifest import PROCESSED_DIR, RAW_DIR, audit_raw_datasets
from app.config import BASE_DIR


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _sample_raster_at_latlon(tif_path: Path, lat: float, lon: float) -> Optional[float]:
    """Sample a real GeoTIFF raster at WGS84 (lat, lon) if rasterio and file exist."""
    if not tif_path.exists():
        return None
    try:
        import rasterio
        from rasterio.warp import transform as warp_transform

        with rasterio.open(tif_path) as src:
            xs, ys = warp_transform("EPSG:4326", src.crs, [lon], [lat])
            row, col = src.index(xs[0], ys[0])
            if 0 <= row < src.height and 0 <= col < src.width:
                val = float(src.read(1)[row, col])
                if src.nodata is not None and val == src.nodata:
                    return None
                return round(val, 3)
    except Exception:
        return None
    return None


def _extract_candidate_ves_points(lat: float, lon: float, boundary_geojson: Optional[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Generate candidate geophysical survey (VES / 2D ERT) test stations inside the
    customer's property boundary (or centered around the property pin if no polygon).
    """
    points: list[dict[str, Any]] = []
    if boundary_geojson and boundary_geojson.get("type") == "Polygon":
        ring = boundary_geojson["coordinates"][0]
        if len(ring) >= 3:
            cx = sum(p[0] for p in ring[:-1]) / max(1, len(ring) - 1)
            cy = sum(p[1] for p in ring[:-1]) / max(1, len(ring) - 1)
            points.append({"label": "VES-Center", "latitude": round(cy, 6), "longitude": round(cx, 6), "note": "Property centroid candidate for Schlumberger VES"})
            # Add up to 2 offset stations inside vertices toward centroid
            for idx, v in enumerate(ring[:2], start=1):
                mx = (cx + v[0]) / 2.0
                my = (cy + v[1]) / 2.0
                points.append({"label": f"VES-Corner-{idx}", "latitude": round(my, 6), "longitude": round(mx, 6), "note": "Secondary resistivity cross-check point"})
            return points

    # Fallback: pin + 2 orthogonal ~25m offsets for VES line orientation
    points.append({"label": "VES-Pin", "latitude": round(lat, 6), "longitude": round(lon, 6), "note": "Primary customer pin for VES sounding"})
    points.append({"label": "VES-North-25m", "latitude": round(lat + 0.00022, 6), "longitude": round(lon, 6), "note": "25 m North cross-check station"})
    points.append({"label": "VES-East-25m", "latitude": round(lat, 6), "longitude": round(lon + 0.00024, 6), "note": "25 m East cross-check station"})
    return points


def evaluate_property(conn: sqlite3.Connection, prop: dict[str, Any]) -> dict[str, Any]:
    lat = float(prop["latitude"])
    lon = float(prop["longitude"])
    boundary = json.loads(prop["boundary_geojson"]) if prop.get("boundary_geojson") else None

    audit = audit_raw_datasets()
    missing_names = [f"{m['name']} ({m['expected_path']})" for m in audit["missing_datasets"]]

    # 1. Sample real processed rasters if user has provided raw SRTM/Sentinel-2
    elevation_m = _sample_raster_at_latlon(RAW_DIR / "dem" / "bhoom_srtm_30m.tif", lat, lon)
    slope_deg = _sample_raster_at_latlon(PROCESSED_DIR / "bhoom_slope_deg_utm43n.tif", lat, lon)
    ndvi = _sample_raster_at_latlon(PROCESSED_DIR / "bhoom_ndvi.tif", lat, lon)

    # 2. Query real groundwater_observations from DB within 5 km
    cur = conn.cursor()
    cur.execute("SELECT * FROM groundwater_observations")
    obs_rows = cur.fetchall()
    nearby_obs = []
    for r in obs_rows:
        d_m = haversine_m(lat, lon, float(r["latitude"]), float(r["longitude"]))
        if d_m <= 5000.0:
            nearby_obs.append(
                {
                    "station_code": r["station_code"],
                    "source_agency": r["source_agency"],
                    "village_name": r["village_name"],
                    "distance_m": round(d_m, 1),
                    "pre_monsoon_wl_mbgl": r["pre_monsoon_wl_mbgl"],
                    "post_monsoon_wl_mbgl": r["post_monsoon_wl_mbgl"],
                    "yield_lpm": r["yield_lpm"],
                    "verified_by_geologist": bool(r["verified_by_geologist"]),
                }
            )
    nearby_obs.sort(key=lambda x: x["distance_m"])

    # 3. Check real ML model artifact
    model_path = BASE_DIR / "ml" / "artifacts" / "gw_rf_model.joblib"
    model_status_path = BASE_DIR / "ml" / "artifacts" / "model_status.json"
    ml_prob: Optional[float] = None
    model_version = "Not Trained (Missing Real Borewell Dataset)"
    if model_path.exists() and model_status_path.exists():
        ms = json.loads(model_status_path.read_text(encoding="utf-8"))
        if ms.get("trained"):
            model_version = f"RF-v1 (n={ms.get('n_verified_samples')}, AUC={ms.get('cv_roc_auc')})"

    # 4. Determine honest GIS score & classification ONLY from real available inputs
    gis_score: Optional[float] = None
    if slope_deg is not None or ndvi is not None or len(nearby_obs) > 0:
        # Partial real-data scoring when at least real terrain or real GSDA wells exist
        pts = 0.0
        w_sum = 0.0
        if slope_deg is not None:
            s_score = 90.0 if slope_deg <= 2 else 72.0 if slope_deg <= 5 else 50.0 if slope_deg <= 10 else 28.0
            pts += 0.45 * s_score
            w_sum += 0.45
        if ndvi is not None:
            n_score = 75.0 if ndvi >= 0.35 else 55.0 if ndvi >= 0.2 else 35.0
            pts += 0.20 * n_score
            w_sum += 0.20
        if nearby_obs:
            productive_cnt = sum(1 for o in nearby_obs if (o.get("yield_lpm") or 0) >= 30)
            o_score = 75.0 if productive_cnt > 0 else 45.0
            pts += 0.35 * o_score
            w_sum += 0.35
        gis_score = round(pts / w_sum, 2) if w_sum > 0 else None

    if gis_score is None:
        potential_class = "Insufficient Data (Desk Screening Only)"
        confidence_level = "Uncalibrated (Real GIS & Well Datasets Missing)"
    else:
        potential_class = "High" if gis_score >= 68 else "Moderate" if gis_score >= 46 else "Low"
        if len(missing_names) >= 4:
            confidence_level = "Low (Partial Real Data Only)"
        elif len(missing_names) >= 1:
            confidence_level = "Moderate (Some Layers Missing)"
        else:
            confidence_level = "Moderate-to-High (Calibrated Desk Assessment)"

    factors = {
        "aquifer_setting": "Deccan Trap Basalt (Bhoom, Dharashiv, Maharashtra)",
        "elevation_m_asl": elevation_m,
        "slope_degrees": slope_deg,
        "ndvi": ndvi,
        "nearby_real_observations_within_5km": len(nearby_obs),
        "nearest_observations": nearby_obs[:5],
        "existing_borewell_reported": bool(prop.get("existing_borewell_present")),
        "existing_borewell_depth_m": prop.get("existing_borewell_depth_m"),
        "existing_borewell_status": prop.get("existing_borewell_status"),
    }

    limitations = [
        "Google Earth, Sentinel-2, and optical satellites CANNOT directly detect underground water.",
        "Deccan Trap Basalt aquifers are highly heterogeneous; water occurs only in localized weathered, vesicular, and fractured zones.",
        "This output is a preliminary desk assessment and NEVER guarantees water availability or borewell yield.",
    ]
    if missing_names:
        limitations.append(
            f"{len(missing_names)} official GIS/groundwater dataset(s) are not yet loaded on the server; missing layers were NOT fabricated."
        )

    recommendations = [
        "Book an on-site hydrogeological inspection and Vertical Electrical Sounding (VES) or 2D ERT survey at the candidate coordinates before drilling.",
        "Inspect 3-5 neighboring borewells/dug wells within 200-300 m for actual total depth, water-bearing fracture depth, and summer sustainability.",
        "Comply with the Maharashtra Groundwater (Development and Management) Act, 2009: maintain >=15 m distance from septic/contamination sources, use a GSDA-registered rig, and register the constructed well.",
    ]
    if prop.get("existing_borewell_status") and "dry" in str(prop.get("existing_borewell_status")).lower():
        recommendations.insert(
            0,
            "An existing nearby borewell was reported dry/failed: avoid drilling near it without a 2D ERT profile to confirm whether conductive fracture zones exist elsewhere on the plot.",
        )

    return {
        "potential_class": potential_class,
        "gis_score": gis_score,
        "ml_probability": ml_prob,
        "confidence_level": confidence_level,
        "model_version": model_version,
        "factors": factors,
        "candidate_points": _extract_candidate_ves_points(lat, lon, boundary),
        "missing_datasets": missing_names,
        "limitations": limitations,
        "recommendations": recommendations,
    }
