"""
REAL GIS DATASET MANIFEST & MISSING DATA AUDITOR
------------------------------------------------
Strict Rule: NEVER fabricate groundwater or satellite data.
Checks `data/raw/` for real official downloads and reports exact missing files,
download sources, and required formats.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"

REQUIRED_DATASETS = [
    {
        "key": "srtm_dem",
        "name": "SRTM / ASTER 30m Digital Elevation Model",
        "expected_path": "data/raw/dem/bhoom_srtm_30m.tif",
        "source": "USGS EarthExplorer (earthexplorer.usgs.gov) or OpenTopography (opentopography.org)",
        "required_for": "Elevation, Slope, Topographic Wetness Index, Watershed Drainage",
    },
    {
        "key": "sentinel2_ndvi",
        "name": "Sentinel-2 L2A Bands (B4 Red, B8 NIR)",
        "expected_path": "data/raw/sentinel2/bhoom_s2_b4.tif & bhoom_s2_b8.tif",
        "source": "Copernicus Data Space Ecosystem (dataspace.copernicus.eu)",
        "required_for": "NDVI Vegetation Vigor & Land Use / Land Cover (LULC)",
    },
    {
        "key": "gsi_lineaments",
        "name": "Geological Lineaments & Structures",
        "expected_path": "data/raw/geology/bhoom_lineaments.geojson",
        "source": "GSI Bhukosh (bhukosh.gsi.gov.in) / ISRO Bhuvan-Bhujal",
        "required_for": "Hard-rock fracture & lineament intersection proximity",
    },
    {
        "key": "geomorphology",
        "name": "Hydrogeomorphology & Lithology",
        "expected_path": "data/raw/geology/bhoom_geomorphology.geojson",
        "source": "GSI Bhukosh / ISRO Bhuvan-Bhujal 1:50,000 maps",
        "required_for": "Pediment, Valley Fill, Dissected Plateau classification",
    },
    {
        "key": "village_boundaries",
        "name": "Bhoom Taluka Village Boundaries",
        "expected_path": "data/raw/admin/bhoom_villages.geojson",
        "source": "MRSAC (mrsac.gov.in) / NWIC (`vb_soi_mh_shp.zip`)",
        "required_for": "Official village & watershed boundary lookup",
    },
    {
        "key": "gsda_wells",
        "name": "Real GSDA / CGWB Groundwater Observation & Borewell Logs",
        "expected_path": "data/raw/wells/gsda_cgwb_bhoom_wells.csv",
        "source": "Maharashtra GSDA (gsda.maharashtra.gov.in), NWIC (nwdp.nwic.gov.in), India-WRIS (indiawris.gov.in)",
        "required_for": "Ground-truth water levels, ML training labels, and model validation",
    },
]


def audit_raw_datasets() -> dict[str, Any]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    present = []
    missing = []

    for item in REQUIRED_DATASETS:
        if item["key"] == "sentinel2_ndvi":
            b4 = RAW_DIR / "sentinel2" / "bhoom_s2_b4.tif"
            b8 = RAW_DIR / "sentinel2" / "bhoom_s2_b8.tif"
            exists = b4.exists() and b8.exists()
        else:
            exists = (ROOT_DIR / item["expected_path"]).exists()

        entry = {**item, "available": exists}
        if exists:
            present.append(entry)
        else:
            missing.append(entry)

    return {
        "study_area": "Bhoom Taluka, Dharashiv District, Maharashtra",
        "total_required": len(REQUIRED_DATASETS),
        "available_count": len(present),
        "missing_count": len(missing),
        "available_datasets": present,
        "missing_datasets": missing,
        "ready_for_calibrated_prediction": len(missing) == 0,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(audit_raw_datasets(), indent=2))
