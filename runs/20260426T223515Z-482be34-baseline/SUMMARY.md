# Run 20260426T223515Z-482be34-baseline

- **Profile:** baseline
- **Fixture bundle SHA256:** `c0b10c3aa19bd3f9…`
- **Git SHA:** `482be34`
- **Seed:** 42
- **Suite pass (all):** False
- **Wall time (s):** 0.149

## Suites

| Suite | Pass |
|-------|------|
| memory_reliability | yes |
| memory_write | no |
| memory_retrieval | no |
| tool_calling | no |
| token_efficiency | yes |

## Notes

- This harness uses **deterministic local simulations** (filesystem, mock tools, jaccard retrieval) per `docs/evaluation-plan.md`. Live LLM or product agents are not required for the runnable subset; for full agent eval, export tool traces to `tool_traces/*.jsonl` and follow the comparison workflow in `manifest.json`.
