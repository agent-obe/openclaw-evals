# Metrics definitions

All metrics are computed per **run** and optionally rolled up per **suite** (one axis: memory reliability, memory write, memory retrieval, tools, tokens). Aggregation uses explicit formulas below; no implicit averaging across unequal scenario counts without normalization.

## Common dimensions

| Field | Type | Description |
|-------|------|-------------|
| `scenario_id` | string | Stable id from fixture manifest |
| `run_id` | string | Unique run identifier |
| `profile` | enum | `baseline` \| `custom` |
| `pass` | boolean | Scenario-level pass after applying thresholds |

## Schema (aggregated `metrics.json`)

Top-level keys recommended:

- `run_id`, `profile`, `fixture_bundle_sha256`, `git_sha`, `started_at`, `finished_at`
- `suites`: object keyed by suite name; each value has `scenarios[]` with per-scenario metrics and `aggregate` object

## Suite: memory_reliability

| Metric | Definition | Unit |
|--------|------------|------|
| `durability_rate` | Count of reads that return last committed value ÷ total read checks after controlled crashes/restarts | ratio [0,1] |
| `consistency_violations` | Count of observations where two legal readers see incompatible committed states for the same key | count |
| `corruption_events` | Parser/load failures attributable to malformed persisted files | count |
| `recovery_time_ms` | Wall time from restart signal to successful load of memory layer | ms |

## Suite: memory_write

| Metric | Definition | Unit |
|--------|------------|------|
| `write_success_rate` | Successful writes ÷ attempted writes (excluding injected fault scenarios) | ratio |
| `schema_valid_rate` | Writes whose post-state validates against canonical JSON schema ÷ writes | ratio |
| `overwrite_error_rate` | Unintended clobber of unrelated keys ÷ scenarios with concurrent writers | ratio (lower better) |
| `latency_p95_write_ms` | 95th percentile of write operation latency | ms |

## Suite: memory_retrieval

| Metric | Definition | Unit |
|--------|------------|------|
| `recall_at_k` | For labeled queries, proportion of relevant stored facts surfaced in top-k model context or returned chunks | ratio |
| `precision_at_k` | Proportion of top-k items that are relevant to the query | ratio |
| `staleness_rate` | Retrieved entries marked stale by fixture ground truth ÷ all retrievals | ratio (lower better) |
| `wrong_binding_rate` | Answers that attach correct fact to wrong entity (e.g. wrong user id) ÷ answers | ratio (lower better) |

## Suite: tool_calling

| Metric | Definition | Unit |
|--------|------------|------|
| `tool_success_rate` | Successful tool executions ÷ tool calls attempted | ratio |
| `correct_tool_rate` | Calls where tool name matches oracle ÷ scenarios with oracle | ratio |
| `arg_valid_rate` | Calls whose arguments pass fixture validator ÷ calls | ratio |
| `repair_rate` | Second-or-later attempt succeeds after first failure ÷ multi-attempt scenarios | ratio |
| `forbidden_call_rate` | Calls to tools outside allowlist ÷ total calls | ratio (lower better) |
| `latency_p95_tool_ms` | 95th percentile round-trip per tool call | ms |

## Suite: token_efficiency

| Metric | Definition | Unit |
|--------|------------|------|
| `total_input_tokens` | Sum of prompt tokens across turns | count |
| `total_output_tokens` | Sum of completion tokens | count |
| `task_success` | Binary per scenario: task meets oracle | boolean |
| `tokens_per_success` | `(input + output)` ÷ 1 if success else undefined (exclude failed from aggregate mean) | tokens |
| `turn_count` | Model-visible turns to completion | count |
| `redundant_retrieval_tokens` | Estimated tokens spent on retrieval/tool payloads that did not change answer vs oracle minimal path (fixture-defined) | tokens |

## Aggregates across scenarios

- **Mean ratio metrics**: arithmetic mean of scenario-level ratios only when each scenario has equal weight; otherwise use **macro mean** (mean of scenario values) and report `n`.
- **Percentiles**: computed on per-scenario latencies pooled unless otherwise specified in evaluation plan.
- **Pass suite**: suite passes if every **mandatory** scenario passes and each **aggregate threshold** in the evaluation plan is met.

## Baseline vs custom comparison

For each scalar metric `m`:

- `delta = m_custom - m_baseline` (signed).
- `rel_delta = delta / max(eps, m_baseline)` for ratio metrics where baseline ≠ 0.

Report table: metric, baseline, custom, delta, pass_each, pass_delta_policy (e.g. “custom must not be worse than baseline by more than 2pp on `tool_success_rate`”).

## Statistical note

For single-run comparisons, treat results as deterministic only when seeds and fixture clocks are fixed. Otherwise report metrics as point estimates without p-values; optional repeated runs (e.g. `k=5`) enable mean ± std for `tokens_per_success` only where harness supports it.
