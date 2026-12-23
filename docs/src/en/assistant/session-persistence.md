# Saved Chats & Interface

When you run the assistant locally, your conversations stay saved across page refreshes, Docker restarts, and computer reboots — while keeping your private chat history completely separate from the locked official manual.

---

## 1. Two Separate Local Files (Manual vs. Your Chats)

Keeping official reference data and personal chat history in two separate files keeps the system safe and easy to manage:

| Local File | Locked Read-Only? | What It Stores |
| --- | :---: | --- |
| **TPDM Reference Manual** | Yes (locked) | Official *TPDM Volume 3* clauses, tables, and diagrams — never modified at runtime. |
| **Your Saved Chat History** | No (private local volume) | Your past chats, answers, and recent follow-up context — stays private on your computer and outside Git. |

---

## 2. How Your Chats Are Loaded and Remembered

Every time you open the Assistant tab, the browser reconnects to your active chat or reloads any saved conversation you click in the sidebar:

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">CH</div>
<div>
<div class="hk-diagram-card__title">How Saved Chats Load</div>
<div class="hk-diagram-card__sub">Reuses an active chat in memory, reloads a saved chat from disk after a restart, or starts a fresh chat cleanly</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>Your Browser</span>
<span><i class="hk-dot hk-dot--amber"></i>Check Active</span>
<span><i class="hk-dot hk-dot--teal"></i>Saved History File</span>
<span><i class="hk-dot hk-dot--green"></i>Ready to Chat</span>
<span><i class="hk-dot hk-dot--purple"></i>New Chat</span>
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

    Req(["You Open or Send a Message"]):::req
    CacheCheck{"Already loaded<br/>in memory?"}:::dec
    Touch["Keep active chat open"]:::ok
    Hydrate[("Look up saved chat<br/>on local disk")]:::db
    LoadMem["Restore messages &amp;<br/>recent follow-up context"]:::ok
    Create["Start a fresh chat<br/>&amp; trim oldest beyond 200"]:::cold

    Req --> CacheCheck
    CacheCheck -->|Yes| Touch
    CacheCheck -->|No| Hydrate
    Hydrate -->|Found| LoadMem
    Hydrate -->|Not found| Create
```

</div>
</div>

### Everyday Conveniences Built In

- **Automatic chat titles:** Your first question automatically becomes the sidebar title (trimmed neatly at a word boundary), and you can rename any chat anytime.
- **Follow-up memory across days:** Alongside your visible messages, the app stores a compact summary of the places you checked, manual sections you opened, active map radius/sign filter, and last 4 Q&A turns — so saying *"Make it 1 km"* or *"What road markings pair with that?"* still works tomorrow.
- **Map sync:** If you adjust the map circle or filter on the Map page before asking a question, the assistant automatically adopts your current map view instead of using an older search area.
- **Automatic cleanup:** Keeps up to **200** saved chats (automatically trimming only the oldest idle chats beyond 200) and cleanly cancels any unfinished choice prompts left over from a restart.

---

## 3. How the Web Interface Works Across Pages

The same lightweight interface scripts power three pages smoothly — with zero heavy frontend frameworks:

- **Automatic mode check:** On page load, the browser checks whether the local assistant service is running. On the public GitHub Pages site, assistant links stay hidden and visiting `assistant.html` shows a friendly guide to running Docker locally.
- **One-click hand-offs:** Typing a full sentence in the **Interactive Sign Map** or **Drawing Gallery** search bar reveals an **Ask assistant →** button that starts a new chat with your question.
- **Inline mini-maps inside chat:** Clicking **Show on map** in a location reply (or inspecting candidate pins when a place name is ambiguous) opens an interactive map right inside that chat card, reusing the exact same map tiles and sign icons as the standalone Map page. Clicking any sign icon shows its code, facing direction, SVG/DXF downloads, and a link to the Drawing Gallery.

---

??? info "Technical details: SQLite WAL pragmas, `memory_json`, and frontend scripts"

    - **Split SQLite databases (`src/svg2dxf/server/session_store.py`):**
      - Reference index: `/app/data/tpdm.sqlite` (`mode=ro&immutable=1`, baked into Docker image).
      - Session history: `/var/lib/svgcad/sessions.sqlite` on named Docker volume `assistant_history` (`PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, `PRAGMA journal_mode = WAL`, `PRAGMA synchronous = NORMAL`) guarded by a `threading.Lock` (`check_same_thread=False`).
      - When `SVG_CAD_SESSION_DB` is unset, falls back to `:memory:` (`persistent = False`, `/api/capabilities` reports `agent.survives_restart: false`).
    - **Lifecycle & pruning (`src/svg2dxf/server/app.py`):**
      - Generates 24-byte urlsafe `svgcad_session` IDs; `auto_title(message, max_len=64)`; rename via `PATCH /api/sessions/<id>` (`1–120` chars).
      - `prune_oldest(max_saved=200, min_age_seconds=3600, exclude_ids=busy_ids)` never evicts locked sessions.
      - Internal LangGraph `thread_id` is stripped from `payload_json` and HTTP responses via `public_agent_turn()`.
      - `SessionStore.__init__()` runs `cleanup_orphaned_waiting()` on boot to expire stale `waiting` turns after RAM `InMemorySaver` resets.
    - **Compact `memory_json` schema (`SearchAgent.describe()`):**
      ```json
      {
        "places": {"p1": {"name_en": "Mong Kok", "latitude": 22.320104, "longitude": 114.171488}},
        "evidence": {"c1": {"kind": "clause", "clause_range": "2.3.2.6–2.3.2.18"}},
        "current": {"place": {"...": "..."}, "radius_km": 1.0, "code": "TS_101"},
        "turns": [{"message": "Stop signs near Mong Kok", "answer": "..."}]
      }
      ```
      Retains up to `MEMORY_PLACES=12`, `MEMORY_EVIDENCE=12`, `MEMORY_TURNS=4`, and up to `20` visible turns on hydration. `current_search()` overrides `memory["current"]` with live `context.scope` from `map.html` (preserving the place name if coordinates match within `1e-6` deg).
    - **Frontend scripts (`site/assets/assistant.js`, `site/assets/inline-map.js`):** Plain JS IIFEs; probes `runtime-config.json` (`cache: 'no-store'`), reveals `[data-assistant-nav]`, detects natural-language queries with `looksLikeSentence()`, cleans `?ask=` via `history.replaceState`, and mounts Leaflet mini-maps with deep links (`map.html?lat=...&lng=...&r=...&code=...&place=...` and `gallery.html?q=...`).
