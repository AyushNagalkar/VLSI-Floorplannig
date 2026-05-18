from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from xgb_floorplan.dataset import normalize_design_name
from xgb_floorplan.paths import MODELS_DIR

FEATURE_COLS = ["design_id", "target_util", "aspect_ratio", "effort"]


class XGBFloorplanPredictor:
    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or MODELS_DIR
        self._pipeline = None
        self._registry: dict | None = None

    def is_ready(self) -> bool:
        return (self.models_dir / "xgb_objective_pipeline.joblib").exists()

    def load(self) -> None:
        pipeline_path = self.models_dir / "xgb_objective_pipeline.joblib"
        registry_path = self.models_dir / "design_registry.json"
        if not pipeline_path.exists():
            raise FileNotFoundError(
                f"XGBoost model not found at {pipeline_path}. Run: python train.py"
            )
        self._pipeline = joblib.load(pipeline_path)
        self._registry = json.loads(registry_path.read_text(encoding="utf-8"))

    @property
    def registry(self) -> dict:
        if self._registry is None:
            self.load()
        return self._registry  # type: ignore[return-value]

    @property
    def pipeline(self):
        if self._pipeline is None:
            self.load()
        return self._pipeline

    def match_design(self, top_module: str | None, verilog_text: str | None = None) -> str | None:
        alias_map: dict[str, str] = self.registry.get("alias_to_design", {})
        candidates: list[str] = []

        if top_module:
            candidates.append(normalize_design_name(top_module))

        if verilog_text:
            for match in __import__("re").finditer(
                r"^\s*module\s+(\w+)", verilog_text, __import__("re").MULTILINE
            ):
                candidates.append(normalize_design_name(match.group(1)))

        for name in candidates:
            if name in alias_map:
                return alias_map[name]

        for design_id in self.registry.get("design_ids", []):
            if design_id in candidates:
                return design_id

        return None

    def _design_entry(self, design_id: str) -> dict | None:
        for entry in self.registry.get("designs", []):
            if entry["design_id"] == design_id:
                return entry
        return None

    def candidate_grid_for_design(self, design_id: str) -> pd.DataFrame:
        entry = self._design_entry(design_id)
        if not entry:
            raise ValueError(f"Unknown design_id: {design_id}")

        df = pd.read_csv(entry["csv_path"])
        subset = df[["target_util", "aspect_ratio", "effort"]].drop_duplicates()
        subset["design_id"] = design_id
        return subset

    def predict_best(self, design_id: str) -> dict[str, Any]:
        grid = self.candidate_grid_for_design(design_id)
        scores = self.pipeline.predict(grid[FEATURE_COLS])
        grid = grid.copy()
        grid["predicted_objective_score"] = scores
        best_idx = grid["predicted_objective_score"].idxmax()
        best = grid.loc[best_idx]

        entry = self._design_entry(design_id)
        rank1 = (entry or {}).get("rank1", {})

        return {
            "design_id": design_id,
            "target_util": float(best["target_util"]),
            "aspect_ratio": float(best["aspect_ratio"]),
            "effort": str(best["effort"]),
            "predicted_objective_score": float(best["predicted_objective_score"]),
            "rank1_reference": rank1,
            "matched": True,
        }

    def list_trained_designs(self) -> list[str]:
        return list(self.registry.get("design_ids", []))


_predictor: XGBFloorplanPredictor | None = None


def get_predictor() -> XGBFloorplanPredictor:
    global _predictor
    if _predictor is None:
        _predictor = XGBFloorplanPredictor()
        if _predictor.is_ready():
            _predictor.load()
    return _predictor
