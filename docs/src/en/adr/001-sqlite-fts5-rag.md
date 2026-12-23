# Why Local Manual Search

## The Challenge

The assistant must answer precise questions from Hong Kong's 764-page *TPDM Volume 3 (August 2026)* — including exact clause numbers (`2.3.2.6`), drawing codes (`TS_101`, `RM_1013`), statutory figure distinctions (`TC` vs. `TS`), multi-row visibility tables (`Table 2.3.2.1`), and everyday Hong Kong Cantonese terms (`雙白線`, `黃格路口`, `讓路牌`).

At the same time, anyone should be able to launch the app locally with one Docker command, using modest memory and zero extra cloud subscriptions.

## What We Chose

We built a **two-step local manual search file** instead of an external AI search server:

1. **Read the official PDF once offline:** Turn the 764-page PDF into a single `3.8 MB` searchable database file that preserves numbered clauses, multi-row tables, diagram page numbers, `TS`/`RM` vs. `TC` separation, and cross-references.
2. **Search it locally in read-only mode:** Combine exact code/clause boosts, a 50+ entry Cantonese glossary, smart keyword matching, and neighboring-clause reading right inside Python with zero extra server software.

## Benefits & Trade-Offs

- **Benefits:** Zero extra hosting cost, zero extra memory-hungry containers, instant exact matches on sign codes and table numbers, and **98.9%** clause discovery / **100%** table discovery when paired with the multi-step assistant.
- **Trade-offs:** Unusual Cantonese phrasing or brand-new synonyms rely on our Cantonese glossary and the AI rewriting search terms into English. Whenever Transport Department releases a new PDF edition, a maintainer re-runs the offline build script once.

## Other Options We Considered

- **Cloud AI semantic search server:** Adds heavy server memory, extra API costs, and often confuses very similar alphanumeric codes (like `TS_102` vs. `TS_103`) or scrambles multi-row tables.
- **Chopping raw PDF text into equal-sized chunks:** Cuts numbered engineering clauses in half and breaks borderless multi-line tables like `Table 2.3.2.1`.

??? info "Technical details: ADR-001 record & source scope"

    - **Status:** Accepted (`ADR-001: Zero-Dependency Read-Only SQLite FTS5 Hybrid RAG`)
    - **Scope:** `scripts/build_tpdm_index.py`, `src/svg2dxf/server/tpdm.py`, `data/tpdm.sqlite`
    - **Key runtime details:** Opened via `?mode=ro&immutable=1` using stdlib `sqlite3` under Docker `mem_limit: 1g` / `read_only: true`. Combines exact clause/table/code boosts, `CANTONESE_GLOSSARY`, weighted FTS5 BM25 (`AND` → selective `OR` with `min_token_hits=2`), reverse `clause_refs` table boosts, and `read_tpdm_section` topic expansion. Layer 2 Raw R@5 is `77.0%` vs. Layer 3 Agentic Clause Recall `98.9%` and Table Recall `100.0%`.
