from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.compose import ColumnTransformer
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from xgb_floorplan.dataset import discover_designs, load_training_frame, normalize_design_name
from xgb_floorplan.paths import AI_TCL_ROOT, MODELS_DIR


FEATURE_COLS = ["design_id", "target_util", "aspect_ratio", "effort"]
TARGET_COL = "objective_score"


def train_and_save(
    ai_tcl_root: Path | None = None,
    models_dir: Path | None = None,
) -> dict:
    models_dir = models_dir or MODELS_DIR
    models_dir.mkdir(parents=True, exist_ok=True)

    df = load_training_frame(ai_tcl_root)
    designs = discover_designs(ai_tcl_root)

    x = df[FEATURE_COLS]
    y = df[TARGET_COL]

    try:
        x_train, x_test, y_train, y_test = train_test_split(
            x, y, test_size=0.2, random_state=42, stratify=df["design_id"]
        )
    except ValueError:
        x_train, x_test, y_train, y_test = train_test_split(
            x, y, test_size=0.2, random_state=42
        )

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ["design_id", "effort"],
            ),
        ],
        remainder="passthrough",
    )

    model = xgb.XGBRegressor(
        n_estimators=300,
        max_depth=6,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        objective="reg:squarederror",
        random_state=42,
    )

    pipeline = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("model", model),
        ]
    )
    pipeline.fit(x_train, y_train)

    preds = pipeline.predict(x_test)
    metrics = {
        "rmse": float(np.sqrt(mean_squared_error(y_test, preds))),
        "r2": float(r2_score(y_test, preds)),
        "train_rows": int(len(x_train)),
        "test_rows": int(len(x_test)),
        "design_count": int(df["design_id"].nunique()),
    }

    joblib.dump(pipeline, models_dir / "xgb_objective_pipeline.joblib")

    registry = {
        "designs": designs,
        "design_ids": sorted(df["design_id"].unique().tolist()),
        "alias_to_design": {},
    }
    for d in designs:
        for alias in d["aliases"]:
            registry["alias_to_design"][alias] = d["design_id"]

    (models_dir / "design_registry.json").write_text(
        json.dumps(registry, indent=2),
        encoding="utf-8",
    )
    (models_dir / "training_metrics.json").write_text(
        json.dumps(metrics, indent=2),
        encoding="utf-8",
    )

    return metrics


def main() -> None:
    if not AI_TCL_ROOT.exists():
        raise SystemExit(f"AI_TCL folder not found: {AI_TCL_ROOT}")
    metrics = train_and_save()
    print("Training complete.")
    print(json.dumps(metrics, indent=2))
    print(f"Models saved to {MODELS_DIR}")


if __name__ == "__main__":
    main()
