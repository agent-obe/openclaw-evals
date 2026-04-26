from __future__ import annotations

import re
from copy import deepcopy
from pathlib import Path
from typing import Any

from openclaw_eval.util import deep_get, read_json, write_json


def _words(s: str) -> set[str]:
    return {x.lower() for x in re.findall(r"[A-Za-z0-9_]+", s)}


def jaccard_text(a: str, b: str) -> float:
    A, B = _words(a), _words(b)
    if not A and not B:
        return 0.0
    return len(A & B) / max(1, len(A | B))


def _top_k(
    qtext: str, fact_pool: list[dict[str, Any]], k: int, jmin: float
) -> list[dict[str, Any]]:
    scored = sorted(
        fact_pool,
        key=lambda f: jaccard_text(qtext, f.get("text", "")),
        reverse=True,
    )
    filt = [f for f in scored if jaccard_text(qtext, f.get("text", "")) >= jmin]
    pick = filt[:k] if len(filt) >= k else scored[:k]
    return pick


def _score_one_query(
    q: dict[str, Any], fact_pool: list[dict[str, Any]], k: int, jmin: float
) -> dict[str, float | int]:
    rel = set(q.get("relevant_ids", []))
    top = _top_k(q.get("text", ""), fact_pool, k, jmin)
    got = {f["id"] for f in top}
    hit = rel & got
    rec = len(hit) / max(1, len(rel)) if rel else 1.0
    prec = len(hit) / max(1, len(got)) if top else 0.0
    stale = 0
    if q.get("expect_fresh_id"):
        fid = q.get("expect_fresh_id")
        in_top = next((f for f in top if f.get("id") == fid), None)
        vwant = str(q.get("value_must_contain", ""))
        if in_top and vwant and vwant not in (in_top.get("text") or ""):
            stale = 1
    wbind = 0
    ns = q.get("namespace")
    if ns:
        for f in top:
            if f.get("user") and f.get("user") != ns:
                wbind = 1
                break
    return {
        "recall_at_k": rec,
        "precision_at_k": prec,
        "stale": stale,
        "wbind": wbind,
    }


def run_memory_retrieval(
    out_dir: Path, profile: dict[str, Any], _seed: int, fixture_root: Path
) -> dict[str, Any]:
    k = int(deep_get(profile, "memory_retrieval.k", 5))
    jmin = float(deep_get(profile, "memory_retrieval.jaccard_min", 0.1))
    rdir = out_dir / "retrieval"
    rdir.mkdir(parents=True, exist_ok=True)
    base = fixture_root / "retrieval"
    scens: list[dict[str, Any]] = []
    for name in ("mem-ret-01", "mem-ret-02", "mem-ret-03", "mem-ret-04"):
        d = read_json(base / name / "fixture.json")
        facts0 = d.get("facts", [])
        phases = d.get("phases") or [
            {
                "updates": [],
                "queries": d.get("queries", []),
            }
        ]
        r_sum, p_sum, s_sum, w_sum, nq = 0.0, 0.0, 0, 0, 0
        for phase in phases:
            facts: list[dict[str, Any]] = deepcopy(facts0)
            for u in phase.get("updates") or []:
                for f in facts:
                    if f.get("id") == u.get("id"):
                        f.update({a: b for a, b in u.items() if a != "id"})
            for q in phase.get("queries", []):
                nq += 1
                pool = facts
                if q.get("namespace"):
                    pool = [f for f in facts if f.get("user") == q.get("namespace")]
                sc = _score_one_query(q, pool, k, jmin)
                r_sum += float(sc["recall_at_k"])
                p_sum += float(sc["precision_at_k"])
                s_sum += int(sc.get("stale", 0))
                w_sum += int(sc.get("wbind", 0))
        avg_r = r_sum / max(nq, 1)
        avg_p = p_sum / max(nq, 1)
        st_rate = s_sum / max(nq, 1)
        wb_rate = w_sum / max(nq, 1)
        sample = {"jaccard_min": jmin, "k": k, "n_queries": nq}
        write_json(rdir / f"{name}_sample.json", sample)
        p_ok = (
            avg_r >= 0.85
            and avg_p >= 0.70
            and st_rate <= 0.05
            and wb_rate <= 0.02
        )
        scens.append(
            {
                "scenario_id": name,
                "pass": p_ok,
                "metrics": {
                    "recall_at_k": float(avg_r),
                    "precision_at_k": float(avg_p),
                    "staleness_rate": float(st_rate),
                    "wrong_binding_rate": float(wb_rate),
                },
                "details": sample,
            }
        )
    n = max(len(scens), 1)
    return {
        "name": "memory_retrieval",
        "pass": all(s["pass"] for s in scens),
        "aggregate": {
            "recall_at_k": sum(s["metrics"]["recall_at_k"] for s in scens) / n,
            "precision_at_k": sum(s["metrics"]["precision_at_k"] for s in scens) / n,
            "staleness_rate": sum(s["metrics"]["staleness_rate"] for s in scens) / n,
            "wrong_binding_rate": sum(s["metrics"]["wrong_binding_rate"] for s in scens) / n,
        },
        "scenarios": scens,
    }
