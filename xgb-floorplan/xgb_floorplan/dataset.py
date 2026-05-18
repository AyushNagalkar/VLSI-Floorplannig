from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from xgb_floorplan.paths import AI_TCL_ROOT


def normalize_design_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")


def discover_designs(ai_tcl_root: Path | None = None) -> list[dict]:
    root = ai_tcl_root or AI_TCL_ROOT
    if not root.exists():
        return []

    designs: list[dict] = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        design_id = normalize_design_name(folder.name)
        meta_files = list(folder.glob("*_ui_metadata.json"))
        csv_files = list(folder.glob("*_ui_candidate_scores.csv"))
        tcl_files = list(folder.glob("*_rank1.tcl"))
        if not csv_files:
            continue

        meta: dict = {}
        if meta_files:
            meta = json.loads(meta_files[0].read_text(encoding="utf-8"))

        aliases = {design_id, normalize_design_name(meta.get("design", design_id))}
        selected = (meta.get("selected") or [{}])[0]

        designs.append(
            {
                "design_id": design_id,
                "folder": folder.name,
                "aliases": sorted(aliases),
                "csv_path": str(csv_files[0]),
                "tcl_path": str(tcl_files[0]) if tcl_files else None,
                "metadata_path": str(meta_files[0]) if meta_files else None,
                "rank1": {
                    "target_util": selected.get("target_util"),
                    "aspect_ratio": selected.get("aspect_ratio"),
                    "effort": selected.get("effort"),
                    "objective_score": selected.get("objective_score"),
                },
                "search_space": meta.get("search_space", {}),
            }
        )
    return designs


def load_training_frame(ai_tcl_root: Path | None = None) -> pd.DataFrame:
    root = ai_tcl_root or AI_TCL_ROOT
    frames: list[pd.DataFrame] = []

    for design in discover_designs(root):
        df = pd.read_csv(design["csv_path"])
        df["design_id"] = design["design_id"]
        frames.append(df)

    if not frames:
        raise FileNotFoundError(f"No candidate CSV files under {root}")

    combined = pd.concat(frames, ignore_index=True)
    combined["target_util"] = combined["target_util"].astype(float)
    combined["aspect_ratio"] = combined["aspect_ratio"].astype(float)
    combined["effort"] = combined["effort"].astype(str)
    return combined
