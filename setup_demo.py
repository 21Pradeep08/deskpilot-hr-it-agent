"""Generate per-installation Compose secrets without printing or replacing existing keys."""

import os
import secrets
from pathlib import Path

path = Path(".env")
keys = (
    {
        line.split("=", 1)[0].strip()
        for line in path.read_text(encoding="utf-8-sig").splitlines()
    }
    if path.exists()
    else set()
)
missing = [
    k for k in ("PG_ADMIN", "PG_READER", "PG_DESK", "MCP_TOKEN") if k not in keys
]
if missing:
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600),
        "a",
        encoding="utf8",
    ) as f:
        f.write("\n" + "".join(f"{k}={secrets.token_hex(32)}\n" for k in missing))
