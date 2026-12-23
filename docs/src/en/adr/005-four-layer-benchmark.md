# Why Four-Step Accuracy Testing

## The Challenge

Early testing only checked whether basic search found the right manual section across 25 sample questions. As the assistant grew to handle multi-chapter rules, follow-up chats, everyday Cantonese wording, and out-of-scope questions, a single pass/fail score could no longer tell us *why* an answer fell short — whether the PDF parser missed a table, search missed a clause, or the AI trimmed too much detail.

## What We Chose

We split testing into **four independent layers** across **68 bilingual Hong Kong traffic questions**:

1. **Step 1 (Free, offline):** Checks the parsed manual database for broken tables, missing diagrams, or skipped clauses.
2. **Step 2 (Free, offline):** Tests one-shot keyword search by itself on both raw questions and clean English phrasing.
3. **Step 3 (Live):** Runs the full multi-step assistant to see how often it locates every required clause and table.
4. **Step 4 (Live + human spot-checks):** Checks automatic fact-checking, factual accuracy, citation precision, honest out-of-scope refusals, and human agreement with the automated grader.

## Benefits & Trade-Offs

- **Benefits:** Immediately pinpoints root causes (for example, showing **100%** clause and table discovery on multi-chapter questions while revealing that summary compression drops some secondary details — proving we should tune summarization, not replace local search). Steps 1 and 2 run in seconds at zero cost.
- **Trade-offs:** Running all 68 questions three times live (`204` runs plus grading) takes API calls and time, and switching grading models calls for a fresh human spot-check.

## Other Options We Considered

- **One overall AI-graded score only:** Hides where regressions actually happened and can silently drift when the same model grades itself.
- **Offline search tests only:** Misses real multi-turn chats, ambiguous-choice flows, over-compressed summaries, and stray citations on out-of-scope questions.

??? info "Technical details: ADR-005 record & source scope"

    - **Status:** Accepted (`ADR-005: Decoupled 4-Layer RAG Benchmark & Human Judge Calibration`)
    - **Scope:** `scripts/run_tpdm_benchmark.py`, `scripts/tpdm_bench/*`, `data/tpdm-benchmark-v2.json`
    - **Layer summary:** Layer 1 (`audit_index.py`), Layer 2 (`eval_retrieval.py`: `Recall@1/3/5`, `Table R@3`, `MRR@5`, `NDCG@5`, `Near-Miss FPR`), Layer 3 (agentic `Clause R`, `Table R`, `pass@1`, `pass^k`), Layer 4 (deterministic rails + TREC vital nugget recall + Citation Attribution Precision + CRAG score + `calibrate.py` `--export-calibration` / `--score-calibration`).
