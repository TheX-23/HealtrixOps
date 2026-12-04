"""Authoritative JSON-based runbook registry, validator, and execution adapter."""

import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import httpx
from fastapi import HTTPException, status

from app.config import settings
from app.schemas.execution import RunbookInfo
from app.utils.logger import logger

ALLOWLISTED_ACTIONS = frozenset(
    {
        "docker_restart_server",
        "mitigate_high_cpu_process",
        "docker_restart_database",
        "flush_memory_cache",
        "docker_restart_app_service",
        "cleanup_disk_storage",
        "diagnose_network_connectivity",
    }
)
VALID_RISK_LEVELS = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})
SAFE_IDENTIFIER_PATTERN = r"^[a-zA-Z0-9._-]+$"
_SHELL_META_CHARS = frozenset({";", "|", "&", "`", "$", ">", "<"})

DEFAULT_REGISTRY_PATH = Path(__file__).resolve().parents[3] / "shared" / "runbooks.json"


class RunbookRegistryError(RuntimeError):
    """Raised when the authoritative runbook JSON registry fails validation."""


def _validate_param_default(param_name: str, spec: Any) -> None:
    default = spec.default
    if default is None:
        return
    if spec.type == "string":
        if not isinstance(default, str) or any(ch in default for ch in _SHELL_META_CHARS):
            raise RunbookRegistryError(f"Unsafe string default for parameter '{param_name}'")
    elif spec.type == "integer":
        if isinstance(default, bool) or not isinstance(default, int):
            raise RunbookRegistryError(f"Invalid integer default for parameter '{param_name}'")
    elif spec.type == "number":
        if isinstance(default, bool) or not isinstance(default, (int, float)):
            raise RunbookRegistryError(f"Invalid numeric default for parameter '{param_name}'")
    elif spec.type == "boolean":
        if not isinstance(default, bool):
            raise RunbookRegistryError(f"Invalid boolean default for parameter '{param_name}'")


def load_runbook_registry(
    registry_path: Optional[Path] = None,
) -> tuple[Dict[str, RunbookInfo], Dict[str, str]]:
    """Load and strictly validate the authoritative JSON runbook registry."""
    path = registry_path or Path(
        os.getenv("RUNBOOK_REGISTRY_PATH", str(DEFAULT_REGISTRY_PATH))
    )
    if not path.exists():
        raise RunbookRegistryError(f"Runbook registry not found at {path}")

    try:
        raw_data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise RunbookRegistryError(f"Invalid JSON in runbook registry: {type(exc).__name__}") from exc

    if not isinstance(raw_data, dict) or not isinstance(raw_data.get("runbooks"), list):
        raise RunbookRegistryError("Runbook registry must contain a 'runbooks' list")

    runbooks: Dict[str, RunbookInfo] = {}
    for item in raw_data["runbooks"]:
        if not isinstance(item, dict):
            raise RunbookRegistryError("Each runbook entry must be a JSON object")
        rb_id = str(item.get("id") or "").strip().upper()
        if not rb_id:
            raise RunbookRegistryError("Runbook entry missing required 'id'")
        if rb_id in runbooks:
            raise RunbookRegistryError(f"Duplicate runbook ID '{rb_id}' in registry")

        risk = str(item.get("risk_level") or "").upper()
        if risk not in VALID_RISK_LEVELS:
            raise RunbookRegistryError(f"Invalid risk_level '{risk}' for runbook '{rb_id}'")

        action = str(item.get("action_identifier") or "").strip()
        if action not in ALLOWLISTED_ACTIONS:
            raise RunbookRegistryError(
                f"Unknown or non-allowlisted action_identifier '{action}' in runbook '{rb_id}'"
            )

        if risk in ("HIGH", "CRITICAL") and not bool(item.get("requires_approval", False)):
            raise RunbookRegistryError(
                f"High-risk runbook '{rb_id}' cannot bypass requires_approval=true"
            )

        if not isinstance(item.get("verification"), dict) or not item["verification"].get("procedure"):
            raise RunbookRegistryError(f"Runbook '{rb_id}' missing valid verification specification")

        try:
            rb_info = RunbookInfo.model_validate({**item, "id": rb_id, "risk_level": risk})
        except Exception as exc:
            raise RunbookRegistryError(f"Schema validation failed for '{rb_id}': {exc}") from exc

        for pname, pspec in rb_info.allowed_parameters.items():
            _validate_param_default(pname, pspec)

        runbooks[rb_id] = rb_info

    aliases_raw = raw_data.get("aliases") or {}
    if not isinstance(aliases_raw, dict):
        raise RunbookRegistryError("Registry 'aliases' must be a JSON object")
    aliases = {
        str(k).strip().upper(): str(v).strip().upper()
        for k, v in aliases_raw.items()
    }
    for alias, target in aliases.items():
        if target not in runbooks:
            raise RunbookRegistryError(f"Alias '{alias}' points to unknown runbook '{target}'")

    return runbooks, aliases


class RunbookIntegrationService:
    """Provides authoritative predefined runbooks and dispatches approved executions."""

    def __init__(self, registry_path: Optional[Path] = None) -> None:
        self._registry_path = registry_path
        self._runbooks, self._aliases = load_runbook_registry(registry_path)

    def reload(self, registry_path: Optional[Path] = None) -> None:
        self._runbooks, self._aliases = load_runbook_registry(registry_path or self._registry_path)

    def list_runbooks(self) -> List[RunbookInfo]:
        return list(self._runbooks.values())

    def get_runbook(self, runbook_id: str) -> Optional[RunbookInfo]:
        normalized = runbook_id.strip().upper()
        canonical = self._aliases.get(normalized, normalized)
        return self._runbooks.get(canonical)

    def validate_parameters(
        self, runbook: RunbookInfo, parameters: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Validate and normalize caller-supplied runbook parameters against the registry schema."""
        supplied = parameters or {}
        if not isinstance(supplied, dict):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Runbook parameters must be a JSON object.",
            )

        schema = runbook.allowed_parameters
        unknown_keys = sorted(set(supplied.keys()) - set(schema.keys()))
        if unknown_keys:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Unsupported parameter(s) for runbook '{runbook.id}': {unknown_keys}",
            )

        validated: Dict[str, Any] = {}
        for name, spec in schema.items():
            if name not in supplied or supplied[name] is None:
                if spec.required:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Missing required parameter '{name}' for runbook '{runbook.id}'.",
                    )
                if spec.default is not None:
                    validated[name] = spec.default
                continue

            val = supplied[name]
            if isinstance(val, (dict, list)):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Nested objects/arrays are not permitted for parameter '{name}'.",
                )

            if spec.type == "string":
                if not isinstance(val, str):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' must be a string.",
                    )
                if any(ch in val for ch in _SHELL_META_CHARS):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' contains disallowed characters.",
                    )
                if spec.max_length is not None and len(val) > spec.max_length:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' exceeds max length {spec.max_length}.",
                    )
                if spec.pattern and not re.fullmatch(spec.pattern, val):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' contains invalid characters.",
                    )
            elif spec.type == "integer":
                if isinstance(val, bool) or not isinstance(val, int):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' must be an integer.",
                    )
            elif spec.type == "number":
                if isinstance(val, bool) or not isinstance(val, (int, float)):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' must be a number.",
                    )
            elif spec.type == "boolean":
                if not isinstance(val, bool):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Parameter '{name}' must be a boolean.",
                    )

            if spec.allowed_values is not None and val not in spec.allowed_values:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Parameter '{name}' must be one of {spec.allowed_values}.",
                )
            if spec.min_value is not None and val < spec.min_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Parameter '{name}' must be >= {spec.min_value}.",
                )
            if spec.max_value is not None and val > spec.max_value:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Parameter '{name}' must be <= {spec.max_value}.",
                )

            validated[name] = val

        return validated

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
            "runbook_version": runbook.version,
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

        steps_log = "\n".join(f"  [OK] {step}" for step in runbook.steps)
        return {
            "execution_status": "SUCCESS",
            "output": (
                f"[SIMULATED / MOCK EXECUTION - Member 4 Docker engine not connected]\n"
                f"Runbook: {runbook.id} v{runbook.version} ({runbook.name})\n"
                f"Action Identifier: {runbook.action_identifier}\n"
                f"Steps:\n{steps_log}"
            ),
            "is_mock": True,
        }


runbook_integration_service = RunbookIntegrationService()
