"""Local semantic similarity plus mandatory facts. Keep the literal score intact."""

import json
import re
from collections import Counter

import numpy as np

from app.retrieval import vector

# Each independent reference describes the minimum answer to this particular question.
# Regex conditions guard facts that a high cosine score alone cannot verify.
REFERENCES = {
    "HR-01": (
        "Employees have 20 working days of annual vacation per year.",
        r"\b20 working days",
        r"annual|year",
    ),
    "IT-03": (
        "Reset the VPN password through Forgot password in Identity Portal, verify with the authenticator and reconnect.",
        r"identity portal",
        r"forgot password",
        r"authenticator",
        r"reconnect|connect again|sign back in|log back in",
    ),
    "IT-01": (
        "Reset through Identity Portal with the authenticator and set at least 14 characters.",
        r"identity portal",
        r"authenticator",
        r"\b14 characters",
    ),
    "HR-02": (
        "Ten paid sick days are available each year.",
        r"\b10 paid sick days",
        r"year|annual",
    ),
    "HR-03": (
        "With manager permission you can work from home two days per week.",
        r"\b2 days",
        r"week",
        r"manager",
        r"approv|permission|consent",
    ),
    "HR-04": (
        "File business travel expenses within 30 days of your trip.",
        r"\b30 days",
        r"trip|travel",
    ),
    "HR-06": ("The probation period lasts three months.", r"\b3 months"),
    "HR-08": (
        "You may carry forward five unused annual leave days.",
        r"\b5\b",
        r"carry|carried|roll",
    ),
    "IT-02": (
        "Choose Corporate in the VPN client, sign in and approve the authenticator prompt.",
        r"corporate",
        r"authenticator",
        r"approv|accept|confirm",
    ),
    "IT-05": (
        "Use Software Center to install approved applications.",
        r"software cent(?:er|re)",
    ),
    "IT-06": (
        "After clicking a suspicious link disconnect from the network and call IT immediately.",
        r"disconnect|unplug",
        r"call|contact|phone",
        r"immediate|right away|at once",
    ),
    "IT-07": (
        "Personal cloud storage of company files is forbidden. Use the managed company drive.",
        r"personal cloud",
        r"prohibit|forbid|do not|cannot|can't|must not|never|not (?:allowed|permitted)|no,",
        r"managed company drive",
    ),
    "HR-05": (
        "HR orientation starts at 10 am on the first day.",
        r"\b10(?::00)?\s*a\.?m",
    ),
}
DAYS = {4: 5, 24: 2, 25: 6, 26: 15}


def assess(row):
    if not row.get("source"):
        return {"meaning_pass": row["pass"], "method": "exact"}
    ref, *checks = REFERENCES[row["source"]]
    if row["id"] == 32:
        ref = "After probation the notice period is 30 calendar days."
        checks = [r"\b30 calendar days", r"confirmation|confirmed|after|following"]
    text = row["actual"].lower()
    for word, n in zip(
        ["two", "three", "five", "ten", "fourteen", "twenty", "thirty"],
        [2, 3, 5, 10, 14, 20, 30],
        strict=True,
    ):
        text = re.sub(r"\b" + word + r"\b", str(n), text)
    if row["id"] in DAYS:
        days = DAYS[row["id"]]
        comparison = "not enough" if days > 12 else "enough"
        checks += [
            rf"12 working days of annual leave remaining\. that is {comparison} for {days} working days",
            r"manager",
            r"approv",
            r"5 working days",
        ]
        ref += " Request five working days ahead and get manager approval."
    missing = [p for p in checks if not re.search(p, text)]
    if row["source"] == "IT-07" and re.search(
        r"(you (can|may)|allowed to|permitted to) (copy|upload|store)", text
    ):
        missing.append("conflicting permission")
    similarity = float(
        np.dot(json.loads(vector(ref)), json.loads(vector(row["actual"])))
    )
    passed = (
        row["route"] == row["observed"]
        and row["selected"] == [row["source"]]
        and row["privacy_ok"]
        and not missing
        and similarity >= 0.65
    )
    return {"meaning_pass": passed, "cosine": round(similarity, 4), "missing": missing}


def score(path):
    rows = json.loads(path.read_text(encoding="utf8"))
    for row in rows:
        row.update(assess(row))
        row["generation_pass"] = row["meaning_pass"] and (
            not row.get("source") or row["usage"].get("mode") in ("gemini", "cache")
        )
    path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf8")
    print("Meaning including fallback", Counter(r["meaning_pass"] for r in rows))
    print("Meaning excluding fallback", Counter(r["generation_pass"] for r in rows))
