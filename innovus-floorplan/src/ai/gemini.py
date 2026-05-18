from __future__ import annotations

import json
import re

import httpx

from src.ai.base import SYSTEM_PROMPT, FloorplanAIRequest, FloorplanAIResponse
from src.models import FloorplanAIResponse as ResponseModel


def _extract_json(text: str) -> dict:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fence:
        text = fence.group(1).strip()
    return json.loads(text)


class GeminiProvider:
    def __init__(
        self,
        name: str,
        model: str,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
    ) -> None:
        self.name = name
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def health_check(self) -> bool:
        return bool(self.api_key)

    def recommend(self, request: FloorplanAIRequest) -> FloorplanAIResponse:
        prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"Design analysis input:\n{json.dumps(request.model_dump(), indent=2)}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        url = f"{self.base_url}/models/{self.model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "X-goog-api-key": self.api_key,
        }

        with httpx.Client(timeout=90.0) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            body = response.json()

        candidates = body.get("candidates") or []
        if not candidates:
            raise RuntimeError("Gemini returned no candidates")

        parts = candidates[0].get("content", {}).get("parts") or []
        if not parts or "text" not in parts[0]:
            raise RuntimeError("Gemini response missing text content")

        data = _extract_json(parts[0]["text"])
        return ResponseModel.model_validate(
            {
                **data,
                "schema_version": "1.0",
                "provider": self.name,
            }
        )
