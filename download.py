"""Download public model artifacts. Refuse to load changed files silently."""

import hashlib
import json
import shutil
from pathlib import Path
from urllib.request import urlopen

for name, digest in json.loads(Path("models.json").read_text()).items():
    path = Path("models") / name
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
        continue
    path.parent.mkdir(exist_ok=True, parents=True)
    model, file = name.split("/")
    owner = "Systran" if model.startswith("faster") else "Qdrant"
    url = f"https://huggingface.co/{owner}/{model}/resolve/main/{file}"
    temp = path.with_suffix(".part")
    print(f"Downloading {name}", flush=True)
    with urlopen(url, timeout=180) as remote, temp.open("wb") as out:
        shutil.copyfileobj(remote, out)
    if hashlib.sha256(temp.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected model digest: " + name)
    temp.replace(path)
