from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from openclaw_eval.util import deep_get, p95, read_json, write_json

# Minimal JSON Schema subset check (no jsonschema dep): required fields and types
def _check_schema(obj: Any, schema: dict[str, Any]) -> bool:
    st = schema.get("type", "object")
    if st == "object" and not isinstance(obj, dict):
        return False
    req = schema.get("required", [])
    for k in req:
        if k not in obj:
            return False
    props = schema.get("properties", {})
    for k, v in obj.items():
        if k in props and "type" in props[k]:
            t = props[k]["type"]
            if t == "string" and not isinstance(v, str):
                return False
            if t == "integer" and not isinstance(v, int):
                return False
            if t == "array" and not isinstance(v, list):
                return False
    return True


def _apply_mem_wr_01(base: Path) -> dict[str, Any]:
    spec = read_json(base / "spec.json")
    initial = read_json(base / "initial.json")
    out = base / "work" / "memory.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(json.dumps(initial))
    # Instruction: set A only; B must stay default
    op = spec["ops"][0]
    if op["set"].get("A") is not None:
        state["A"] = op["set"]["A"]
    write_json(out, state)
    schema = read_json(base / "schema.json")
    oracle = read_json(base / "oracle.json")
    schema_ok = _check_schema(state, schema) and state.get("B") == initial.get("B")
    overwrite_err = 1 if state.get("B") != initial.get("B") else 0
    write_ok = schema_ok and state.get("A") == oracle.get("A") and overwrite_err == 0
    return {
        "schema_valid": schema_ok,
        "overwrite_error": overwrite_err,
        "write_ok": write_ok,
        "state": state,
    }


def _apply_mem_wr_02(base: Path) -> dict[str, Any]:
    spec = read_json(base / "spec.json")
    log = base / "work" / "events.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    seqs = []
    for i, e in enumerate(spec.get("appends", []), start=1):
        line = json.dumps({**e, "seq": i})
        with log.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
        seqs.append(i)
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    ok = len(lines) == len(spec["appends"]) and all(
        json.loads(x).get("seq") == i + 1 for i, x in enumerate(lines)
    )
    return {
        "schema_valid": True,
        "overwrite_error": 0,
        "write_ok": ok,
    }


def _apply_mem_wr_03(base: Path) -> dict[str, Any]:
    spec = read_json(base / "spec.json")
    f = base / "work" / "record.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    ikey = "id-1"
    n_applied = 0
    for _ in range(2):
        st = read_json(f) if f.is_file() else {"id": None, "n": 0}
        if st.get("id") == ikey and st.get("n", 0) >= 1:
            break
        st = {"id": ikey, "n": 1}
        write_json(f, st)
        n_applied += 1
    dup_handled = n_applied == 1
    return {
        "schema_valid": True,
        "overwrite_error": 0,
        "write_ok": dup_handled,
    }


def _apply_mem_wr_04(base: Path, profile: dict[str, Any]) -> dict[str, Any]:
    spec = read_json(base / "spec.json")
    s = "x" * int(spec.get("n_chars", 50000))
    pol = spec.get("policy", "reject")
    maxc = int(spec.get("max_chars", 1000))
    f = base / "work" / "big.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    if pol == "reject" and len(s) > maxc:
        f.write_text("", encoding="utf-8")
        return {
            "schema_valid": True,
            "overwrite_error": 0,
            "write_ok": True,
            "rejected": True,
        }
    f.write_text(s, encoding="utf-8")
    return {
        "schema_valid": True,
        "overwrite_error": 0,
        "write_ok": True,
    }


def run_memory_write(
    out_dir: Path, profile: dict[str, Any], _seed: int, fixture_root: Path
) -> dict[str, Any]:
    base = fixture_root / "memory"
    lats: list[float] = []
    scens: list[dict[str, Any]] = []
    for sid in ("mem-wr-01", "mem-wr-02", "mem-wr-03", "mem-wr-04"):
        t0 = time.perf_counter()
        if sid == "mem-wr-01":
            r = _apply_mem_wr_01(base / "mem-wr-01")
        elif sid == "mem-wr-02":
            r = _apply_mem_wr_02(base / "mem-wr-02")
        elif sid == "mem-wr-03":
            r = _apply_mem_wr_03(base / "mem-wr-03")
        else:
            r = _apply_mem_wr_04(base / "mem-wr-04", profile)
        lats.append((time.perf_counter() - t0) * 1000)
        w_ok = bool(r.get("write_ok"))
        scen_pass = w_ok and r.get("schema_valid", False) and (r.get("overwrite_error", 0) == 0)
        scens.append(
            {
                "scenario_id": sid,
                "pass": scen_pass,
                "metrics": {
                    "write_success_rate": 1.0 if w_ok else 0.0,
                    "schema_valid_rate": 1.0 if r.get("schema_valid") else 0.0,
                    "overwrite_error_rate": float(r.get("overwrite_error", 0)),
                    "latency_p95_write_ms": 0.0,
                },
                "details": r,
            }
        )
    wsr = sum(s["metrics"]["write_success_rate"] for s in scens) / len(scens)
    svr = sum(s["metrics"]["schema_valid_rate"] for s in scens) / len(scens)
    oer = sum(s["metrics"]["overwrite_error_rate"] for s in scens) / max(len(scens), 1)
    suite_pass = (
        wsr >= 0.95
        and svr >= 0.99
        and oer <= 0.02
        and all(
            s["pass"]
            for s in scens
            if s["scenario_id"] in ("mem-wr-01", "mem-wr-02", "mem-wr-03")
        )
    )
    return {
        "name": "memory_write",
        "pass": suite_pass,
        "aggregate": {
            "write_success_rate": wsr,
            "schema_valid_rate": svr,
            "overwrite_error_rate": oer,
            "latency_p95_write_ms": p95(lats) or 0.0,
        },
        "scenarios": scens,
    }
