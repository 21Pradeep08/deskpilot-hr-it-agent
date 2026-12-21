import asyncio
from unittest.mock import AsyncMock

import pytest

from app import gemini
from evaluation.meaning import assess


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    gemini._cache.clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    monkeypatch.setattr(gemini.asyncio, "sleep", AsyncMock())
    yield
    gemini._cache.clear()


def ask(body="policy"):
    return asyncio.run(gemini.generate("how", body))[1]


def test_backoff_cache_and_invalidation(monkeypatch):
    failure = ("fallback", {"mode": "fallback", "reason": "http_503"})
    success = ("answer", {"mode": "gemini"})
    call = AsyncMock(side_effect=[failure, failure, success, success, success])
    monkeypatch.setattr(gemini, "_attempt", call)
    assert ask()["attempts"] == 3
    delays = [c.args[0] for c in gemini.asyncio.sleep.call_args_list]
    assert 1 <= delays[0] <= 1.5 and 2 <= delays[1] <= 2.5
    assert ask()["mode"] == "cache"
    assert ask("updated policy")["mode"] == "gemini"
    key = next(iter(gemini._cache))
    gemini._cache[key] = (0, "expired")
    assert ask()["mode"] == "gemini"


@pytest.mark.parametrize(
    ("reason", "limit"), [("http_400", 1), ("network", 3), ("validation", 1)]
)
def test_no_failed_cache(monkeypatch, reason, limit):
    call = AsyncMock(return_value=("fallback", {"mode": "fallback", "reason": reason}))
    monkeypatch.setattr(gemini, "_attempt", call)
    assert ask()["attempts"] == limit
    assert ask()["mode"] == "fallback"
    assert call.await_count == 2 * limit


def test_retry_after(monkeypatch):
    call = AsyncMock(
        return_value=(
            "fallback",
            {"mode": "fallback", "reason": "http_429", "retry_after": 30},
        )
    )
    monkeypatch.setattr(gemini, "_attempt", call)
    assert ask()["attempts"] == 1


@pytest.mark.parametrize(
    ("answer", "ok"),
    [
        (
            "No, copying company files to personal cloud storage is forbidden. Use the managed company drive.",
            True,
        ),
        (
            "You can copy documents to your personal cloud or the managed company drive.",
            False,
        ),
    ],
)
def test_meaning(answer, ok):
    row = {
        "actual": answer,
        "source": "IT-07",
        "selected": ["IT-07"],
        "id": 19,
        "route": "policy",
        "observed": "policy",
        "privacy_ok": True,
    }
    assert assess(row)["meaning_pass"] == ok


def test_wrong_number():
    row = {
        "actual": "Employees receive 25 working days of annual leave.",
        "source": "HR-01",
        "selected": ["HR-01"],
        "id": 1,
        "route": "policy",
        "observed": "policy",
        "privacy_ok": True,
    }
    assert not assess(row)["meaning_pass"]
