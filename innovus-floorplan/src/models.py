from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


TechNode = Literal["180nm", "90nm", "65nm"]


class VerilogSummary(BaseModel):
    top_module: str | None = None
    input_ports: int = 0
    output_ports: int = 0
    inout_ports: int = 0
    total_ports: int = 0
    instance_count: int = 0
    module_count: int = 0
    estimated_gate_count: int = 0
    macros: list[str] = Field(default_factory=list)
    hierarchy_depth_hint: int = 1


class ClockInfo(BaseModel):
    name: str
    period_ns: float | None = None
    frequency_mhz: float | None = None


class SdcSummary(BaseModel):
    clocks: list[ClockInfo] = Field(default_factory=list)
    max_clock_mhz: float | None = None
    input_delay_count: int = 0
    output_delay_count: int = 0
    multicycle_path_count: int = 0
    operating_conditions: list[str] = Field(default_factory=list)
    has_sdc: bool = False


class DesignProfile(BaseModel):
    verilog: VerilogSummary
    sdc: SdcSummary
    tech_node: TechNode


class PowerNets(BaseModel):
    vdd: str = "VDD"
    vss: str = "VSS"


class FloorplanRecommendations(BaseModel):
    """All values that populate the floorplan form after Analyze — from AI (any provider)."""

    design_name: str = Field(
        default="design",
        description="Top-level design name for TCL (match RTL top when appropriate).",
    )
    die_width_um: float
    die_height_um: float
    core_width_um: float
    core_height_um: float
    core_area_um2: float = 0.0
    logic_area_um2: float = 0.0
    core_margin_um: float
    margin_l_um: float = 10.0
    margin_b_um: float = 10.0
    margin_r_um: float = 10.0
    margin_t_um: float = 10.0
    utilization_pct: float
    aspect_ratio: float
    site_name: str
    power_nets: PowerNets
    ring_width_um: float
    ring_spacing_um: float
    filler_cell: str
    well_tap_cell: str
    io_filler_cell: str
    well_tap_gap_um: float


class FloorplanReasoning(BaseModel):
    die_size: str
    utilization: str
    aspect_ratio: str
    power: str
    margins: str


class FloorplanAIRequest(BaseModel):
    schema_version: str = "1.0"
    task: str = "floorplan_recommendation"
    tech_node: TechNode
    design_profile: DesignProfile
    tech_defaults: dict[str, Any]
    user_overrides: dict[str, Any] = Field(default_factory=dict)


class FloorplanAIResponse(BaseModel):
    schema_version: str = "1.0"
    recommendations: FloorplanRecommendations
    reasoning: FloorplanReasoning
    confidence: Literal["low", "medium", "high"] = "medium"
    warnings: list[str] = Field(default_factory=list)
    provider: str = "gemini"


class XgbPrediction(BaseModel):
    design_id: str
    target_util: float
    aspect_ratio: float
    effort: str
    predicted_objective_score: float
    matched: bool = True
    rank1_reference: dict[str, Any] = Field(default_factory=dict)


class FloorplanParams(BaseModel):
    tech_node: TechNode
    placement_effort: str | None = None
    die_width_um: float
    die_height_um: float
    core_width_um: float
    core_height_um: float
    core_area_um2: float = 0.0
    logic_area_um2: float = 0.0
    core_margin_um: float
    margin_l_um: float = 10.0
    margin_b_um: float = 10.0
    margin_r_um: float = 10.0
    margin_t_um: float = 10.0
    utilization_pct: float
    aspect_ratio: float
    site_name: str
    power_nets: PowerNets
    ring_width_um: float
    ring_spacing_um: float
    filler_cell: str
    well_tap_cell: str
    io_filler_cell: str
    well_tap_gap_um: float
    design_name: str = "design"


class TclScriptSet(BaseModel):
    basic: str
    power: str
    full: str
    placement: str = ""


class AnalyzeResponse(BaseModel):
    design_profile: DesignProfile
    ai_response: FloorplanAIResponse
    metrics: dict[str, Any]
    prediction_source: Literal["xgb+ai_explain", "ai_full"] = "ai_full"
    matched_training_design: str | None = None
    xgb_prediction: dict[str, Any] | None = None
    trained_designs: list[str] = Field(default_factory=list)


class GenerateTclRequest(BaseModel):
    params: FloorplanParams
    xgb_prediction: dict[str, Any] | None = None


class Metrics(BaseModel):
    die_area_um2: float
    core_area_um2: float
    utilization_pct: float
    utilization_risk: bool
    aspect_ratio: float
