from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

def _repo_root() -> Path:
    """Repo root = parent of innovus-floorplan (works locally and on Render)."""
    innovus_root = Path(__file__).resolve().parents[2]
    sibling = innovus_root.parent / "xgb-floorplan"
    if sibling.is_dir():
        return innovus_root.parent
    return innovus_root.parent


VLSI_ROOT = _repo_root()
XGB_ROOT = VLSI_ROOT / "xgb-floorplan"
MODELS_DIR = XGB_ROOT / "models"

if str(XGB_ROOT) not in sys.path:
    sys.path.insert(0, str(XGB_ROOT))

from xgb_floorplan.inference import XGBFloorplanPredictor  # noqa: E402
from xgb_floorplan.tcl_gen import render_ai_tcl_placement  # noqa: E402

from src.geometry import compute_floorplan_geometry, geometry_to_recommendation_fields
from src.models import FloorplanParams, FloorplanRecommendations, PowerNets
from src.tech_loader import load_tech_config


def xgb_available() -> bool:
    return (MODELS_DIR / "xgb_objective_pipeline.joblib").exists()


def _predictor() -> XGBFloorplanPredictor:
    predictor = XGBFloorplanPredictor(models_dir=MODELS_DIR)
    predictor.load()
    return predictor


def match_trained_design(top_module: str | None, verilog_text: str) -> str | None:
    if not xgb_available():
        return None
    return _predictor().match_design(top_module, verilog_text)


def predict_for_design(design_id: str) -> dict[str, Any]:
    return _predictor().predict_best(design_id)


def list_trained_designs() -> list[str]:
    if not xgb_available():
        return []
    try:
        return _predictor().list_trained_designs()
    except Exception:
        return []


def render_placement_tcl(params: FloorplanParams) -> str:
    return render_ai_tcl_placement(
        design_name=params.design_name,
        aspect_ratio=params.aspect_ratio,
        core_area_um2=params.core_area_um2,
        effort=params.placement_effort or "medium",
        utilization_pct=params.utilization_pct,
        site=params.site_name,
        margins=(
            params.margin_l_um,
            params.margin_b_um,
            params.margin_r_um,
            params.margin_t_um,
        ),
    )


def xgb_to_recommendations(
    profile,
    xgb_result: dict[str, Any],
    user_overrides: dict | None = None,
) -> FloorplanRecommendations:
    tech = load_tech_config(profile.tech_node)
    innovus = tech["innovus_defaults"]
    fp_margin = float(innovus.get("floorplan_margin_um", 10))

    util_fraction = float(xgb_result["target_util"])
    util_pct = util_fraction * 100.0 if util_fraction <= 1.0 else util_fraction
    aspect = float(xgb_result["aspect_ratio"])
    overrides = user_overrides or {}

    gate_count = max(profile.verilog.estimated_gate_count, 1)
    margins = (
        float(overrides.get("margin_l_um", fp_margin)),
        float(overrides.get("margin_b_um", fp_margin)),
        float(overrides.get("margin_r_um", fp_margin)),
        float(overrides.get("margin_t_um", fp_margin)),
    )

    geom = compute_floorplan_geometry(
        gate_count=gate_count,
        gate_area_um2=float(tech["gate_area_um2"]),
        utilization_pct=float(overrides.get("utilization_pct", util_pct)),
        aspect_ratio=float(overrides.get("aspect_ratio", aspect)),
        margins_um=margins,
        macro_count=len(profile.verilog.macros),
    )

    power = tech["power_nets"]
    cells = tech["default_cells"]
    design_name = str(
        overrides.get("design_name")
        or xgb_result.get("design_id")
        or profile.verilog.top_module
        or "design"
    )

    return FloorplanRecommendations(
        **geometry_to_recommendation_fields(
            geom,
            design_name=design_name,
            site_name=str(overrides.get("site_name") or tech["site_name"]),
            power_nets=PowerNets(vdd=power["vdd"], vss=power["vss"]),
            ring_width_um=float(innovus["ring_width_um"]),
            ring_spacing_um=float(innovus["ring_spacing_um"]),
            filler_cell=str(cells["filler"]),
            well_tap_cell=str(cells["well_tap"]),
            io_filler_cell=str(cells["io_filler"]),
            well_tap_gap_um=float(innovus["well_tap_gap_um"]),
        )
    )
