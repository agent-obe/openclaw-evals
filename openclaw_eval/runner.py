from __future__ import annotations

import os
import random
import time
from pathlib import Path
from typing import Any

from openclaw_eval.paths import fixtures_dir, repo_root
from openclaw_eval.suites import memory_reliability, memory_retrieval, memory_write
from openclaw_eval.suites import token_efficiency, tool_calling
from openclaw_eval.util import (
    dir_manifest_sha256,
    git_short_sha,
    now_iso,
    read_json,
    write_json,
)


def _run_id_prefix() -> str:
    t = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    return f"{t}-{git_short_sha(repo_root())}"


def run(
    out_dir: Path,
    profile_name: str,
    seed: int | None = None,
    fixture_root: Path | None = None,
) -> dict[str, Any]:
    root = repo_root()
    prof_path = root / "profiles" / f"{profile_name}.json"
    profile = read_json(prof_path) if prof_path.is_file() else {"name": profile_name}
    fr = fixture_root or fixtures_dir()
    sd = int(seed) if seed is not None else int(
        os.environ.get("EVAL_SEED", "42")
    )
    random.seed(sd)

    t0 = time.time()
    started = now_iso()
    fix_sha = dir_manifest_sha256(fr)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "logs").mkdir(exist_ok=True)
    (out_dir / "memory_snapshots").mkdir(exist_ok=True)

    order = [
        "memory_reliability",
        "memory_write",
        "memory_retrieval",
        "tool_calling",
        "token_efficiency",
    ]
    suite_mods = {
        "memory_reliability": memory_reliability.run_memory_reliability,
        "memory_write": memory_write.run_memory_write,
        "memory_retrieval": memory_retrieval.run_memory_retrieval,
        "tool_calling": tool_calling.run_tool_calling,
        "token_efficiency": token_efficiency.run_token_efficiency,
    }
    metrics: dict[str, Any] = {
        "run_id": out_dir.name,
        "profile": profile_name,
        "fixture_bundle_sha256": fix_sha,
        "git_sha": git_short_sha(root),
        "seed": sd,
        "started_at": started,
        "finished_at": None,
        "waivers": [],
        "suites": {},
    }
    for name in order:
        fn = suite_mods[name]
        metrics["suites"][name] = fn(out_dir, profile, sd, fr)
    metrics["finished_at"] = now_iso()
    metrics["wall_time_s"] = round(time.time() - t0, 3)
    metrics["suite_pass"] = all(
        metrics["suites"][k].get("pass", False) for k in order
    )
    write_json(out_dir / "metrics.json", metrics)
    write_json(
        out_dir / "manifest.json",
        {
            "run_id": out_dir.name,
            "profile": profile_name,
            "profile_path": str(prof_path) if prof_path.is_file() else None,
            "git_sha": metrics["git_sha"],
            "seed": sd,
            "fixture_bundle_sha256": fix_sha,
            "started_at": started,
            "finished_at": metrics["finished_at"],
            "harness": "openclaw-evals",
            "comparison_workflow": {
                "step_1": "Run baseline: openclaw-eval run --profile baseline --out runs/RUN1",
                "step_2": "Run custom: openclaw-eval run --profile custom --out runs/RUN2 (same EVAL_SEED, same fixture tree)",
                "step_3": "Compare: openclaw-eval-compare --baseline runs/RUN1 --custom runs/RUN2 --out runs/COMPARE",
            },
        },
    )
    _write_summary(out_dir, metrics)
    return metrics


def _write_summary(out_dir: Path, metrics: dict[str, Any]) -> None:
    lines = [
        f"# Run {metrics.get('run_id', '')}",
        "",
        f"- **Profile:** {metrics.get('profile', '')}",
        f"- **Fixture bundle SHA256:** `{metrics.get('fixture_bundle_sha256', '')[:16]}…`",
        f"- **Git SHA:** `{metrics.get('git_sha', '')}`",
        f"- **Seed:** {metrics.get('seed', '')}",
        f"- **Suite pass (all):** {metrics.get('suite_pass', False)}",
        f"- **Wall time (s):** {metrics.get('wall_time_s', 0)}",
        "",
        "## Suites",
        "",
        "| Suite | Pass |",
        "|-------|------|",
    ]
    for k, v in (metrics.get("suites") or {}).items():
        p = "yes" if v.get("pass") else "no"
        lines.append(f"| {k} | {p} |")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append(
        "- This harness uses **deterministic local simulations** (filesystem, mock tools, jaccard retrieval) per `docs/evaluation-plan.md`. "
        "Live LLM or product agents are not required for the runnable subset; for full agent eval, export tool traces to `tool_traces/*.jsonl` and follow the comparison workflow in `manifest.json`."
    )
    (out_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
