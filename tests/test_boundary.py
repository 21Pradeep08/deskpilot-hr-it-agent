import pytest
from fastapi.testclient import TestClient

from app.boundary import ServiceAuth
from app.gemini import supported
from app.main import app
from app.safety import redact


def test_mcp_auth(monkeypatch):
    monkeypatch.setenv("MCP_TOKEN", "a" * 48)
    with TestClient(ServiceAuth(app)) as client:
        assert client.get("/health").status_code == 401
        assert (
            client.get(
                "/health", headers={"Authorization": "Bearer " + "a" * 48}
            ).status_code
            == 200
        )


def test_fail_closed(monkeypatch):
    monkeypatch.delenv("MCP_TOKEN", raising=False)
    with pytest.raises((KeyError, RuntimeError)):
        ServiceAuth(app)


def test_input_bounds():
    with TestClient(app) as c:
        assert (
            c.post("/reset", headers={"Origin": "https://example.invalid"}).status_code
            == 403
        )
        assert c.post("/chat", content=b"x" * 17000).status_code == 413
        assert c.post("/voice", content=b"x" * 4100001).status_code == 413
        assert (
            c.post("/decision", json={"token": "abc", "confirm": "yes"}).status_code
            == 422
        )


def test_ticket_negation():
    with TestClient(app) as c:
        assert (
            "token"
            not in c.post("/chat", json={"text": "Do not create a ticket"}).json()
        )


def test_sensitive_patterns():
    assert "abc123" not in redact("My API key is abc123.")
    assert "123-45-6789" not in redact("SSN 123-45-6789")


def test_not_approved():
    policy = "Annual leave requests require manager approval."
    assert not supported("Your annual leave is approved.", policy, policy)
