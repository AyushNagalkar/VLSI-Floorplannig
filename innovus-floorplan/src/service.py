from __future__ import annotations

from src.ai.base import build_ai_request, compute_metrics
from src.ai.explain import explain_recommendations
from src.ai.factory import DEFAULT_PROVIDER, get_provider
from src.ml import xgb_bridge
from src.models import (
    AnalyzeResponse,
    DesignProfile,
    FloorplanAIResponse,
    FloorplanParams,
    GenerateTclRequest,
    TclScriptSet,
    TechNode,
)
from src.parsers.sdc import parse_sdc
from src.parsers.verilog import parse_verilog
from src.tcl.generator import generate_tcl_scripts


def analyze_design(
    verilog_text: str,
    sdc_text: str | None,
    tech_node: TechNode,
    provider_name: str | None = None,
    user_overrides: dict | None = None,
) -> AnalyzeResponse:
    verilog_summary = parse_verilog(verilog_text)
    sdc_summary = parse_sdc(sdc_text)

    profile = DesignProfile(
        verilog=verilog_summary,
        sdc=sdc_summary,
        tech_node=tech_node,
    )

    request = build_ai_request(profile, user_overrides)
    matched_design = xgb_bridge.match_trained_design(
        verilog_summary.top_module,
        verilog_text,
    )

    xgb_prediction = None
    prediction_source = "ai_full"

    if matched_design and xgb_bridge.xgb_available():
        xgb_prediction = xgb_bridge.predict_for_design(matched_design)
        recommendations = xgb_bridge.xgb_to_recommendations(
            profile, xgb_prediction, user_overrides
        )
        ai_response = explain_recommendations(
            request,
            recommendations,
            xgb_meta=xgb_prediction,
            provider_name=provider_name,
        )
        ai_response.warnings = list(ai_response.warnings) + [
            f"Matched AI_TCL training design '{matched_design}'. "
            "Floorplan parameters from XGBoost; reasoning from AI."
        ]
        prediction_source = "xgb+ai_explain"
    else:
        provider = get_provider(provider_name or DEFAULT_PROVIDER)
        ai_response: FloorplanAIResponse = provider.recommend(request)
        if not matched_design and xgb_bridge.xgb_available():
            ai_response.warnings = list(ai_response.warnings) + [
                "Verilog top module not in AI_TCL training set — full AI prediction used."
            ]
        elif not xgb_bridge.xgb_available():
            ai_response.warnings = list(ai_response.warnings) + [
                "XGBoost model not trained. Run: cd xgb-floorplan && python train.py"
            ]
        prediction_source = "ai_full"

    if not (ai_response.recommendations.design_name or "").strip():
        ai_response.recommendations.design_name = profile.verilog.top_module or "design"

    metrics = compute_metrics(ai_response.recommendations)

    return AnalyzeResponse(
        design_profile=profile,
        ai_response=ai_response,
        metrics=metrics,
        prediction_source=prediction_source,
        matched_training_design=matched_design,
        xgb_prediction=xgb_prediction,
        trained_designs=_safe_trained_designs(),
    )


def _safe_trained_designs() -> list[str]:
    try:
        return xgb_bridge.list_trained_designs()
    except Exception:
        return []


def generate_tcl(request: GenerateTclRequest) -> TclScriptSet:
    scripts = generate_tcl_scripts(request.params)
    if request.params.placement_effort or request.xgb_prediction:
        scripts.placement = xgb_bridge.render_placement_tcl(request.params)
    return scripts
