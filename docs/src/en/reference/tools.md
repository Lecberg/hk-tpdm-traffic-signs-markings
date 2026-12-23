# Assistant Lookup Tools

The AI assistant cannot browse random websites or run arbitrary commands on your computer. It can **only** call **8 built-in lookup tools** across our three official Hong Kong datasets — and every single call is checked before it runs.

---

## The 8 Tools Available to the Assistant

| Area | Tool | Plain-Language Purpose | Can Ask You to Choose? |
| --- | --- | --- | :---: |
| **Drawing Catalog** | `search_signs` | Searches all 1,327 drawings by code (`TS 101`, `RM 1001`) or verified bilingual name. | No |
| **Drawing Catalog** | `get_sign` | Fetches one specific drawing and attaches its SVG/DXF download card. | No |
| **Drawing Catalog** | `choose_drawing` | Pauses and shows preview cards when several drawings match an ambiguous request. | **Yes** |
| **Places & Sign Map** | `resolve_place` | Looks up a Hong Kong place name and assigns it a safe reference code (`p1`, `p2`). | **Yes** |
| **Places & Sign Map** | `find_nearby_signs` | Counts surveyed traffic signs within `0.01–5 km` of a registered place code. | No |
| **TPDM Manual** | `search_tpdm` | Searches *TPDM Volume 3* clauses and tables by keywords, clause ID, drawing code, or Cantonese term, issuing short reference codes (`c1`, `c2`). | No |
| **TPDM Manual** | `read_tpdm_section` | Reads the full official text of a clause and its neighboring rules on the same topic. | No |
| **TPDM Manual** | `get_tpdm_table` | Fetches a complete structured TPDM table (such as `Table 2.3.2.1`) and assigns a table code (`t1`). | No |

Notice how each tool separates what the AI sees (a short summary with safe reference codes) from what you see on screen (full official clause cards, complete tables, exact map counts, and verified download links).

---

??? info "Technical details: JSON Schema parameters, registry effects, and UI card payloads"

    Source: `src/svg2dxf/server/tools.py` (`Toolbox`). Every tool enforces `"additionalProperties": false`, runtime `_allowed()` argument whitelisting, and returns `Outcome(model, cards, pending, places, evidence, detail)`. `TPDM_TOOLS` (`search_tpdm`, `read_tpdm_section`, `get_tpdm_table`) attach only when `data/tpdm.sqlite` is present.

    ### 1. Drawing Catalog Tools

    - **`search_signs(query, category)`**
      - `query`: string `1–120` chars (`TS101`, `RM1001`, `Stop`, `讓路`); `category`: `"ALL" | "TS" | "RM"`.
      - Model view: `{query, matched_total, results: [{code, category, name_en?, name_zh_hant?, exact}]}` (top 10).
      - UI card: `{"tool": "search_signs", "result": <Catalog.search>}` (suppressed if `find_nearby_signs` ran in the same turn).
    - **`get_sign(code)`**
      - `code`: regex `(TS|RM)[\s_-]?\d+[A-Z]?`, must exist in `site/index.json`.
      - Model view: `{code, category, name_en?, name_zh_hant?, downloads: ["dxf", "svg"]}`.
      - UI card: `{"tool": "get_sign", "result": <Catalog.detail>}`.
    - **`choose_drawing(codes)`**
      - `codes`: `array[string]`, `2–8` distinct valid catalog codes.
      - Pauses with `pending={"kind": "drawing", "question": ..., "choices": [...]}`; on resume, `Toolbox.chosen()` returns `{...sign_brief, selected_by_user: true}` and attaches a `get_sign` UI card.

    ### 2. Spatial Map Tools

    - **`resolve_place(query)`**
      - `query`: string `1–120` chars.
      - `0` matches → returns `{query, matched_total: 0, status, message}`.
      - `1` match (or `1` exact normalized match) → registers coordinates in `places` under `pN` (reusing handle within `1e-7` deg) and returns `{query, place_id, name_en, name_zh_hant, district_en?, note?}`.
      - Multiple matches → pauses with `pending={"kind": "place", "choices": [...]}` (up to `10` candidates).
    - **`find_nearby_signs(place_id, radius_km, code)`**
      - `place_id`: registered session handle (`p1`, `current`, `map_point`); raw coordinates rejected.
      - `radius_km`: finite float in `[0.01, 5]`.
      - `code`: one `TS_*` code or `""`; passing `RM_*` raises `ToolError`.
      - Model view: `{place_id, place, radius_km, code, matched_total, distinct_drawings, top_codes (top 15), data_complete, note}`.
      - UI cards: `get_sign` (if filtered by `code`) + `find_nearby_signs` (full payload including up to 50 `returned_records` and `query_scope` for inline Leaflet rendering).

    ### 3. TPDM Volume 3 Tools

    - **`search_tpdm(query, chapter, code)`**
      - `query`: string `1–160` chars; `chapter`: `"ALL" | "1".."7"`; `code`: optional `TS`/`RM` code or `""`.
      - Registers up to `5` returned clauses under `cN` (`"clause:<clause_id>"`).
      - Model view: `{query, chapter, edition, matched_total, results: [{handle, clause_id, chapter, subsection_title, pdf_page, snippet, catalog_codes?, referenced_tables?, referenced_diagrams?, section_refs?, chapter_refs?}], tables: [{table_id, title, chapter, pdf_page, source_url}]}`.
    - **`read_tpdm_section(section_id, include_neighbors)`**
      - `section_id`: string `1–32` chars (`"2.3.2.6"`, `"5.3.2"`, `"6.3"`); `include_neighbors`: boolean (expands topic siblings up to `4,500` chars).
      - Registers section under `cN` (`"section:<clause_range>"`), upgrading shorter snippets in place when keys match.
      - Model view: `{handle, clause_range, chapter, subsection_title, pdf_page_start, pdf_page_end, edition, text, catalog_codes, referenced_tables, referenced_diagrams, section_refs, chapter_refs, truncated}`.
    - **`get_tpdm_table(table_id)`**
      - `table_id`: string `1–32` chars (`"Table 2.3.2.1"` or `"2.3.2.1"`).
      - Registers table under `tN` (`"table:<table_id>"`) and attaches full structured `headers`, `rows`, `remarks`, and PDF `#page=N` link to UI cards.
