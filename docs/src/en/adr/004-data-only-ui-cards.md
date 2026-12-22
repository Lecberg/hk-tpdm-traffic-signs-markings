# ADR-004: Deterministic Data-Only UI Cards & Embedded Inline Mini-Maps

- **Status:** Accepted
- **Scope:** `src/svg2dxf/server/presentation.py`, `site/assets/assistant.js`, `site/assets/inline-map.js`

## Context

In engineering assistants, asking an LLM to format large markdown tables, download links, coordinates, or map summaries leads to broken URLs, dropped rows, mangled numeric formatting, and context-switching friction when users have to jump back and forth between chat and a separate map tab.

## Decision

Separate **narrative synthesis** from **factual presentation**:

1. **Deterministic Presenter (`presentation.py`):** Construct all structured UI blocks (`tpdm` clause/table cards, `map` count summaries, `signs` download cards, `places` lists, `notice` errors) and actions (`open_map`, `show_gallery`) strictly from verified tool outputs (`Outcome.cards`), never by parsing LLM markdown.
2. **Embedded Inline Leaflet Mini-Maps (`inline-map.js`):** Render interactive Leaflet mini-maps directly inside chat turns (both for spatial query counts via **Show on map** and for HITL place disambiguation candidates), reusing the exact same split-cell JSON tiles and SVG sign plates as `map.html`.

## Consequences

- **Positive:** Structured tables (e.g., `Table 2.3.2.1`), PDF `#page=N` links, SVG/DXF download paths, and surveyed sign counts are guaranteed 100% faithful to backend data; users compare multiple places visually inside a single chat thread without losing conversation context.
- **Negative / Trade-offs:** Frontend rendering logic (`assistant.js`, `inline-map.js`) must stay aligned with `presentation.py`'s block schema (protected by `tests/test_agent_workflow.py` and `scripts/check_agent_ui.py`).

## Rejected Alternatives

- **Markdown-Only Chat Output:** Forces the LLM to copy large tables verbatim (increasing token cost, latency, and numeric transcription errors) and cannot provide interactive spatial exploration.
- **Redirecting to `map.html` on Every Spatial Query:** Breaks multi-turn comparison workflows (e.g., *"Compare Mong Kok and Tsim Sha Tsui"*) and splits user attention across tabs.
