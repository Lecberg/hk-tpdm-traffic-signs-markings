# Session Persistence & Frontend Architecture

The Assistant provides a full-page conversational workspace (`site/assistant.html`) with persistent multi-session history that survives browser refreshes, container restarts, and machine reboots — without compromising the immutability of the TPDM reference index.

---

## 1. Split-Storage SQLite WAL Design (`src/svg2dxf/server/session_store.py`)

Conversation data is intentionally isolated from reference data:

| Database | Path in Docker | Mount / Mode | Purpose |
| --- | --- | --- | --- |
| **Reference Manual** | `/app/data/tpdm.sqlite` | Baked in image, `mode=ro&immutable=1` | Static TPDM Volume 3 clauses, tables, diagrams, FTS5 indexes |
| **Session History** | `/var/lib/svgcad/sessions.sqlite` | Named volume `assistant_history`, read-write `WAL` mode | Saved chat sessions, turn payloads, and server-side `agent_memory` |

### SQLite Pragmas & Concurrency

- Uses Python's standard-library `sqlite3` behind a `threading.Lock` (`check_same_thread=False`).
- Configures `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, and for file-backed stores `PRAGMA journal_mode = WAL` + `PRAGMA synchronous = NORMAL`.
- When `SVG_CAD_SESSION_DB` is unset (e.g. unit tests or ephemeral dev mode), falls back cleanly to `:memory:` (`persistent = False`), reporting `agent.survives_restart: false` via `/api/capabilities`.

### Session Lifecycle & Hydration (`app.py`)

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SL</div>
<div>
<div class="hk-diagram-card__title">Session Lifecycle &amp; Lazy Hydration (app.py)</div>
<div class="hk-diagram-card__sub">Hot in-memory hit vs. SQLite WAL lazy hydration vs. cold-start session creation &amp; pruning</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>Request</span>
<span><i class="hk-dot hk-dot--amber"></i>Lookup Check</span>
<span><i class="hk-dot hk-dot--teal"></i>SQLite Store</span>
<span><i class="hk-dot hk-dot--green"></i>Active Session</span>
<span><i class="hk-dot hk-dot--purple"></i>Cold Create &amp; Prune</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
flowchart TD
    classDef req fill:#2563eb24,stroke:#3b82f6,stroke-width:2px,font-weight:bold
    classDef dec fill:#d9770626,stroke:#f59e0b,stroke-width:2px,font-weight:bold
    classDef db fill:#0e8a7d26,stroke:#14b8a6,stroke-width:2px
    classDef ok fill:#16a34a26,stroke:#22c55e,stroke-width:2px,font-weight:bold
    classDef cold fill:#7c3aed26,stroke:#8b5cf6,stroke-width:2px

    Req(["Browser Request<br/>Cookie: svgcad_session"]):::req
    CacheCheck{"In-memory<br/>sessions dict?"}:::dec
    Touch["Hot Hit: Update seen timestamp"]:::ok
    Hydrate[("SessionStore.get_session<br/>(sid, max_turns=20)")]:::db
    LoadMem["Hydrate turns + agent_memory<br/>into in-memory sessions dict"]:::ok
    Create["Create new 24-byte urlsafe sid<br/>+ prune_oldest(max_saved=200, ttl=3600)"]:::cold

    Req --> CacheCheck
    CacheCheck -->|Yes| Touch
    CacheCheck -->|No| Hydrate
    Hydrate -->|Found| LoadMem
    Hydrate -->|Missing| Create
```

</div>
</div>

- **Auto-titling:** The first user message generates a clean title via `auto_title(message, max_len=64)` (word-boundary truncation with ellipsis); users can rename any session via `PATCH /api/sessions/<id>` (`1–120` chars).
- **Safe Pruning:** `prune_oldest(max_saved=200, min_age_seconds=3600, exclude_ids=busy_ids)` deletes only the oldest inactive sessions when saved count exceeds 200 and never evicts sessions with an active lock.
- **Sanitized Turn Storage:** `thread_id` (internal LangGraph checkpoint key) is stripped from both `payload_json` and public HTTP responses (`public_agent_turn()`).
- **Orphaned Waiting-Turn Recovery:** Because LangGraph `InMemorySaver` checkpoints live in process RAM, `SessionStore.__init__()` calls `cleanup_orphaned_waiting()` on every startup to transition any pre-restart `status='waiting'` rows to `cancelled` with a bilingual expiration notice.

---

## 2. Agent Memory Hydration & Map-Scope Synchronization

Each session persists a compact `memory_json` blob alongside its turns:

```json
{
  "places": {"p1": {"name_en": "Mong Kok", "latitude": 22.320104, "longitude": 114.171488, "...": "..."}},
  "evidence": {"c1": {"kind": "clause", "clause_range": "2.3.2.6–2.3.2.18", "...": "..."}},
  "current": {"place": {"...": "..."}, "radius_km": 1.0, "code": "TS_101"},
  "turns": [{"message": "Stop signs near Mong Kok", "answer": "..."}]
}
```

- **Bounded Windows:** `SearchAgent.describe()` retains the last `12` places, `12` evidence handles, and `4` prior Q&A turns (`MEMORY_PLACES`, `MEMORY_EVIDENCE`, `MEMORY_TURNS`) so reopening an archived chat immediately restores follow-up context (e.g., *"Make it 1 km"* or *"What road markings pair with that?"*).
- **Map-Scope Override (`current_search()`):** When a request originates from `map.html` with `context.scope` (after the user manually dragged the radius circle or changed code chips), `current_search()` adopts the live map scope instead of stale `memory["current"]`, preserving the place name if center coordinates match within `1e-6` degrees.

---

## 3. Frontend Workspace Architecture (`site/assets/assistant.js` & `inline-map.js`)

The frontend uses plain, framework-free JavaScript (IIFEs) + CSS custom properties matching the rest of the site:

### Capability Handshake & Multi-Page Behavior

`assistant.js` runs on `assistant.html`, `map.html`, and `gallery.html`:

1. Fetches `runtime-config.json` (`cache: 'no-store'`). If `api_enabled !== true`, `assistant.html` renders an offline Docker notice and exits cleanly.
2. Reveals `[data-assistant-nav]` tabs and queries `GET /api/capabilities`.
3. On `gallery.html` and `map.html`, detects natural-language queries (`looksLikeSentence()`, e.g., ≥ 3 words or engineering/spatial keywords like `near`, `tpdm`, `visibility`, `附近`, `條文`, `標記`) and displays an **Ask assistant →** button routing to `assistant.html?ask=...`.
4. On `assistant.html`, initializes the collapsible history sidebar (`GET /api/sessions`), loads the active session or starts a fresh turn for `?ask=...` (immediately cleaning `?ask=` from the URL via `history.replaceState` so reloading never duplicates the prompt).

### Reusable Inline Leaflet Mini-Map (`site/assets/inline-map.js`)

`inline-map.js` mounts self-contained Leaflet instances inside chat turn cards for two scenarios:

- **Spatial Query Results (`type: "map"`):** Renders the queried radius circle, place marker, and surveyed signs using the exact same `site/map-data/` split cells and `site/map-icons/` SVGs as `map.html`, with zoom-tier switching (clusters → dots → proportionally scaled rotated SVG sign plates), **Re-center**, **Expand / Compact**, and **Open in Map tab ↗** (`map.html?lat=...&lng=...&r=...&code=...&place=...`).
- **HITL Place Disambiguation (`pending.kind === "place"`):** Renders numbered pins matching the candidate buttons so users can inspect locations geographically before clicking a choice.
- **Popups:** Clicking any sign plate inside an inline mini-map shows its code, facing angle arrow, direct **SVG / DXF** downloads, and an **Open in gallery** link (`gallery.html?q=...`).
