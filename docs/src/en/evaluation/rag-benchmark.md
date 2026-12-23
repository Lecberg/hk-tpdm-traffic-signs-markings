# Accuracy Test Results

When an AI assistant gets an engineering question wrong, it is important to know **where** the mistake happened — was a table missed in the PDF, did keyword search miss the right page, or did the AI summarize a rule poorly?

To test each step separately, we built a **4-step accuracy test** using **68 real-world Hong Kong traffic questions** in English, Traditional Chinese, and everyday Cantonese.

---

## 1. What the Four Test Layers Check

The diagram below shows how the four checks stack from reading the PDF at the bottom up to grading the final user-facing answers at the top.

![Four-layer accuracy testing diagram stacking PDF file audit, keyword search check, full assistant lookup check, and final answer grading](../../assets/images/rag-benchmark-layers.svg#only-light)
![Four-layer accuracy testing diagram stacking PDF file audit, keyword search check, full assistant lookup check, and final answer grading](../../assets/images/rag-benchmark-layers-dark.svg#only-dark)

1. **Step 1 — Did we read the manual PDF cleanly?** Checks the parsed database for empty rows, broken tables, missing diagrams, or skipped clauses.
2. **Step 2 — Does basic keyword search find the right pages?** Tests one-shot keyword search on its own, without any AI rewriting.
3. **Step 3 — Does the full assistant find the right rules and tables?** Runs the full multi-step assistant and checks whether it pulled every required clause and table.
4. **Step 4 — Are the final answers accurate, well-cited, and honest?** Checks that answers pass automatic fact-checking, match the manual without contradicting it, cite the right pages, and decline out-of-scope questions cleanly.

### Six Question Types in the 68-Question Test Set

| Question Type | Examples of What It Tests |
| --- | --- |
| **Direct rules & tables** | Single-topic siting rules and exact numbers from TPDM tables |
| **Multi-chapter questions** | Rules that span multiple chapters (for example, Chapter 2 signs paired with Chapter 5 road markings) |
| **Follow-up questions** | Multi-turn conversations where the second question relies on earlier chat context |
| **Out-of-scope questions** | Realistic Hong Kong road topics **not** covered by TPDM Volume 3 (traffic signal timings, fixed-penalty fines, curve superelevation, street lighting levels, asphalt mixes, bridge loads) |
| **Practical design scenarios** | Applied engineering judgment requiring both written conditions and numeric tables |
| **Everyday Cantonese wording** | Colloquial Hong Kong terms (`雙白線`, `黃格路口`, `讓路牌`, `鋸齒線`, `禁區燈柱`, `細路`) |

---

## 2. Headline Results (December 2026 Run)

Tested with `deepseek-flash` across **3 full repeats** of all 68 questions (**204 total runs**):

| What Was Measured | Result | Plain Meaning |
| --- | ---: | --- |
| **Manual clauses found by assistant** | **98.9%** | Almost every required clause was located and cited. |
| **Manual tables found by assistant** | **100.0%** | Every required TPDM table was found across all runs. |
| **Out-of-scope questions declined** | **100.0%** | Never guessed or made up rules for topics outside TPDM Volume 3. |
| **Contradictions against the manual** | **0.0%** | Zero answers contradicted official TPDM facts. |
| **Citation accuracy** | **97.6%** | Citations pointed to the right clause or table almost every time. |
| **Key facts included in answer** | **94.3%** | Most key facts made it into the concise summary (`5.7%` minor omissions). |
| **Automatic fact-check pass rate** | **97.5%** | Passed built-in number and citation checks (`16.0%` used the 1 automatic retry; `0.0%` fell back to template text). |
| **Typical response time** | **3.6 s** median | Mean `4.3 s` (average `3.4` AI steps and `4.0` lookups per question). |

!!! tip "Why Multi-Step Search Beats Single-Shot Search"
    Plain one-shot keyword search alone found **77.0%** of target clauses in the top 5 results and often pulled noisy hits on out-of-scope questions. Adding the step-by-step assistant workflow lifted clause discovery to **98.9%**, table discovery to **100.0%**, and out-of-scope refusal accuracy to **100.0%** — without needing a heavy cloud AI search server.

---

## 3. Honest Limitations & What We Are Improving

We publish the known weak spots openly alongside the strengths:

1. **Long cross-chapter answers can be over-compressed:** Even when the assistant finds `100%` of the right clauses and tables across multiple chapters, the short-summary cap occasionally drops secondary details (`87.7%` key-fact coverage on multi-chapter questions). Keeping multi-part bullets fuller without turning answers into walls of text is our top priority.
2. **Traditional Chinese nuance:** Traditional Chinese replies cover `89.5%` of key facts vs. `95.8%` in English, occasionally omitting English standard codes (like `BS EN 12899-1:2007`) or extra road-width caveats when translating dense paragraphs.
3. **Four image-based tables still missing from the PDF parser:** `Table 3.3.2.1`, `Table 3.3.3.1`, `Table 3.5.1.1`, and `Table 5.6.5.1` are stored as images or unusual layouts in Transport Department's PDF and need dedicated extraction rules.
4. **Same-model grading note:** This test run used the same model family (`deepseek-flash`) to both answer and grade (`4` judge errors). When comparing different AI models formally, we pair results with human spot-checks or a separate grading model.

---

??? info "Technical details: full 4-layer metrics, per-stratum breakdown, and CLI commands"

    Source artifact: `docs/evaluations/benchmark-v2-20261221-200742.md` · Dataset: `data/tpdm-benchmark-v2.json` (`68` cases, `dev` + `test`, `en` + `zh-Hant`) · Model: `deepseek/deepseek-flash` (high-reasoning thinking mode), `3` trials/case (`204` runs).

    ### Layer 1 — Parser & Index Integrity Audit (`rev 35a0e4405897`)

    - Corpus: **1,690** clauses, **76** tables, **436** diagrams, **452** catalog codes, bilingual clause tagging **16.5%**.
    - Table defects: `0` empty-row, `0` empty-header, `0` ragged-row, `7` single-row tables.
    - Referential gaps: `4` missing referenced tables out of `80` (`Table 3.3.2.1`, `Table 3.3.3.1`, `Table 3.5.1.1`, `Table 5.6.5.1`), `8` missing diagrams out of `420`, `9` unresolved section references, `9` `#N` duplicate ID suffixes, `1` suspected swallowed sequential clause.

    ### Layer 2 — Pure Retriever IR Metrics (`sqlite_fts5_default`, Top-5, Zero Oracle Hints)

    | Query Mode | Recall@1 | Recall@3 | Recall@5 | Table R@3 | MRR@5 | NDCG@5 | Full Hit | Near-Miss FPR | Near-Miss Avg Hits |
    | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
    | Raw `message` | 39.3% | 68.8% | 77.0% | 95.8% | 0.642 | 0.526 | 70.8% | 88.9% | 14.67 |
    | Clean `paraphrased_en` | 49.2% | 81.2% | 89.3% | 100.0% | 0.722 | 0.643 | 86.2% | 88.9% | 18.00 |

    | Stratum | Raw R@5 | Clean EN R@5 | Raw Table R@3 | Raw NDCG@5 | Clean EN NDCG@5 | Raw Near-Miss FPR |
    | --- | ---: | ---: | ---: | ---: | ---: | ---: |
    | `direct_rule_table` | 93.8% | 100.0% | 100.0% | 0.608 | 0.769 | — |
    | `multihop_cross_chapter` | 63.6% | 68.2% | 100.0% | 0.495 | 0.482 | — |
    | `multiturn_followup` | 63.6% | 100.0% | 83.3% | 0.440 | 0.665 | — |
    | `near_miss_abstention` | — | — | — | — | — | 88.9% |
    | `scenario_decision` | 72.2% | 72.2% | 100.0% | 0.458 | 0.525 | — |
    | `vocab_mismatch_cantonese` | 82.1% | 96.4% | 100.0% | 0.579 | 0.679 | — |

    ### Layers 3 & 4 — Agentic Recall, TREC/CRAG Judge & Stability (`3` Trials)

    | Metric Category | Metric | Score |
    | --- | --- | ---: |
    | Layer 3 Retrieval | Clause Recall / Cited Clause Recall | **98.9%** / **98.9%** |
    | Layer 3 Retrieval | Table Recall / Cited Table Recall | **100.0%** / **100.0%** |
    | Layer 3 Stability | `pass@1` / `pass^3` | **98.5%** / **98.5%** |
    | Deterministic Rails | `pass@1` / Mean Trial / `pass^3` | **97.1%** / **97.5%** / **94.1%** |
    | Deterministic Rails | Repair Rate / Fallback Summary Rate | **16.0%** / **0.0%** |
    | Layer 4 Judge (TREC + CRAG) | Strict Vital Recall (Contradiction / Missing) | **94.3%** (`0.0%` / `5.7%`) |
    | Layer 4 Judge | Citation Attribution Precision / Near-Miss Abstention | **97.6%** / **100.0%** |
    | Layer 4 Judge | CRAG Mean Score (`correct=179`, `abstained=0`, `wrong=25`) | **0.755** |
    | Combined Stability | `pass@1` / Mean Trial / `pass_any_3` / `pass^3` | **88.2%** / **86.3%** / **97.1%** / **70.6%** |
    | Efficiency | Mean / p50 / p95 Latency · Mean Model / Tool Calls | **4.29 s** / **3.64 s** / **8.32 s** · **3.43** / **4.00** |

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

    ### Benchmark & Calibration CLI (`scripts/run_tpdm_benchmark.py`)

    ```powershell
    # Zero-cost offline Layers 1 + 2
    python scripts/run_tpdm_benchmark.py --layers 1,2 --split all

    # Full 4-layer live run (3 trials, 4 workers, LLM judge)
    python scripts/run_tpdm_benchmark.py --layers 1,2,3,4 --split all --trials 3 --workers 4 --judge

    # Export human calibration sheet & score agreement
    python scripts/run_tpdm_benchmark.py --export-calibration docs/evaluations/benchmark-v2-<ts>.json
    python scripts/run_tpdm_benchmark.py --score-calibration docs/evaluations/calibration-sheet.json --against docs/evaluations/benchmark-v2-<ts>.json

    # Legacy 25-case smoke check (100% offline Top-5 recall)
    python scripts/eval_tpdm_rag.py --retrieval-only
    ```
