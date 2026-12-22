# ADR-005: Decoupled 4-Layer RAG Benchmark & Human Judge Calibration

- **Status:** Accepted
- **Scope:** `scripts/run_tpdm_benchmark.py`, `scripts/tpdm_bench/*`, `data/tpdm-benchmark-v2.json`

## Context

Early evaluation relied on a 25-case smoke script (`eval_tpdm_rag.py`) checking Top-5 retrieval recall. As the system expanded to multi-chapter synthesis, multi-turn follow-ups, Cantonese queries, and out-of-scope abstentions, single-metric pass rates masked whether failures came from PDF table parsing, FTS5 ranking, agent tool loops, or answer compression.

## Decision

Adopt a **decoupled 4-layer evaluation pipeline** over a stratified 68-case bilingual dataset (`data/tpdm-benchmark-v2.json`):

1. **Layer 1 ($0, Offline):** Structural parser audit (`audit_index.py`) detecting empty/ragged tables, missing cross-referenced tables/diagrams, and duplicate/swallowed clauses.
2. **Layer 2 ($0, Offline):** Pure single-shot retriever IR benchmark (`eval_retrieval.py`) reporting `Recall@1/3/5`, `Table R@3`, `MRR@5`, `NDCG@5`, and `Near-Miss FPR` on raw queries vs. clean English paraphrases with zero oracle hints.
3. **Layer 3 (Live):** Multi-turn agentic retrieval recall (`Clause R`, `Table R`, `pass@1`, `pass^k`) proving how much the LangGraph loop recovers beyond single-shot IR.
4. **Layer 4 (Live + Calibration):** Deterministic guardrail pass rate + TREC vital nugget recall + Citation Attribution Precision + CRAG score, paired with `calibrate.py` (`--export-calibration` / `--score-calibration`) to measure human-vs-judge agreement and guard against same-model judge bias.

## Consequences

- **Positive:** Immediately pinpoints root causes (e.g., showing `100%` L3 retrieval on `multihop_cross_chapter` vs. `0.394` CRAG synthesis score, proving the bottleneck is synthesis compression rather than SQLite FTS5 retrieval); Layers 1 & 2 run at $0 in seconds during index iteration.
- **Negative / Trade-offs:** Full 3-trial Layer 3+4 runs (`204` executions + judge calls) incur API latency/cost and require periodic human calibration when changing judge models.

## Rejected Alternatives

- **End-to-End LLM-as-a-Judge Score Only:** Opaque when regressions occur and vulnerable to silent same-model grading drift.
- **Pure Offline Retrieval Benchmarks Only:** Misses real multi-turn agent behaviors, HITL paths, brevity-cap omissions, and abstention citation leakage.
