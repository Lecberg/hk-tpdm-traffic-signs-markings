# 助手内置查询工具

AI 助手不能随意上网搜索，也不能在你的电脑上执行任意命令。它**只能**调用下面这 **8 个内置查询工具**来读取三份官方香港资料，且每一次调用的参数都会先经过严格校验。

---

## 助手可用的 8 个工具

| 所属资料 | 工具名称 | 通俗用途 | 是否可能暂停请你确认？ |
| --- | --- | --- | :---: |
| **图纸目录** | `search_signs` | 按编号（`TS 101`、`RM 1001`）或已核验中英文名称搜索 1,327 份标准图纸。 | 否 |
| **图纸目录** | `get_sign` | 读取某一张具体图纸并附上 SVG/DXF 下载卡片。 | 否 |
| **图纸目录** | `choose_drawing` | 描述同时匹配多张图纸时暂停下来，展示缩略图卡片请你选择。 | **是** |
| **地名与标志地图** | `resolve_place` | 查找香港地名，并在后台分配安全的地点编号（`p1`、`p2`）。 | **是** |
| **地名与标志地图** | `find_nearby_signs` | 统计某个已登记地点周边 `0.01–5 公里` 内的实测交通标志。 | 否 |
| **TPDM 设计手册** | `search_tpdm` | 按关键词、条文号、图纸编码或粤语词汇检索 *TPDM 第三卷* 条文与表格，并分配引用编号（`c1`、`c2`）。 | 否 |
| **TPDM 设计手册** | `read_tpdm_section` | 读取某条规范的完整原文及同主题前后相邻条文。 | 否 |
| **TPDM 设计手册** | `get_tpdm_table` | 读取完整的结构化 TPDM 表格（如 `Table 2.3.2.1`）并分配表格编号（`t1`）。 | 否 |

每个工具都会把「给 AI 看的精简摘要（含安全引用编号）」与「给用户看的完整卡片（原文、完整表格、精确统计和下载链接）」严格分开。

---

??? info "技术细节：JSON Schema 参数、会话注册表与 UI 卡片结构"

    源码路径：`src/svg2dxf/server/tools.py`（`Toolbox`）。所有工具均配置 `"additionalProperties": false` 并经 `_allowed()` 运行时白名单复核，统一返回 `Outcome(model, cards, pending, places, evidence, detail)`。仅当 `data/tpdm.sqlite` 存在时挂载 `TPDM_TOOLS`。

    ### 1. 图纸目录工具

    - **`search_signs(query, category)`**
      - `query`：`1–120` 字符（`TS101`、`RM1001`、`Stop`、`讓路`）；`category`：`"ALL" | "TS" | "RM"`。
      - 模型视图：`{query, matched_total, results: [{code, category, name_en?, name_zh_hant?, exact}]}`（前 10 条）。
      - UI 卡片：`{"tool": "search_signs", "result": <Catalog.search>}`（同轮调用过 `find_nearby_signs` 时自动隐藏）。
    - **`get_sign(code)`**
      - `code`：匹配正则 `(TS|RM)[\s_-]?\d+[A-Z]?` 且必须存在于 `site/index.json`。
      - 模型视图：`{code, category, name_en?, name_zh_hant?, downloads: ["dxf", "svg"]}`。
      - UI 卡片：`{"tool": "get_sign", "result": <Catalog.detail>}`。
    - **`choose_drawing(codes)`**
      - `codes`：`2–8` 个不重复的有效图纸编码。
      - 触发 `pending={"kind": "drawing", "question": ..., "choices": [...]}` 暂停；恢复后 `Toolbox.chosen()` 输出 `{...sign_brief, selected_by_user: true}` 并附带 `get_sign` 卡片。

    ### 2. 空间地图工具

    - **`resolve_place(query)`**
      - `query`：`1–120` 字符。
      - `0` 条命中 → 返回 `{query, matched_total: 0, status, message}`。
      - `1` 条命中（或唯一精确匹配）→ 在 `places` 中登记为 `pN`（坐标差 ≤ `1e-7` 度复用原句柄）并返回 `{query, place_id, name_en, name_zh_hant, district_en?, note?}`。
      - 多条命中 → 触发 `pending={"kind": "place", "choices": [...]}`（最多 `10` 个候选）。
    - **`find_nearby_signs(place_id, radius_km, code)`**
      - `place_id`：必须为已登记句柄（`p1`、`current`、`map_point`），拒绝原始坐标。
      - `radius_km`：`[0.01, 5]` 有限浮点数。
      - `code`：单个 `TS_*` 或 `""`；传入 `RM_*` 抛出 `ToolError`。
      - 模型视图：`{place_id, place, radius_km, code, matched_total, distinct_drawings, top_codes (top 15), data_complete, note}`。
      - UI 卡片：`get_sign`（按编码筛选时）+ `find_nearby_signs`（含最多 50 条 `returned_records` 与供内嵌地图使用的 `query_scope`）。

    ### 3. TPDM 第三卷手册工具

    - **`search_tpdm(query, chapter, code)`**
      - `query`：`1–160` 字符；`chapter`：`"ALL" | "1".."7"`；`code`：可选 `TS`/`RM` 或 `""`。
      - 为前 `5` 条条文分配 `cN` 句柄（键 `"clause:<clause_id>"`）。
      - 模型视图：`{query, chapter, edition, matched_total, results: [{handle, clause_id, chapter, subsection_title, pdf_page, snippet, catalog_codes?, referenced_tables?, referenced_diagrams?, section_refs?, chapter_refs?}], tables: [{table_id, title, chapter, pdf_page, source_url}]}`。
    - **`read_tpdm_section(section_id, include_neighbors)`**
      - `section_id`：`1–32` 字符（`"2.3.2.6"`、`"5.3.2"`、`"6.3"`）；`include_neighbors`：布尔值（同主题相邻扩展上限 `4,500` 字符）。
      - 分配 `cN` 句柄（键 `"section:<clause_range>"`），键相同时原地升级为全文。
      - 模型视图：`{handle, clause_range, chapter, subsection_title, pdf_page_start, pdf_page_end, edition, text, catalog_codes, referenced_tables, referenced_diagrams, section_refs, chapter_refs, truncated}`。
    - **`get_tpdm_table(table_id)`**
      - `table_id`：`1–32` 字符（`"Table 2.3.2.1"` 或 `"2.3.2.1"`）。
      - 分配 `tN` 句柄（键 `"table:<table_id>"`），并向 UI 卡片输出完整 `headers`、`rows`、`remarks` 及 PDF `#page=N` 锚点链接。
