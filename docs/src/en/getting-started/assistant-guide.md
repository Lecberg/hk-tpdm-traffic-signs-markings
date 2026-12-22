# Assistant User Guide

The Assistant (`assistant.html`) is a full-page bilingual workspace (`English` / `繁體中文`) combining three operational workflows inside a single persistent chat thread: **TPDM Volume 3 design-rule Q&A**, **spatial sign analytics with inline maps**, and **CAD drawing retrieval**.

---

## 1. Spatial Sign Analytics & Inline Leaflet Mini-Maps

Ask location-based questions in plain language or follow up incrementally inside the same conversation:

- *"Stop signs near Mong Kok within 500 metres"*
- *"Make it 1 kilometre"* (reuses the confirmed `current` place and `TS_101` filter automatically)
- *"Compare Stop signs near Mong Kok and Tsim Sha Tsui"* (triggers two `find_nearby_signs` calls in one turn)
- *"Which sign is most common near Causeway Bay?"*

![Full-page Assistant showing persistent session history sidebar, Mong Kok 1 km Stop sign follow-up, inline Leaflet mini-map, and TS_101 downloads](../../assets/images/assistant-inline-map.png)

### Working with Inline Mini-Maps

Clicking **Show on map** inside any spatial answer card expands an interactive Leaflet mini-map directly inside that turn without navigating away from the chat:

- **Zoom-tier rendering:** Displays aggregated clusters at low zoom, colored dots at medium zoom, and proportionally scaled SVG sign plates at street zoom.
- **Controls:** **Re-center** snaps back to the queried circle; **Expand / Compact** toggles viewport height; **Open in Map tab ↗** hands the exact center, radius, and drawing code to `map.html`.
- **Survey disclaimer:** Counts represent Transport Department surveyed point records (`DTAD_TS_ABV_PT`), not necessarily unique physical sign posts. Road-marking (`RM_*`) locations are not part of the survey dataset; the assistant explicitly reports this rather than substituting traffic sign counts.

---

## 2. Citation-Backed TPDM Volume 3 Design Rules Q&A

Ask siting, visibility, spacing, material, or sign/marking pairing questions in English, Traditional Chinese, or Hong Kong Cantonese:

- *"When is a Stop sign justified over Give Way?"*
- *"What road markings pair with TS 102?"*
- *"讓路標誌要配咩路面標記？"*
- *"雙白線同黃格路口嘅設置條件有咩分別？"*

![Assistant answering a Stop vs Give Way visibility rule question with bold takeaways, verified citation card, and structured Table 2.3.2.1](../../assets/images/assistant-tpdm-qa.png)

### Anatomy of a Grounded Design Answer

1. **Concise Summary with Verified Badges:** A 1-sentence headline followed by scannable topic bullets. Every internal handle (`[c1]`, `[t1]`) emitted by the LLM is deterministically expanded into authoritative badges such as `[TPDM §2.3.2.6–2.3.2.18, pp. 20–22]` or `[Table 2.3.2.1, p. 21]`.
2. **Deterministic Clause & Table Cards:** Rendered strictly from `tpdm.sqlite` tool outputs — never parsed from model prose. Clause cards offer expandable verbatim text, cross-referenced diagram links, and direct Transport Department PDF page anchors (`#page=N`). Table cards render full structured headers, normalized rows, and spanning remarks.
3. **CAD Download Strip:** Whenever matching `TS_*` or `RM_*` catalog codes are fetched, one-click **SVG** and AutoCAD-ready **DXF** downloads attach directly below the answer.
4. **Clean Out-of-Scope Abstentions:** Topics outside TPDM Volume 3 (e.g., traffic signal phase/intergreen timings, fixed-penalty HKD fines, geometric curve superelevation, or bridge structural loads) return a plain 1–2 sentence abstention with **zero** misleading citation cards.

!!! tip "Requesting Full Verbatim Detail"
    By default, the verify gate enforces a concise draft length (`1,350` chars EN / `750` chars ZH-Hant) to keep answers scannable. Include words such as `detailed`, `full`, `all rows`, `詳細`, or `完整` in your prompt to lift the brevity gate for that turn.

---

## 3. Human-in-the-Loop (HITL) Disambiguation

When a place name matches multiple locations (e.g., *Tuen Mun* town vs. district centre) or multiple catalog drawings fit an ambiguous prompt, the LangGraph execution pauses at the `choose` interrupt node:

- For **places**, the assistant renders numbered candidate choices alongside an inline mini-map with numbered pins.
- For **drawings**, the assistant renders visual candidate drawing cards.
- Clicking a choice resumes the exact suspended LangGraph checkpoint (`POST /api/agent/resume`) with a fresh 90-second turn timer; clicking **Cancel** cleanly aborts (`POST /api/agent/cancel`).

---

## 4. Persistent Session History & Trace Inspection

Conversations persist in `sessions.sqlite` (mounted on Docker volume `assistant_history`):

- **Sidebar controls:** `+ New chat` archives the active session and starts clean; the search box filters saved sessions by title or turn message (`GET /api/sessions?q=...`); each item supports inline **Rename** (`PATCH`), **Delete** (`DELETE`), and **Clear all**.
- **Cross-restart continuity:** Reopening a session restores both visible turns (up to 20) and server-side `agent_memory` (known places, evidence handles, current map scope, and the last 4 turns) so follow-ups work seamlessly the next day.
- **How it ran trace:** Every response includes a collapsible execution trace listing every tool call, HITL choice, verification repair (if triggered), and reply provenance note.
- **Cross-tab hand-offs:** Typing a natural-language question in the Companion Map or Gallery search bar reveals an **Ask assistant →** action that routes straight to `assistant.html?ask=...` and starts a fresh turn.
