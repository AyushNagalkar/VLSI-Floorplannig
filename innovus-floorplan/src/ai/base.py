from __future__ import annotations

import json
from typing import Protocol

from src.geometry import compute_floorplan_geometry, geometry_to_recommendation_fields
from src.models import (
    DesignProfile,
    FloorplanAIRequest,
    FloorplanAIResponse,
    FloorplanReasoning,
    FloorplanRecommendations,
    PowerNets,
    TechNode,
)
from src.tech_loader import load_tech_config


class FloorplanAIProvider(Protocol):
    name: str

    def recommend(self, request: FloorplanAIRequest) -> FloorplanAIResponse: ...

    def health_check(self) -> bool: ...


def _utilization_for_freq(tech: dict, max_mhz: float | None) -> float:
    if max_mhz is None:
        return float(tech["default_utilization"])

    for entry in tech.get("utilization_by_freq", []):
        if max_mhz <= entry["max_mhz"]:
            return float(entry["util"])
    return float(tech["default_utilization"])


def _aspect_ratio_from_io(profile: DesignProfile, default: float) -> float:
    total_io = profile.verilog.total_ports
    if total_io >= 256:
        return 1.4
    if total_io >= 128:
        return 1.2
    if total_io <= 32:
        return 1.0
    return default


def build_ai_request(
    profile: DesignProfile,
    user_overrides: dict | None = None,
) -> FloorplanAIRequest:
    tech = load_tech_config(profile.tech_node)
    return FloorplanAIRequest(
        tech_node=profile.tech_node,
        design_profile=profile,
        tech_defaults=tech,
        user_overrides=user_overrides or {},
    )


def compute_metrics(recommendations: FloorplanRecommendations) -> dict:
    die_area = recommendations.die_width_um * recommendations.die_height_um
    core_area = recommendations.core_area_um2 or (
        recommendations.core_width_um * recommendations.core_height_um
    )
    util = recommendations.utilization_pct
    est_util = (
        (recommendations.logic_area_um2 / core_area * 100.0)
        if core_area > 0 and recommendations.logic_area_um2
        else util
    )
    return {
        "die_area_um2": round(die_area, 2),
        "core_area_um2": round(core_area, 2),
        "logic_area_um2": round(recommendations.logic_area_um2, 2),
        "estimated_fill_pct": round(est_util, 1),
        "utilization_pct": util,
        "utilization_risk": util > 80,
        "aspect_ratio": recommendations.aspect_ratio,
        "core_width_um": recommendations.core_width_um,
        "core_height_um": recommendations.core_height_um,
    }


class RuleBasedProvider:
    name = "rule_based"

    def health_check(self) -> bool:
        return True

    def recommend(self, request: FloorplanAIRequest) -> FloorplanAIResponse:
        tech = request.tech_defaults
        profile = request.design_profile
        overrides = request.user_overrides

        gate_count = max(profile.verilog.estimated_gate_count, 1)
        gate_area = float(tech["gate_area_um2"])
        max_mhz = profile.sdc.max_clock_mhz
        util = float(overrides.get("utilization_pct") or _utilization_for_freq(tech, max_mhz))
        aspect = float(overrides.get("aspect_ratio") or _aspect_ratio_from_io(profile, tech["default_aspect_ratio"]))

        innovus = tech["innovus_defaults"]
        fp_margin = float(innovus.get("floorplan_margin_um", 10))
        margins = (
            float(overrides.get("margin_l_um", fp_margin)),
            float(overrides.get("margin_b_um", fp_margin)),
            float(overrides.get("margin_r_um", fp_margin)),
            float(overrides.get("margin_t_um", fp_margin)),
        )

        macro_count = len(profile.verilog.macros)
        geom = compute_floorplan_geometry(
            gate_count=gate_count,
            gate_area_um2=gate_area,
            utilization_pct=util,
            aspect_ratio=aspect,
            margins_um=margins,
            macro_count=macro_count,
        )

        power = tech["power_nets"]
        cells = tech["default_cells"]
        design_name = str(
            overrides.get("design_name")
            or profile.verilog.top_module
            or "design"
        )

        recommendations = FloorplanRecommendations(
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

        freq_text = f"{max_mhz:.0f} MHz" if max_mhz else "unknown (no SDC clock)"
        reasoning = FloorplanReasoning(
            die_size=(
                f"Estimated {gate_count:,} cells at {request.tech_node} "
                f"({gate_area} µm²/gate) → logic area {geom.logic_area_um2:.1f} µm². "
                f"Core area {geom.core_area_um2:.1f} µm² ({geom.core_width_um}×{geom.core_height_um} µm) "
                f"for target utilization {util:.0f}%."
            ),
            utilization=(
                f"Target {util:.0f}% based on clock {freq_text}. "
                f"Tighter timing → lower utilization headroom."
            ),
            aspect_ratio=(
                f"Aspect ratio {aspect:.2f} from {profile.verilog.total_ports} IO ports "
                f"and macro count {macro_count}."
            ),
            power=(
                f"Default {power['vdd']}/{power['vss']} rings "
                f"{innovus['ring_width_um']} µm wide, {innovus['ring_spacing_um']} µm spacing."
            ),
            margins=(
                f"Innovus floorPlan margins L/B/R/T = "
                f"{geom.margin_l_um:.0f}/{geom.margin_b_um:.0f}/"
                f"{geom.margin_r_um:.0f}/{geom.margin_t_um:.0f} µm."
            ),
        )

        warnings: list[str] = []
        if util > 80:
            warnings.append("Utilization above 80% — congestion risk during placement.")
        if not profile.sdc.has_sdc:
            warnings.append("No SDC provided — using conservative utilization defaults.")
        if profile.verilog.instance_count == 0:
            warnings.append("No cell instances detected — gate count is heuristic.")
        if macro_count:
            warnings.append(f"Detected {macro_count} macro types — verify core area manually.")

        confidence = "high" if profile.sdc.has_sdc and profile.verilog.instance_count > 0 else "medium"
        if profile.verilog.instance_count == 0 and not profile.sdc.has_sdc:
            confidence = "low"

        return FloorplanAIResponse(
            recommendations=recommendations,
            reasoning=reasoning,
            confidence=confidence,
            warnings=warnings,
            provider=self.name,
        )


SYSTEM_PROMPT = """You are a physical design engineer recommending Innovus floorplan parameters.
Return ONLY valid JSON matching this schema. Populate EVERY key under recommendations; use tech_defaults from the input when the RTL does not imply a different choice.
{
  "recommendations": {
    "design_name": string,
    "die_width_um": number, "die_height_um": number,
    "core_width_um": number, "core_height_um": number,
    "core_area_um2": number, "logic_area_um2": number,
    "margin_l_um": number, "margin_b_um": number, "margin_r_um": number, "margin_t_um": number,
    "core_margin_um": number, "utilization_pct": number,
    "aspect_ratio": number, "site_name": string,
    "power_nets": {"vdd": string, "vss": string},
    "ring_width_um": number, "ring_spacing_um": number,
    "filler_cell": string, "well_tap_cell": string,
    "io_filler_cell": string, "well_tap_gap_um": number
  },
  "reasoning": {
    "die_size": string, "utilization": string,
    "aspect_ratio": string, "power": string, "margins": string
  },
  "confidence": "low"|"medium"|"high",
  "warnings": [string]
}
Use tech defaults unless design data justifies changes. Keep values physically reasonable."""


class OpenAICompatibleProvider:
    def __init__(
        self,
        name: str,
        base_url: str,
        model: str,
        api_key: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.extra_headers = extra_headers or {}

    def health_check(self) -> bool:
        return bool(self.api_key)

    def recommend(self, request: FloorplanAIRequest) -> FloorplanAIResponse:
        import httpx

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(request.model_dump(), indent=2)},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **self.extra_headers,
        }

        with httpx.Client(timeout=60.0) as client:
            response = client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]

        data = json.loads(content)
        ai_response = FloorplanAIResponse.model_validate(
            {
                **data,
                "schema_version": "1.0",
                "provider": self.name,
            }
        )
        return ai_response


def recommendations_to_params(
    recommendations: FloorplanRecommendations,
    tech_node: TechNode,
) -> dict:
    out = recommendations.model_dump()
    out["tech_node"] = tech_node
    return out
