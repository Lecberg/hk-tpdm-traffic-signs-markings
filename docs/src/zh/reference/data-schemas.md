# 数据与存储结构

仓库内的全部持久化数据均为显式 SQLite 数据库或受自动化测试守护的确定性 JSON 文件。

---

## 1. TPDM 第三卷只读索引库（`data/tpdm.sqlite`）

由 `scripts/build_tpdm_index.py` 离线构建，运行时由 `TpdmIndex` 以 `?mode=ro&immutable=1` 打开。

```sql
CREATE TABLE meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE clauses (
    id TEXT PRIMARY KEY,              -- 例如 '2.3.2.6'
    seq INTEGER NOT NULL UNIQUE,      -- 手册原始单调顺序号
    chapter INTEGER NOT NULL,         -- 1..7
    chapter_title TEXT NOT NULL,
    subsection TEXT NOT NULL,         -- 例如 '2.3.2'
    subsection_title TEXT NOT NULL,
    topic_code TEXT,                  -- 主控 TS_*/RM_* 编码（自动向后续条款延续）
    pdf_page_start INTEGER NOT NULL,
    pdf_page_end INTEGER NOT NULL,
    text TEXT NOT NULL,
    tc_codes_json TEXT NOT NULL,      -- 法定 T.C. 图号（与 TS/RM 严格分离）
    bilingual_terms TEXT NOT NULL     -- 已审 EN/ZH-Hant 名称与别名（以 ' | ' 拼接）
);

CREATE TABLE tables (
    table_id TEXT PRIMARY KEY,        -- 例如 'Table 2.3.2.1'
    chapter INTEGER NOT NULL,
    subsection TEXT NOT NULL,
    title TEXT NOT NULL,
    pdf_page INTEGER NOT NULL,
    headers_json TEXT NOT NULL,       -- 列头字符串 JSON 数组
    rows_json TEXT NOT NULL,          -- 归一化二维数据行 JSON 数组
    remarks TEXT NOT NULL,
    plain_text TEXT NOT NULL
);

CREATE TABLE diagrams (
    diagram_id TEXT PRIMARY KEY,      -- 例如 'Diagram 2.3.2.1'
    chapter INTEGER NOT NULL,
    subsection TEXT NOT NULL,
    title TEXT NOT NULL,
    pdf_page INTEGER NOT NULL
);

CREATE TABLE clause_codes (
    clause_id TEXT NOT NULL,
    code TEXT NOT NULL,               -- 归一化 TS_101 / RM_1013
    in_catalog INTEGER NOT NULL,      -- 存在于 site/index.json 为 1，否则 0
    PRIMARY KEY (clause_id, code)
);

CREATE TABLE clause_refs (
    clause_id TEXT NOT NULL,
    ref_kind TEXT NOT NULL,           -- 'table' | 'diagram' | 'section' | 'chapter'
    ref_target TEXT NOT NULL,
    PRIMARY KEY (clause_id, ref_kind, ref_target)
);

CREATE VIRTUAL TABLE clauses_fts USING fts5(
    clause_id UNINDEXED,
    title,
    text,
    codes,
    bilingual_terms,
    tokenize = 'porter unicode61'
);

CREATE VIRTUAL TABLE tables_fts USING fts5(
    table_id UNINDEXED,
    title,
    plain_text,
    tokenize = 'porter unicode61'
);
```

辅助 B-Tree 索引：`idx_clauses_chapter`、`idx_clauses_subsection`、`idx_clauses_topic`、`idx_clause_codes_code`、`idx_clause_refs_target`。

---

## 2. 持久化会话历史库（`sessions.sqlite`）

由 `SessionStore`（`src/svg2dxf/server/session_store.py`）以 `WAL` 模式管理，Docker 下位于 `assistant_history` 命名卷。

```sql
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,              -- 24 字节 urlsafe 令牌（正则 [A-Za-z0-9_-]{8,64}）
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

---

## 3. 图纸目录与已审元数据

### `site/index.json`（由 `scripts/build_site.py` 生成）

包含全部 `1,327` 条图纸对象（`1,176` `TS` + `151` `RM`）：

```json
{
  "code": "TS_101",
  "cat": "TS",
  "svg": "svgs/TS_101.svg",
  "dxf": "dxfs/TS_101.dxf",
  "w": 600.0,
  "h": 600.0,
  "svgSize": 4120,
  "dxfSize": 48912
}
```

### `data/sign-metadata.json`（经 `scripts/approve_sign.py` 审核写入）

包含 `100` 条人工核验双语元数据（导出公开文件 `site/sign-names.json` 时会剥离内部 `review` 字段，由 `tests/test_site_indexes.py` 强制校验）：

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
  "review": {
    "reviewer": "Project owner",
    "approved_at": "2026-09-24T08:50:02.749220+00:00"
  }
}
```

---

## 4. 空间实测网格与本地地名库

### `site/map-data/index.json` 与分片文件（`scripts/build_map_data.py`）

- `index.json` 记录 `cell: 0.05`（度）、`total: 157372`、`cells: {"<x>_<y>": count}` 以及高密度分片 `splits: {"<x>_<y>": {"n": 2|3, "parts": {"<i>-<j>": count}}}`（未压缩超过 `200 KB` 的网格自动拆分）。
- 每个网格/子网格文件为紧凑四元组数组，坐标精确至 5 位小数（约 1 米）：

```json
[["TS101", 114.17142, 22.32018, 180], ["TS102", 114.17205, 22.31984, null]]
```

四元组含义：`[数据集编码, 经度, 纬度, 朝向角度或 null]`。

### `data/places.json`

内置 `26` 个香港常用分区与地标（`name_en`、`name_zh_hant`、`aliases`、`latitude`、`longitude`、`source: {url, coordinate_system}`），Flask 启动时逐条校验其坐标落在 `HK = (22.1, 113.8, 22.65, 114.5)` 边界框内。
