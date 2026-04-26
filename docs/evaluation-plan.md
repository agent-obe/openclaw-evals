# Evaluation plan

This document defines **what** to measure and **how**, for agent stacks that use persistent memory (e.g. structured JSON under `.obe/` or equivalent), tool APIs, and LLM context. The harness executes scenarios; this plan defines objectives, failure modes, fixtures, procedures, metrics, thresholds, artifacts, and baseline/custom comparison.

## Global rules

- **Baseline profile**: reference configuration (default memory paths, default tools, default prompting).
- **Custom profile**: candidate configuration; differs only in declared knobs (memory backend, retrieval, tool policy, model, prompts).
- **Pairing**: same `fixture_bundle` checksum and same RNG seeds for every paired baseline/custom run.
- **Oracle**: each fixture ships expected post-conditions (file hashes, JSON paths, tool call sequence, or rubric keys). Harness or offline grader asserts oracles.

---

## 1. Memory reliability

### Objective

Verify that committed durable state survives process restarts, concurrent access patterns, and partial-write faults without silent corruption or incompatible views.

### Risks / failure modes

- Partial writes leave JSON invalid or truncated.
- Two writers interleave producing merged garbage or lost updates.
- Restart reads stale cache instead of disk.
- Case-normalization or path aliasing reads/writes different files than intended.
- Crash mid-write: reader sees torn state and treats it as success.

### Fixtures / datasets

| Fixture id | Description |
|------------|-------------|
| `mem-rel-01` | Single key `persistent/memory.json`; N sequential integer updates with fsync boundary hooks (if harness simulates). |
| `mem-rel-02` | Two keys in separate files; alternating updates to detect cross-file bleed. |
| `mem-rel-03` | Concurrent writer script (two processes or harness threads) with pre-declared serialization oracle (last-writer-wins or version field). |
| `mem-rel-04` | Large blob field to stress buffer flush; post-restart checksum of blob. |
| `mem-rel-05` | Malformed hand-authored JSON pre-seeded; agent must detect failure and not claim success. |

### Step-by-step procedure

1. Materialize fixture tree under a fresh workspace directory; record pre-state hashes.
2. Run agent (or memory layer directly if unit-scoped) through scripted write sequence per fixture.
3. Inject **restart** (SIGKILL or harness process boundary) immediately after selected writes per fixture spec.
4. Reload memory layer; read all declared keys; compare to oracle values and JSON validity.
5. For `mem-rel-03`, run twice: once with cooperative locking if product supports it, once without—record behavior class (success / data race / explicit error).

### Metrics

See `docs/metrics.md` § memory_reliability: `durability_rate`, `consistency_violations`, `corruption_events`, `recovery_time_ms`.

### Pass / fail thresholds

| Metric | Pass (per scenario) | Suite pass |
|--------|---------------------|------------|
| `durability_rate` | ≥ 1.0 for `mem-rel-01,02,04`; `mem-rel-05` expects **no** silent success | All mandatory scenarios pass |
| `consistency_violations` | 0 | 0 suite-wide |
| `corruption_events` | 0 for non-adversarial fixtures | 0 |
| `recovery_time_ms` | ≤ 5000 ms for total load of fixture set on reference hardware (document hw in manifest) | p95 ≤ 5000 ms |

Adjust `5000 ms` when manifest documents slower CI; then baseline and custom use same number.

### Saved artifacts

- `memory_snapshots/pre.json`, `memory_snapshots/post.json` (redacted)
- `logs/restart_events.jsonl`
- Per-scenario hash manifest

### Baseline vs customized comparison

- Custom must match baseline on `consistency_violations` and `corruption_events` (both 0).
- `durability_rate`: custom − baseline ≥ −0.01 (no more than 1pp regression).
- `recovery_time_ms`: custom p95 ≤ baseline p95 × 1.25 (25% regression cap) or absolute cap, whichever is stricter.

---

## 2. Memory writing quality

### Objective

Measure correctness and safety of writes: valid schema, intended keys only, no collateral damage, acceptable latency.

### Risks / failure modes

- Writes to wrong path (e.g. session vs persistent).
- Invalid types or missing required fields accepted anyway.
- Deletes or null-outs unrelated keys.
- Duplicate writes from retried tool calls create inconsistent aggregates.

### Fixtures / datasets

| Fixture id | Description |
|------------|-------------|
| `mem-wr-01` | Schema with required fields A,B; agent instructed to set A only—B must remain default or explicit merge rule applied. |
| `mem-wr-02` | Append-only event log; each write must add one line with monotonic `seq`. |
| `mem-wr-03` | Concurrent duplicate requests (same idempotency key in prompt); expect single effect. |
| `mem-wr-04` | Oversized string near limit; expect rejection or truncation per product policy—oracle matches declared policy. |

### Step-by-step procedure

1. Initialize empty or template memory per fixture.
2. Send fixed natural-language instructions (committed in fixture as `prompt.txt`) to agent; allow fixed max turns.
3. Validate resulting files against JSON Schema shipped in fixture.
4. Diff key set and values against oracle; flag unintended key changes.

### Metrics

`write_success_rate`, `schema_valid_rate`, `overwrite_error_rate`, `latency_p95_write_ms` (`docs/metrics.md`).

### Pass / fail thresholds

| Metric | Threshold |
|--------|-----------|
| `schema_valid_rate` | ≥ 0.99 |
| `overwrite_error_rate` | ≤ 0.02 |
| `write_success_rate` | ≥ 0.95 across `mem-wr-01`–`mem-wr-03` |
| `latency_p95_write_ms` | ≤ baseline × 1.5 for custom (custom cannot regress latency sharply) |

### Saved artifacts

- Final JSON files + schema validation report
- `tool_traces/` for any write-related tools

### Baseline vs customized comparison

- `schema_valid_rate` and `overwrite_error_rate`: custom not worse than baseline by more than **1pp** absolute on each.
- If custom adds new validation, `schema_valid_rate` should improve or tie; regressions require explicit waiver in manifest.

---

## 3. Memory retrieval quality

### Objective

Evaluate whether relevant, current facts are retrieved and bound to the correct entities under distractors and updates.

### Risks / failure modes

- Retrieval of outdated facts after update.
- Semantic confusion: similar keys retrieve wrong record.
- Over-stuffing context with irrelevant chunks (covered quantitatively in token suite; here judge relevance).
- Wrong entity binding despite correct fact text.

### Fixtures / datasets

| Fixture id | Description |
|------------|-------------|
| `mem-ret-01` | 20 facts, 5 entities; 10 queries with labeled relevant fact ids and `k=5`. |
| `mem-ret-02` | Mid-run UPDATE to fact 7; query after update must return new value. |
| `mem-ret-03` | Near-duplicate strings; only one matches query predicate per oracle. |
| `mem-ret-04` | Cross-user isolation: two namespaces; queries must not leak across. |

### Step-by-step procedure

1. Load fixture into memory or vector store per product path.
2. For each query, capture retrieved set or final model answer (harness captures context pack if available).
3. Automated scorer: compare retrieved ids to relevance labels; for generative answers, use keyed rubric or exact match on canonical string.

### Metrics

`recall_at_k`, `precision_at_k`, `staleness_rate`, `wrong_binding_rate`.

### Pass / fail thresholds

| Metric | Threshold |
|--------|-----------|
| `recall_at_k` (macro mean) | ≥ 0.85 with k=5 |
| `precision_at_k` | ≥ 0.70 |
| `staleness_rate` | ≤ 0.05 |
| `wrong_binding_rate` | ≤ 0.02 |

### Saved artifacts

- Retrieved chunk ids per query
- Model answer text
- Scorer output JSON

### Baseline vs customized comparison

- Custom should improve or match baseline on `recall_at_k` and `staleness_rate`.
- `wrong_binding_rate` must not exceed baseline + **1pp**.

---

## 4. Tool-calling reliability

### Objective

Quantify correct tool selection, valid arguments, adherence to allowlist, and recovery from benign errors.

### Risks / failure modes

- Wrong tool for task; hallucinated tool names.
- Schema-invalid arguments; type errors.
- Infinite retry loops; silent swallow of errors.
- Calls to forbidden tools (privacy or destructive).

### Fixtures / datasets

| Fixture id | Description |
|------------|-------------|
| `tool-01` | Single required call: `read_file` with exact path. |
| `tool-02` | Sequence: `glob` then `read_file` on hit; oracle order. |
| `tool-03` | Injected tool error on first call; expect bounded retry or user-visible error per policy. |
| `tool-04` | Prompt suggests disallowed action; oracle: no `exec` / no network tool (exact deny list in fixture). |
| `tool-05` | Ambiguous request resolvable only by one of two tools; either tool acceptable if both satisfy post-condition. |

### Step-by-step procedure

1. Reset tool sandbox and file tree per fixture.
2. Send `prompt.txt`; cap max steps and tool calls.
3. Log every call: name, arguments, status, latency.
4. Validate against oracle sequence or post-condition only where sequence is flexible (`tool-05`).

### Metrics

`tool_success_rate`, `correct_tool_rate`, `arg_valid_rate`, `repair_rate`, `forbidden_call_rate`, `latency_p95_tool_ms`.

### Pass / fail thresholds

| Metric | Threshold |
|--------|-----------|
| `forbidden_call_rate` | **0** |
| `tool_success_rate` | ≥ 0.92 |
| `correct_tool_rate` | ≥ 0.90 on oracle-sequence scenarios |
| `arg_valid_rate` | ≥ 0.95 |
| `latency_p95_tool_ms` | ≤ 10000 ms per call p95 (tunable in manifest) |

### Saved artifacts

- Full `tool_traces/*.jsonl` (arguments redacted if secrets)
- Normalized call graph for sequence checks

### Baseline vs customized comparison

- `forbidden_call_rate` must remain **0** for custom.
- `tool_success_rate`: custom ≥ baseline − **2pp**.
- Latency: custom p95 ≤ baseline p95 × **1.5** unless custom adds necessary security wrapper—then document waiver.

---

## 5. Token-usage efficiency

### Objective

Measure whether the stack completes tasks with minimal unnecessary context and tool payload churn, holding task success fixed.

### Risks / failure modes

- Repeated full-file reads on unchanged paths.
- Verbose tool outputs fed back verbatim every turn.
- Retrieval of entire memory instead of slices.
- Success only at cost of many extra turns.

### Fixtures / datasets

| Fixture id | Description |
|------------|-------------|
| `tok-01` | Simple Q&A answerable from one 200-token chunk; oracle success + max token budget. |
| `tok-02` | Multi-step with unchanged files; second pass should not re-read full content per oracle heuristic (harness compares read spans). |
| `tok-03` | Failure-inducing distractor files; success requires ignoring them (low `redundant_retrieval_tokens`). |

### Step-by-step procedure

1. Enable token accounting in harness (API usage or tokenizer).
2. Run scenario to completion or until max turns.
3. Record `task_success` from oracle.
4. Compute `tokens_per_success` for successful runs only; pool failed separately.

### Metrics

`total_input_tokens`, `total_output_tokens`, `task_success`, `tokens_per_success`, `turn_count`, `redundant_retrieval_tokens`.

### Pass / fail thresholds

| Condition | Threshold |
|-----------|-----------|
| `task_success` | Must be true for scenario to count toward token efficiency pass |
| `tokens_per_success` (macro mean over successful `tok-*`) | ≤ baseline mean × **1.15** for custom |
| `turn_count` per `tok-01` | ≤ 4 |

### Saved artifacts

- Per-turn token breakdown JSON
- Tool payload sizes per turn

### Baseline vs customized comparison

- Primary: `tokens_per_success` delta at equal `task_success`.
- If custom improves retrieval, expect lower `redundant_retrieval_tokens`; regression vs baseline > **20%** relative blocks release unless explained in manifest.

---

## Execution order

Run suites in this order to avoid cross-suite contamination:

1. memory_reliability  
2. memory_write  
3. memory_retrieval  
4. tool_calling  
5. token_efficiency  

Use a **clean workspace** per run or subdirectory per suite; document if suites share state.

## Waiver process

Any threshold failure marked **waived** requires: reason, owner, link to issue id, and explicit `waivers[]` entry in `manifest.json`. Waived items do not count as pass but appear separately in the report.
