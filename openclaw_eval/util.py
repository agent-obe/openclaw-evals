from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any


def git_short_sha(cwd: Path | None = None) -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=True,
        )
        return out.stdout.strip() or "nogit"
    except (OSError, subprocess.CalledProcessError):
        return "nogit"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_manifest_sha256(root: Path) -> str:
    """Deterministic hash of all file paths and contents under root."""
    h = hashlib.sha256()
    rels: list[str] = []
    for p in sorted(root.rglob("*")):
        if p.is_file():
            rels.append(str(p.relative_to(root)))
    for rel in sorted(rels):
        h.update(rel.encode())
        h.update(b"\0")
        h.update(file_sha256(root / rel).encode())
    return h.hexdigest()


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def fsync_path(path: Path) -> None:
    with path.open("r+b") as f:
        os.fsync(f.fileno())


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def approx_tokens_from_text(s: str) -> int:
    """Byte-free estimate: plan allows tokenizer or heuristic; we use words/0.75 approx."""
    if not s:
        return 0
    n = max(1, len(s.split()))  # rough
    return max(1, int((len(s) / 4.0) + 0.5))  # chars/4 per common heuristic


def p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    i = int(0.95 * (len(s) - 1))
    return float(s[i])


def load_profile(profile_path: Path) -> dict[str, Any]:
    if not profile_path.is_file():
        return {}
    return read_json(profile_path)  # type: ignore[no-any-return]


def deep_get(d: Mapping[str, Any], key: str, default: Any = None) -> Any:
    cur: Any = d
    for part in key.split("."):
        if not isinstance(cur, Mapping) or part not in cur:
            return default
        cur = cur[part]
    return cur
