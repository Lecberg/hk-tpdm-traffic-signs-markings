# TPDM Volume 3 RAG Benchmark Report (v2.0)

- **Generated (UTC):** `2026-12-21T10:43:59.621262+00:00`
- **Dataset:** `data\tpdm-benchmark-v2.json` (68 cases, split=`all`)
- **Layers executed:** `[1, 2, 3, 4]`

## Layer 1 — Parser & Index Integrity Audit

- **Index:** TPDM Volume 3, August 2026 (rev `6558c828b87b`) — **1638** clauses, **72** tables, **436** diagrams, **452** catalog codes, bilingual clause tagging **16.5%**.
- **Table defects:** 1 empty-row table(s), 0 empty-header, 0 ragged-row, 6 single-row table(s).
- **Referential gaps:** 8 missing referenced table(s) out of 80, 8 missing diagram(s) out of 421, 17 unresolved section ref(s).
- **Clause hygiene:** 2 `#N` duplicate IDs, 32 suspected swallowed sequential clause(s).

**Empty-row tables:** `Table 3.5.5.2` (p. 276)

**Missing referenced tables:** `Table 2.3.3.2`, `Table 3.3.2.1`, `Table 3.3.3.1`, `Table 3.5.1.1`, `Table 3.6.3.2`, `Table 5.6.5.1`, `Table 7.3.2.5`, `Table 7.3.2.7`

## Layer 2 — Pure Retriever Benchmark (`sqlite_fts5_default`, Top-5, zero oracle hints)

| Query Mode | Recall@1 | Recall@3 | Recall@5 | Table R@3 | MRR@5 | NDCG@5 | Full Hit | Near-Miss FPR | Near-Miss Avg Hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Raw `message`** | 31.1% | 53.3% | 54.1% | 91.7% | 0.492 | 0.414 | 49.2% | 100.0% | 16.11 |
| **Clean `paraphrased_en`** | 50.0% | 76.2% | 82.8% | 100.0% | 0.696 | 0.597 | 80.0% | 100.0% | 18.89 |

### Layer 2 Breakdown by Stratum (Raw vs. Clean EN)

| Stratum | Raw R@5 | Clean EN R@5 | Raw Table R@3 | Raw NDCG@5 | Clean EN NDCG@5 | Raw Near-Miss FPR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `direct_rule_table` | 81.2% | 93.8% | 100.0% | 0.616 | 0.697 | — |
| `multihop_cross_chapter` | 63.6% | 63.6% | 100.0% | 0.504 | 0.492 | — |
| `multiturn_followup` | 45.5% | 81.8% | 66.7% | 0.323 | 0.497 | — |
| `near_miss_abstention` | — | — | — | — | — | 100.0% |
| `scenario_decision` | 50.0% | 66.7% | 100.0% | 0.403 | 0.512 | — |
| `vocab_mismatch_cantonese` | 25.0% | 96.4% | 100.0% | 0.191 | 0.712 | — |

## Layers 3 & 4 — Live Agentic Retrieval, Answer & Attribution (`deepseek-flash`, 3 trial(s))

- **Assistant:** `deepseek/deepseek-flash`
- **Judge:** `deepseek/deepseek-flash` (reasoning=`default`, same_model_judge=`True`)
- **Layer 3 Evidence Recall:** Clause **90.7%** (cited 86.6%), Table **98.6%** (cited 98.6%), pass@1 **80.9%**, pass^3 **75.0%**.
- **Deterministic Checks:** pass@1 **77.9%**, mean trial **77.0%**, pass^3 **72.1%**, repair rate 27.1%, fallback summary rate 1.8%.
- **Efficiency:** mean latency **2.997s** (p50 2.95s, p95 5.084s), mean **3.7867** model calls & **4.7422** tool calls/turn.

- **Layer 4 Judge (TREC + CRAG):** Strict Vital Recall **81.5%** (contradiction 0.6%, missing 17.9%), Citation Attribution Precision **89.1%**, Near-Miss Abstention **88.0%**, **CRAG Mean Score `0.324`** (`correct=135`, `abstained=0`, `wrong=69`), judge errors=2.
- **Final Stability (Det + Judge):** pass@1 **55.9%**, mean trial **51.5%**, pass_any_3 **67.7%**, **pass^3 38.2%**.

### Layers 3 & 4 Breakdown by Split & Stratum

| Bucket | L3 Clause R | L3 Table R | Vital Recall | Citation Attr | CRAG Score | Mean Trial Pass | pass^k |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| split:`dev` | 91.1% | 98.0% | 83.9% | 90.1% | 0.347 | 52.8% | 37.5% |
| split:`test` | 89.8% | 100.0% | 75.0% | 86.7% | 0.267 | 48.3% | 40.0% |
| stratum:`direct_rule_table` | 85.4% | 100.0% | 87.0% | 93.0% | 0.451 | 62.7% | 47.1% |
| stratum:`multihop_cross_chapter` | 92.4% | 88.9% | 66.7% | 89.9% | -0.273 | 36.4% | 18.2% |
| stratum:`multiturn_followup` | 87.9% | 100.0% | 87.5% | 85.6% | 0.333 | 52.4% | 42.9% |
| stratum:`near_miss_abstention` | — | — | — | 60.0% | 0.630 | 11.1% | 11.1% |
| stratum:`scenario_decision` | 98.2% | 100.0% | 85.7% | 91.2% | 0.533 | 66.7% | 40.0% |
| stratum:`vocab_mismatch_cantonese` | 92.9% | 100.0% | 82.1% | 93.3% | 0.286 | 64.3% | 57.1% |
| lang:`en` | 90.1% | 98.6% | 83.7% | 88.9% | 0.399 | 54.9% | 41.2% |
| lang:`zh-Hant` | 92.2% | 100.0% | 74.7% | 89.6% | 0.098 | 41.2% | 29.4% |

