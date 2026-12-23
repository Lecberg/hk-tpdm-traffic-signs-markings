# Web API Endpoints

When you run the assistant locally, the web browser talks to a private local backend server through **18 web endpoints** under `/api/*`. Every endpoint accepts connections only from your own computer (`localhost` / `127.0.0.1`) and blocks external websites from sending commands.

---

## What the Endpoints Do (Grouped by Purpose)

| Group | What It Handles | Endpoints |
| --- | --- | --- |
| **Status & Setup** | Checks that the local server is healthy and reports which AI model, features, and manual edition are active. | `GET /api/health`, `GET /api/capabilities` |
| **TPDM Manual Search** | Searches *TPDM Volume 3* clauses or fetches one full structured table directly. | `GET /api/tpdm/search`, `GET /api/tpdm/tables/<table_id>` |
| **Drawing Catalog** | Searches standard `TS`/`RM` drawings by code or verified name and returns SVG/DXF download details. | `GET /api/signs`, `GET /api/signs/<code>` |
| **Places & Sign Map** | Looks up Hong Kong place names and counts surveyed signs inside a circle or rectangle. | `GET /api/places`, `POST /api/map/query` |
| **Assistant Chat** | Starts a new assistant question, continues after you pick an ambiguous choice, cancels a waiting choice, or loads the current chat turns. | `GET /api/agent/history`, `POST /api/agent/search`, `POST /api/agent/resume`, `POST /api/agent/cancel` |
| **Saved Chat History** | Lists, searches, reopens, renames, deletes, clears, or archives saved conversations (`+ New chat`). | `GET /api/sessions`, `GET /api/sessions/<id>`, `PATCH /api/sessions/<id>`, `DELETE /api/sessions/<id>`, `DELETE /api/sessions`, `POST /api/session/reset` |

---

??? info "Technical details: full endpoint list, JSON request/response payloads, and error codes"

    Source: `src/svg2dxf/server/app.py`. All responses include `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`; mutating calls (`POST`, `PUT`, `PATCH`, `DELETE`) enforce same-origin `Origin` checks.

    ### Endpoint Summary

    | Method | Path | Category | Purpose |
    | --- | --- | --- | --- |
    | `GET` | `/api/health` | System | Container health probe (`{"status": "ok"}`) |
    | `GET` | `/api/capabilities` | System | Provider, model, feature flags, TPDM stats, agent limits, metadata coverage |
    | `GET` | `/api/tpdm/search` | TPDM | Direct SQLite FTS5 hybrid search (`q` `1–160` chars, `chapter=ALL\|1..7`, `code`, `limit=1..20`) |
    | `GET` | `/api/tpdm/tables/<table_id>` | TPDM | Fetch structured table (e.g., `Table 2.3.2.1` or `2.3.2.1`; `404` if missing) |
    | `GET` | `/api/signs` | Catalog | Search drawings (`q` `1–120` chars, `limit=1..50`) |
    | `GET` | `/api/signs/<code>` | Catalog | Normalized lookup (`TS101`, `TS_101`, `RM 1001`) with SVG/DXF paths |
    | `GET` | `/api/places` | Spatial | Resolve HK place name (`q` `1–120` chars) via local gazetteer + Lands Dept API |
    | `POST` | `/api/map/query` | Spatial | Radius (`0.01..5 km`) or bbox (max `0.1°`/side) query inside `HK = (22.1, 113.8, 22.65, 114.5)`, `limit=1..500` |
    | `GET` | `/api/agent/history` | Agent | Public turns for current `svgcad_session` cookie |
    | `POST` | `/api/agent/search` | Agent | Start a bounded LangGraph assistant turn |
    | `POST` | `/api/agent/resume` | Agent | Resume a `waiting` HITL turn with `choice_id` |
    | `POST` | `/api/agent/cancel` | Agent | Cancel a `waiting` HITL turn without using a model slot or rate limit |
    | `GET` | `/api/sessions` | Sessions | List saved sessions (optional `?q=` title/message filter) |
    | `GET` | `/api/sessions/<session_id>` | Sessions | Load saved session turns and set `svgcad_session` cookie |
    | `PATCH` | `/api/sessions/<session_id>` | Sessions | Rename saved session (`1–120` chars) |
    | `DELETE` | `/api/sessions/<session_id>` | Sessions | Delete one saved session and its turns |
    | `DELETE` | `/api/sessions` | Sessions | Clear all non-busy saved sessions |
    | `POST` | `/api/session/reset` | Sessions | Detach current session cookie (`+ New chat`), cancelling any pending `waiting` turn |

    ### Sample `GET /api/capabilities` Response

    ```json
    {
      "api_version": 1,
      "version": "0.4.0",
      "provider": "deepseek",
      "configured_provider": "deepseek",
      "model": "deepseek-flash",
      "features": {"search": true, "map_query": true, "search_agent": true, "tpdm_qa": true},
      "tpdm": {
        "edition": "TPDM Volume 3, August 2026",
        "source_url": "https://www.td.gov.hk/filemanager/en/content_5055/V3_08_2026.pdf",
        "revision": "35a0e4405897",
        "clauses": 1690,
        "tables": 76,
        "diagrams": 436
      },
      "agent": {
        "framework": "LangGraph",
        "loop": "tool-calling",
        "max_model_calls": 10,
        "max_tool_calls": 12,
        "storage": "sqlite",
        "survives_restart": true
      },
      "metadata_coverage": {
        "total_drawings": 1327,
        "verified_bilingual": 100,
        "source_checked_bilingual": 0,
        "code_only": 1227
      },
      "places": 26,
      "session_ttl_seconds": 3600
    }
    ```

    ### `POST /api/agent/search` Request & Response

    ```json
    {
      "request_id": "550e8400-e29b-41d4-a716-446655440000",
      "message": "When is a Stop sign justified over Give Way?",
      "language": "en",
      "context": {"page": "assistant"}
    }
    ```

    - `request_id`: Canonical lowercase UUID (64-entry idempotency cache).
    - `message`: Trimmed non-empty string (`1–2000` chars).
    - `language`: `"en"` (default) or `"zh-Hant"`.
    - `context`: Optional `{page: "gallery"|"map"|"assistant"}`; `map_point` (`{latitude, longitude, source: "selected"|"center"}`) and `scope` (`{latitude, longitude, radius_km, code?, place?}`) are allowed only when `page == "map"`.

    ```json
    {
      "turn": {
        "id": "550e8400-e29b-41d4-a716-446655440000",
        "message": "When is a Stop sign justified over Give Way?",
        "language": "en",
        "created_at": 1766320000.0,
        "status": "complete",
        "answer": "A Stop sign (TS_101) is only justified where visibility is severely restricted [TPDM §2.3.2.6–2.3.2.18, pp. 20–22]...",
        "blocks": [{"type": "tpdm", "items": ["..."]}],
        "actions": [{"type": "show_gallery", "codes": ["TS_101", "TS_102"]}],
        "pending": null,
        "trace": [{"node": "search_tpdm", "detail": "..."}],
        "search": {}
      },
      "session": {
        "id": "...",
        "title": "When is a Stop sign justified over Give Way?",
        "language": "en",
        "created_at": 1766320000.0,
        "updated_at": 1766320004.2,
        "turn_count": 1
      }
    }
    ```

    ### `POST /api/agent/resume` & `POST /api/agent/cancel`

    ```json
    {
      "request_id": "660e8400-e29b-41d4-a716-446655440001",
      "turn_id": "550e8400-e29b-41d4-a716-446655440000",
      "interrupt_id": "<pending.interrupt_id>",
      "choice_id": "0"
    }
    ```

    Omit `choice_id` on `/cancel`.

    ### Error Contract (`ApiError`)

    Every error returns `{"error": {"code": "<machine_code>", "message": "<human_message>"}}`:

    | HTTP Status | Error Code(s) | Trigger |
    | :---: | --- | --- |
    | `400` | `invalid_json`, `invalid_argument` | Malformed JSON, out-of-range coordinates/radius/limit, invalid UUID or `session_id` |
    | `403` | `invalid_host`, `invalid_origin` | Non-localhost `Host` header or cross-origin mutating request |
    | `404` | `not_found` | Missing drawing code, TPDM table, or session ID |
    | `409` | `selection_pending`, `stale_selection`, `turn_in_progress` | New search while waiting on HITL, resuming expired interrupt, or mutating busy session |
    | `413` | `request_too_large` | Body exceeds `64 KB` |
    | `429` | `turn_in_progress`, `request_limit` | Concurrent turn in session, >5 turns/min per session, or >60 turns/hr globally |
    | `503` | `provider_unavailable`, `tpdm_unavailable`, `busy` | Missing API key, missing `tpdm.sqlite`, both model slots busy, or >100 active sessions |
