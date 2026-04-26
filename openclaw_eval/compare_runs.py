from __future__ import annotations

from pathlib import Path
from typing import Any

from openclaw_eval.util import read_json, write_json


def _get(m: dict[str, Any], key: str) -> dict[str, Any]:
    s = m.get("suites", {}).get(key, {})
    return s.get("aggregate", {}) or {}


def compare(baseline_dir: Path, custom_dir: Path, out: Path) -> dict[str, Any]:
    b = read_json(baseline_dir / "metrics.json")
    c = read_json(custom_dir / "metrics.json")
    out.mkdir(parents=True, exist_ok=True)
    tables: list[dict[str, Any]] = []
    rules = {
        "memory_reliability": {
            "consistency_violations": ("eq", 0),
            "corruption_events": ("eq", 0),
            "durability_rate": ("ge_delta", -0.01),
        },
        "memory_write": {
            "schema_valid_rate": ("ge_delta", -0.01),
            "overwrite_error_rate": ("le_delta", 0.01),
        },
        "memory_retrieval": {
            "recall_at_k": ("ge_delta", 0.0),
            "staleness_rate": ("le_delta", 0.0),
            "wrong_binding_rate": ("le_delta", 0.01),
        },
        "tool_calling": {
            "forbidden_call_rate": ("eq", 0),
            "tool_success_rate": ("ge_delta", -0.02),
        },
        "token_efficiency": {
            "tokens_per_success": ("custom_le_baseline_times", 1.15),
        },
    }
    for suite, metas in rules.items():
        ba = _get(b, suite)
        ca = _get(c, suite)
        for mk, (kind, bound) in metas.items():
            vb, vc = float(ba.get(mk, 0) or 0), float(ca.get(mk, 0) or 0)
            delta = vc - vb
            rel = delta / max(1e-9, abs(vb)) if vb else 0.0
            ok = True
            if kind == "eq":
                t = float(bound)
                ok = abs(vc - t) < 1e-9 and abs(vb - t) < 1e-9
            elif kind == "ge_delta":
                ok = delta >= float(bound)
            elif kind == "le_delta":
                ok = delta <= float(bound)
            elif kind == "le_rel":
                ok = rel <= float(bound) or vc <= vb
            elif kind == "custom_le_baseline_times":
                t = float(bound)
                ok = vc <= vb * t + 1e-9 or vb == 0
            tables.append(
                {
                    "suite": suite,
                    "metric": mk,
                    "baseline": vb,
                    "custom": vc,
                    "delta": delta,
                    "rel_delta": rel,
                    "pass_policy": ok,
                }
            )
    rep = {
        "baseline_run": b.get("run_id"),
        "custom_run": c.get("run_id"),
        "rows": tables,
        "pass": all(r["pass_policy"] for r in tables),
    }
    write_json(out / "compare.json", rep)
    lines = [
        f"# Baseline vs custom",
        "",
        f"- **Baseline:** `{b.get('run_id')}`",
        f"- **Custom:** `{c.get('run_id')}`",
        f"- **Policy pass:** {rep['pass']}",
        "",
        "| Suite | Metric | Baseline | Custom | Delta | Pass |",
        "|-------|--------|----------|--------|-------|------|",
    ]
    for r in tables:
        lines.append(
            f"| {r['suite']} | {r['metric']} | {r['baseline']:.4f} | {r['custom']:.4f} | {r['delta']:.4f} | {r['pass_policy']} |"
        )
    (out / "COMPARE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rep
