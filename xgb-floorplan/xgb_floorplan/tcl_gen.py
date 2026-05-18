from __future__ import annotations

from pathlib import Path


def render_ai_tcl_placement(
    design_name: str,
    aspect_ratio: float,
    core_area_um2: float,
    effort: str,
    utilization_pct: float | None = None,
    site: str = "core",
    margins: tuple[float, float, float, float] = (10, 10, 10, 10),
) -> str:
    """
    Innovus: floorPlan -site siteName -r aspect_ratio core_area_um2 marginL marginB marginR marginT

    core_area_um2 is NOT utilization percent.
    """
    l, b, r, t = margins
    wire_effort = "high" if effort in ("high", "extreme") else "medium"
    util_note = (
        f"target utilization {utilization_pct:.1f}%"
        if utilization_pct is not None
        else "utilization from training sweep"
    )

    return f"""# XGBoost-selected Innovus Tcl for {design_name}
# floorPlan -r <aspect_ratio> <core_area_um2> <marginL> <marginB> <marginR> <marginT>
# aspect={aspect_ratio:.4f} core_area={core_area_um2:.2f} um2 ({util_note}) effort={effort}

set DESIGN_NAME {design_name}
set NETLIST ./inputs/top.v
set SDC ./inputs/constraints.sdc
set LEF_LIST [list ./tech/tech.lef ./tech/stdcells.lef]
set LIB_LIST [list ./lib/slow.lib]
set MMMC_FILE ./inputs/mmmc.tcl
set SITE {site}
set OUT_DIR ./innovus_out
file mkdir $OUT_DIR

set init_lef_file $LEF_LIST
set init_verilog $NETLIST
set init_top_cell $DESIGN_NAME
set init_mmmc_file $MMMC_FILE
init_design

if {{[file exists $SDC]}} {{
    read_sdc $SDC
}}

floorPlan -site $SITE -r {aspect_ratio:.4f} {core_area_um2:.2f} {l:g} {b:g} {r:g} {t:g}

setPlaceMode -timingDriven true
setPlaceMode -congEffort {effort}
setPlaceMode -wireLenOptEffort {wire_effort}

placeDesign
optDesign -preCTS

saveDesign $OUT_DIR/${{DESIGN_NAME}}_postplace.enc
report_timing > $OUT_DIR/${{DESIGN_NAME}}_timing.rpt
report_power > $OUT_DIR/${{DESIGN_NAME}}_power.rpt
reportCongestion > $OUT_DIR/${{DESIGN_NAME}}_congestion.rpt
"""


def load_reference_rank1_tcl(design_id: str, registry: dict) -> str | None:
    for entry in registry.get("designs", []):
        if entry["design_id"] == design_id and entry.get("tcl_path"):
            path = Path(entry["tcl_path"])
            if path.exists():
                return path.read_text(encoding="utf-8")
    return None
