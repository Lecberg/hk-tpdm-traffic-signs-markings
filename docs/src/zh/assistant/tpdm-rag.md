# TPDM 第三卷混合 RAG 引擎

与常见的外部向量数据库 + 运行时 Embedding 架构不同，本系统的规范问答引擎被设计为一套**两阶段、零外部依赖的 SQLite FTS5 混合检索器**，专门针对香港运输署《运输策划及设计手册》第三卷（*TPDM Volume 3*, 2026 年 8 月版）的层级编号条文与技术表格特点进行优化。

![两阶段 SQLite FTS5 RAG 管线图](../../assets/images/tpdm-rag-pipeline.svg#only-light)
![两阶段 SQLite FTS5 RAG 管线图](../../assets/images/tpdm-rag-pipeline-dark.svg#only-dark)

---

## 1. 阶段一 — 离线结构化索引构建（`scripts/build_tpdm_index.py`）

离线构建器通过 PyMuPDF（`fitz`）解析全部 764 页官方 PDF（`tmp/pdfs/TPDM_V3_2026.pdf`），原子化生成经过 `ANALYZE` 与 `VACUUM` 压缩的 `data/tpdm.sqlite`（`3,817,472` 字节 / `3.8 MB`）及结构审计报告 `data/tpdm-index-report.json`。

### 索引语料规模（`rev 35a0e4405897`）

| 指标 | 数量 | 分章节条文分布 |
| --- | ---: | --- |
| **已解析页数** | 764 | 第 1 章 总则：`27` · 第 2 章 规管标志：`405` · 第 3 章 警告标志：`522` |
| **编号条文** | **1,690** | 第 4 章 指示标志：`97` · 第 5 章 道路标记：`416` |
| **结构化表格** | **76** | 第 6 章 快速公路/隧道标志：`148` · 第 7 章 其他：`75` |
| **图号引用** | **436** | — |
| **关联图纸编码（`TS`/`RM`）** | **452** | 与 `site/index.json` 交叉校验 |

### 核心领域解析机制

1. **条文层级与主控 `topic_code` 继承：** 精确记录章节（`1–7`）、小节（`2.3.2`）、条文编号（`2.3.2.6`）、起止 PDF 页码及主控图纸代码 `topic_code`（例如将 `TS_101` 自动延续传播至 `2.3.2.7–2.3.2.17` 后续条文，保证按编码检索不漏子规则）。
2. **双编号体系隔离（`TS`/`RM` 与 `TC` 分离）：** `extract_codes()` 严格区分可下载的 TPDM 图纸编码（`T.S. 101` → `TS_101`、`R.M. 1013` → `RM_1013`）与香港《道路交通（交通管制）规例》法定图号（`T.C. 101` 单独存入 `tc_codes_json`），避免不同编号体系发生串号误匹配。
3. **无框多行 PDF 表格归一化（`normalize_table_rows()`）：** 许多 TPDM 表格在同一无框单元格内堆叠多行速度/视距参数（如 `Table 2.3.2.1` 的 5 档车速视距行）。归一化模块将堆叠行拆分为标准关系行，同时完整保留跨行备注（`remarks`）。
4. **交叉引用关系图（`clause_refs`）：** 自动抽取条文内提及的 `Table X.Y.Z`、`Diagram X.Y.Z`、`paragraph/section/clause X.Y.Z` 与 `Chapter 1–7`，既支撑 `read_tpdm_section` 的跨节导航，也支持按表号反向提权关联条文。
5. **已审双语标签注入：** 将条文关联的 `TS`/`RM` 代码与 `data/sign-metadata.json` 中 `review_status == "verified"` 的条目关联，生成 `bilingual_terms` 写入 `clauses_fts`。
6. **内置构建期冒烟抽检：** 每次构建结束自动校验 7 个章节非空、`2.3.2.6` 存在、`Table 2.3.2.1` 包含全部 5 行（含 `50`/`30` 与 `"3m back"` 备注）以及 `2.3.2.20` 正确关联 `RM_1013`、`RM_1115`、`TS_102`，任意失败即终止发布。

---

## 2. 阶段二 — 运行时只读混合检索器（`src/svg2dxf/server/tpdm.py`）

运行时 `TpdmIndex` 为每个线程以只读不可变 URI 打开 `data/tpdm.sqlite`：

```python
self._uri = f"{self.db_path.as_uri()}?mode=ro&immutable=1"
```

该模式不创建任何锁文件或日志，完全兼容 Docker 的 `read_only: true` 只读根文件系统。

### 五信号融合排序公式

`TpdmIndex.search(query, chapter="ALL", code="", limit=8)` 融合五类确定性打分信号，同分时按手册原始顺序（`seq`）稳定排序：

```mermaid
flowchart TD
    Q["查询词 + 可选章节 / 编码过滤"] --> S1["1. 精确条文编号命中\n+1000.0"]
    Q --> S2["2. 香港粤语 / 繁体工程词表扩展\n（50+ 词条 -> 英文关键词 + TS/RM 编码）"]
    S2 --> S3["3. 显式或词表编码加权\n主控 topic_code 条文: +240 / +175\n其他提及条文: +110 / +80"]
    S2 --> S4["4. SQLite FTS5 加权 BM25\n(porter unicode61)\n严格 AND (+90 + BM25)\n选择性 OR 回退 (+30 + BM25, min_token_hits>=2)"]
    Q --> S5["5. 反向表号引用提权\n查询含 Table ID -> 引用该表的条文 (+140)"]
    S1 & S3 & S4 & S5 --> Rank["分数累加 -> Top-K 条文\n+ 关联编码、表格、图号与交叉引用"]
```

#### 各信号细节说明

1. **精确条文号匹配（`+1000.0`）：** 通过 `\b(\d+(?:\.\d+){1,4})\b` 直接锁定如 `2.3.2.6` 等明确条文。
2. **香港粤语与繁体工程词表（`CANTONESE_GLOSSARY`）：** 按最长短语优先匹配，将 50+ 条香港本地口语与官方术语映射为英文检索词与可选 `TS`/`RM` 代码，例如：
    - `雙白線` → `double white line` + `RM_1001`
    - `黃格路口` / `黃格` → `box junction` + `RM_1038`
    - `讓路牌` / `讓路標誌` → `give way sign` + `TS_102`
    - `讓路線` → `give way dotted line` + `RM_1013`
    - `鋸齒線` → `zig-zag zebra controlled area`
    - `禁區燈柱` → `no stopping sign post colour`
    - `無人陪同` / `細路` → `unsupervised children` / `children age`
3. **编码加权（`clause_codes` 联表）：** 显式 `TS`/`RM` 编码命中 `topic_code` 条文加 `+240.0`，其他提及条文加 `+110.0`（词表推断编码为 `+175.0` / `+80.0`），并辅以温和位置衰减 `-min(idx * 0.5, 20.0)` 优先召回定义条文。
4. **列加权 SQLite FTS5 BM25（`clauses_fts`）：**
    - 采用 `porter unicode61` 分词器，列权重为：
      ```sql
      bm25(clauses_fts, 0.0, 2.0, 1.5, 3.0, 2.5)
      -- 列顺序: clause_id(0), title(2.0), text(1.5), codes(3.0), bilingual_terms(2.5)
      ```
    - 先执行严格 **`AND`** 检索（基础分 `90.0`，上限 `25` 条）。
    - 当 `and_hits < limit` 时，在过滤掉停用词与通用泛词 `FALLBACK_GENERIC_WORDS`（如 `tpdm`、`manual`、`rule`、`hong`、`kong`、`guideline`）后的 `specific_tokens` 上执行选择性 **`OR`** 回退（基础分 `30.0`，上限 `30` 条），且当有效词数 ≥ 3 时强制要求至少命中 **`min_token_hits = 2`**。该约束有效抑制单词噪声，使越界问题能干净触发零命中拒答。
5. **反向表号提权（`+140.0`）：** 查询提及 `Table 2.3.2.1` 时，自动提升通过 `clause_refs` 引用该表的正文条文，确保智能体在读取表格数据的同时掌握其适用前提（道路类型、行车道宽度、临街通道条件等）。

### 并行表格检索

`tables_fts` 独立执行 BM25 评分（`bm25(tables_fts, 0.0, 2.5, 1.0)`），综合精确表号（`+1000.0`）、前 3 条命中条文引用的 `referenced_tables`（`+60.0`）及 FTS5 `AND`/`OR` 得分，返回最多 3 张候选表概要供智能体按需调用 `get_tpdm_table`。

---

## 3. 主题感知邻接条文展开（`read_section`）

TPDM 规则往往跨 4–10 条连续编号条款（判断标准、例外条款、几何尺寸与配套标记）。`read_tpdm_section(section_id, include_neighbors=True)` 在 `4,500` 字符预算内自动合并完整上下文：

- **当存在 `topic_code`：** 按 `seq` 顺序拉取同一 `(chapter, subsection, topic_code)` 下的全部同主题条文。
- **当 `topic_code` 为空：** 拉取同一 `(chapter, subsection)` 内 `[seq - 2, seq + 4]` 邻域窗口。
- **以目标条款为中心的对称裁剪（`_trim_around`）：** 从目标条款向两侧交替扩展，绝不截断单条正文；若仍有未装入条款则标记 `truncated: true`。
- **小节/章节前缀模式：** 传入小节号（如 `2.3.2`、`6.3`）或章节号（`5`）时，按顺序组装条文直至达到 `max_chars`。
