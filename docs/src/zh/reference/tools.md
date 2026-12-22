# 智能体工具契约

LangGraph 规划器可调用的全部工具均注册于 `Toolbox`（`src/svg2dxf/server/tools.py`）。所有工具在 JSON Schema 中声明 `"additionalProperties": false`，并在运行期经 `_allowed()` 二次拦截。每次调用返回 `Outcome(model, cards, pending, places, evidence, detail)`，将面向模型的精简观测（`model`）与面向前端卡片的完整数据（`cards`）彻底解耦。

---

## 工具注册表一览

| 序号 | 工具名 | 数据平面 | 写入会话注册表 | 可触发人工中断 (HITL)？ |
| :---: | --- | --- | --- | :---: |
| 1 | `search_signs` | 图纸目录 | — | 否 |
| 2 | `get_sign` | 图纸目录 | — | 否 |
| 3 | `choose_drawing` | 图纸目录 | — | **是**（`kind="drawing"`） |
| 4 | `resolve_place` | 空间地图 | `places`（`pN`） | **是**（`kind="place"`） |
| 5 | `find_nearby_signs` | 空间地图 | — | 否 |
| 6 | `search_tpdm` | 规范手册 RAG | `evidence`（`cN`） | 否 |
| 7 | `read_tpdm_section` | 规范手册 RAG | `evidence`（`cN`） | 否 |
| 8 | `get_tpdm_table` | 规范手册 RAG | `evidence`（`tN`） | 否 |

!!! note "按需挂载 TPDM 工具"
    `TPDM_TOOLS`（`search_tpdm`、`read_tpdm_section`、`get_tpdm_table`）仅在启动时检测到 `data/tpdm.sqlite` 存在时动态挂载。

---

## 1. 图纸目录工具

### `search_signs`

按编码或已审双语名称检索 1,327 份标准图纸。

- **必填参数：**
  - `query`（`string`，`1–120` 字符）：图纸编码（`TS101`、`RM1001`）或简短名称（`Stop`、`讓路`）。
  - `category`（`"ALL" | "TS" | "RM"`）：类别过滤。
- **模型观测：** `{query, matched_total, results: [{code, category, name_en?, name_zh_hant?, exact}]}`（前 10 条；为空时附带引导 `note`）。
- **UI 卡片：** `{"tool": "search_signs", "result": <Catalog.search 完整载荷>}`（若同轮调用了 `find_nearby_signs`，`_cards()` 会自动隐藏冗余列表卡片）。

### `get_sign`

获取单张图纸详情并挂载 SVG/DXF 下载卡片。

- **参数：** `code`（`string`，须匹配 `(TS|RM)[\s_-]?\d+[A-Z]?` 且存在于 `site/index.json`）。
- **模型观测：** `{code, category, name_en?, name_zh_hant?, downloads: ["dxf", "svg"]}`。
- **UI 卡片：** `{"tool": "get_sign", "result": <Catalog.detail 完整载荷>}`。

### `choose_drawing`

当多张标准图纸均符合用户描述时暂停并请用户选定。

- **参数：** `codes`（`array[string]`，`2–8` 个互不相同的有效图纸编码）。
- **行为：** 返回 `Outcome(pending={"kind": "drawing", "question": ..., "choices": [...]})`；用户选择后由 `Toolbox.chosen()` 注入 `selected_by_user: true` 并附带 `get_sign` 卡片。

---

## 2. 空间地图工具

### `resolve_place`

将香港地名解析为不透明地点句柄（`p1`、`p2` 等）。

- **参数：** `query`（`string`，`1–120` 字符）。
- **行为：**
  - `0` 命中 → 返回 `{query, matched_total: 0, status, message}`，不中断轮次；
  - 唯一命中或唯一精确匹配 → 登记至 `places`（坐标误差 < `1e-7` 度则复用已有句柄）并返回 `{query, place_id, name_en, name_zh_hant, district_en?, note?}`；
  - 多项命中 → 暂停返回 `pending={"kind": "place", "choices": [...]}`（最多 `10` 个候选点）。

### `find_nearby_signs`

统计指定地点句柄圆形半径内的运输署实测交通标志记录。

- **必填参数：**
  - `place_id`（`string`）：须存在于会话 `places`（`p1`、`current` 或 `map_point`），严禁传入原始经纬度。
  - `radius_km`（`number`）：有限浮点数，范围 `[0.01, 5]`。
  - `code`（`string`）：单个交通标志编码（`TS_*`）或空串 `""`（全部标志）。传入 `RM_*` 会抛出 `ToolError` 提示实测点位仅覆盖交通标志。
- **模型观测：** `{place_id, place, radius_km, code, matched_total, distinct_drawings, top_codes (前 15), data_complete, note}`。
- **UI 卡片：** 附带 `get_sign`（如有筛选 `code`）与 `find_nearby_signs`（含最多 50 条 `returned_records` 与 `query_scope` 供内嵌小地图渲染）。

---

## 3. TPDM 第三卷 RAG 工具

### `search_tpdm`

在 `data/tpdm.sqlite` 上执行词法 + 编码 + 粤语词表混合检索。

- **必填参数：**
  - `query`（`string`，`1–160` 字符）：简明英文工程关键词、条文号或标志名称。
  - `chapter`（`"ALL" | "1" | "2" | "3" | "4" | "5" | "6" | "7"`）：章节过滤。
  - `code`（`string`）：可选 `TS`/`RM` 编码或空串 `""`。
- **注册表更新：** 将前 5 条命中条文登记为 `c1..cN`（key 为 `"clause:<clause_id>"`）。
- **模型观测：** `{query, chapter, edition, matched_total, results: [{handle, clause_id, chapter, subsection_title, pdf_page, snippet, catalog_codes?, referenced_tables?, referenced_diagrams?, section_refs?, chapter_refs?}], tables: [{table_id, title, chapter, pdf_page, source_url}]}`。

### `read_tpdm_section`

读取指定条文或小节的完整原文（可选展开同主题邻接条文，预算上限 `4,500` 字符）。

- **必填参数：**
  - `section_id`（`string`，`1–32` 字符）：条文号、小节号或章节号（如 `"2.3.2.6"`、`"5.3.2"`、`"6.3"`）。
  - `include_neighbors`（`boolean`）：设为 `true` 自动包含同主题相邻条文。
- **注册表更新：** 按 `"section:<clause_range>"` 登记为 `cN`（若已存在同 key 摘要则原地升级为全文）。
- **模型观测：** `{handle, clause_range, chapter, subsection_title, pdf_page_start, pdf_page_end, edition, text, catalog_codes, referenced_tables, referenced_diagrams, section_refs, chapter_refs, truncated}`。

### `get_tpdm_table`

按表号读取归一化结构化 TPDM 表格。

- **参数：** `table_id`（`string`，如 `"Table 2.3.2.1"` 或 `"2.3.2.1"`）。
- **注册表更新：** 按 `"table:<table_id>"` 登记为 `tN`。
- **模型观测：** `{handle, table_id, title, chapter, pdf_page, edition, headers, rows, remarks}`。
