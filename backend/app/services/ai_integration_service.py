"""Integration service for Member 3's AI Incident Analysis Module."""

import httpx
from app.config import settings
from app.schemas.incident import AIAnalysisRequest, AIAnalysisResponse
from app.utils.logger import logger


class AIIntegrationService:
    """Forwards incident context to Member 3's AI module or uses a deterministic mock."""

    async def analyze_incident(self, payload: AIAnalysisRequest) -> AIAnalysisResponse:
        if settings.AI_MODULE_URL and not settings.USE_MOCK_AI:
            try:
                async with httpx.AsyncClient(timeout=settings.AI_MODULE_TIMEOUT) as client:
                    response = await client.post(
                        settings.AI_MODULE_URL,
                        json=payload.model_dump(),
                    )
                    response.raise_for_status()
                    data = response.json()
                    data.setdefault("is_mock", False)
                    return AIAnalysisResponse(**data)
            except Exception as exc:
                logger.warning(
                    "External AI module unavailable; falling back to mock analyzer",
                    extra={"extra_data": {"incident_id": payload.incident_id, "error": str(exc)}},
                )

        return self._mock_analyze(payload)

    def _mock_analyze(self, payload: AIAnalysisRequest) -> AIAnalysisResponse:
        text = f"{payload.title} {payload.description} {payload.logs or ''}".lower()

        if any(kw in text for kw in ("database", "db", "postgres", "mysql", "sqlite", "connection refused")):
            return AIAnalysisResponse(
                category="DATABASE",
                severity="HIGH",
                root_cause="Database service unavailable or connection pool exhausted.",
                recommended_action="Restart database service and verify connection health.",
                runbook_id="DB-001",
                risk_level="MEDIUM",
                requires_approval=True,
                is_mock=True,
            )

        if any(kw in text for kw in ("cpu", "load", "throttl", "processor", "spike")):
            return AIAnalysisResponse(
                category="COMPUTE",
                severity="HIGH",
                root_cause="Runaway worker process consuming excessive CPU cycles.",
                recommended_action="Run CPU diagnostics and throttle/recycle offending worker.",
                runbook_id="CPU-001",
                risk_level="MEDIUM",
                requires_approval=False,
                is_mock=True,
            )

        if any(kw in text for kw in ("memory", "ram", "oom", "heap", "leak")):
            return AIAnalysisResponse(
                category="MEMORY",
                severity="MEDIUM",
                root_cause="Elevated memory pressure due to uncollected cache buffers.",
                recommended_action="Flush non-essential caches and inspect heap usage.",
                runbook_id="MEM-001",
                risk_level="LOW",
                requires_approval=False,
                is_mock=True,
            )

        if any(kw in text for kw in ("server down", "unreachable", "timeout", "502", "503", "host")):
            return AIAnalysisResponse(
                category="INFRASTRUCTURE",
                severity="CRITICAL",
                root_cause="Primary application host or container failed health probes.",
                recommended_action="Execute controlled server/container restart procedure.",
                runbook_id="SYS-001",
                risk_level="HIGH",
                requires_approval=True,
                is_mock=True,
            )

        return AIAnalysisResponse(
            category="APPLICATION",
            severity="HIGH",
            root_cause="Application service health check failure or unhandled worker crash.",
            recommended_action="Restart application container and run smoke verification.",
            runbook_id="APP-001",
            risk_level="HIGH",
            requires_approval=True,
            is_mock=True,
        )


ai_integration_service = AIIntegrationService()
