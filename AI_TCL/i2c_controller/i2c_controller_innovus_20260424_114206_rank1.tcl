# Auto-generated Innovus Tcl for i2c_controller
# Fill all placeholder paths below before running in Innovus.

set DESIGN_NAME i2c_controller
set NETLIST ./inputs/top.v
set SDC ./inputs/constraints.sdc
set LEF_LIST [list ./tech/tech.lef ./tech/stdcells.lef]
set LIB_LIST [list ./lib/slow.lib]
set MMMC_FILE ./inputs/mmmc.tcl
set SITE core
set OUT_DIR ./innovus_out
file mkdir $OUT_DIR

# Initialize design database
set init_lef_file $LEF_LIST
set init_verilog $NETLIST
set init_top_cell $DESIGN_NAME
set init_mmmc_file $MMMC_FILE
init_design

# Read timing constraints (safe to call again after init)
if {[file exists $SDC]} {
    read_sdc $SDC
}

# Floorplan: floorPlan -site <site> -r <aspect_ratio> <util_percent> <l> <b> <r> <t>
floorPlan -site $SITE -r 0.5000 49.50 10 10 10 10

# Placement settings
setPlaceMode -timingDriven true
setPlaceMode -congEffort low
setPlaceMode -wireLenOptEffort high

# Global + legalization placement
placeDesign
optDesign -preCTS

# Save and report
saveDesign $OUT_DIR/${DESIGN_NAME}_postplace.enc
report_timing > $OUT_DIR/${DESIGN_NAME}_timing.rpt
report_power > $OUT_DIR/${DESIGN_NAME}_power.rpt
reportCongestion > $OUT_DIR/${DESIGN_NAME}_congestion.rpt

# Optional per-instance placement command example:
# placeInstance <inst_name> <x> <y> -fixed
