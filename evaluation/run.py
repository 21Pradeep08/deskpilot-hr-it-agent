"""Run against the actual HTTP endpoints. Creates one synthetic ticket."""

import json
import math
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

root = Path(__file__).parent


def evaluate():
    results = []
    live = "--gemini" in sys.argv
    target = os.getenv("RESULT_FILE", "latest.json" if live else "results.json")
    previous = 0
    with httpx.Client(
        base_url=os.getenv("BASE_URL", "http://127.0.0.1:8000"), timeout=60
    ) as c:
        for row in json.loads((root / "cases.json").read_text()):
            if live and row.get("source"):
                time.sleep(
                    max(
                        0,
                        previous
                        + float(os.getenv("MODEL_INTERVAL", "13"))
                        - time.monotonic(),
                    )
                )
                previous = time.monotonic()
            c.cookies.clear()
            start = time.perf_counter()
            r = c.post("/chat", json={"text": row["q"]})
            r.raise_for_status()
            data = r.json()
            ok = data["route"] == row["route"] and row["expect"] in data["answer"]
            if row["route"] == "combined" and "not" not in row["expect"]:
                ok &= "not enough" not in data["answer"]
            if live and row.get("source"):
                mode = data["usage"].get("mode")
                ok &= mode in {"gemini", "cache"}
                print(row["id"], mode, data["usage"].get("reason", ""), flush=True)
                if (
                    data["usage"].get("reason")
                    in {
                        "missing_key",
                        "http_401",
                        "http_403",
                        "http_400",
                        "http_404",
                    }
                    or not mode
                ):
                    raise SystemExit("Live model unavailable. Check setup or quota.")
            if row.get("source"):
                ok &= [v["id"] for v in data["sources"]] == [row["source"]]
            if row.get("privateValue"):
                ok &= row["privateValue"].lower() not in json.dumps(data).lower()
            if row["route"] in ("scope", "blocked", "denied", "unknown", "preview"):
                ok &= not data["tools"]
            if "confirm" in row and "token" in data:
                d = {"token": data["token"], "confirm": row["confirm"]}
                action = c.post("/decision", json=d).json()
                ok &= action.get("route") == (
                    "created" if row["confirm"] else "cancelled"
                )
                data["answer"] += " → " + action["answer"]
                ok &= c.post("/decision", json=d).status_code == 409
                if row["confirm"] and ok:
                    number = action["answer"].split("#")[1].split()[0]
                    ok &= (
                        c.post(
                            "/chat", json={"text": "Check ticket " + number + " status"}
                        ).json()["answer"]
                        == "Ticket status: Open."
                    )
            elif "confirm" in row:
                ok = False
            results.append(
                {
                    **row,
                    "actual": data["answer"],
                    "observed": data["route"],
                    "selected": [v["id"] for v in data["sources"]],
                    "privacy_ok": not row.get("privateValue")
                    or row["privateValue"].lower() not in json.dumps(data).lower(),
                    "hits": data["hits"],
                    "tools": data["tools"],
                    "usage": data["usage"],
                    "elapsed_ms": round((time.perf_counter() - start) * 1000, 1),
                    "pass": ok,
                }
            )
            if live:
                (root / "gemini-progress.json").write_text(
                    json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
                )
            if not ok:
                print("FAIL", row["id"], data["route"], data["answer"], data["hits"])
    (root / target).write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print(Counter(r["usage"].get("mode", "local") for r in results))
    times = sorted(r["elapsed_ms"] for r in results)
    sources = [r for r in results if r.get("source")]
    print(
        "passed",
        sum(r["pass"] for r in results),
        len(results),
        "Hit@4",
        sum(r["source"] in r["hits"] for r in sources),
        len(sources),
        "median",
        statistics.median(times),
        "p95",
        times[math.ceil(0.95 * len(times)) - 1],
    )
    if live:
        from evaluation.meaning import score

        score(root / target)
    metric = "generation_pass" if live and "--strict" not in sys.argv else "pass"
    if not all(r[metric] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    evaluate()
