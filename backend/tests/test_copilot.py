"""Copilot access follows interactive role and conversation ownership."""

import pytest


@pytest.mark.parametrize("role", ["monitoring", "executor"])
def test_copilot_rejects_service_accounts(client, role):
    response = client.get(
        "/api/chat/conversations",
        headers={
            "X-Session-ID": "copilot-test-session",
            "Authorization": f"Bearer test-{role}-token",
        },
    )
    assert response.status_code == 403


def test_copilot_sessions_are_isolated_by_identity(client, admin_headers, operator_headers):
    session = {"X-Session-ID": "copilot-test-session"}
    assert client.get("/api/chat/conversations", headers=session).status_code == 401

    response = client.post(
        "/api/chat/conversations",
        headers={**session, **admin_headers},
        json={"title": "Administrator conversation"},
    )
    assert response.status_code == 200
    conversation_id = response.json()["data"]["id"]

    response = client.get("/api/chat/conversations", headers={**session, **operator_headers})
    assert response.json()["data"] == []
    response = client.get(
        f"/api/chat/conversations/{conversation_id}/messages",
        headers={**session, **operator_headers},
    )
    assert response.status_code == 404
    response = client.get(
        f"/api/chat/conversations/{conversation_id}/messages",
        headers={**session, **admin_headers},
    )
    assert response.status_code == 200
