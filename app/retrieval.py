"""Short, self-contained handbook sections are the retrieval and citation unit."""

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import onnxruntime as ort
import psycopg
from tokenizers import Tokenizer


@lru_cache
def encoder():
    root = Path("models/bge-small-en-v1.5-onnx-q")
    tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=512)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return tokenizer, ort.InferenceSession(
        str(root / "model_optimized.onnx"), options, providers=["CPUExecutionProvider"]
    )


def vector(text):
    tokenizer, model = encoder()
    enc = tokenizer.encode(text)
    inputs = {
        "input_ids": [enc.ids],
        "attention_mask": [enc.attention_mask],
        "token_type_ids": [enc.type_ids],
    }
    result = model.run(
        None,
        {
            key.name: np.asarray(inputs[key.name], dtype=np.int64)
            for key in model.get_inputs()
        },
    )[0]
    cls = result[0, 0] if result.ndim == 3 else result[0]
    return str((cls / np.linalg.norm(cls)).tolist())


def sections():
    for path in sorted(Path("data").glob("*.md")):
        header, *parts = path.read_text(encoding="utf8").split("\n## ")
        for part in parts:
            heading, body = part.strip().split("\n", 1)
            key, title = heading.split(" ", 1)
            yield key, f"{header.split(' • synthetic')[0][2:]} / {title}", body


def ingest():
    rows = [
        (key, title, body, vector(title + " " + body))
        for key, title, body in sections()
    ]
    if not rows:
        raise ValueError("Missing handbook")
    with psycopg.connect(os.environ["ADMIN_DSN"]) as db:
        db.execute(Path("db/init.sql").read_text())
        for role in ("desk", "reader"):
            password = os.environ["PG_" + role.upper()]
            db.execute(
                psycopg.sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                    psycopg.sql.Identifier(role), psycopg.sql.Literal(password)
                )
            )
        db.execute("DELETE FROM policies")
        with db.cursor() as cur:
            cur.executemany("INSERT INTO policies VALUES (%s,%s,%s,%s::vector)", rows)


def search(question):
    with psycopg.connect(os.environ["READER_DSN"], connect_timeout=4) as db:
        rows = db.execute(
            "SELECT id,title,body,1-(embedding <=> %s::vector) AS score FROM policies ORDER BY score DESC LIMIT 4",
            (vector(question),),
        ).fetchall()
    return [
        {"id": k, "title": t, "body": b, "score": round(s, 4)} for k, t, b, s in rows
    ]


if __name__ == "__main__":
    ingest()
