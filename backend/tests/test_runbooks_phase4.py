"""Phase 4 authoritative JSON runbook registry, validation, disabled-runbook, and consistency tests."""

import json
import pytest

from app.services.runbook_integration_service import (
    DEFAULT_REGISTRY_PATH,
    RunbookIntegrationService,
    RunbookRegistryError,
    load_runbook_registry,
)


def test_authoritative_registry_loads_and_matches_ai_agent():
    runbooks, aliases = load_runbook_registry(DEFAULT_REGISTRY_PATH)
    assert set(runbooks.keys()) == {"SYS-001", "CPU-001", "DB-001", "MEM-001", "APP-001", "STORAGE-001", "NET-001"}
    assert aliases["SERVER-001"] == "SYS-001"
    assert aliases["MEMORY-001"] == "MEM-001"
    assert runbooks["CPU-001"].requires_approval is True
    for rb in runbooks.values():
        assert rb.verification.procedure
        assert rb.verification.expected_condition
        assert rb.version


def test_registry_rejects_duplicate_ids_and_invalid_entries(tmp_path):
    base = json.loads(DEFAULT_REGISTRY_PATH.read_text(encoding="utf-8"))

    # Duplicate ID
    dup_path = tmp_path / "dup.json"
    dup_data = {**base, "runbooks": [base["runbooks"][0], base["runbooks"][0]]}
    dup_path.write_text(json.dumps(dup_data), encoding="utf-8")
    with pytest.raises(RunbookRegistryError, match="Duplicate"):
        load_runbook_registry(dup_path)

    # Unknown action_identifier
    bad_action_path = tmp_path / "bad_action.json"
    bad_rb = {**base["runbooks"][0], "action_identifier": "rm_rf_everything"}
    bad_action_path.write_text(json.dumps({**base, "runbooks": [bad_rb]}), encoding="utf-8")
    with pytest.raises(RunbookRegistryError, match="action_identifier"):
        load_runbook_registry(bad_action_path)

    # High-risk bypassing approval
    bad_policy_path = tmp_path / "bad_policy.json"
    bad_policy_rb = {**base["runbooks"][0], "risk_level": "HIGH", "requires_approval": False}
    bad_policy_path.write_text(json.dumps({**base, "runbooks": [bad_policy_rb]}), encoding="utf-8")
    with pytest.raises(RunbookRegistryError, match="requires_approval"):
        load_runbook_registry(bad_policy_path)

    # Corrupted JSON
    corrupt_path = tmp_path / "corrupt.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(RunbookRegistryError, match="Invalid JSON"):
        load_runbook_registry(corrupt_path)


def test_disabled_runbook_and_nested_parameters_rejected(client, operator_headers, tmp_path):
    from app.services import execution_service as exec_mod

    inc = client.post(
        "/api/incidents",
        json={"title": "Test", "description": "Desc", "severity": "LOW", "auto_analyze": False},
        headers=operator_headers,
    ).json()["data"]

    # Nested dict parameter rejected
    nested = client.post(
        "/api/runbooks/execute",
        json={"incident_id": inc["id"], "runbook_id": "MEM-001", "parameters": {"target_service": {"nested": "x"}}},
        headers=operator_headers,
    )
    assert nested.status_code == 422

    # Disabled runbook cannot be executed
    base = json.loads(DEFAULT_REGISTRY_PATH.read_text(encoding="utf-8"))
    for rb in base["runbooks"]:
        if rb["id"] == "MEM-001":
            rb["enabled"] = False
    disabled_path = tmp_path / "disabled.json"
    disabled_path.write_text(json.dumps(base), encoding="utf-8")

    custom_service = RunbookIntegrationService(disabled_path)
    orig = exec_mod.runbook_integration_service
    exec_mod.runbook_integration_service = custom_service
    try:
        resp = client.post(
            "/api/runbooks/execute",
            json={"incident_id": inc["id"], "runbook_id": "MEM-001"},
            headers=operator_headers,
        )
        assert resp.status_code == 403
    finally:
        exec_mod.runbook_integration_service = orig


def test_catalog_reports_only_policy_eligible_targets(client, operator_headers):
    catalog = client.get("/api/runbooks", headers=operator_headers).json()["data"]
    items = {runbook["id"]: runbook for runbook in catalog}
    assert items["CPU-001"]["eligible_targets"] == ["demo-worker"]
    assert items["DB-001"]["eligible_targets"] == ["demo-db"]
    assert "host" not in items["CPU-001"]["eligible_targets"]
    assert "host" not in items["DB-001"]["eligible_targets"]
    assert "demo-web" in items["SYS-001"]["eligible_targets"]

    detail = client.get("/api/runbooks/CPU-001", headers=operator_headers)
    assert detail.status_code == 200
    assert detail.json()["data"]["eligible_targets"] == ["demo-worker"]
