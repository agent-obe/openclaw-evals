# OpenClaw Evaluations

Deterministic, local evaluation harness for the five axes in [docs/evaluation-plan.md](docs/evaluation-plan.md): memory reliability, memory write quality, memory retrieval quality, tool-calling reliability, and token-usage efficiency. Produces `manifest.json`, per-suite `metrics.json` (aggregated in one file), `SUMMARY.md`, and comparison artifacts for **baseline** vs **custom** profiles per [docs/metrics.md](docs/metrics.md).

This repo does **not** call proprietary or hidden internal product APIs. The runnable suite uses: filesystem and subprocess checks, a **mock** tool sandbox, **jaccard** ranking over fixture facts for retrieval scoring, and **heuristic** token accounting (`chars/4`–style, defined in `openclaw_eval/util.approx_tokens_from_text`). A live LLM agent is optional: record tool traces to JSONL and plug them in later; `manifest.json` encodes the paired comparison workflow.

## Install

```bash
cd /path/to/openclaw-evals
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

Edible install is optional; you can instead run with `PYTHONPATH=.` and no install.

## Exact run commands

**Single profile (default output under `runs/` with UTC timestamp + short git SHA):**

```bash
export EVAL_SEED=42
openclaw-eval run --profile baseline
```

**Explicit output directory and fixtures root:**

```bash
openclaw-eval run --profile baseline --out "runs/20260426T120000Z-abc1234-baseline" --seed 42
openclaw-eval run --profile custom  --out "runs/20260426T120000Z-abc1234-custom"  --seed 42
```

**Same without installing the package:**

```bash
export EVAL_SEED=42
PYTHONPATH=. python3 -m openclaw_eval run --profile baseline --out "runs/MYRUN-baseline"
PYTHONPATH=. python3 -m openclaw_eval run --profile custom  --out "runs/MYRUN-custom"
```

**Compare baseline vs custom (policy table from `docs/evaluation-plan.md` / `openclaw_eval/compare_runs.py`):**

```bash
openclaw-eval-compare \
  --baseline "runs/MYRUN-baseline" \
  --custom  "runs/MYRUN-custom" \
  --out     "runs/MYRUN-compare"
```

`compare` writes `compare.json` and `COMPARE.md`.

**One-line timestamped run (bash):**

```bash
export EVAL_SEED=42
RID="$(date -u +%Y%m%dT%H%M%SZ)-$(git rev-parse --short HEAD 2>/dev/null || echo nogit)"
openclaw-eval run --profile baseline --out "runs/${RID}-baseline"
openclaw-eval run --profile custom  --out "runs/${RID}-custom"
openclaw-eval-compare --baseline "runs/${RID}-baseline" --custom "runs/${RID}-custom" --out "runs/${RID}-compare"
```

## Layout

| Path | Role |
|------|------|
| [profiles/baseline.json](profiles/baseline.json) / [profiles/custom.json](profiles/custom.json) | Knobs (thresholds, allowlists, `k`, jaccard floor, etc.) for paired runs |
| [fixtures/](fixtures/) | Synthetic inputs + `spec.json` / `fixture.json` oracles |
| [openclaw_eval/](openclaw_eval/) | Runners, scoring, CLI |
| [schemas/run-manifest.schema.json](schemas/run-manifest.schema.json) | JSON Schema for `manifest.json` (informative) |
| `runs/<RUN_ID>/` (ignored by default) | `manifest.json`, `metrics.json`, `SUMMARY.md`, `logs/`, `tool_traces/`, `memory_snapshots/`, ... |
| `runs/_committed/` | Optional frozen copies of run trees for sharing; tracked because `.gitignore` whitelists it. |

Other `runs/*` paths stay ignored unless you add matching `!` rules in `.gitignore` next to the pinned run-id lines (see that file).

## Suite order

1. `memory_reliability`  
2. `memory_write`  
3. `memory_retrieval`  
4. `tool_calling`  
5. `token_efficiency`  

## Reference docs

| Path | Content |
|------|--------|
| [docs/evaluation-plan.md](docs/evaluation-plan.md) | Scenarios, thresholds, baseline vs custom |
| [docs/metrics.md](docs/metrics.md) | Metric definitions and aggregates |
| [docs/repo-structure.md](docs/repo-structure.md) | Naming, run directory layout (supplemented by this README) |
