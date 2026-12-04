"""Authoritative runbook knowledge base loader, validator, and strict policy enforcer."""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

SHARED_REGISTRY_PATH = Path(__file__).resolve().parents[3] / "shared" / "runbooks.json"
LEGACY_KNOWLEDGE_PATH = Path(__file__).resolve().parent.parent / "knowledge" / "runbooks.json"
VALID_RISK_LEVELS = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL"})


def _default_registry_path() -> Path:
    env_path = os.getenv("RUNBOOK_REGISTRY_PATH", "").strip()
    if env_path:
        return Path(env_path)
    if SHARED_REGISTRY_PATH.exists():
        return SHARED_REGISTRY_PATH
    return LEGACY_KNOWLEDGE_PATH


class RunbookSelector:
    """Loads the authoritative JSON runbook registry and enforces runbook/approval policies."""

    def __init__(self, knowledge_path: Optional[Path] = None) -> None:
        path = knowledge_path or _default_registry_path()
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if not isinstance(data, dict) or not isinstance(data.get("runbooks"), list):
            raise ValueError("Invalid runbook registry format: missing 'runbooks' list")

        self._runbooks: Dict[str, Dict[str, Any]] = {}
        for rb in data["runbooks"]:
            rb_id = str(rb.get("id") or "").strip().upper()
            if not rb_id:
                raise ValueError("Runbook entry missing 'id'")
            if rb_id in self._runbooks:
                raise ValueError(f"Duplicate runbook ID '{rb_id}' in registry")
            risk = str(rb.get("risk_level") or "").upper()
            if risk not in VALID_RISK_LEVELS:
                raise ValueError(f"Invalid risk_level '{risk}' for runbook '{rb_id}'")
            if risk in ("HIGH", "CRITICAL") and not bool(rb.get("requires_approval", False)):
                raise ValueError(f"High-risk runbook '{rb_id}' must require approval")
            self._runbooks[rb_id] = {**rb, "id": rb_id, "risk_level": risk}

        aliases_raw = data.get("aliases") or {}
        self._aliases: Dict[str, str] = {
            str(k).strip().upper(): str(v).strip().upper()
            for k, v in aliases_raw.items()
        }

    def list_runbooks(self, include_disabled: bool = False) -> List[Dict[str, Any]]:
        if include_disabled:
            return list(self._runbooks.values())
        return [rb for rb in self._runbooks.values() if rb.get("enabled", True)]

    def get_runbook(self, runbook_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not runbook_id:
            return None
        normalized = runbook_id.strip().upper()
        canonical = self._aliases.get(normalized, normalized)
        return self._runbooks.get(canonical)

    def is_valid_runbook(self, runbook_id: Optional[str]) -> bool:
        rb = self.get_runbook(runbook_id)
        return rb is not None and bool(rb.get("enabled", True))

    def match_runbook(
        self,
        category: Optional[str],
        target: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Match an enabled runbook by category and optional target; return None for unknown."""
        if not category or category.strip().upper() == "UNKNOWN":
            return None
        cat_upper = category.strip().upper()
        for rb in self.list_runbooks(include_disabled=False):
            supported = [c.upper() for c in rb.get("supported_categories", [rb.get("category", "")])]
            if cat_upper not in supported:
                continue
            targets = rb.get("applicable_targets") or []
            if target and targets and target not in targets:
                continue
            return rb
        return None

    def enforce_policy(self, raw_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate runbook_id against the authoritative registry.
        If valid & enabled, enforce authoritative risk_level and requires_approval policy.
        If invalid/invented/disabled, reject runbook_id (set to None) and require approval.
        """
        rb = self.get_runbook(raw_analysis.get("runbook_id"))
        if rb is None or not rb.get("enabled", True):
            raw_analysis["runbook_id"] = None
            raw_analysis["requires_approval"] = True
            return raw_analysis

        raw_analysis["runbook_id"] = rb["id"]
        if rb.get("requires_approval", True):
            raw_analysis["requires_approval"] = True
        if rb.get("risk_level") in ("HIGH", "CRITICAL"):
            raw_analysis["risk_level"] = rb["risk_level"]
            raw_analysis["requires_approval"] = True

        # Strip unknown recommended_parameters keys
        rec_params = raw_analysis.get("recommended_parameters")
        if isinstance(rec_params, dict):
            allowed_keys = set((rb.get("allowed_parameters") or {}).keys())
            raw_analysis["recommended_parameters"] = {
                k: v for k, v in rec_params.items() if k in allowed_keys
            }
        else:
            raw_analysis["recommended_parameters"] = {}

        return raw_analysis


runbook_selector = RunbookSelector()
