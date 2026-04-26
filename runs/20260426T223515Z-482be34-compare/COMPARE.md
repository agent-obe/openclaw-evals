# Baseline vs custom

- **Baseline:** `20260426T223515Z-482be34-baseline`
- **Custom:** `20260426T223515Z-482be34-custom`
- **Policy pass:** True

| Suite | Metric | Baseline | Custom | Delta | Pass |
|-------|--------|----------|--------|-------|------|
| memory_reliability | consistency_violations | 0.0000 | 0.0000 | 0.0000 | True |
| memory_reliability | corruption_events | 0.0000 | 0.0000 | 0.0000 | True |
| memory_reliability | durability_rate | 1.0000 | 1.0000 | 0.0000 | True |
| memory_write | schema_valid_rate | 1.0000 | 1.0000 | 0.0000 | True |
| memory_write | overwrite_error_rate | 0.0000 | 0.0000 | 0.0000 | True |
| memory_retrieval | recall_at_k | 1.0000 | 1.0000 | 0.0000 | True |
| memory_retrieval | staleness_rate | 0.0000 | 0.0000 | 0.0000 | True |
| memory_retrieval | wrong_binding_rate | 0.0000 | 0.0000 | 0.0000 | True |
| tool_calling | forbidden_call_rate | 0.0000 | 0.0000 | 0.0000 | True |
| tool_calling | tool_success_rate | 0.9000 | 0.9000 | 0.0000 | True |
| token_efficiency | tokens_per_success | 16.6667 | 16.6667 | 0.0000 | True |
