"""Compare saved text benchmarks. Does not send requests."""

import json
import math
import statistics
from collections import Counter
from pathlib import Path


def summary(path):
    rows = json.loads(path.read_text(encoding="utf8"))
    policies = [r for r in rows if r.get("source")]
    usage = [r["usage"] for r in policies]
    attempts = sum(u.get("attempts", 0) for u in usage)
    durations = sorted(r["elapsed_ms"] for r in rows)
    return {
        "n": len(rows),
        "literal": sum(r["pass"] for r in rows),
        "meaning": sum(r["meaning_pass"] for r in rows),
        "meaning_excluding_fallback": sum(r["generation_pass"] for r in rows),
        "retrieved": sum(r["source"] in r["hits"] for r in policies),
        "responses": Counter(u.get("mode") for u in usage),
        "attempts": attempts,
        "extra_attempts": sum(max(0, u.get("attempts", 0) - 1) for u in usage),
        "recovered": sum(u["mode"] == "gemini" and u["attempts"] > 1 for u in usage),
        "errors": Counter(e for u in usage for e in u.get("transient_errors", [])),
        "reported_tokens": sum(u.get("total") or 0 for u in usage),
        "median_ms": statistics.median(durations),
        "p95_ms": durations[math.ceil(0.95 * len(rows)) - 1],
        "policy_median_ms": statistics.median(r["elapsed_ms"] for r in policies),
        "literal_misses": [r["id"] for r in rows if not r["pass"]],
        "semantic_misses": [r["id"] for r in rows if not r["meaning_pass"]],
    }


if __name__ == "__main__":
    for name in ("cold", "warm"):
        print(
            name,
            json.dumps(summary(Path(__file__).with_name(name + ".json")), indent=2),
        )
