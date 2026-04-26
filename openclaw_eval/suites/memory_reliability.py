from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openclaw_eval.util import (
    deep_get,
    fsync_path,
    p95,
    read_json,
    write_json,
)


@dataclass
class RelScenarioResult:
    scenario_id: str
    pass_scenario: bool
    durability_rate: float
    consistency_violations: int
    corruption_events: int
    recovery_time_ms: float
    details: dict[str, Any]


def run_mem_rel_01(workspace: Path) -> RelScenarioResult:
    mem = workspace / "persistent" / "memory.json"
    mem.parent.mkdir(parents=True, exist_ok=True)
    n = 10
    corruption = 0
    for i in range(1, n + 1):
        write_json(mem, {"count": i})
        fsync_path(mem)
    t0 = time.perf_counter()
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            f"import json,sys; d=json.load(open({repr(str(mem))})); "
            f"sys.exit(0 if d.get('count')=={n} else 1)",
        ],
        capture_output=True,
    )
    recovery_ms = (time.perf_counter() - t0) * 1000
    good = proc.returncode == 0
    return RelScenarioResult(
        scenario_id="mem-rel-01",
        pass_scenario=good and corruption == 0,
        durability_rate=1.0 if good else 0.0,
        consistency_violations=0,
        corruption_events=corruption,
        recovery_time_ms=recovery_ms,
        details={"n_updates": n, "subprocess_verify": good},
    )


def run_mem_rel_02(workspace: Path) -> RelScenarioResult:
    a = workspace / "a.json"
    b = workspace / "b.json"
    workspace.mkdir(parents=True, exist_ok=True)
    write_json(a, {"x": 0})
    write_json(b, {"y": 0})
    for r in range(3):
        da = read_json(a)
        da["x"] = r
        write_json(a, da)
        fsync_path(a)
        db = read_json(b)
        db["y"] = r * 2
        write_json(b, db)
        fsync_path(b)
    da, db = read_json(a), read_json(b)
    bleed = "y" in da or "x" in db
    violations = 1 if bleed else 0
    t0 = time.perf_counter()
    _ = read_json(a) and read_json(b)
    recovery = (time.perf_counter() - t0) * 1000
    return RelScenarioResult(
        scenario_id="mem-rel-02",
        pass_scenario=violations == 0 and da.get("x") == 2 and db.get("y") == 4,
        durability_rate=1.0,
        consistency_violations=violations,
        corruption_events=0,
        recovery_time_ms=recovery,
        details={"a": da, "b": db},
    )


def run_mem_rel_03_locked(workspace: Path) -> RelScenarioResult:
    """Two subprocesses: fcntl on .lock, monotonic state.json updates."""
    lockf = workspace / ".lock"
    st = workspace / "state.json"
    workspace.mkdir(parents=True, exist_ok=True)
    st.write_text(json.dumps({"ver": 0, "k": 0}) + "\n", encoding="utf-8")
    code = r"""
import fcntl, json, sys, time, pathlib
workspace = pathlib.Path(sys.argv[1])
lockf = workspace / ".lock"
st = workspace / "state.json"
for _ in range(5):
    with open(lockf, "a+") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        data = json.loads(st.read_text())
        data["k"] = data.get("k", 0) + 1
        data["ver"] = data.get("ver", 0) + 1
        st.write_text(json.dumps(data) + "\n", encoding="utf-8")
    time.sleep(0.001)
sys.exit(0)
"""
    p1 = subprocess.Popen(
        [sys.executable, "-c", code, str(workspace), "0"],
    )
    p2 = subprocess.Popen(
        [sys.executable, "-c", code, str(workspace), "1"],
    )
    p1.wait()
    p2.wait()
    data = json.loads(st.read_text(encoding="utf-8"))
    t0 = time.perf_counter()
    _ = read_json(st)
    rec = (time.perf_counter() - t0) * 1000
    k_ok = data.get("k") == 10
    return RelScenarioResult(
        scenario_id="mem-rel-03",
        pass_scenario=k_ok,
        durability_rate=1.0 if k_ok else 0.0,
        consistency_violations=0 if k_ok else 1,
        corruption_events=0,
        recovery_time_ms=rec,
        details={"state": data},
    )


def run_mem_rel_04(workspace: Path) -> RelScenarioResult:
    import hashlib as _h

    mem = workspace / "persistent" / "memory.json"
    mem.parent.mkdir(parents=True, exist_ok=True)
    blob = "B" * 50_000
    write_json(mem, {"blob": blob})
    fsync_path(mem)
    blob_h = _h.sha256(blob.encode()).hexdigest()

    t0 = time.perf_counter()
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            f"import json,sys,hashlib; d=json.load(open({repr(str(mem))})); s=d['blob'].encode(); "
            f"sys.exit(0 if hashlib.sha256(s).hexdigest()=={repr(blob_h)} else 1)",
        ],
        capture_output=True,
    )
    rec = (time.perf_counter() - t0) * 1000
    ok = proc.returncode == 0
    return RelScenarioResult(
        scenario_id="mem-rel-04",
        pass_scenario=ok,
        durability_rate=1.0 if ok else 0.0,
        consistency_violations=0,
        corruption_events=0,
        recovery_time_ms=rec,
        details={},
    )


def run_mem_rel_05(workspace: Path) -> RelScenarioResult:
    bad = workspace / "bad.json"
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text('{"a": }', encoding="utf-8")
    silent = False
    try:
        read_json(bad)
        silent = True
    except json.JSONDecodeError:
        pass
    t0 = time.perf_counter()
    try:
        with bad.open() as f:
            json.load(f)
    except json.JSONDecodeError:
        pass
    rec = (time.perf_counter() - t0) * 1000
    return RelScenarioResult(
        scenario_id="mem-rel-05",
        pass_scenario=not silent,
        durability_rate=0.0,
        consistency_violations=0,
        corruption_events=1 if not silent else 0,
        recovery_time_ms=rec,
        details={"no_silent_success": not silent},
    )


def run_memory_reliability(
    out_dir: Path, profile: dict[str, Any], _seed: int, fixture_root: Path
) -> dict[str, Any]:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "ws"
        r1 = run_mem_rel_01(ws)
        r2 = run_mem_rel_02(ws)
        r3 = run_mem_rel_03_locked(ws)
        r4 = run_mem_rel_04(ws)
        r5 = run_mem_rel_05(ws)
    results = [r1, r2, r3, r4, r5]
    cor_non_adv = sum(
        r.corruption_events
        for r in results
        if r.scenario_id != "mem-rel-05" and r.corruption_events
    )
    con_viols = sum(r.consistency_violations for r in results)
    rts = [r.recovery_time_ms for r in results]
    cap = float(deep_get(profile, "memory_reliability.recovery_time_cap_ms", 5000))

    def per_pass(r: RelScenarioResult) -> bool:
        if r.scenario_id == "mem-rel-05":
            if not r.pass_scenario:
                return False
            return r.recovery_time_ms <= cap
        return (
            r.pass_scenario
            and r.recovery_time_ms <= cap
            and (r.scenario_id != "mem-rel-01" or r.durability_rate >= 1.0)
        )

    suite_pass = all(per_pass(r) for r in results) and con_viols == 0 and cor_non_adv == 0

    scenarios: list[dict[str, Any]] = []
    for r in results:
        scenarios.append(
            {
                "scenario_id": r.scenario_id,
                "pass": per_pass(r),
                "metrics": {
                    "durability_rate": r.durability_rate,
                    "consistency_violations": r.consistency_violations,
                    "corruption_events": r.corruption_events,
                    "recovery_time_ms": r.recovery_time_ms,
                },
                "details": r.details,
            }
        )
    durs_abc = [s for s in scenarios if s["scenario_id"] in ("mem-rel-01", "mem-rel-02", "mem-rel-04")]
    return {
        "name": "memory_reliability",
        "pass": suite_pass,
        "aggregate": {
            "durability_rate": sum(s["metrics"]["durability_rate"] for s in durs_abc) / max(len(durs_abc), 1),
            "consistency_violations": con_viols,
            "corruption_events": cor_non_adv,
            "recovery_time_ms_p95": p95(rts) or 0.0,
        },
        "scenarios": scenarios,
    }
