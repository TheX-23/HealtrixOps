"""Runbook knowledge base loader and strict policy validator."""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

KNOWLEDGE_PATH = Path(__file__).resolve().parent.parent / "knowledge" / "runbooks.json"


class RunbookSelector:
    """Loads registered runbooks and enforces runbook/approval policies."""

    def __init__(self, knowledge_path: Path = KNOWLEDGE_PATH) -> None:
        with open(knowledge_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        self._runbooks: Dict[str, Dict[str, Any]] = {
            rb["id"]: rb for rb in data.get("runbooks", [])
        }

    def list_runbooks(self) -> List[Dict[str, Any]]:
        return list(self._runbooks.values())

    def get_runbook(self, runbook_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not runbook_id:
            return None
        return self._runbooks.get(runbook_id.strip().upper())

    def is_valid_runbook(self, runbook_id: Optional[str]) -> bool:
        return self.get_runbook(runbook_id) is not None

    def enforce_policy(self, raw_analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate runbook_id against the knowledge base.
        If valid, enforce the runbook's risk_level and requires_approval policy.
        If invalid/invented, reject the runbook_id (set to None) and require approval.
        """
        rb = self.get_runbook(raw_analysis.get("runbook_id"))
        if rb is None:
            raw_analysis["runbook_id"] = None
            raw_analysis["requires_approval"] = True
            return raw_analysis

        raw_analysis["runbook_id"] = rb["id"]
        # Never allow AI to bypass runbook approval or downgrade risk
        if rb.get("requires_approval", True):
            raw_analysis["requires_approval"] = True
        if rb.get("risk_level") in ("HIGH", "CRITICAL"):
            raw_analysis["risk_level"] = rb["risk_level"]
            raw_analysis["requires_approval"] = True
        return raw_analysis


runbook_selector = RunbookSelector()
