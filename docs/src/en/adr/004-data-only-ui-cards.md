# Why Fixed Data Cards & Inline Maps

## The Challenge

Asking an AI to type out big tables, download links, coordinates, and sign counts in plain text leads to broken links, dropped table rows, and subtle typos. And forcing you to jump back and forth to a separate map page every time you ask about a location breaks your train of thought — especially when comparing two districts.

## What We Chose

We split **written explanation** from **factual display**:

1. **Fixed data cards built straight from official data:** The AI writes only the short summary. All clause cards, full TPDM tables (such as `Table 2.3.2.1`), official PDF page links, surveyed sign counts, and SVG/DXF download buttons are generated directly from verified lookup results.
2. **Interactive mini-maps inside the chat:** Clicking **Show on map** (or reviewing candidate pins when a place name is ambiguous) opens an interactive map right inside that chat reply, using the exact same map tiles and sign icons as the full-screen map.

## Benefits & Trade-Offs

- **Benefits:** Tables, PDF page links, download paths, and sign counts match backend data **100%** every time; you can compare two places visually in one chat thread without switching tabs.
- **Trade-offs:** The browser display code must stay in sync with the server's card format (checked automatically by our offline logic and browser tests).

## Other Options We Considered

- **Plain-text markdown replies only:** Forces the AI to retype large tables word for word (slower, costlier, and error-prone) and cannot show interactive maps.
- **Opening the separate Map page on every location question:** Interrupts multi-turn workflows like *"Compare Stop signs near Mong Kok and Tsim Sha Tsui."*

??? info "Technical details: ADR-004 record & source scope"

    - **Status:** Accepted (`ADR-004: Deterministic Data-Only UI Cards & Embedded Inline Mini-Maps`)
    - **Scope:** `src/svg2dxf/server/presentation.py`, `site/assets/assistant.js`, `site/assets/inline-map.js`
    - **Implementation summary:** `present(tool_results)` constructs structured blocks (`tpdm`, `map`, `signs`, `places`, `notice`) and actions (`open_map`, `show_gallery`) strictly from `Outcome.cards`. `inline-map.js` mounts Leaflet instances reusing `site/map-data/` split cells and `site/map-icons/` SVGs. Contract alignment is guarded by `tests/test_agent_workflow.py` and `scripts/check_agent_ui.py`.
