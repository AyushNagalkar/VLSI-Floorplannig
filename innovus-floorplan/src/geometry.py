from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class FloorplanGeometry:
    """Consistent die/core geometry for UI and Innovus floorPlan TCL."""

    logic_area_um2: float
    core_area_um2: float
    core_width_um: float
    core_height_um: float
    die_width_um: float
    die_height_um: float
    aspect_ratio: float
    utilization_pct: float
    margin_l_um: float
    margin_b_um: float
    margin_r_um: float
    margin_t_um: float

    @property
    def core_margin_um(self) -> float:
        return (self.margin_l_um + self.margin_b_um + self.margin_r_um + self.margin_t_um) / 4.0


def compute_floorplan_geometry(
    gate_count: int,
    gate_area_um2: float,
    utilization_pct: float,
    aspect_ratio: float,
    margins_um: tuple[float, float, float, float] = (10.0, 10.0, 10.0, 10.0),
    macro_count: int = 0,
) -> FloorplanGeometry:
    """
    Innovus: floorPlan -site S -r aspect_ratio core_area_um2 marginL marginB marginR marginT

    core_area_um2 = estimated_cell_area / (utilization_pct / 100)
    core_width * core_height = core_area_um2 with width/height = aspect_ratio
    """
    gates = max(gate_count, 1)
    util = max(utilization_pct, 1.0)
    aspect = max(aspect_ratio, 0.1)

    logic_area = gates * gate_area_um2
    core_area = logic_area / (util / 100.0)

    core_w = math.sqrt(core_area * aspect)
    core_h = core_area / core_w if core_w > 0 else math.sqrt(core_area)

    if macro_count > 0:
        scale = 1.0 + 0.05 * macro_count
        core_w *= scale
        core_h *= scale
        core_area = core_w * core_h

    ml, mb, mr, mt = margins_um
    die_w = core_w + ml + mr
    die_h = core_h + mb + mt

    return FloorplanGeometry(
        logic_area_um2=round(logic_area, 2),
        core_area_um2=round(core_area, 2),
        core_width_um=round(core_w, 2),
        core_height_um=round(core_h, 2),
        die_width_um=round(die_w, 2),
        die_height_um=round(die_h, 2),
        aspect_ratio=round(aspect, 4),
        utilization_pct=round(util, 1),
        margin_l_um=ml,
        margin_b_um=mb,
        margin_r_um=mr,
        margin_t_um=mt,
    )


def geometry_to_recommendation_fields(geom: FloorplanGeometry, **extra) -> dict:
    return {
        "die_width_um": geom.die_width_um,
        "die_height_um": geom.die_height_um,
        "core_width_um": geom.core_width_um,
        "core_height_um": geom.core_height_um,
        "core_margin_um": geom.core_margin_um,
        "core_area_um2": geom.core_area_um2,
        "logic_area_um2": geom.logic_area_um2,
        "margin_l_um": geom.margin_l_um,
        "margin_b_um": geom.margin_b_um,
        "margin_r_um": geom.margin_r_um,
        "margin_t_um": geom.margin_t_um,
        "utilization_pct": geom.utilization_pct,
        "aspect_ratio": geom.aspect_ratio,
        **extra,
    }
