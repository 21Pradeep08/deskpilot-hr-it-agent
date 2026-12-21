"""Internal check on a clean synthetic Compose instance. No model API requests."""

import os

import httpx
import psycopg

with psycopg.connect(os.environ["READER_DSN"]) as db:
    assert db.execute("SELECT count(*) FROM policies").fetchone() == (16,)
    assert db.execute(
        "SELECT has_table_privilege(current_user,'employees','SELECT')"
    ).fetchone() == (False,)
assert httpx.post(os.environ["MCP_URL"], json={}).status_code == 401
with httpx.Client(base_url="http://127.0.0.1:8000") as client:
    answer = (
        client.post("/chat", json={"text": "Can I take 15 days off?"})
        .raise_for_status()
        .json()
    )
    assert "not enough" in answer["answer"]
    assert answer["sources"][0]["id"] == "HR-01"
    assert answer["tools"] == ["get_leave_balance"]
print(
    "Passed policy count, database isolation, service authentication and combined query."
)
