# Architecture Decision Records (ADRs)

This log records the major engineering decisions behind the **Hong Kong Traffic Signs & Road Markings Assistant** using the lightweight **MADR** format (*Context → Decision → Consequences → Rejected Alternatives*).

| ID | Decision | Status | Core Subsystem |
| --- | --- | :---: | --- |
| [ADR-001](001-sqlite-fts5-rag.md) | Zero-Dependency Read-Only SQLite FTS5 Hybrid RAG | Accepted | `tpdm.py`, `build_tpdm_index.py` |
| [ADR-002](002-langgraph-opaque-handles.md) | Bounded LangGraph State Machine with Opaque Handles & Verify Gate | Accepted | `search_agent.py`, `tools.py` |
| [ADR-003](003-dual-edition-storage.md) | Dual-Edition Product/Docs Site + Split RO/RW SQLite Storage | Accepted | `compose.yaml`, `session_store.py`, `pages.yml` |
| [ADR-004](004-data-only-ui-cards.md) | Deterministic Data-Only UI Cards & Inline Leaflet Mini-Maps | Accepted | `presentation.py`, `assistant.js`, `inline-map.js` |
| [ADR-005](005-four-layer-benchmark.md) | Decoupled 4-Layer RAG Benchmark & Human Judge Calibration | Accepted | `run_tpdm_benchmark.py`, `scripts/tpdm_bench/*` |
