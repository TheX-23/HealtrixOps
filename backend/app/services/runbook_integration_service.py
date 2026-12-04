"""Predefined runbook registry and Member 4 Docker/execution integration service."""

from typing import Any, Dict, List, Optional
import httpx

from app.config import settings
from app.schemas.execution import RunbookInfo
from app.utils.logger import logger

# Security: Only predefined, vetted runbook identifiers may ever be dispatched.
# Arbitrary shell commands from users or AI responses are strictly rejected.
PREDEFINED_RUNBOOKS: Dict[str, RunbookInfo] = {
    "SYS-001": RunbookInfo(
        id="SYS-001",
        name="Controlled Server Recovery",
        category="INFRASTRUCTURE",
        description="Safely restart unresponsive server container and verify health endpoints.",
        risk_level="HIGH",
        requires_approval=True,
        action_identifier="docker_restart_server",
        steps=[
            "Capture pre-restart container logs",
            "Gracefully stop target server container",
            "Start container and wait for health probe",
            "Verify HTTP 200 on /health",
        ],
    ),
    "CPU-001": RunbookInfo(
        id="CPU-001",
        name="High CPU Process Mitigation",
        category="COMPUTE",
        description="Identify top CPU-consuming worker and apply controlled nice/recycle action.",
        risk_level="MEDIUM",
        requires_approval=False,
        action_identifier="mitigate_high_cpu_process",
        steps=[
            "Sample top CPU processes",
            "Collect thread dump for diagnostics",
            "Recycle runaway worker process",
            "Verify CPU utilization drops below threshold",
        ],
    ),
    "DB-001": RunbookInfo(
        id="DB-001",
        name="Database Service Restart & Verification",
        category="DATABASE",
        description="Restart database container/service and run connection pool verification.",
        risk_level="HIGH",
        requires_approval=True,
        action_identifier="docker_restart_database",
        steps=[
            "Check active database locks and connections",
            "Restart database service cleanly",
            "Run readiness query",
            "Confirm application reconnection",
        ],
    ),
    "MEM-001": RunbookInfo(
        id="MEM-001",
        name="Memory Cache Flush & Diagnostics",
        category="MEMORY",
        description="Clear stale in-memory caches and verify available RAM stabilizes.",
        risk_level="LOW",
        requires_approval=False,
        action_identifier="flush_memory_cache",
        steps=[
            "Snapshot current memory allocation",
            "Flush non-critical cache buffers",
            "Verify memory usage returns to normal band",
        ],
    ),
    "APP-001": RunbookInfo(
        id="APP-001",
        name="Application Service Container Restart",
        category="APPLICATION",
        description="Restart failing application service container and run smoke checks.",
        risk_level="HIGH",
        requires_approval=True,
        action_identifier="docker_restart_app_service",
        steps=[
            "Archive recent stderr logs",
            "Restart application container",
            "Execute smoke test suite",
        ],
    ),
    "STORAGE-001": RunbookInfo(
        id="STORAGE-001",
        name="Disk Space Cleanup",
        category="STORAGE",
        description="Archive old logs and reclaim temporary disk space.",
        risk_level="MEDIUM",
        requires_approval=True,
        action_identifier="cleanup_disk_storage",
        steps=[
            "Identify largest log and temporary directories",
            "Archive and compress rotated logs",
            "Verify available disk space recovers above threshold",
        ],
    ),
    "NET-001": RunbookInfo(
        id="NET-001",
        name="Network Connectivity Diagnostics",
        category="NETWORK",
        description="Verify DNS, gateway routing, and service port reachability.",
        risk_level="LOW",
        requires_approval=False,
        action_identifier="diagnose_network_connectivity",
        steps=[
            "Check DNS resolution for upstream services",
            "Verify gateway routing and interface link state",
            "Probe target service ports",
        ],
    ),
}

# Aliases between ai-agent runbook IDs and backend predefined runbook IDs
RUNBOOK_ID_ALIASES: Dict[str, str] = {
    "SERVER-001": "SYS-001",
    "MEMORY-001": "MEM-001",
}


class RunbookIntegrationService:
    """Provides predefined runbooks and dispatches approved executions to Member 4."""

    def list_runbooks(self) -> List[RunbookInfo]:
        return list(PREDEFINED_RUNBOOKS.values())

    def get_runbook(self, runbook_id: str) -> Optional[RunbookInfo]:
        normalized = runbook_id.strip().upper()
        canonical = RUNBOOK_ID_ALIASES.get(normalized, normalized)
        return PREDEFINED_RUNBOOKS.get(canonical)

    async def dispatch_execution(
        self,
        execution_id: int,
        incident_id: int,
        runbook: RunbookInfo,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Forward an approved, predefined runbook execution to Member 4's execution engine.
        When Member 4's module is not connected, returns a clearly labeled simulated result.
        """
        payload = {
            "execution_id": execution_id,
            "incident_id": incident_id,
            "runbook_id": runbook.id,
            "action_identifier": runbook.action_identifier,
            "parameters": parameters or {},
        }

        if settings.EXECUTION_MODULE_URL and not settings.USE_MOCK_EXECUTION:
            try:
                async with httpx.AsyncClient(timeout=settings.EXECUTION_MODULE_TIMEOUT) as client:
                    response = await client.post(settings.EXECUTION_MODULE_URL, json=payload)
                    response.raise_for_status()
                    result = response.json()
                    result.setdefault("is_mock", False)
                    return result
            except Exception as exc:
                logger.error(
                    "External execution module request failed",
                    extra={"extra_data": {"execution_id": execution_id, "error": str(exc)}},
                )
                return {
                    "execution_status": "FAILED",
                    "output": f"Execution module error: {exc}",
                    "is_mock": False,
                }

        # Clearly distinguish simulated output from real Member 4 Docker execution
        steps_log = "\n".join(f"  [OK] {step}" for step in runbook.steps)
        return {
            "execution_status": "SUCCESS",
            "output": (
                f"[SIMULATED / MOCK EXECUTION - Member 4 Docker engine not connected]\n"
                f"Runbook: {runbook.id} ({runbook.name})\n"
                f"Action Identifier: {runbook.action_identifier}\n"
                f"Steps:\n{steps_log}"
            ),
            "is_mock": True,
        }


runbook_integration_service = RunbookIntegrationService()
