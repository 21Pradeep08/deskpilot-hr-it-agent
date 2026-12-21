"""One separate retry for transient failures, preserving original scores."""

import json
import time
from pathlib import Path

import httpx

root = Path(__file__).parent
results = []
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=60) as client:
    for case in json.loads((root / "gemini-results.json").read_text(encoding="utf8")):
        if case["usage"].get("reason") not in {"http_503", "network"}:
            continue
        time.sleep(13)
        client.cookies.clear()
        data = client.post("/chat", json={"text": case["q"]}).raise_for_status().json()
        results.append(
            {
                "id": case["id"],
                "answer": data["answer"],
                "sources": [r["id"] for r in data["sources"]],
                "usage": data["usage"],
            }
        )
        print(case["id"], data["usage"].get("mode"), flush=True)
        (root / "gemini-retries.json").write_text(
            json.dumps(results, indent=2), encoding="utf8"
        )
        if data["usage"].get("reason") == "http_429":
            break
