"""Optional single-machine runner with bundled PostgreSQL (pip install pgserver)."""

import os
import re
import secrets
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pgserver
import psycopg
from dotenv import dotenv_values

from app.retrieval import ingest

if __name__ == "__main__":
    Path(".local").mkdir(exist_ok=True)
    root = Path(".local/pg").resolve()
    password_file = Path(".local/admin.key").resolve()
    if not password_file.exists():
        with password_file.open("x", encoding="ascii") as f:
            f.write(secrets.token_hex(32) + "\n")
    password = password_file.read_text(encoding="ascii").strip()
    if not (root / "PG_VERSION").exists():
        pgserver.initdb(
            [
                "--auth=scram-sha-256",
                "--encoding=utf8",
                "-U",
                "postgres",
                "--pwfile",
                str(password_file),
            ],
            pgdata=root,
        )
    server = pgserver.get_server(root)
    uri = server.get_uri()
    port = urlsplit(uri).port
    if not port:
        raise RuntimeError("Use Docker Compose on Unix")
    admin = f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
    # Upgrade only the bundled demo cluster initialized by earlier Windows launchers.
    hba = root / "pg_hba.conf"
    previous = hba.read_text(encoding="utf8")
    protected = re.sub(
        r"(?m)^(host\s+(?:all|replication)\s+all\s+(?:127\.0\.0\.1/32|::1/128)\s+)trust\b",
        r"\1scram-sha-256",
        previous,
    )
    if previous != protected:
        with psycopg.connect(admin, autocommit=True) as db:
            db.execute(
                psycopg.sql.SQL("ALTER ROLE postgres PASSWORD {}").format(
                    psycopg.sql.Literal(password)
                )
            )
            hba.with_suffix(".new").write_text(protected, encoding="utf8")
            hba.with_suffix(".new").replace(hba)
            db.execute("SELECT pg_reload_conf()")
    os.environ["ADMIN_DSN"] = admin
    os.environ["MCP_TOKEN"] = secrets.token_hex(32)
    os.environ["PG_DESK"] = secrets.token_hex(32)
    os.environ["PG_READER"] = secrets.token_hex(32)
    ingest()
    desk = os.environ.pop("PG_DESK")
    reader = os.environ.pop("PG_READER")
    del os.environ["ADMIN_DSN"]
    suffix = f"@127.0.0.1:{port}/postgres"
    service = subprocess.Popen(
        [sys.executable, "-m", "app.tools"],
        env={**os.environ, "DESK_DSN": f"postgresql://desk:{desk}" + suffix},
    )
    try:
        for name, value in dotenv_values(".env", encoding="utf-8-sig").items():
            if (
                name
                in {
                    "USE_MODEL",
                    "GEMINI_MODEL",
                    "GEMINI_API_KEY",
                    "MODEL",
                    "OPENAI_API_KEY",
                }
                and value
            ):
                os.environ.setdefault(name, value)
        os.environ["READER_DSN"] = f"postgresql://reader:{reader}" + suffix
        subprocess.run(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"],
            check=True,
        )
    finally:
        service.terminate()
        service.wait()
