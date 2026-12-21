"""Pass a directory with voice1.wav ... voice6.wav. Does not store audio."""

import json
import sys
import time
from pathlib import Path

import httpx

rows = []
live = "--gemini" in sys.argv
last = 0
with httpx.Client(base_url="http://127.0.0.1:8000", timeout=60) as c:
    for i, expect in enumerate(
        ["HR-02", "IT-03", "balance", "blocked", "scope", "combined"], 1
    ):
        if live and i in (1, 2, 6):
            time.sleep(max(0, last + 13 - time.monotonic()))
            last = time.monotonic()
        start = time.perf_counter()
        r = c.post(
            "/voice",
            files={
                "audio": (
                    "clip.wav",
                    (Path(sys.argv[1]) / f"voice{i}.wav").read_bytes(),
                    "audio/wav",
                )
            },
        )
        r.raise_for_status()
        data = r.json()
        actual = (
            data["sources"][0]["id"] if data["route"] == "policy" else data["route"]
        )
        rows.append(
            {
                "transcript": data["transcript"],
                "expected": expect,
                "actual": actual,
                "ms": round(1000 * (time.perf_counter() - start)),
                "answer": data["answer"],
                "usage": data["usage"],
                "passed": actual == expect
                and (
                    not live
                    or i not in (1, 2, 6)
                    or data["usage"].get("mode") in {"cache", "gemini"}
                ),
            }
        )
print(rows)
Path(
    "evaluation/resilient-voice.json" if live else "evaluation/voice-results.json"
).write_text(json.dumps(rows, indent=2))
if not all(r["passed"] for r in rows):
    raise SystemExit(1)
