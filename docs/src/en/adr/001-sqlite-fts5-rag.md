# ADR-001: Zero-Dependency Read-Only SQLite FTS5 Hybrid RAG

- **Status:** Accepted
- **Scope:** `scripts/build_tpdm_index.py`, `src/svg2dxf/server/tpdm.py`, `data/tpdm.sqlite`

## Context

The assistant must answer precision traffic-engineering questions over the 764-page *Hong Kong TPDM Volume 3 (August 2026)* — including exact clause numbers (`2.3.2.6`), drawing codes (`TS_101`, `RM_1013`), statutory figure distinctions (`TC` vs. `TS`), structured multi-row visibility/size tables (`Table 2.3.2.1`), and Hong Kong Cantonese engineering terms (`雙白線`, `黃格路口`, `讓路牌`).

The Docker backend runs under strict local resource limits (`mem_limit: 1g`, `read_only: true`) and must deploy with a single `docker compose up` without downloading gigabyte embedding weights or maintaining an external vector database container.

## Decision

Build a **two-stage, zero-dependency SQLite FTS5 hybrid retriever**:

1. **Offline PyMuPDF Parser:** Parses the PDF once into a normalized relational + FTS5 SQLite database (`data/tpdm.sqlite`, `3.8 MB`), preserving numbered clause hierarchy, governing `topic_code`, borderless multiline tables, diagram pages, `TS`/`RM` vs. `TC` code separation, and a cross-reference graph (`clause_refs`).
2. **Read-Only Runtime Engine:** Opens `data/tpdm.sqlite` via `?mode=ro&immutable=1` using only Python's standard library `sqlite3`, fusing exact clause/table/code boosts, a 50+ term `CANTONESE_GLOSSARY`, column-weighted FTS5 BM25 (`AND` → selective `OR` with `min_token_hits=2`), reverse `clause_refs` table boosts, and topic-aware neighbor expansion (`read_tpdm_section`).

## Consequences

- **Positive:** Zero runtime embedding API costs or latency; zero extra pip/Docker services; exact match precision on codes/clauses/tables; deterministic `100%` Layer 3 table recall and `98.9%` Layer 3 clause recall when paired with the agentic query-rewrite loop.
- **Negative / Trade-offs:** Pure single-shot retrieval on colloquial Cantonese or unseen synonyms relies on the curated `CANTONESE_GLOSSARY` and the LLM's multi-step English keyword reformulation (Layer 2 Raw R@5 is `77.0%` vs. Layer 3 Agentic Clause Recall `98.9%`).
- **Operational note:** Source PDF updates require re-running `scripts/build_tpdm_index.py` offline and committing the compact `3.8 MB` SQLite artifact.

## Rejected Alternatives

- **External Vector DB (Qdrant / Milvus / pgvector) + Cloud Embeddings:** Adds container RAM overhead, runtime embedding API keys/latency, and poor exact-match fidelity on alphanumeric drawing codes (`TS_102` vs. `TS_103`) and table structures.
- **Fixed-Size Token Chunking of Raw PDF Text:** Splits numbered clauses mid-condition and destroys borderless stacked-line PDF tables such as `Table 2.3.2.1`.
