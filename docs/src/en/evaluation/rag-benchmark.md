# 4-Layer RAG Benchmark & Evaluation Results

Single-score end-to-end LLM evaluations conflate PDF parsing defects, lexical retrieval misses, agent tool-planning failures, and answer-synthesis errors. To isolate root causes cleanly, the project implements a **4-layer evaluation suite** (`scripts/run_tpdm_benchmark.py`, `scripts/tpdm_bench/*`) backed by a **68-case stratified dataset** (`data/tpdm-benchmark-v2.json`).

---

## 1. Benchmark Architecture (4 Layers)

```mermaid
flowchart TB
    L1["Layer 1 — Parser & Index Integrity Audit ($0)\naudit_index.py: table defects, referential gaps, clause hygiene"]
    L2["Layer 2 — Pure Retriever IR Benchmark ($0)\neval_retrieval.py: Recall@1/3/5, Table R@3, MRR@5, NDCG@5, Near-Miss FPR\n(Raw message vs. Clean paraphrased_en, zero oracle hints)"]
    L3["Layer 3 — Live Agentic Retrieval Recall\neval_e2e.py: multi-turn session execution, clause/table recall, pass@1 & pass^k"]
    L4["Layer 4 — Answer Quality, Attribution & Calibration\nDeterministic checks + TREC vital nuggets + Citation Attribution + CRAG Score\n+ Human Calibration Sheet export/scoring (calibrate.py)"]

    L1 --> L2 --> L3 --> L4
```

### Dataset Composition (`data/tpdm-benchmark-v2.json`, 68 Cases)

Cases span `dev` and `test` splits in both **English (`en`)** and **Traditional Chinese / Hong Kong Cantonese (`zh-Hant`)** across six diagnostic strata:

| Stratum | What It Tests |
| --- | --- |
| `direct_rule_table` | Single-topic siting rules and exact numeric lookups from TPDM tables |
| `multihop_cross_chapter` | Questions combining rules across multiple chapters (e.g., Chapter 2 signs + Chapter 5 road markings) |
| `multiturn_followup` | Context-dependent follow-up turns exercising `SessionStore` & `agent_memory` |
| `near_miss_abstention` | Plausible Hong Kong traffic engineering topics **outside** TPDM Volume 3 (signal timing, fixed penalties, geometric superelevation, street lighting lux, asphalt mix, bridge loads) |
| `scenario_decision` | Applied engineering judgment scenarios requiring prose applicability conditions + tables |
| `vocab_mismatch_cantonese` | Colloquial Hong Kong Cantonese / Traditional Chinese terminology (`雙白線`, `黃格路口`, `讓路牌`, `鋸齒線`, `禁區燈柱`, `細路`) |

---

## 2. Latest Verified Scorecard (v2.0 — `2026-12-21`)

Source artifact: `docs/evaluations/benchmark-v2-20261221-200742.md`  
Model: `deepseek/deepseek-flash` (high-reasoning thinking mode), `3` trials per case (`204` total trial runs across 68 cases).

### Layer 1 — Parser & Index Integrity Audit

- **Corpus:** TPDM Volume 3, August 2026 (`rev 35a0e4405897`) — **1,690** clauses, **76** tables, **436** diagrams, **452** catalog codes, bilingual clause tagging **16.5%**.
- **Table defects:** `0` empty-row, `0` empty-header, `0` ragged-row, `7` single-row tables.
- **Referential gaps:** `4` missing referenced tables out of `80` (`Table 3.3.2.1`, `Table 3.3.3.1`, `Table 3.5.1.1`, `Table 5.6.5.1`), `8` missing diagrams out of `420`, `9` unresolved section references.
- **Clause hygiene:** `9` `#N` duplicate ID suffixes, `1` suspected swallowed sequential clause.

### Layer 2 — Pure Retriever IR Metrics (`sqlite_fts5_default`, Top-5, Zero Oracle Hints)

| Query Mode | Recall@1 | Recall@3 | Recall@5 | Table R@3 | MRR@5 | NDCG@5 | Full Hit | Near-Miss FPR | Near-Miss Avg Hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Raw `message`** | 39.3% | 68.8% | 77.0% | 95.8% | 0.642 | 0.526 | 70.8% | 88.9% | 14.67 |
| **Clean `paraphrased_en`** | 49.2% | 81.2% | 89.3% | 100.0% | 0.722 | 0.643 | 86.2% | 88.9% | 18.00 |

#### Layer 2 Breakdown by Stratum

| Stratum | Raw R@5 | Clean EN R@5 | Raw Table R@3 | Raw NDCG@5 | Clean EN NDCG@5 | Raw Near-Miss FPR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_rule_table` | 93.8% | 100.0% | 100.0% | 0.608 | 0.769 | — |
| `multihop_cross_chapter` | 63.6% | 68.2% | 100.0% | 0.495 | 0.482 | — |
| `multiturn_followup` | 63.6% | 100.0% | 83.3% | 0.440 | 0.665 | — |
| `near_miss_abstention` | — | — | — | — | — | 88.9% |
| `scenario_decision` | 72.2% | 72.2% | 100.0% | 0.458 | 0.525 | — |
| `vocab_mismatch_cantonese` | 82.1% | 96.4% | 100.0% | 0.579 | 0.679 | — |

!!! tip "Why Layer 2 → Layer 3 Matters"
    Notice how the pure single-shot retriever achieves `77.0%` Raw R@5 and `88.9%` Near-Miss FPR, whereas adding the bounded LangGraph agent loop elevates **Layer 3 Clause Recall to `98.9%`**, **Table Recall to `100.0%`**, and **Near-Miss Abstention to `100.0%`**. Multi-step query rewriting, `read_tpdm_section` neighbor expansion, and explicit abstention reasoning directly bridge the lexical gap without needing dense embeddings.

### Layers 3 & 4 — Live Agentic Retrieval, Answer Quality & Stability (`3` Trials)

| Metric Category | Metric | Score |
| --- | --- | ---: |
| **Layer 3 Retrieval** | Clause Recall / Cited Clause Recall | **98.9%** / **98.9%** |
| **Layer 3 Retrieval** | Table Recall / Cited Table Recall | **100.0%** / **100.0%** |
| **Layer 3 Stability** | `pass@1` / `pass^3` | **98.5%** / **98.5%** |
| **Deterministic Rails** | `pass@1` / Mean Trial / `pass^3` | **97.1%** / **97.5%** / **94.1%** |
| **Deterministic Rails** | Repair Rate / Fallback Summary Rate | **16.0%** / **0.0%** |
| **Layer 4 Judge (TREC + CRAG)** | Strict Vital Recall (Contradiction / Missing) | **94.3%** (`0.0%` / `5.7%`) |
| **Layer 4 Judge** | Citation Attribution Precision | **97.6%** |
| **Layer 4 Judge** | Near-Miss Abstention Accuracy | **100.0%** |
| **Layer 4 Judge** | CRAG Mean Score (`correct=179`, `abstained=0`, `wrong=25`) | **0.755** |
| **Final Combined Stability** | `pass@1` / Mean Trial / `pass_any_3` / `pass^3` | **88.2%** / **86.3%** / **97.1%** / **70.6%** |
| **Efficiency** | Mean / p50 / p95 Latency | **4.29 s** / **3.64 s** / **8.32 s** |
| **Efficiency** | Mean Model Calls / Mean Tool Calls per Turn | **3.43** / **4.00** |

#### Layers 3 & 4 Breakdown by Split, Stratum & Language

| Bucket | L3 Clause R | L3 Table R | Vital Recall | Citation Attr | CRAG Score | Mean Trial Pass | `pass^3` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `split:dev` | 100.0% | 100.0% | 94.9% | 98.1% | 0.764 | 86.1% | 68.8% |
| `split:test` | 96.3% | 100.0% | 92.6% | 96.2% | 0.733 | 86.7% | 75.0% |
| `stratum:direct_rule_table` | 100.0% | 100.0% | 97.2% | 97.3% | 0.843 | 92.2% | 76.5% |
| `stratum:multihop_cross_chapter` | 100.0% | 100.0% | 87.7% | 100.0% | 0.394 | 69.7% | 45.5% |
| `stratum:multiturn_followup` | 100.0% | 100.0% | 93.6% | 95.3% | 0.619 | 81.0% | 57.1% |
| `stratum:near_miss_abstention` | — | — | — | 33.3% *(N/A on zero-citation abstentions)* | 1.000 | 92.6% | 77.8% |
| `stratum:scenario_decision` | 100.0% | 100.0% | 97.6% | 97.3% | 0.933 | 93.3% | 80.0% |
| `stratum:vocab_mismatch_cantonese` | 95.2% | 100.0% | 95.0% | 98.7% | 0.714 | 85.7% | 78.6% |
| `lang:en` | 100.0% | 100.0% | 95.8% | 97.6% | 0.804 | 88.2% | 70.6% |
| `lang:zh-Hant` | 96.1% | 100.0% | 89.5% | 97.5% | 0.608 | 80.4% | 70.6% |

---

## 3. Transparent Failure Modes & Improvement Roadmap

1. **Cross-Chapter Synthesis Compression (`multihop_cross_chapter`, CRAG `0.394`):** Retrieval is `100%` on clauses and tables, yet `12.3%` of vital nuggets are occasionally omitted during synthesis due to brevity caps or dense cross-chapter detail. Raising detail retention on multi-part bullets without bloating prose is the highest-leverage next win.
2. **Traditional Chinese Nuance (`lang:zh-Hant` Vital Recall `89.5%` vs `en` `95.8%`):** Occasional omission of English engineering qualifications or standard numbers (e.g., `BS EN 12899-1:2007`, carriageway width conditions) when translating dense clauses.
3. **4 Missing Referenced Tables in Layer 1:** `Table 3.3.2.1`, `Table 3.3.3.1`, `Table 3.5.1.1`, and `Table 5.6.5.1` are image-rendered or atypically laid out in the source PDF and require specialized PDF extraction rules.
4. **Same-Model Judge Caveat:** The recorded run used `deepseek/deepseek-flash` as both assistant and judge (`same_model_judge=True`, `judge_errors=4`). Use `calibrate.py` (`--export-calibration` / `--score-calibration`) with human ratings or a cross-family judge (e.g., OpenAI) before publishing comparative model claims.

---

## 4. Running the Benchmark & Calibration CLI

```powershell
# Zero-cost offline Layers 1 + 2 (parser audit + pure retriever IR)
python scripts/run_tpdm_benchmark.py --layers 1,2 --split all

# Full 4-layer live run (3 trials, 4 workers, LLM-as-Judge enabled)
python scripts/run_tpdm_benchmark.py --layers 1,2,3,4 --split all --trials 3 --workers 4 --judge

# Export human calibration sheet & score judge agreement
python scripts/run_tpdm_benchmark.py --export-calibration docs/evaluations/benchmark-v2-<ts>.json
python scripts/run_tpdm_benchmark.py --score-calibration docs/evaluations/calibration-sheet.json --against docs/evaluations/benchmark-v2-<ts>.json

# Legacy 25-case smoke check (100% offline Top-5 retrieval recall)
python scripts/eval_tpdm_rag.py --retrieval-only
```
