# ADR-001：零依赖只读 SQLite FTS5 混合 RAG

- **状态：** 已采纳
- **涉及模块：** `scripts/build_tpdm_index.py`、`src/svg2dxf/server/tpdm.py`、`data/tpdm.sqlite`

## 背景

助手需要针对 764 页的香港运输署《运输策划及设计手册》第三卷（*TPDM Volume 3*, 2026 年 8 月版）回答高精度交通工程规范问题——涵盖精确条文号（`2.3.2.6`）、图纸编号（`TS_101`、`RM_1013`）、法定图号区分（`TC` 与 `TS`）、无框多行视距/尺寸表格（`Table 2.3.2.1`）以及香港粤语工程习惯用语（`雙白線`、`黃格路口`、`讓路牌`）。

与此同时，本地 Docker 后端运行在严格资源限制下（`mem_limit: 1g`、`read_only: true`），必须做到单条 `docker compose up` 开箱即用，而无需下载数 GB 向量模型权重或维护额外向量数据库容器。

## 决策

构建一套 **两阶段、零外部依赖的 SQLite FTS5 混合检索器**：

1. **离线 PyMuPDF 结构化构建：** 一次性解析官方 PDF 为紧凑的关系型 + FTS5 SQLite 文件（`data/tpdm.sqlite`，`3.8 MB`），完整保留条文编号层级、主控 `topic_code`、无框多行表格归一化结果、图号页码、`TS`/`RM` 与 `TC` 隔离以及交叉引用图（`clause_refs`）。
2. **只读运行时检索引擎：** 仅依赖 Python 标准库 `sqlite3` 并通过 `?mode=ro&immutable=1` 打开索引，融合精确条文/表号/编码提权、50+ 词条 `CANTONESE_GLOSSARY`、列加权 FTS5 BM25（`AND` 优先 + 要求 `min_token_hits=2` 的选择性 `OR`）、反向 `clause_refs` 提权与主题邻接展开（`read_tpdm_section`）。

## 影响与权衡

- **收益：** 运行时零 Embedding 费用与延迟、零额外 pip/Docker 服务、对编码/条文/表格具备精确匹配优势；叠加智能体多步查询改写后，在 68 用例 v2.0 评测中取得 **98.9%** 第三层条文召回与 **100.0%** 表格召回。
- **代价：** 纯单轮检索对未收录粤语口语或陌生同义词的召回依赖维护良好的 `CANTONESE_GLOSSARY` 以及智能体二次英文改写（第二层原始 R@5 为 `77.0%`，经智能体第三层跃升至 `98.9%`）。
- **运维说明：** 官方手册改版时需离线重跑 `scripts/build_tpdm_index.py` 并提交更新后的 `3.8 MB` SQLite 文件。

## 被否决方案

- **外部向量库（Qdrant / Milvus / pgvector）+ 云端 Embedding：** 增加容器内存开销与外部 API 依赖，且对字母数字编码（`TS_102` vs `TS_103`）和结构化多行表格精确匹配表现逊于结构化关系 + BM25。
- **固定 Token 滑窗切片：** 极易在条件/例外条款中间截断语境，并破坏无框多行 PDF 表格结构。
