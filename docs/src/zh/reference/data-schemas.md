# 数据文件与存储格式

助手和所有配套工具背后的资料全部存放在 **四组精简、结构清晰的本地文件** 里，无需额外部署云端数据库。

---

## 四组本地数据一览

| 数据模块 | 文件位置 | 是否只读锁定 | 存放内容 |
| --- | --- | :---: | --- |
| **1. TPDM 手册数据库** | `data/tpdm.sqlite`（`3.8 MB`） | 是 | *TPDM 第三卷（2026 年 8 月版）* 全部 1,690 条编号条文、76 张表格、436 条图号关联、`TS`/`RM` 与 `TC` 编码及全文检索索引。 |
| **2. 本地聊天记录库** | `/var/lib/svgcad/sessions.sqlite`（本地 Docker 卷） | 否 | 你的历史对话、已保存回复与近期追问上下文，完全私密留在本地。 |
| **3. 图纸目录与已核验名称** | `site/index.json` + `data/sign-metadata.json` | 是 | 全部 1,327 份 SVG/DXF 图纸清单及 100 条人工核验的双语名称（公开导出时自动剔除内部审核人信息）。 |
| **4. 地图网格与本地地名表** | `site/map-data/` + `data/places.json` | 是 | 切分为小块区域文件的 157,372 条实测交通标志，以及内置的 26 个香港常见地区与地标。 |

---

??? info "技术细节：SQL 建表语句与 JSON 数据格式"

    ### 1. `data/tpdm.sqlite` 表结构（`scripts/build_tpdm_index.py`）

    运行时以 `?mode=ro&immutable=1` 只读打开。

    ```sql
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

    CREATE TABLE clauses (
        id TEXT PRIMARY KEY,              -- 例如 '2.3.2.6'
        seq INTEGER NOT NULL UNIQUE,      -- 手册顺序编号
        chapter INTEGER NOT NULL,         -- 1..7
        chapter_title TEXT NOT NULL,
        subsection TEXT NOT NULL,         -- 例如 '2.3.2'
        subsection_title TEXT NOT NULL,
        topic_code TEXT,                  -- 主归属 TS_*/RM_* 编码
        pdf_page_start INTEGER NOT NULL,
        pdf_page_end INTEGER NOT NULL,
        text TEXT NOT NULL,
        tc_codes_json TEXT NOT NULL,      -- 法例 T.C. 图号单独存放
        bilingual_terms TEXT NOT NULL     -- 已核验中英文名称与别名
    );

    CREATE TABLE tables (
        table_id TEXT PRIMARY KEY,        -- 例如 'Table 2.3.2.1'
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
        code TEXT NOT NULL,               -- 标准化 TS_101 / RM_1013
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

    辅助 B-tree 索引：`idx_clauses_chapter`、`idx_clauses_subsection`、`idx_clauses_topic`、`idx_clause_codes_code`、`idx_clause_refs_target`。

    ### 2. `sessions.sqlite` 表结构（`src/svg2dxf/server/session_store.py`，WAL 模式）

    ```sql
    CREATE TABLE IF NOT EXISTS sessions (
        id TEXT PRIMARY KEY,              -- 24 字节 urlsafe 标识（[A-Za-z0-9_-]{8,64}）
        title TEXT NOT NULL DEFAULT '',
        language TEXT NOT NULL DEFAULT 'en',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        turn_count INTEGER NOT NULL DEFAULT 0,
        memory_json TEXT NOT NULL         -- {places, evidence, current, turns}
    );

    CREATE TABLE IF NOT EXISTS turns (
        id TEXT PRIMARY KEY,              -- 标准请求 UUID
        session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
        seq INTEGER NOT NULL,
        message TEXT NOT NULL,
        language TEXT NOT NULL,
        created_at REAL NOT NULL,
        status TEXT NOT NULL,             -- 'complete' | 'waiting' | 'cancelled' | 'failed'
        payload_json TEXT NOT NULL        -- 脱敏公开轮次 JSON（不含 thread_id）
    );

    CREATE INDEX IF NOT EXISTS idx_turns_session_seq ON turns(session_id, seq);
    CREATE INDEX IF NOT EXISTS idx_sessions_updated ON sessions(updated_at DESC);
    ```

    ### 3. 图纸目录与双语名称 JSON

    **`site/index.json`**（共 `1,327` 条：`1,176` `TS` + `151` `RM`）：

    ```json
    {"code": "TS_101", "cat": "TS", "svg": "svgs/TS_101.svg", "dxf": "dxfs/TS_101.dxf", "w": 600.0, "h": 600.0, "svgSize": 4120, "dxfSize": 48912}
    ```

    **`data/sign-metadata.json`**（`100` 条已核验记录；导出到公开 `site/sign-names.json` 时剥离 `review`，由 `tests/test_site_indexes.py` 强制检验）：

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

    ### 4. 地图网格分片与本地地名表

    - **`site/map-data/index.json`：** `cell: 0.05`（度）、`total: 157372`、`cells: {"<x>_<y>": count}`、`splits: {"<x>_<y>": {"n": 2|3, "parts": {"<i>-<j>": count}}}`（未压缩超 `200 KB` 时细分）。
    - **网格分片文件（`<x>_<y>.json` / `<x>_<y>_<i>-<j>.json`）：** 保留 5 位小数（约 1 米精度）的紧凑四元组 `[dataset_code, longitude, latitude, facing_angle_deg_or_null]`：
      ```json
      [["TS101", 114.17142, 22.32018, 180], ["TS102", 114.17205, 22.31984, null]]
      ```
    - **`data/places.json`：** `26` 个香港常见区/地标（`name_en`、`name_zh_hant`、`aliases`、`latitude`、`longitude`、`source`），启动时统一校验位于 `HK = (22.1, 113.8, 22.65, 114.5)` 内。
