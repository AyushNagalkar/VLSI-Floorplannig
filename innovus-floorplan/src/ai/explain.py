from __future__ import annotations

import json

from src.ai.base import FloorplanAIRequest, FloorplanReasoning
from src.ai.factory import DEFAULT_PROVIDER, get_provider
from src.ai.gemini import GeminiProvider
from src.models import FloorplanAIResponse, FloorplanRecommendations


EXPLAIN_SYSTEM = """You are a physical design engineer. Floorplan parameters are FIXED.
Return ONLY JSON:
{
  "reasoning": {
    "die_size": string,
    "utilization": string,
    "aspect_ratio": string,
    "power": string,
    "margins": string
  },
  "confidence": "low"|"medium"|"high",
  "warnings": [string]
}
Reference the XGBoost objective score when provided. Do not invent different util/aspect values."""


def explain_recommendations(
    request: FloorplanAIRequest,
    recommendations: FloorplanRecommendations,
    xgb_meta: dict | None = None,
    provider_name: str | None = None,
) -> FloorplanAIResponse:
    """Always uses Gemini for explanations; errors propagate (no silent fallback)."""
    provider = get_provider(provider_name or DEFAULT_PROVIDER)
    if not isinstance(provider, GeminiProvider):
        provider = get_provider(DEFAULT_PROVIDER)

    payload_user = {
        "task": "explain_only",
        "fixed_recommendations": recommendations.model_dump(),
        "design_profile": request.design_profile.model_dump(),
        "tech_node": request.tech_node,
        "xgb_prediction": xgb_meta,
    }
    prompt = f"{EXPLAIN_SYSTEM}\n\n{json.dumps(payload_user, indent=2)}"

    import httpx

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }
    url = f"{provider.base_url}/models/{provider.model}:generateContent"
    with httpx.Client(timeout=90.0) as client:
        response = client.post(
            url,
            headers={
                "Content-Type": "application/json",
                "X-goog-api-key": provider.api_key,
            },
            json=body,
        )
        response.raise_for_status()
        candidates = response.json().get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no candidates for explanation")
        parts = candidates[0].get("content", {}).get("parts") or []
        if not parts or "text" not in parts[0]:
            raise RuntimeError("Gemini explanation response missing text")
        data = json.loads(parts[0]["text"])

    reasoning = FloorplanReasoning.model_validate(data["reasoning"])
    return FloorplanAIResponse(
        recommendations=recommendations,
        reasoning=reasoning,
        confidence=data.get("confidence", "high"),
        warnings=data.get("warnings", []),
        provider=f"{provider.name}_explain",
    )
