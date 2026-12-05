def test_copilot_stream_and_conversation_isolation(
    client, admin_headers, operator_headers, monkeypatch
):
    from app.routes import chat

    def local_reply(history, db):
        assert history[-1] == {"role": "user", "content": "Local test prompt"}
        yield {"type": "meta", "provider": "local-test", "tools_used": []}
        yield {"type": "token", "content": "Local test response"}
        yield {"type": "done", "provider": "local-test", "tools_used": []}

    monkeypatch.setattr(chat, "stream_reply", local_reply)
    session = {"X-Session-ID": "copilot-test-browser"}
    headers = {**admin_headers, **session}
    request = {"message": "Local test prompt"}
    assert client.get("/api/chat/conversations", headers=session).status_code == 401

    stream = client.post("/api/chat/stream", json=request, headers=headers)
    assert stream.status_code == 200
    assert stream.headers["content-type"].startswith("text/event-stream")
    assert '"type": "done"' in stream.text
    assert "Local test response" in stream.text

    conversations = client.get("/api/chat/conversations", headers=headers).json()["data"]
    assert len(conversations) == 1
    url = f"/api/chat/conversations/{conversations[0]['id']}"
    messages = client.get(f"{url}/messages", headers=headers).json()["data"]
    assert [(row["role"], row["content"]) for row in messages] == [
        ("user", "Local test prompt"), ("assistant", "Local test response"),
    ]

    assert client.get(f"{url}/messages", headers={**operator_headers, **session}).status_code == 404
    assert client.delete(url, headers={**headers, "X-Session-ID": "another-browser-session"}).status_code == 404
    assert client.delete(url, headers=headers).status_code == 200
    assert client.get(f"{url}/messages", headers=headers).status_code == 404
