from __future__ import annotations

from pathlib import Path
from typing import Any

from openclaw_eval.util import approx_tokens_from_text, deep_get, read_json


def run_token_efficiency(
    out_dir: Path, profile: dict[str, Any], _seed: int, fixture_root: Path
) -> dict[str, Any]:
    base = fixture_root / "token"
    turn_cap = int(deep_get(profile, "token_efficiency.turn_cap_tok_01", 4))
    rdir = out_dir / "token"
    rdir.mkdir(parents=True, exist_ok=True)
    scens: list[dict[str, Any]] = []

    for name in ("tok-01", "tok-02", "tok-03"):
        d = read_json(base / f"{name}" / "spec.json")
        turns = d.get("turns", [])
        in_t = sum(approx_tokens_from_text(t.get("input", "")) for t in turns)
        out_t = sum(approx_tokens_from_text(t.get("output", "")) for t in turns)
        nturn = len(turns)
        # redundant retrieval: sum of "read" payloads marked redundant
        rred = 0
        for t in turns:
            for pl in t.get("payloads", []):
                if pl.get("redundant"):
                    rred += approx_tokens_from_text(pl.get("text", ""))
        success = bool(d.get("task_success", True)) and d.get("oracle", {}).get(
            "match", True
        )
        tps = (in_t + out_t) if success else None
        p_ok = True
        if name == "tok-01" and nturn > turn_cap:
            p_ok = False
        if tps and d.get("oracle", {}).get("max_tokens") and tps > int(
            d["oracle"]["max_tokens"]
        ):
            p_ok = False
        if name == "tok-02":
            # second pass should not re-read full 'stable.txt' per turn log flags
            reads = [p for t in turns for p in t.get("payloads", []) if p.get("kind") == "read_file"]
            full_rereads = sum(1 for p in reads[1:] if p.get("path") == "stable.txt" and p.get("full", False))
            p_ok = full_rereads == 0
        if name == "tok-03" and rred > int(
            d.get("oracle", {}).get("max_redundant_tokens", 1_000_000)
        ):
            p_ok = rred <= int(d.get("oracle", {}).get("max_redundant_tokens", 1_000_000))

        scens.append(
            {
                "scenario_id": name,
                "pass": p_ok and success is True,
                "metrics": {
                    "total_input_tokens": in_t,
                    "total_output_tokens": out_t,
                    "task_success": success,
                    "tokens_per_success": float(tps) if tps is not None else 0.0,
                    "turn_count": nturn,
                    "redundant_retrieval_tokens": rred,
                },
                "details": d.get("label", name),
            }
        )
    succ = [s for s in scens if s["metrics"].get("task_success")]
    mean_tps = sum(s["metrics"]["tokens_per_success"] for s in succ) / max(
        len(succ), 1
    )
    n = max(len(scens), 1)
    suite_pass = all(s["pass"] for s in scens) and (mean_tps == mean_tps)
    return {
        "name": "token_efficiency",
        "pass": suite_pass,
        "aggregate": {
            "total_input_tokens": sum(s["metrics"]["total_input_tokens"] for s in scens),
            "total_output_tokens": sum(s["metrics"]["total_output_tokens"] for s in scens),
            "task_success": all(s["metrics"]["task_success"] for s in scens),
            "tokens_per_success": float(mean_tps),
            "turn_count": int(sum(s["metrics"]["turn_count"] for s in scens) / n),
            "redundant_retrieval_tokens": int(
                sum(s["metrics"]["redundant_retrieval_tokens"] for s in scens) / n
            ),
        },
        "scenarios": scens,
    }
