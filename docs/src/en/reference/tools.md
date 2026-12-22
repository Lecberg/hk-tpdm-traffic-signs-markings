# Agent Tool Contracts

All tools available to the LangGraph planner are registered in `Toolbox` (`src/svg2dxf/server/tools.py`). Every tool specifies `"additionalProperties": false` in its JSON Schema and is double-checked at runtime by `_allowed()`. Every call returns an `Outcome(model, cards, pending, places, evidence, detail)` separating the compact LLM view (`model`) from rich deterministic UI payloads (`cards`).

---

## Tool Registry Overview

| # | Tool Name | Plane | Mutates Session Registry | Can Pause (HITL)? |
| :---: | --- | --- | --- | :---: |
| 1 | `search_signs` | Drawing Catalog | — | No |
| 2 | `get_sign` | Drawing Catalog | — | No |
| 3 | `choose_drawing` | Drawing Catalog | — | **Yes** (`kind="drawing"`) |
| 4 | `resolve_place` | Spatial Map | `places` (`pN`) | **Yes** (`kind="place"`) |
| 5 | `find_nearby_signs` | Spatial Map | — | No |
| 6 | `search_tpdm` | Design Manual RAG | `evidence` (`cN`) | No |
| 7 | `read_tpdm_section` | Design Manual RAG | `evidence` (`cN`) | No |
| 8 | `get_tpdm_table` | Design Manual RAG | `evidence` (`tN`) | No |

!!! note "Conditional TPDM Tools"
    `TPDM_TOOLS` (`search_tpdm`, `read_tpdm_section`, `get_tpdm_table`) are attached dynamically only when `data/tpdm.sqlite` is present at startup.

---

## 1. Drawing Catalog Tools

### `search_signs`

Search the 1,327-drawing catalog by code or verified bilingual name.

- **Parameters (all required):**
  - `query` (`string`, `1–120` chars): Drawing code (`TS101`, `RM1001`) or short name (`Stop`, `讓路`).
  - `category` (`"ALL" | "TS" | "RM"`): Category filter.
- **Model observation:** `{query, matched_total, results: [{code, category, name_en?, name_zh_hant?, exact}]}` (top 10; adds instructional `note` if empty).
- **UI card:** `{"tool": "search_signs", "result": <full Catalog.search payload>}` (suppressed automatically in `_cards()` if `find_nearby_signs` also ran in the same turn).

### `get_sign`

Fetch one catalog drawing and attach its SVG/DXF download card.

- **Parameters:** `code` (`string`, regex `(TS|RM)[\s_-]?\d+[A-Z]?`, must exist in `site/index.json`).
- **Model observation:** `{code, category, name_en?, name_zh_hant?, downloads: ["dxf", "svg"]}`.
- **UI card:** `{"tool": "get_sign", "result": <full Catalog.detail payload>}`.

### `choose_drawing`

Pause execution when multiple catalog drawings fit an underspecified prompt.

- **Parameters:** `codes` (`array[string]`, `2–8` distinct valid catalog codes).
- **Behavior:** Returns `Outcome(pending={"kind": "drawing", "question": ..., "choices": [...]})`. After user selection, `Toolbox.chosen()` emits `{...sign_brief, selected_by_user: true}` and attaches a `get_sign` UI card.

---

## 2. Spatial Survey Map Tools

### `resolve_place`

Resolve a Hong Kong place name into an opaque `place_id` handle (`p1`, `p2`, …).

- **Parameters:** `query` (`string`, `1–120` chars).
- **Behavior:**
  - `0` matches → returns `{query, matched_total: 0, status, message}` (never crashes).
  - `1` match or `1` exact normalized match → registers coordinates in `places` (reusing existing handle if coordinates match within `1e-7` deg) and returns `{query, place_id, name_en, name_zh_hant, district_en?, note?}`.
  - Multiple matches → pauses with `pending={"kind": "place", "choices": [...]}` (up to `10` candidates).

### `find_nearby_signs`

Count surveyed Transport Department traffic signs within a circular radius around a registered place handle.

- **Parameters (all required):**
  - `place_id` (`string`): Must exist in session `places` (`p1`, `current`, or `map_point`). Raw coordinates are rejected.
  - `radius_km` (`number`): Finite float in `[0.01, 5]`.
  - `code` (`string`): One traffic-sign code (`TS_*`) or `""` for all signs. Passing an `RM_*` code raises `ToolError("Surveyed locations exist only for traffic signs (TS)...")`.
- **Model observation:** `{place_id, place, radius_km, code, matched_total, distinct_drawings, top_codes (top 15), data_complete, note}`.
- **UI cards:** Attaches `get_sign` (if filtered by `code`) + `find_nearby_signs` (full spatial payload including up to 50 `returned_records` and `query_scope` for inline Leaflet rendering).

---

## 3. TPDM Volume 3 RAG Tools

### `search_tpdm`

Hybrid lexical + code + Cantonese glossary search across `data/tpdm.sqlite`.

- **Parameters (all required):**
  - `query` (`string`, `1–160` chars): Concise English engineering keywords, clause number, or sign name.
  - `chapter` (`"ALL" | "1" | "2" | "3" | "4" | "5" | "6" | "7"`): Chapter filter.
  - `code` (`string`): Optional `TS`/`RM` code or `""`.
- **Registry effect:** Registers up to 5 returned clauses under handles `c1..cN` (keyed by `"clause:<clause_id>"`).
- **Model observation:** `{query, chapter, edition, matched_total, results: [{handle, clause_id, chapter, subsection_title, pdf_page, snippet, catalog_codes?, referenced_tables?, referenced_diagrams?, section_refs?, chapter_refs?}], tables: [{table_id, title, chapter, pdf_page, source_url}]}`.

### `read_tpdm_section`

Read full verbatim clause text (with optional topic-sibling expansion up to `4,500` chars).

- **Parameters (all required):**
  - `section_id` (`string`, `1–32` chars): Clause, subsection, or chapter ID (e.g., `"2.3.2.6"`, `"5.3.2"`, `"6.3"`).
  - `include_neighbors` (`boolean`): `true` expands adjacent clauses on the same topic.
- **Registry effect:** Registers bundled section under handle `cN` (keyed by `"section:<clause_range>"`), upgrading shorter snippets in place if the key matches.
- **Model observation:** `{handle, clause_range, chapter, subsection_title, pdf_page_start, pdf_page_end, edition, text, catalog_codes, referenced_tables, referenced_diagrams, section_refs, chapter_refs, truncated}`.

### `get_tpdm_table`

Retrieve a normalized structured TPDM table by ID.

- **Parameters:** `table_id` (`string`, e.g., `"Table 2.3.2.1"` or `"2.3.2.1"`).
- **Registry effect:** Registers under handle `tN` (keyed by `"table:<table_id>"`).
- **Model observation:** `{handle, table_id, title, chapter, pdf_page, edition, headers, rows, remarks}`.
