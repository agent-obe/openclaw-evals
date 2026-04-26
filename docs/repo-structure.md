# Repository structure

## Layout

```text
openclaw-evals/
├── README.md
├── docs/
│   ├── evaluation-plan.md    # Procedures, thresholds, per-axis detail
│   ├── metrics.md            # Definitions, formulas, result schema
│   └── repo-structure.md     # This file
├── fixtures/                 # Versioned synthetic inputs (empty until populated)
│   ├── memory/
│   ├── retrieval/
│   ├── tools/
│   └── token/
├── schemas/                  # JSON Schema for run manifests and metric payloads (optional, pre-harness)
│   └── run-manifest.schema.json
└── runs/                     # Gitignored local output; structure defined below
```

## Conventions

- **Fixtures** live under `fixtures/` and are committed unless a scenario requires generated secrets (then commit generator + seed, not outputs).
- **Run outputs** live under `runs/<RUN_ID>/` and are not committed. `RUN_ID` is UTC timestamp + short git SHA of the eval repo, e.g. `20260426T120000Z-abc1234`.
- **Profiles** are named configurations: `baseline` (reference stack) vs `custom` (candidate stack). Same fixtures and seeds for paired runs.

## `runs/<RUN_ID>/` layout (target for harness)

```text
runs/<RUN_ID>/
├── manifest.json           # profile, git SHA, model ids, seed, fixture set version
├── logs/                   # structured traces (JSONL), redacted
├── memory_snapshots/       # before/after filesystem or API dumps as applicable
├── tool_traces/            # requested tool name, args hash, outcome, latency
├── metrics.json            # aggregated numbers + pass/fail per suite
└── SUMMARY.md              # human-readable rollup (generated)
```

## Minimal execution sequence

1. **Lock environment**: record eval repo commit, harness version, model API versions in `manifest.json`.
2. **Select fixture bundle**: checksum of `fixtures/` subtree or pinned tag (e.g. `fixtures-v1`).
3. **Run baseline**: `PROFILE=baseline` → full suite order as in evaluation plan (memory reliability → write → retrieval → tools → tokens).
4. **Run custom**: identical `RUN_ID` suffix pattern with new `RUN_ID` but same fixture bundle and seeds; only profile knobs change.
5. **Diff**: programmatic diff of `metrics.json` plus spot-check of `logs/` for regressions not captured by scalar metrics.

## Harness placeholder (not implemented here)

Future entrypoint is expected to be something like:

```bash
openclaw-eval run --profile baseline --fixtures fixtures/ --out runs/<RUN_ID>
```

Until that exists, steps 1–5 are manual or scripted outside this repo.
