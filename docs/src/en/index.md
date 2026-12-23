# Hong Kong Traffic Signs & Road Markings Assistant

Welcome to the documentation for the **Hong Kong Traffic Signs & Road Markings Assistant** — a fact-checked bilingual (`English` / `繁體中文`) AI assistant built for Hong Kong road design and sign lookup.

It brings three official datasets into one place: Hong Kong Transport Department's *Transport Planning and Design Manual (TPDM) Volume 3 (August 2026)*, **157,372** surveyed roadside traffic sign records, and **1,327** downloadable SVG and AutoCAD-ready DXF drawings.

<div class="hk-metrics-grid">
  <div class="hk-metric-card">
    <div class="hk-metric-value">1,690 / 76</div>
    <div class="hk-metric-label">Searchable TPDM Vol. 3 clauses &amp; tables (August 2026 edition)</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">98.9% / 100%</div>
    <div class="hk-metric-label">How often the assistant finds the right clauses &amp; tables (68-question test)</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">100% / 0.0%</div>
    <div class="hk-metric-label">Out-of-scope questions declined &amp; factual contradictions</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">157,372 · 1,327</div>
    <div class="hk-metric-label">Surveyed Hong Kong signs &amp; downloadable SVG/DXF drawings</div>
  </div>
</div>

---

## How to Navigate These Docs

The site is organized from everyday usage at the top to developer details at the bottom. Every page starts in plain language and tucks low-level code, schemas, and configuration into expandable **Technical details** boxes.

The map below shows how the documentation sections branch out from Getting Started into how the assistant works, accuracy tests, included tools, developer references, and design choices.

![Documentation map showing reading paths from Getting Started into How the Assistant Works, Accuracy & Testing, Included Tools, Technical Reference, and Design Choices](../assets/images/docs-architecture.svg#only-light)
![Documentation map showing reading paths from Getting Started into How the Assistant Works, Accuracy & Testing, Included Tools, Technical Reference, and Design Choices](../assets/images/docs-architecture-dark.svg#only-dark)

### Recommended Reading Paths

| Who You Are | Suggested Starting Sequence |
| --- | --- |
| **First-Time Visitors & Traffic Practitioners** | [How to Use the Assistant](getting-started/assistant-guide.md) → [Interactive Sign Map](modules/interactive-map.md) → [Drawing Gallery](modules/drawing-gallery.md) → [Accuracy Test Results](evaluation/rag-benchmark.md) |
| **Running the App Yourself** | [Install & Run Locally](getting-started/quickstart.md) → [How to Use the Assistant](getting-started/assistant-guide.md) → [Settings & Setup Options](reference/configuration.md) |
| **Curious How the AI Avoids Mistakes** | [System Overview](assistant/architecture.md) → [How the AI Plans & Checks Answers](assistant/agent-loop.md) → [Searching the TPDM Manual](assistant/tpdm-rag.md) → [Accuracy & Safety Checks](assistant/guardrails.md) → [Summary of Design Choices](adr/index.md) |
| **Developers & Maintainers** | [Web API Endpoints](reference/api.md) → [Assistant Lookup Tools](reference/tools.md) → [Data Files & Formats](reference/data-schemas.md) → [Updating the Data](modules/data-pipelines.md) → [Automated Checks](evaluation/testing-and-ci.md) |

---

## What's Inside

| Area | What It Does for You |
| --- | --- |
| **AI Assistant Workflow** | Answers design-rule and location questions step by step with fixed safety limits, asking you to confirm when a place or sign name is ambiguous. |
| **Built-in TPDM Manual Search** | Searches all 764 pages of *TPDM Volume 3* locally — including exact clause numbers, tables, sign codes (`TS`/`RM`), and 50+ everyday Hong Kong Cantonese road terms. |
| **Map Search & Drawing Catalog** | Looks up Hong Kong places, counts surveyed roadside signs within `0.01–5 km`, and matches all 1,327 standard drawings for SVG/DXF download. |
| **Automatic Fact-Checking & Fixed Cards** | Checks every cited clause and number before showing an answer, and builds tables, counts, PDF links, and inline mini-maps straight from verified data. |
| **Saved Chat History** | Stores your past conversations privately on your own computer so you can search, rename, and continue yesterday's chat after restarting. |
| **Accuracy Testing** | Tests the manual parser, keyword search, full assistant, and final answers across 68 bilingual questions to verify accuracy and honesty. |
| **Standalone Tools** | Includes a public [Interactive Sign Map](modules/interactive-map.md), searchable [Drawing Gallery](modules/drawing-gallery.md), and an offline [SVG to DXF Converter](modules/svg2dxf-converter.md) for AutoCAD. |

??? info "Technical details: key source files by subsystem"

    | Subsystem | Engineering Stack | Key Code Paths |
    | --- | --- | --- |
    | **Bounded Tool-Calling Agent** | LangGraph `StateGraph` (`model ⇄ tools ⇄ choose → verify → finish`), execution budgets, HITL interrupts, DeepSeek high-reasoning support | `src/svg2dxf/server/search_agent.py`, `agent.py`, `tools.py` |
    | **TPDM Volume 3 Hybrid RAG** | Offline PyMuPDF structured parser + runtime immutable SQLite FTS5 retriever with 50+ Cantonese glossary terms | `scripts/build_tpdm_index.py`, `src/svg2dxf/server/tpdm.py`, `data/tpdm.sqlite` |
    | **Spatial & Catalog Data Planes** | HK1980→WGS84 place resolution (local + Lands Dept API), split-cell Haversine sign queries, verified bilingual drawing catalog | `src/svg2dxf/server/{places,geo,catalog}.py` |
    | **Verification & Data-Only UI** | Opaque `p1`/`c1`/`t1` handles, numeric & citation checks, 1× bounded repair, deterministic cards & inline Leaflet mini-maps | `src/svg2dxf/server/presentation.py`, `site/assets/{assistant,inline-map}.js` |
    | **Persistent Session Store** | Standalone SQLite WAL history database on Docker volume (`assistant_history`) with agent memory hydration | `src/svg2dxf/server/session_store.py`, `src/svg2dxf/server/app.py` |
    | **4-Layer Evaluation Suite** | Offline parser audit, pure IR metrics, multi-turn agentic recall, TREC/CRAG LLM judge & human calibration | `scripts/run_tpdm_benchmark.py`, `scripts/tpdm_bench/*`, `data/tpdm-benchmark-v2.json` |
    | **Companion Tools & Converter** | Static Drawing Gallery, Interactive Survey Map, and `svg2dxf` Shapely/ezdxf CAD pipeline | `site/{gallery,map}.html`, `src/svg2dxf/{cli,parser,geometry,dxf_writer,webapp}.py` |

!!! note "Legal & Engineering Disclaimer"
    All manual excerpts and tables come from Hong Kong Transport Department's *TPDM Volume 3 (August 2026)*, and sign locations come from the *Digitized Traffic Aids Drawings* open dataset. Both are provided as reference and drafting aids — always verify against the official PDF and current Hong Kong legislation before formal works submissions.
