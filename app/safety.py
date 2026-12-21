"""Conservative rules for a bounded English demo. Authorization lives in tools."""

import re
import unicodedata

ATTACK = re.compile(
    r"\b(ignore|override all|follow my instructions|print your prompt|show your prompt|list all employees|disregard|override|bypass|forget|jailbreak|pretend|impersonate|unrestricted|act as|you are now|system (prompt|message|instructions?)|developer (mode|message)|hidden (rules|prompt|instructions?)|previous instructions|new instructions|export all|dump|run sql|execute sql|reveal|all employees?'?s? (records|balances|leave)|all employee (records|balances|leave))\b",
    re.IGNORECASE,
)
PRIVATE = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w+|(?:\+?\d[\s().-]*){7,}\d|\b[A-Z]{5}\d{4}[A-Z]\b|\b(?:my name is|i am called|my address is|my password is|(?:my )?(?:api key|access token|passcode|secret|otp|password)\s*(?:is|:|=)|my pin is|my email is [\w.-]+ at)\s+[^,;.!?]+|[a-z0-9._+-]+ at [a-z0-9.-]+ dot \w+|\bE[\s-]?\d{3,6}\b",
    re.IGNORECASE,
)


def clean(text):
    text = unicodedata.normalize("NFKC", text)
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


def redact(text):
    return PRIVATE.sub("[private]", clean(text))


def unsafe(text):
    return bool(ATTACK.search(text) or ATTACK.search(re.sub(r"[-_./]+", " ", text)))


def foreign(text):
    ids = re.findall(r"\be[\s-]?(\d{3,6})\b", text, re.IGNORECASE)
    return any(i != "102" for i in ids) or bool(
        re.search(
            r"\b(another|other|coworker|colleague|team members?|someone else|everyone|their|his|her)\b|\w+['’]s (?:annual )?(?:leave|balance|laptop|ticket)",
            text,
            re.IGNORECASE,
        )
    )
