# HTTP API Reference

The local Docker/dev backend (`src/svg2dxf/server/app.py`) exposes **18 HTTP endpoints** under `/api/*`. All requests must carry `Host: localhost` or `127.0.0.1`; mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) verify same-origin `Origin` headers; all responses set `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.

---

## Endpoint Summary

| Method | Path | Category | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/health` | System | Container health probe (`{"status": "ok"}`) |
| `GET` | `/api/capabilities` | System | Reports provider, model, feature flags, TPDM index stats, agent limits, and metadata coverage |
| `GET` | `/api/tpdm/search` | TPDM RAG | Direct SQLite FTS5 hybrid search over TPDM Volume 3 |
| `GET` | `/api/tpdm/tables/<table_id>` | TPDM RAG | Fetch one structured TPDM table (e.g., `Table 2.3.2.1` or `2.3.2.1`) |
| `GET` | `/api/signs` | Catalog | Search drawings by code or verified bilingual name |
| `GET` | `/api/signs/<code>` | Catalog | Fetch one drawing's metadata, viewBox, and SVG/DXF download paths |
| `GET` | `/api/places` | Spatial | Resolve a Hong Kong place name via local gazetteer + Lands Dept API |
| `POST` | `/api/map/query` | Spatial | Bounded radius or bounding-box query over surveyed traffic signs |
| `GET` | `/api/agent/history` | Agent | Fetch public turns for the current `svgcad_session` cookie |
| `POST` | `/api/agent/search` | Agent | Start a new LangGraph assistant turn |
| `POST` | `/api/agent/resume` | Agent | Resume a `waiting` HITL interrupt turn with the user's `choice_id` |
| `POST` | `/api/agent/cancel` | Agent | Cancel a `waiting` HITL turn and clear its checkpoint |
| `GET` | `/api/sessions` | Sessions | List saved sessions (optional `?q=` filter by title or turn message) |
| `GET` | `/api/sessions/<session_id>` | Sessions | Load a saved session's turns and set `svgcad_session` cookie |
| `PATCH` | `/api/sessions/<session_id>` | Sessions | Rename a saved session (`1–120` chars) |
| `DELETE` | `/api/sessions/<session_id>` | Sessions | Delete one saved session and its turns |
| `DELETE` | `/api/sessions` | Sessions | Clear all non-busy saved sessions |
| `POST` | `/api/session/reset` | Sessions | Archive/detach current session cookie (`+ New chat`), cancelling any pending `waiting` turn |

---

## Core Endpoint Contracts

### `GET /api/capabilities`

Returns runtime discovery metadata consumed by `assistant.js` at page load:

```json
{
  "api_version": 1,
  "version": "0.4.0",
  "provider": "deepseek",
  "configured_provider": "deepseek",
  "model": "deepseek-flash",
  "features": {
    "search": true,
    "map_query": true,
    "search_agent": true,
    "tpdm_qa": true
  },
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

---

### `POST /api/agent/search`

Starts a bounded LangGraph turn. Sets or renews the `svgcad_session` cookie (`HttpOnly; SameSite=Strict; Path=/api; Max-Age=3600`).

**Request Body:**

```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "When is a Stop sign justified over Give Way?",
  "language": "en",
  "context": {
    "page": "assistant"
  }
}
```

| Field | Constraints |
| --- | --- |
| `request_id` | Standard canonical lowercase UUID string (used for 64-entry idempotency replay cache) |
| `message` | Non-empty string, `1–2000` characters after trimming |
| `language` | `"en"` (default) or `"zh-Hant"` |
| `context` | Optional object: `page` in `{"gallery", "map", "assistant"}`; `map_point` (`{latitude, longitude, source: "selected"|"center"}`) and `scope` (`{latitude, longitude, radius_km, code?, place?}`) are permitted only when `page == "map"` |

**Response Body (`200 OK`):**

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

---

### `POST /api/agent/resume` & `POST /api/agent/cancel`

Used exclusively when a turn returns `status: "waiting"` with `pending: {kind, question, choices, interrupt_id}`:

```json
{
  "request_id": "660e8400-e29b-41d4-a716-446655440001",
  "turn_id": "550e8400-e29b-41d4-a716-446655440000",
  "interrupt_id": "<pending.interrupt_id>",
  "choice_id": "0"
}
```

- `choice_id` is required on `/resume` and validated against offered `pending.choices`. Omit `choice_id` on `/cancel`.
- Calling `/cancel` consumes neither a model slot nor the per-session rate limit.

---

### Direct Data Plane Endpoints

- **`GET /api/tpdm/search?q=<query>&chapter=ALL&code=&limit=8`**: `q` `1–160` chars; `chapter` in `ALL|1..7`; `limit` `1–20`.
- **`GET /api/tpdm/tables/<table_id>`**: Accepts `Table 2.3.2.1` or `2.3.2.1`; returns `404 not_found` if absent.
- **`GET /api/signs?q=<query>&limit=20`**: `q` `1–120` chars; `limit` `1–50`.
- **`GET /api/signs/<code>`**: Normalized lookup (`TS101`, `TS_101`, `RM 1001`).
- **`GET /api/places?q=<query>`**: `q` `1–120` chars; returns `{query, results, matched_total, ambiguous, truncated, lookup_status}`.
- **`POST /api/map/query`**: Accepts either `{latitude, longitude, radius_km (0.01..5), code?, limit? (1..500)}` or `{south, west, north, east (max 0.1° per side), code?, limit?}` inside `HK = (22.1, 113.8, 22.65, 114.5)`.

---

## Error Contract (`ApiError`)

Every error returns `{"error": {"code": "<machine_code>", "message": "<human_message>"}}`:

| HTTP Status | Error Code(s) | Trigger |
| :---: | --- | --- |
| `400` | `invalid_json`, `invalid_argument` | Malformed JSON, out-of-range coordinates/radius/limit, invalid UUID or `session_id` |
| `403` | `invalid_host`, `invalid_origin` | Non-localhost `Host` header or cross-origin mutating request |
| `404` | `not_found` | Missing drawing code, TPDM table, or session ID |
| `409` | `selection_pending`, `stale_selection`, `turn_in_progress` | Starting a search while waiting for HITL choice, resuming an expired interrupt, or resetting/deleting an active session |
| `413` | `request_too_large` | Request body exceeds `64 KB` |
| `429` | `turn_in_progress`, `request_limit` | Concurrent turn in same session, >5 turns/min per session, or >60 turns/hr globally |
| `503` | `provider_unavailable`, `tpdm_unavailable`, `busy` | Unconfigured API key, missing `tpdm.sqlite`, all 2 model slots occupied, or >100 active sessions |
