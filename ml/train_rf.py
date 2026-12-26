"""
MACHINE LEARNING MODEL TRAINER (SCIKIT-LEARN RANDOM FOREST)
-----------------------------------------------------------
Strict Scientific Rule:
- NEVER trains on synthetic/fake groundwater labels.
- NEVER emits fabricated accuracy metrics.
- Requires real verified borewell logs (`data/raw/wells/gsda_cgwb_bhoom_wells.csv`)
  with at least 50 labeled rows (`productive_label` in {0, 1}) and `verified_real=true`.
"""

from __future__ import annotations

import json
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parent.parent
WELLS_CSV = ROOT_DIR / "data" / "raw" / "wells" / "gsda_cgwb_bhoom_wells.csv"
ARTIFACTS_DIR = ROOT_DIR / "ml" / "artifacts"

REQUIRED_COLUMNS = [
    "elevation_m",
    "slope_deg",
    "dist_to_lineament_m",
    "dist_to_drainage_m",
    "drainage_density_km_km2",
    "ndvi",
    "geomorphology_score",
    "pre_monsoon_wl_mbgl",
    "annual_rainfall_mm",
    "productive_label",
    "verified_real",
]

FEATURE_COLUMNS = REQUIRED_COLUMNS[:-2]


def train_real_model() -> dict:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    if not WELLS_CSV.exists():
        status = {
            "trained": False,
            "reason": "MISSING_REAL_GROUNDWATER_DATA",
            "expected_file": str(WELLS_CSV),
            "required_columns": REQUIRED_COLUMNS,
            "message": (
                "No real GSDA/CGWB/field borewell training CSV found. "
                "Per strict scientific rules, synthetic training data is not generated and no accuracy is claimed."
            ),
        }
        (ARTIFACTS_DIR / "model_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        return status

    df = pd.read_csv(WELLS_CSV)
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns in {WELLS_CSV}: {missing_cols}")

    real_df = df[df["verified_real"].astype(str).str.lower().isin(["true", "1", "yes"])].dropna(subset=REQUIRED_COLUMNS)
    if len(real_df) < 50:
        status = {
            "trained": False,
            "reason": "INSUFFICIENT_VERIFIED_RECORDS",
            "verified_rows_found": int(len(real_df)),
            "minimum_required": 50,
            "message": "At least 50 real, field-verified borewell records are required before training Random Forest.",
        }
        (ARTIFACTS_DIR / "model_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
        return status

    X = real_df[FEATURE_COLUMNS]
    y = real_df["productive_label"].astype(int)

    if y.nunique() < 2:
        raise ValueError("Training data must contain both productive (1) and low/dry (0) borewell classes.")

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "rf",
                RandomForestClassifier(
                    n_estimators=250,
                    max_depth=8,
                    min_samples_leaf=3,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_probs = cross_val_predict(pipeline, X, y, cv=cv, method="predict_proba")[:, 1]
    oof_preds = (oof_probs >= 0.5).astype(int)

    pipeline.fit(X, y)
    rf = pipeline.named_steps["rf"]

    joblib.dump({"pipeline": pipeline, "features": FEATURE_COLUMNS}, ARTIFACTS_DIR / "gw_rf_model.joblib")

    status = {
        "trained": True,
        "model_type": "RandomForestClassifier (Scikit-learn)",
        "n_verified_samples": int(len(real_df)),
        "cv_folds": 5,
        "cv_accuracy": round(float(accuracy_score(y, oof_preds)), 4),
        "cv_f1": round(float(f1_score(y, oof_preds)), 4),
        "cv_roc_auc": round(float(roc_auc_score(y, oof_probs)), 4),
        "confusion_matrix": confusion_matrix(y, oof_preds).tolist(),
        "feature_importances": {
            f: round(float(imp), 4)
            for f, imp in sorted(zip(FEATURE_COLUMNS, rf.feature_importances_), key=lambda x: -x[1])
        },
    }
    (ARTIFACTS_DIR / "model_status.json").write_text(json.dumps(status, indent=2), encoding="utf-8")
    return status


if __name__ == "__main__":
    print(json.dumps(train_real_model(), indent=2))
