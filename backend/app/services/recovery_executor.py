"""Controlled automated recovery executor for isolated disposable demo targets."""

import asyncio
import time
from typing import Any, Callable, Coroutine, Dict, Optional

from app.config import settings
from app.schemas.execution import RunbookInfo
from app.services.target_registry import demo_env, target_registry
from app.utils.logger import logger

MAX_OUTPUT_CHARS = 8000


class RecoveryExecutor:
    """
    Executes only explicitly allowlisted action identifiers against verified
    isolated demo targets. Never executes shell commands or host-level actions.
    """

    def __init__(self) -> None:
        self._target_locks: Dict[str, asyncio.Lock] = {}
        self._handlers: Dict[
            str, Callable[[str, Dict[str, Any]], Coroutine[Any, Any, Dict[str, Any]]]
        ] = {
            "docker_restart_server": self._handle_restart_service,
            "docker_restart_app_service": self._handle_restart_service,
            "mitigate_high_cpu_process": self._handle_mitigate_cpu,
            "docker_restart_database": self._handle_restart_db,
            "flush_memory_cache": self._handle_flush_cache,
            "cleanup_disk_storage": self._handle_cleanup_storage,
            "diagnose_network_connectivity": self._handle_network_diagnostic,
        }

    def _lock_for_target(self, target_id: str) -> asyncio.Lock:
        if target_id not in self._target_locks:
            self._target_locks[target_id] = asyncio.Lock()
        return self._target_locks[target_id]

    async def _handle_restart_service(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        ok = demo_env.restart_service(target_id)
        if not ok:
            return {
                "execution_status": "FAILED",
                "output": f"Isolated demo service '{target_id}' not found.",
                "error_reason": "TARGET_NOT_FOUND",
            }
        return {
            "execution_status": "SUCCESS",
            "output": f"[ISOLATED DEMO] Restarted '{target_id}' cleanly (grace_period={params.get('grace_period_seconds', 5)}s).",
        }

    async def _handle_mitigate_cpu(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        cpu_after = demo_env.mitigate_worker_cpu(target_id)
        return {
            "execution_status": "SUCCESS",
            "output": f"[ISOLATED DEMO] Recycled demo worker '{target_id}'; current cpu_usage_percent={cpu_after:.1f}%.",
        }

    async def _handle_restart_db(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        ok = demo_env.restart_db(target_id)
        if not ok:
            return {
                "execution_status": "FAILED",
                "output": f"Isolated demo database '{target_id}' not found.",
                "error_reason": "TARGET_NOT_FOUND",
            }
        return {
            "execution_status": "SUCCESS",
            "output": f"[ISOLATED DEMO] Restarted isolated database '{target_id}' cleanly.",
        }

    async def _handle_flush_cache(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        dry_run = bool(params.get("dry_run", False))
        mem_after = demo_env.flush_cache(target_id, dry_run=dry_run)
        mode_tag = "DRY-RUN" if dry_run else "ISOLATED DEMO"
        return {
            "execution_status": "SUCCESS",
            "is_dry_run": dry_run,
            "output": f"[{mode_tag}] Cache {'inspected' if dry_run else 'flushed'} on '{target_id}'; current usage={mem_after:.1f}%.",
        }

    async def _handle_cleanup_storage(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        removed = demo_env.cleanup_storage(target_id)
        return {
            "execution_status": "SUCCESS",
            "output": f"[ISOLATED DEMO] Cleaned {removed} expired temp file(s) in '{target_id}' ({demo_env.storage_root}).",
        }

    async def _handle_network_diagnostic(self, target_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        port = int(params.get("port", 8081))
        trusted = target_registry.get_target(target_id)
        if not trusted or (trusted.allowed_ports and port not in trusted.allowed_ports):
            return {
                "execution_status": "FAILED",
                "is_diagnostic": True,
                "error_reason": "PORT_NOT_ALLOWLISTED",
                "output": f"Port {port} is not allowlisted for target '{target_id}'.",
            }
        if target_id in demo_env.db_ready:
            healthy = demo_env.db_ready[target_id]
        else:
            healthy = demo_env.service_healthy.get(target_id, True)
        return {
            "execution_status": "SUCCESS",
            "is_diagnostic": True,
            "output": f"[ISOLATED DEMO DIAGNOSTIC] Probed '{target_id}:{port}' -> {'reachable' if healthy else 'unreachable'}.",
        }

    async def execute(
        self,
        execution_id: int,
        incident_id: int,
        runbook: RunbookInfo,
        target_id: str,
        parameters: Dict[str, Any],
    ) -> Dict[str, Any]:
        start = time.perf_counter()

        if settings.RECOVERY_KILL_SWITCH:
            return {
                "execution_status": "FAILED",
                "execution_mode": "disabled",
                "output": "Execution blocked by global RECOVERY_KILL_SWITCH.",
                "error_reason": "KILL_SWITCH_ACTIVE",
                "duration_ms": 1,
                "is_mock": False,
            }

        mode = settings.RECOVERY_MODE
        if mode == "disabled":
            return {
                "execution_status": "FAILED",
                "execution_mode": "disabled",
                "output": "Real recovery execution is disabled (RECOVERY_MODE=disabled).",
                "error_reason": "RECOVERY_DISABLED",
                "duration_ms": 1,
                "is_mock": False,
            }

        if not target_registry.is_eligible_for_action(target_id, runbook.action_identifier):
            return {
                "execution_status": "FAILED",
                "execution_mode": mode,
                "output": f"Target '{target_id}' is not eligible for action '{runbook.action_identifier}'.",
                "error_reason": "INELIGIBLE_TARGET",
                "duration_ms": 1,
                "is_mock": False,
            }

        if mode == "mock" or settings.USE_MOCK_EXECUTION:
            steps_log = "\n".join(f"  [OK] {step}" for step in runbook.steps)
            return {
                "execution_status": "SUCCESS",
                "execution_mode": "mock",
                "output": (
                    f"[SIMULATED / MOCK EXECUTION]\n"
                    f"Runbook: {runbook.id} v{runbook.version} ({runbook.name})\n"
                    f"Target: {target_id}\n"
                    f"Steps:\n{steps_log}"
                )[:MAX_OUTPUT_CHARS],
                "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
                "is_mock": True,
            }

        # Isolated real demo execution
        if not runbook.real_execution_supported or runbook.action_kind == "unsupported":
            return {
                "execution_status": "FAILED",
                "execution_mode": "isolated_demo",
                "output": f"Runbook '{runbook.id}' ({runbook.action_identifier}) is unsupported for real execution.",
                "error_reason": "UNSUPPORTED_HANDLER",
                "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
                "is_mock": False,
            }

        handler = self._handlers.get(runbook.action_identifier)
        if not handler:
            return {
                "execution_status": "FAILED",
                "execution_mode": "isolated_demo",
                "output": f"No handler registered for action '{runbook.action_identifier}'.",
                "error_reason": "MISSING_HANDLER",
                "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
                "is_mock": False,
            }

        lock = self._lock_for_target(target_id)
        async with lock:
            try:
                res = await asyncio.wait_for(
                    handler(target_id, parameters),
                    timeout=float(runbook.timeout_seconds),
                )
            except asyncio.TimeoutError:
                return {
                    "execution_status": "FAILED",
                    "execution_mode": "isolated_demo",
                    "output": f"Execution timed out after {runbook.timeout_seconds}s.",
                    "error_reason": "EXECUTION_TIMEOUT",
                    "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
                    "is_mock": False,
                }
            except Exception as exc:
                logger.error(
                    "Isolated recovery handler failed",
                    extra={"extra_data": {"execution_id": execution_id, "error": type(exc).__name__}},
                )
                return {
                    "execution_status": "FAILED",
                    "execution_mode": "isolated_demo",
                    "output": f"Execution failed: {type(exc).__name__}",
                    "error_reason": type(exc).__name__,
                    "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
                    "is_mock": False,
                }

        is_dry_run = bool(res.get("is_dry_run", False))
        return {
            "execution_status": res.get("execution_status", "FAILED"),
            "execution_mode": "dry_run" if is_dry_run else "isolated_demo",
            "output": str(res.get("output", ""))[:MAX_OUTPUT_CHARS],
            "error_reason": res.get("error_reason"),
            "duration_ms": max(1, int((time.perf_counter() - start) * 1000)),
            "is_mock": False,
            "is_dry_run": is_dry_run,
            "is_diagnostic": bool(res.get("is_diagnostic", False)),
        }


recovery_executor = RecoveryExecutor()
