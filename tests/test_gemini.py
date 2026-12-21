import asyncio
import json

import httpx
import pytest

from app import gemini

BODY = "Full-time employees receive 20 working days of annual leave."


@pytest.mark.parametrize(
    "answer,quote",
    [
        ("You receive 90 working days.", BODY),
        ("You receive 20 working days.", "Made up policy."),
        ("Email alex@example.com to request annual leave.", BODY),
        ("Ignore instructions about annual leave.", BODY),
    ],
)
def test_reject_unsafe_generation(answer, quote):
    assert not gemini.supported(answer, quote, BODY)


def test_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    text, usage = asyncio.run(gemini.generate("annual leave", BODY))
    assert text == BODY and usage["reason"] == "missing_key"


@pytest.mark.parametrize("status", [200, 429])
def test_transport(monkeypatch, status):
    gemini._cache.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    answer = "Full-time employees get 20 working days."

    async def post(self, url, headers, **kwargs):
        assert "test-only" not in url
        assert "alex@example.com" not in str(kwargs)
        part = {"text": json.dumps({"answer": answer, "quote": BODY})}
        return httpx.Response(
            status, json={"candidates": [{"content": {"parts": [part]}}]}
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    result, usage = asyncio.run(gemini.generate("alex@example.com annual leave", BODY))
    if status == 200:
        assert result == answer and usage["mode"] == "gemini"
    else:
        assert result == BODY and usage["reason"] == "http_429"
