# Hong Kong Traffic Signs & Road Markings Assistant

Welcome to the engineering and architecture documentation for the **Hong Kong Traffic Signs & Road Markings Assistant** — a grounded, bilingual (`English` / `繁體中文`) AI engineering system built over Hong Kong Transport Department's *Transport Planning and Design Manual (TPDM) Volume 3 (August 2026)*, ~157,372 surveyed sign records, and 1,327 CAD-ready SVG/DXF drawings.

<div class="hk-metrics-grid">
  <div class="hk-metric-card">
    <div class="hk-metric-value">1,690 / 76</div>
    <div class="hk-metric-label">Indexed TPDM Vol. 3 clauses &amp; structured tables (3.8 MB read-only SQLite)</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">98.9% / 100%</div>
    <div class="hk-metric-label">Layer 3 agentic clause recall &amp; table recall (68-case benchmark v2.0)</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">100% / 0.0%</div>
    <div class="hk-metric-label">Near-miss abstention accuracy &amp; vital contradiction rate</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">157,372 · 1,327</div>
    <div class="hk-metric-label">Surveyed HK traffic signs &amp; downloadable SVG/DXF drawings</div>
  </div>
</div>

---

## Documentation Architecture

This portal synthesizes **Diátaxis** (task separation), **arc42 + C4** (architecture views), **MADR** (Architecture Decision Records), and **LLM agent/RAG governance practices**, focusing roughly **70% on the AI Assistant core** and **30% on companion systems and data pipelines**.

![Documentation Architecture tree map showing reading paths from Quick Start into Assistant Core, Evaluation, Reference, ADRs, and Companion Modules](../assets/images/docs-architecture.svg#only-light)
![Documentation Architecture tree map showing reading paths from Quick Start into Assistant Core, Evaluation, Reference, ADRs, and Companion Modules](../assets/images/docs-architecture-dark.svg#only-dark)

### Recommended Reading Paths

| Reader Profile | Suggested Starting Sequence |
| --- | --- |
| **Technical & Portfolio Reviewers** | [System Architecture](assistant/architecture.md) → [LangGraph Agent Loop](assistant/agent-loop.md) → [TPDM Volume 3 RAG](assistant/tpdm-rag.md) → [Guardrails & Verification](assistant/guardrails.md) → [4-Layer RAG Benchmark](evaluation/rag-benchmark.md) → [ADRs](adr/index.md) |
| **Backend & AI Contributors** | [Quick Start](getting-started/quickstart.md) → [Agent Tool Contracts](reference/tools.md) → [HTTP API Reference](reference/api.md) → [Data & Storage Schemas](reference/data-schemas.md) → [Testing & CI Pipeline](evaluation/testing-and-ci.md) |
| **Data & CAD Maintainers** | [Data & Indexing Pipelines](modules/data-pipelines.md) → [svg2dxf CAD Converter](modules/svg2dxf-converter.md) → [Interactive Survey Map](modules/interactive-map.md) → [Drawing Gallery](modules/drawing-gallery.md) |

---

## System At-a-Glance

| Subsystem | Responsibility | Key Code Paths |
| --- | --- | --- |
| **Bounded Tool-Calling Agent** | LangGraph `StateGraph` (`model ⇄ tools ⇄ choose → verify → finish`), execution budgets, HITL interrupts, DeepSeek high-reasoning support | `src/svg2dxf/server/search_agent.py`, `agent.py`, `tools.py` |
| **TPDM Volume 3 Hybrid RAG** | Offline PyMuPDF structured parser + runtime immutable SQLite FTS5 retriever with 50+ Cantonese glossary terms | `scripts/build_tpdm_index.py`, `src/svg2dxf/server/tpdm.py`, `data/tpdm.sqlite` |
| **Spatial & Catalog Data Planes** | HK1980→WGS84 place resolution (local + Lands Dept API), split-cell Haversine sign queries, verified bilingual drawing catalog | `src/svg2dxf/server/{places,geo,catalog}.py` |
| **Verification & Data-Only UI** | Opaque `p1`/`c1`/`t1` handles, numeric & citation checks, 1× bounded repair, deterministic cards & inline Leaflet mini-maps | `src/svg2dxf/server/presentation.py`, `site/assets/{assistant,inline-map}.js` |
| **Persistent Session Store** | Standalone SQLite WAL history database on Docker volume (`assistant_history`) with agent memory hydration | `src/svg2dxf/server/session_store.py`, `src/svg2dxf/server/app.py` |
| **4-Layer Evaluation Suite** | Offline parser audit, pure IR metrics, multi-turn agentic recall, TREC/CRAG LLM judge & human calibration | `scripts/run_tpdm_benchmark.py`, `scripts/tpdm_bench/*`, `data/tpdm-benchmark-v2.json` |
| **Companion Tools & Converter** | Static Drawing Gallery, Interactive Survey Map, and `svg2dxf` Shapely/ezdxf CAD pipeline | `site/{gallery,map}.html`, `src/svg2dxf/{cli,parser,geometry,dxf_writer,webapp}.py` |

!!! note "Legal & Engineering Disclaimer"
    Indexed excerpts and tables come from the Transport Department's *TPDM Volume 3 (August 2026)* and *Digitized Traffic Aids Drawings* open data. Both are provided as engineering reference and drafting aids — always verify against the official PDF and Hong Kong legislation before formal works submissions.
