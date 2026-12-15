<div align="center">

<img src="site/assets/icon.svg" width="72" alt="">

# Hong Kong Traffic Signs & Road Markings Assistant

A grounded AI engineering assistant for Hong Kong traffic signs, road markings, and **TPDM Volume 3** —<br>
combining a LangGraph tool-calling agent, citation-backed manual RAG, inline spatial maps over ~157,000 surveyed signs, and 1,327 downloadable SVG/DXF CAD drawings.

[![Tests](https://github.com/Lecberg/hk-tpdm-traffic-signs-markings/actions/workflows/test.yml/badge.svg)](https://github.com/Lecberg/hk-tpdm-traffic-signs-markings/actions/workflows/test.yml)
[![Site](https://github.com/Lecberg/hk-tpdm-traffic-signs-markings/actions/workflows/pages.yml/badge.svg)](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-0f5fd7)
![LangGraph Agent](https://img.shields.io/badge/agent-LangGraph%20%2B%20FTS5%20RAG-0f5fd7)
![1,327 drawings](https://img.shields.io/badge/drawings-1%2C327-0f5fd7)

**[Run the Assistant](#quick-start)** · **[Agent Loop](#agent-loop-framework)** · **[TPDM RAG System](#tpdm-volume-3-rag-mechanism)** · [Public Gallery](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/) · [Public Map](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/map.html) · [CLI Converter](#convert-your-own-files)

<br>

<img src="site/map-icons/TS_101.svg" height="52" alt="Stop">&nbsp;
<img src="site/map-icons/TS_102.svg" height="52" alt="Give way">&nbsp;
<img src="site/map-icons/TS_115.svg" height="52" alt="No entry">&nbsp;
<img src="site/map-icons/TS_116.svg" height="52" alt="All vehicles prohibited">&nbsp;
<img src="site/map-icons/TS_106.svg" height="52" alt="Go straight ahead only">&nbsp;
<img src="site/map-icons/TS_108.svg" height="52" alt="Turn right">&nbsp;
<img src="site/map-icons/TS_182.svg" height="52" alt="One-way traffic">

</div>

<br>

## Overview

At the core of this project is a **full-page bilingual AI Assistant** (`English` / `繁體中文`) built for Hong Kong traffic engineering workflows. Ask questions in plain language and get verified answers backed by three local data planes — without hallucinations, invented coordinates, or unverified manual quotes:

1. **TPDM Volume 3 Design Rules (RAG):** Searches 1,638 clauses, 72 structured tables, and 436 diagram references from the Transport Department's *Transport Planning and Design Manual (TPDM) Volume 3 (August 2026)*, returning concise takeaways paired with clickable PDF page links and full clause/table cards.
2. **Surveyed Sign Spatial Analytics & Inline Maps:** Resolves Hong Kong places, counts and compares ~157,000 surveyed Transport Department traffic signs within any radius (`0.01–5 km`), and opens interactive **inline Leaflet mini-maps directly inside chat responses** when you click **Show on map**.
3. **CAD Drawing Catalog & Persistent Sessions:** Surfaces matching `TS` / `RM` drawings with one-click **SVG** and AutoCAD-ready **DXF** downloads, and persists multi-session chat history (plus agent context for follow-ups) locally in SQLite across Docker and computer restarts.

| Module | Role in the Project | Runtime |
| --- | --- | --- |
| 💬 **[Assistant (`assistant.html`)](#the-assistant)** | Core AI workspace: multi-turn chat, TPDM Volume 3 RAG with citations, spatial sign counts, inline mini-maps, CAD downloads, and persistent session history sidebar. | Local Docker + model API key |
| 🗺️ **[Map (`map.html`)](#companion-tools)** | Standalone full-screen map of ~157,000 surveyed sign locations with manual place/code search, draggable radius circle, and per-drawing breakdown. | Browser (public site or Docker) |
| 🗂️ **[Gallery (`index.html`)](#companion-tools)** | Searchable catalog of 1,327 drawings (1,176 traffic signs, 151 road markings) with SVG and DXF downloads. | Browser (public site or Docker) |
| 📐 **[`svg2dxf`](#convert-your-own-files)** | Python CLI converting custom SVG traffic drawings into clean, solid-fill AutoCAD DXF files. | Python 3.9+ |

---

## The Assistant

### Spatial Queries with Embedded Inline Mini-Maps & Persistent History

Ask location-based questions (*“Stop signs near Mong Kok within 500 metres”*, *“Make it 1 kilometre”*, *“Compare Stop signs near Mong Kok and Tsim Sha Tsui”*, or *“Which sign is most common near Causeway Bay?”*). Clicking **Show on map** expands an interactive Leaflet mini-map directly inside that answer card — keeping you in the chat thread — with zoom tiers (clusters, dots, SVG sign plates), **Re-center**, **Expand / Compact**, and an optional **Open in Map tab ↗** link.

![Full-page Assistant tab showing persistent session history sidebar, Mong Kok 1 km Stop sign follow-up, embedded inline Leaflet mini-map, and TS_101 CAD downloads](docs/assistant-screenshot.png)

<sub>Follow-up turn inside a renamed, persisted session (<code>Mong Kok Stop Audit</code>): the assistant remembers the previous Mong Kok + <code>TS_101</code> context, expands to 1 km (36 surveyed records), opens an inline Leaflet mini-map right inside the response, and attaches SVG/DXF downloads.</sub>

### Citation-Backed TPDM Volume 3 Q&A

Ask design, siting, visibility, or sign/marking pairing questions in English or Traditional Chinese (*“When is a Stop sign justified over Give Way?”*, *“What road markings pair with TS 102?”*, *“讓路標誌要配咩路面標記？”*). Replies are compressed into scannable takeaways with verified section/table citations, followed by deterministic clause cards (with expandable full clause text and diagram page links) and structured tables.

![Assistant answering a TPDM Volume 3 visibility rule question with concise bold bullets, clause citation card, and structured Table 2.3.2.1](docs/assistant-tpdm-screenshot.png)

<sub>Answering “When is a Stop sign justified over Give Way?”: the reply cites verified handles expanded to <code>[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]</code> and <code>[Table 2.3.2.1, p. 21]</code>, backed by clickable Transport Department PDF links and the structured 5-row visibility table.</sub>

### Key Capabilities
- **Persistent Session History Sidebar:** Conversations are stored in a dedicated SQLite database (`sessions.sqlite`) inside the `assistant_history` Docker volume — surviving page reloads, container restarts, and system reboots. Supports `+ New chat` (archives previous chats), search filtering, inline rename, delete, `Clear all`, and resuming full agent context on any past session.
- **Interactive Place & Drawing Disambiguation:** When a place name is ambiguous (e.g. *Tuen Mun* town vs. district centre), the agent pauses and renders an inline mini-map with numbered candidate pins alongside the choice list; clicking either resumes the graph cleanly.
- **Cross-Tab Hand-Offs:** Natural-language queries typed into the **Gallery** or **Map** search bars hand off directly to a new conversation in the **Assistant** tab (`assistant.html?ask=...`), with a unified top-center `Gallery | Map | Assistant` header across all three pages.

---

## Agent Loop Framework

The assistant runs on a bounded **LangGraph** state machine (`src/svg2dxf/server/search_agent.py`) designed around strict factual grounding rather than open-ended freeform generation.

![Plain-language Assistant Agent Loop flowchart: Start → AI Thinks ⇄ Look Up Data (⇄ Ask User) → Fact Check (1 retry max) → Build Answer → Done](docs/agent-loop.svg)

### Tools Available to the Agent (`src/svg2dxf/server/tools.py`)

| Plane | Tool | Purpose |
| --- | --- | --- |
| **Drawing Catalog** | `search_signs`, `get_sign`, `choose_drawing` | Look up `TS`/`RM` codes and bilingual names across 1,327 drawings; prompt the user when multiple drawings match. |
| **Spatial Survey Map** | `resolve_place`, `find_nearby_signs` | Resolve HK places (local gazetteer + Lands Department API) into opaque `p1` handles; count surveyed signs inside a `0.01–5 km` circle. |
| **TPDM Volume 3 RAG** | `search_tpdm`, `read_tpdm_section`, `get_tpdm_table` | Search clauses/tables by engineering terms or `TS`/`RM` codes, expand neighboring clauses within a topic, fetch structured tables, and issue opaque `[c1]`/`[t1]` evidence handles. |

### Grounding, Verification & Safety Guardrails

- **Opaque Session Handles:** The LLM never touches raw latitude/longitude coordinates (`resolve_place` returns `p1`, and `find_nearby_signs` only accepts registered session handles). Likewise, TPDM tools issue short session handles (`c1`, `t1`); the LLM cites `[c1]`/`[t1]` in its draft and **`finish`** deterministically formats them into authoritative badges (`[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]`).
- **Deterministic `verify` Gate + Bounded 1× Repair:** Before any answer reaches the user, `_verify()` checks:
  1. Every `[cN]`/`[tN]` handle in the draft was genuinely retrieved in this session, and TPDM answers include citations whenever evidence was fetched.
  2. Every digit in the reply matches numbers present in tool outputs, retrieved evidence, or the user's prompt (`unsupported_numbers()`, allowing km/m conversions and valid catalog codes).
  3. TPDM replies stay concise and scannable (1-sentence headline + short bullets) unless the user explicitly asks for full details.
  - On the first failure, the agent gets **at most 1 repair turn** (`tool_choice="none"`) without leaking failed drafts into the trusted number pool. If it still fails, `_finish()` falls back to a deterministic bilingual summary.
- **Data-Only UI Cards:** Map count boxes, inline mini-maps, TPDM clause/table cards, and SVG/DXF download cards are constructed strictly from verified tool outputs (`presentation.py`) — never parsed from model prose.
- **Execution Budgets & Isolation:** Max **8 model calls**, **12 tool calls**, **1 repair attempt**, **60 s** turn timeout, **5 requests/min** per session, and **60 requests/hr** globally. Every answer exposes a collapsible **How it ran** step trace.

---

## TPDM Volume 3 RAG Mechanism

Rather than deploying an external vector database or heavy runtime embedding stack, TPDM RAG is built as a **zero-dependency, deterministic SQLite FTS5 hybrid retrieval pipeline** engineered specifically for structured regulatory manuals.

```mermaid
flowchart TB
    subgraph Offline["Stage 1 — Offline Indexing (scripts/build_tpdm_index.py)"]
        pdf["TPDM Volume 3 PDF<br/>(Aug 2026 · 764 pages)"] --> parse["PyMuPDF Parser<br/>Clauses + find_tables() +<br/>multiline stacked-row expansion"]
        meta["site/index.json +<br/>data/sign-metadata.json"] --> enrich["Cross-Linker & Normalizer<br/>TS/RM catalog codes vs Cap. 374G TC codes<br/>+ bilingual sign terms + diagram pages"]
        parse --> enrich
        enrich --> db[("data/tpdm.sqlite (3.8 MB)<br/>clauses · tables · diagrams · clause_codes<br/>FTS5: clauses_fts · tables_fts")]
    end

    subgraph Online["Stage 2 — Runtime Retrieval & Grounding (read_only Docker)"]
        q["User Query (EN / 中文)"] --> route["Agent Tool Calls<br/>search_tpdm → read_tpdm_section / get_tpdm_table"]
        db -- "mode=ro&immutable=1<br/>(zero WAL/SHM writes)" --> ret["TpdmIndex (tpdm.py)<br/>Exact ID/Code Boost + Weighted FTS5 BM25<br/>+ min_token_hits=2 OR filter"]
        route <--> ret
        ret --> ev["Session Evidence Registry<br/>Opaque handles [c1], [t1] +<br/>neighbor section bundling"]
        ev --> gate["Verify Gate → Finish<br/>Verified citations + structured UI cards +<br/>official td.gov.hk #page=N links"]
    end
```

### Why This RAG Design Works Well for Technical Standards
- **Structure-Preserving Parsing (`scripts/build_tpdm_index.py`):** Preserves numbered clause hierarchy (`1,638` clauses across all 7 chapters), governing topic codes, page ranges, and `436` diagram captions/pages. A custom `normalize_table_rows()` pass expands borderless stacked-line PDF tables (such as `Table 2.3.2.1`'s five speed/visibility rows) while keeping spanning remarks intact.
- **Clean Code Disambiguation:** Separates downloadable TPDM drawing codes (`TS`, `RM` — `452` codes validated against `site/index.json`) from statutory Road Traffic (Traffic Control) Regulations figure numbers (`TC`) so queries never confuse the two numbering systems.
- **Exact + Weighted BM25 Retrieval (`src/svg2dxf/server/tpdm.py`):** Exact clause IDs (`2.3.2.6`), table IDs (`Table 2.3.2.1`), and drawing codes (`TS 102`, `RM 1001`) get boosted first; natural-language queries use column-weighted SQLite FTS5 BM25 with an AND-then-OR fallback (`min_token_hits=2` for 3+ word queries to suppress noisy single-word hits and trigger clean zero-hit abstention on out-of-scope questions).
- **Read-Only Container Fit:** `data/tpdm.sqlite` (`3.8 MB`) ships inside the image without bundling the 36.6 MB source PDF and opens via SQLite URI `mode=ro&immutable=1` — zero extra runtime pip packages and full compatibility with Docker `read_only: true`.
- **Benchmarked Retrieval & End-to-End Quality:** Evaluated against a 25-case benchmark across all 7 chapters (`data/tpdm-eval-cases.json`, `scripts/eval_tpdm_rag.py`) achieving **25/25 (100%) Top-5 retrieval recall** offline and verified end-to-end against live LLM runs.

### Session Persistence Architecture (`src/svg2dxf/server/session_store.py`)
- User conversations live in a **separate** SQLite WAL database (`/var/lib/svgcad/sessions.sqlite`) mounted on a named Docker volume (`assistant_history`), keeping `data/tpdm.sqlite` immutable and private chat logs strictly outside Git.
- Stores both sanitized public turns and trusted server-side `agent_memory` (`places`, `evidence`, `current`, recent turns) so reopening a session from yesterday restores seamless follow-up context.
- On backend startup, any pre-restart `waiting` interrupt turn whose LangGraph RAM checkpoint expired is automatically transitioned to `cancelled` with a clear notice so no dead choice buttons remain.

---

## Quick Start

### 1. Run with Docker (Recommended — Full Assistant, RAG & History)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or Docker Engine + Compose).
2. Copy `.env.example` to `.env` and configure a model provider:

   ```text
   AI_PROVIDER=deepseek
   DEEPSEEK_API_KEY=your-key
   ```

   Supported providers: `deepseek`, `openai`, `vercel` (AI Gateway), or `custom` (any OpenAI-compatible base URL).

3. Build and start the stack:

   ```sh
   docker compose up --build -d
   ```

4. Open **http://localhost:8517/assistant.html** (or switch between **Gallery**, **Map**, and **Assistant** from the top bar).

Stop containers while keeping your saved chat history:

```sh
docker compose down
```

*(To also wipe the `assistant_history` SQLite volume, run `docker compose down -v`.)*

<details>
<summary><b>Use another OpenAI-compatible provider or reload <code>.env</code></b></summary>

<br>

Set `AI_PROVIDER=custom` along with `CUSTOM_API_BASE_URL` (base URL without `/chat/completions`), `CUSTOM_MODEL`, and `CUSTOM_API_KEY`. The model should support multi-step tool calling; verify a candidate model with `python scripts/eval_tpdm_rag.py --live` and `python scripts/eval_agent.py`.

After editing `.env`, recreate the backend:

```sh
docker compose up -d --force-recreate backend
```

</details>

<details>
<summary><b>Run locally without Docker (development mode)</b></summary>

<br>

Requires Python 3.10+ (3.12 recommended). Configure `.env`, then run:

```sh
pip install -e ".[agent]"
python scripts/run_agent_prototype.py --port 8518
```

Open **http://localhost:8518/assistant.html**. *(To persist sessions in dev mode, set `SVG_CAD_SESSION_DB=tmp/sessions.sqlite` before starting.)*

</details>

> [!IMPORTANT]
> Keep `.env` private — Git ignores it by default. All backend API endpoints enforce localhost-only host checks and same-origin `Origin` validation on mutating requests.

---

## Companion Tools

Both the **Gallery** and **Map** run inside Docker alongside the Assistant **and** as a zero-install public static site on GitHub Pages (with the Assistant tab hidden automatically when `api_enabled: false`).

### Interactive Map

**[Open the public map →](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/map.html)**

Explore ~157,000 surveyed Transport Department traffic signs across Hong Kong. Filter by drawing code (`TS101`), search any place with a draggable search radius (`250 m – 5 km`), right-click anywhere to inspect nearby signs, or type a natural-language question to jump straight into the Assistant.

[![Interactive map showing 2,080 surveyed signs within 500 m of Mong Kok and per-drawing breakdown](docs/map-current-screenshot.png)](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/map.html)

### Drawing Gallery

**[Open the public gallery →](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/)**

Browse and search all **1,327** Hong Kong TPDM drawings (1,176 traffic signs and 151 road markings) by code, view surveyed map counts per sign, and download crisp **SVG** or AutoCAD-ready **DXF** files.

[![Gallery of Hong Kong TPDM traffic sign drawings with SVG and DXF download buttons](docs/gallery-screenshot.png)](https://lecberg.github.io/hk-tpdm-traffic-signs-markings/)

### Convert Your Own Files (`svg2dxf`)

The repository includes a standalone SVG-to-DXF converter (Python 3.9+, no Docker required):

```sh
pip install -e .
svg2dxf sign.svg
```

Writes a clean, solid-fill `sign.dxf` beside `sign.svg`.

---

## Data Sources & Attribution

- **TPDM Volume 3 (August 2026 Edition):** Transport Department, HKSAR Government (*Traffic Signs and Road Markings*). Indexed excerpts and tables are provided for reference; TPDM is a design framework — always verify against the official PDF and current Hong Kong legislation.
- **Surveyed Traffic Sign Locations:** Transport Department [Digitized Traffic Aids Drawings open data](https://data.gov.hk/en-data/dataset/hk-td-tis_16-traffic-aids-drawings-v2). Surveyed records do not necessarily equal unique physical sign posts, and road-marking locations are not included in the survey dataset.
- **Place Lookup & Map Tiles:** Local Hong Kong gazetteer + Lands Department GeoData location/tile APIs (map tiles require an internet connection).

---

## For Developers

| Path | Contents |
| --- | --- |
| `src/svg2dxf/server/` | Flask API (`app.py`), LangGraph agent & verify gate (`search_agent.py`), tool registry (`tools.py`), TPDM SQLite FTS5 retriever (`tpdm.py`), persistent session store (`session_store.py`), spatial query engine (`geo.py`), and deterministic card presenter (`presentation.py`). |
| `site/` | Frontend pages (`assistant.html`, `map.html`, `index.html`), full-page chat & history UI (`assets/assistant.js`), reusable inline Leaflet mini-map (`assets/inline-map.js`), map/gallery scripts, drawings, and pre-partitioned map data. |
| `data/` | Read-only TPDM Volume 3 SQLite index (`tpdm.sqlite`), index audit report (`tpdm-index-report.json`), 25-case RAG eval suite (`tpdm-eval-cases.json`), verified bilingual sign metadata (`sign-metadata.json`), and place gazetteer (`places.json`). |
| `scripts/` | Offline TPDM PDF indexer (`build_tpdm_index.py`), RAG & agent evaluation runners (`eval_tpdm_rag.py`, `eval_agent.py`), site/map builders, and Playwright UI check (`check_agent_ui.py`). |
| `docker/`, `compose.yaml` | Read-only hardened Docker containers + `assistant_history` named volume. |
| `tests/` | 85 automated unit, API, agent-loop, TPDM RAG, and SQLite restart-persistence tests. |

### Run Tests & Evaluations

```sh
# Install dev + agent extras
pip install -e ".[dev,agent]"

# Full automated test suite (85 tests, completely offline)
python -m pytest tests/ -q

# Offline TPDM RAG retrieval recall benchmark (25 cases)
python scripts/eval_tpdm_rag.py --retrieval-only

# Optional: rebuild data/tpdm.sqlite from local TPDM Volume 3 PDF
pip install -e ".[tpdm]"
python scripts/build_tpdm_index.py
```
