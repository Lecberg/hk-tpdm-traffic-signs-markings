# 架构决策记录（ADR）

本目录采用轻量级 **MADR** 格式（背景 → 决策 → 影响与权衡 → 被否决方案）记录 **香港交通标志与道路标记助手** 的关键工程决策。

| 编号 | 决策主题 | 状态 | 核心模块 |
| --- | --- | :---: | --- |
| [ADR-001](001-sqlite-fts5-rag.md) | 零依赖只读 SQLite FTS5 混合 RAG | 已采纳 | `tpdm.py`、`build_tpdm_index.py` |
| [ADR-002](002-langgraph-opaque-handles.md) | 有界 LangGraph 状态机、不透明句柄与确定性校验门 | 已采纳 | `search_agent.py`、`tools.py` |
| [ADR-003](003-dual-edition-storage.md) | 双版本产品/文档站点与只读/可写双 SQLite 存储分离 | 已采纳 | `compose.yaml`、`session_store.py`、`pages.yml` |
| [ADR-004](004-data-only-ui-cards.md) | 确定性数据驱动 UI 卡片与内嵌 Leaflet 小地图 | 已采纳 | `presentation.py`、`assistant.js`、`inline-map.js` |
| [ADR-005](005-four-layer-benchmark.md) | 解耦式四层 RAG 评测体系与人工裁判校准 | 已采纳 | `run_tpdm_benchmark.py`、`scripts/tpdm_bench/*` |
