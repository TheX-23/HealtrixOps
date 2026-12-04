"""Phase 4 authoritative runbook registry and matching tests for ai-agent."""

import json
import pytest

from app.services.runbook_selector import RunbookSelector, SHARED_REGISTRY_PATH


def test_ai_agent_uses_shared_authoritative_registry():
    selector = RunbookSelector()
    shared = json.loads(SHARED_REGISTRY_PATH.read_text(encoding="utf-8"))
    assert len(selector.list_runbooks()) == len(shared["runbooks"])
    assert selector.get_runbook("SERVER-001")["id"] == "SYS-001"
    assert selector.get_runbook("CPU-001")["requires_approval"] is True


def test_selector_rejects_duplicate_and_matches_by_category(tmp_path):
    shared = json.loads(SHARED_REGISTRY_PATH.read_text(encoding="utf-8"))
    dup_path = tmp_path / "dup.json"
    dup_path.write_text(
        json.dumps({**shared, "runbooks": [shared["runbooks"][0], shared["runbooks"][0]]}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate"):
        RunbookSelector(dup_path)

    selector = RunbookSelector()
    assert selector.match_runbook("DATABASE", target="demo-db")["id"] == "DB-001"
    assert selector.match_runbook("UNKNOWN") is None
