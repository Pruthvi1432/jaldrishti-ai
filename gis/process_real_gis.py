"""
REAL GIS PROCESSING PIPELINE (GDAL / RASTERIO / GEOPANDAS)
----------------------------------------------------------
Processes real downloaded spatial layers into EPSG:32643 (UTM Zone 43N - Maharashtra)
and extracts terrain/hydrogeological rasters & vectors.
Does NOT fabricate any synthetic data if raw files are absent.
"""

from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from gis.data_manifest import PROCESSED_DIR, RAW_DIR, audit_raw_datasets


def compute_slope_from_dem(dem_path: Path, out_slope_path: Path) -> None:
    import rasterio
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    dst_crs = "EPSG:32643"
    with rasterio.open(dem_path) as src:
        transform, width, height = calculate_default_transform(
            src.crs, dst_crs, src.width, src.height, *src.bounds
        )
        dem_utm = np.empty((height, width), dtype=np.float32)
        reproject(
            source=rasterio.band(src, 1),
            destination=dem_utm,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=transform,
            dst_crs=dst_crs,
            resampling=Resampling.bilinear,
        )

        # Cell spacing in meters from UTM transform
        px_x = abs(transform.a)
        px_y = abs(transform.e)
        dy, dx = np.gradient(dem_utm, px_y, px_x)
        slope_deg = np.degrees(np.arctan(np.hypot(dx, dy))).astype(np.float32)

        profile = src.profile.copy()
        profile.update(
            crs=dst_crs,
            transform=transform,
            width=width,
            height=height,
            dtype="float32",
            count=1,
            nodata=-9999.0,
        )
        with rasterio.open(out_slope_path, "w", **profile) as dst:
            dst.write(slope_deg, 1)


def compute_ndvi(b4_path: Path, b8_path: Path, out_ndvi_path: Path) -> None:
    import rasterio

    with rasterio.open(b4_path) as red_src, rasterio.open(b8_path) as nir_src:
        red = red_src.read(1).astype(np.float32)
        nir = nir_src.read(1).astype(np.float32)
        denom = nir + red
        ndvi = np.where(denom == 0, 0.0, (nir - red) / denom).astype(np.float32)
        profile = red_src.profile.copy()
        profile.update(dtype="float32", count=1, nodata=-9999.0)
        with rasterio.open(out_ndvi_path, "w", **profile) as dst:
            dst.write(ndvi, 1)


def process_available_layers() -> dict:
    audit = audit_raw_datasets()
    outputs = []
    skipped = []

    dem_path = RAW_DIR / "dem" / "bhoom_srtm_30m.tif"
    if dem_path.exists():
        slope_out = PROCESSED_DIR / "bhoom_slope_deg_utm43n.tif"
        compute_slope_from_dem(dem_path, slope_out)
        outputs.append(str(slope_out))
    else:
        skipped.append("SRTM DEM missing at data/raw/dem/bhoom_srtm_30m.tif")

    b4 = RAW_DIR / "sentinel2" / "bhoom_s2_b4.tif"
    b8 = RAW_DIR / "sentinel2" / "bhoom_s2_b8.tif"
    if b4.exists() and b8.exists():
        ndvi_out = PROCESSED_DIR / "bhoom_ndvi.tif"
        compute_ndvi(b4, b8, ndvi_out)
        outputs.append(str(ndvi_out))
    else:
        skipped.append("Sentinel-2 B4/B8 missing at data/raw/sentinel2/")

    report = {
        "processed_outputs": outputs,
        "skipped_due_to_missing_raw_data": skipped,
        "audit_summary": audit,
    }
    (PROCESSED_DIR / "gis_processing_status.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(process_available_layers(), indent=2))
