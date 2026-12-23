# Data Files & Formats

All knowledge behind the assistant and companion tools lives in **four compact, predictable local data stores** — no cloud database server required.

---

## The Four Local Data Stores

| Data Store | File Location | Locked Read-Only? | What It Contains |
| --- | --- | :---: | --- |
| **1. TPDM Manual File** | `data/tpdm.sqlite` (`3.8 MB`) | Yes | All 1,690 numbered clauses, 76 structured tables, 436 diagram links, `TS`/`RM` vs. `TC` codes, and full-text search indexes from *TPDM Volume 3 (August 2026)*. |
| **2. Saved Chats File** | `/var/lib/svgcad/sessions.sqlite` (local Docker volume) | No | Your private chat sessions, saved replies, and recent follow-up memory. |
| **3. Drawing Catalog & Verified Sign Names** | `site/index.json` + `data/sign-metadata.json` | Yes | All 1,327 SVG/DXF drawing entries plus the 100 human-verified bilingual sign names (internal reviewer notes are stripped before public export). |
| **4. Map Grid Tiles & Place List** | `site/map-data/` + `data/places.json` | Yes | All 157,372 surveyed traffic signs split into compact regional files, plus the built-in list of 26 common Hong Kong districts and landmarks. |

---

??? info "Technical details: SQL table definitions and JSON schemas"

    ### 1. `data/tpdm.sqlite` Schema (`scripts/build_tpdm_index.py`)

    Opened read-only via `?mode=ro&immutable=1`.

    ```sql
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

    CREATE TABLE clauses (
        id TEXT PRIMARY KEY,              -- e.g. '2.3.2.6'
        seq INTEGER NOT NULL UNIQUE,      -- monotonic document order
        chapter INTEGER NOT NULL,         -- 1..7
        chapter_title TEXT NOT NULL,
        subsection TEXT NOT NULL,         -- e.g. '2.3.2'
        subsection_title TEXT NOT NULL,
        topic_code TEXT,                  -- governing TS_*/RM_* code
        pdf_page_start INTEGER NOT NULL,
        pdf_page_end INTEGER NOT NULL,
        text TEXT NOT NULL,
        tc_codes_json TEXT NOT NULL,      -- statutory T.C. codes kept separate
        bilingual_terms TEXT NOT NULL     -- verified EN/ZH-Hant names & aliases
    );

    CREATE TABLE tables (
        table_id TEXT PRIMARY KEY,        -- e.g. 'Table 2.3.2.1'
        chapter INTEGER NOT NULL,
        subsection TEXT NOT NULL,
        title TEXT NOT NULL,
        pdf_page INTEGER NOT NULL,
        headers_json TEXT NOT NULL,
        rows_json TEXT NOT NULL,
        remarks TEXT NOT NULL,
        plain_text TEXT NOT NULL
    );

    CREATE TABLE diagrams (
        diagram_id TEXT PRIMARY KEY,
        chapter INTEGER NOT NULL,
        subsection TEXT NOT NULL,
        title TEXT NOT NULL,
        pdf_page INTEGER NOT NULL
    );

    CREATE TABLE clause_codes (
        clause_id TEXT NOT NULL,
        code TEXT NOT NULL,               -- normalized TS_101 / RM_1013
        in_catalog INTEGER NOT NULL,
        PRIMARY KEY (clause_id, code)
    );

    CREATE TABLE clause_refs (
        clause_id TEXT NOT NULL,
        ref_kind TEXT NOT NULL,           -- 'table' | 'diagram' | 'section' | 'chapter'
        ref_target TEXT NOT NULL,
        PRIMARY KEY (clause_id, ref_kind, ref_target)
    );

    CREATE VIRTUAL TABLE clauses_fts USING fts5(
        clause_id UNINDEXED, title, text, codes, bilingual_terms,
        tokenize = 'porter unicode61'
    );

    CREATE VIRTUAL TABLE tables_fts USING fts5(
        table_id UNINDEXED, title, plain_text,
        tokenize = 'porter unicode61'
    );
    ```

    Secondary B-tree indexes: `idx_clauses_chapter`, `idx_clauses_subsection`, `idx_clauses_topic`, `idx_clause_codes_code`, `idx_clause_refs_target`.

    ### 2. `sessions.sqlite` Schema (`src/svg2dxf/server/session_store.py`, WAL mode)

    ```sql
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,              -- 24-byte urlsafe token ([A-Za-z0-9_-]{8,64})
        title TEXT NOT NULL DEFAULT '',
        language TEXT NOT NULL DEFAULT 'en',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        turn_count INTEGER NOT NULL DEFAULT 0,
        memory_json TEXT NOT NULL         -- {places, evidence, current, turns}
    );

    CREATE TABLE IF NOT EXISTS turns (
        id TEXT PRIMARY KEY,              -- canonical request UUID
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        seq INTEGER NOT NULL,
        message TEXT NOT NULL,
        language TEXT NOT NULL,
        created_at REAL NOT NULL,
        status TEXT NOT NULL,             -- 'complete' | 'waiting' | 'cancelled' | 'failed'
        payload_json TEXT NOT NULL        -- sanitized public turn JSON (no thread_id)
    );

    CREATE INDEX IF NOT EXISTS idx_turns_session_seq ON turns(session_id, seq);
    CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
    ```

    ### 3. Drawing Catalog & Sign Metadata JSON

    **`site/index.json`** (`1,327` entries: `1,176` `TS` + `151` `RM`):

    ```json
    {"code": "TS_101", "cat": "TS", "svg": "svgs/TS_101.svg", "dxf": "dxfs/TS_101.dxf", "w": 600.0, "h": 600.0, "svgSize": 4120, "dxfSize": 48912}
    ```

    **`data/sign-metadata.json`** (`100` verified entries; `review` stripped from public `site/sign-names.json`, enforced by `tests/test_site_indexes.py`):

    ```json
    {
      "code": "TS_101",
      "name_en": "Stop",
      "name_zh_hant": "停車",
      "aliases_en": [],
      "aliases_zh_hant": [],
      "source": {
        "url": "https://www.td.gov.hk/filemanager/en/content_5055/V3_08_2026.pdf",
        "zh_url": "https://www.td.gov.hk/tc/road_safety/...",
        "edition": "TPDM Volume 3, August 2026",
        "section": "2.3.2.6",
        "pdf_page": 21
      },
      "review_status": "verified",
      "review": {"reviewer": "Project owner", "approved_at": "2026-09-24T08:50:02.749220+00:00"}
    }
    ```

    ### 4. Spatial Grid Tiles & Local Place List

    - **`site/map-data/index.json`:** `cell: 0.05` (degrees), `total: 157372`, `cells: {"<x>_<y>": count}`, `splits: {"<x>_<y>": {"n": 2|3, "parts": {"<i>-<j>": count}}}` for cells exceeding `200 KB` uncompressed.
    - **Cell files (`<x>_<y>.json` / `<x>_<y>_<i>-<j>.json`):** Compact tuples `[dataset_code, longitude, latitude, facing_angle_deg_or_null]` rounded to 5 dp (~1 m):
      ```json
      [["TS101", 114.17142, 22.32018, 180], ["TS102", 114.17205, 22.31984, null]]
      ```
    - **`data/places.json`:** `26` Hong Kong districts/landmarks (`name_en`, `name_zh_hant`, `aliases`, `latitude`, `longitude`, `source`), validated at startup against `HK = (22.1, 113.8, 22.65, 114.5)`.
