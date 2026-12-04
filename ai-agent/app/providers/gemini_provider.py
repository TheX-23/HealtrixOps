"""Google Gemini LLM provider integration."""

import json
import logging
from typing import Any, Dict
from google import genai
from google.genai import types

from app.config import settings
from app.providers.groq_provider import SYSTEM_PROMPT
from app.schemas import IncidentAnalysisRequest

logger = logging.getLogger("healtrixops.ai.gemini")


class GeminiProvider:
    """Secondary/fallback AI provider using the official google-genai SDK."""

    def is_available(self) -> bool:
        return bool(settings.GEMINI_API_KEY)

    def _client(self) -> genai.Client:
        timeout_ms = max(1000, int(settings.AI_TIMEOUT * 1000))
        return genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def ping(self) -> str:
        """Send a lightweight health check prompt directly to Gemini."""
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        with self._client() as client:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents='Respond with valid JSON: {"status": "ok"}',
                config=types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=256,
                    response_mime_type="application/json",
                ),
            )
            candidates = getattr(response, "candidates", None) or []
            finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
            content = response.text
            logger.info(
                "Gemini ping metadata: model=%s candidates=%d finish_reason=%s has_text=%s",
                settings.GEMINI_MODEL,
                len(candidates),
                finish_reason,
                bool(content and content.strip()),
            )
        if not content or not content.strip():
            raise ValueError("Gemini returned an empty response")
        return content.strip()

    def analyze(self, request: IncidentAnalysisRequest, runbooks_summary: str) -> Dict[str, Any]:
        if not settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        user_prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"Registered Runbooks:\n{runbooks_summary}\n\n"
            f"<untrusted_incident_data>\n"
            f"Incident ID: {request.incident_id}\n"
            f"Title: {request.title}\n"
            f"Description: {request.description}\n"
            f"Logs: {request.logs or 'None'}\n"
            f"Metrics: {json.dumps(request.metrics)}\n"
            f"</untrusted_incident_data>"
        )

        with self._client() as client:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                ),
            )
            candidates = getattr(response, "candidates", None) or []
            finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
            content = response.text
            logger.info(
                "Gemini analyze metadata: model=%s candidates=%d finish_reason=%s has_text=%s",
                settings.GEMINI_MODEL,
                len(candidates),
                finish_reason,
                bool(content and content.strip()),
            )
        if not content:
            raise ValueError("Gemini returned an empty response")

        return json.loads(content)


gemini_provider = GeminiProvider()
