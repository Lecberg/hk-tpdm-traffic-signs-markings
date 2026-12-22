# 香港交通标志与道路标记助手 — 技术文档

欢迎阅读 **香港交通标志与道路标记助手（Hong Kong Traffic Signs & Road Markings Assistant）** 的工程与架构文档。本系统是一个面向香港交通工程场景的可验证双语 AI 助手（运行时界面支持 `English` / `繁體中文`），深度整合了香港运输署《运输策划及设计手册》第三卷（*TPDM Volume 3*, 2026 年 8 月版）、约 `157,372` 条实测交通标志记录及 `1,327` 份可直接用于 AutoCAD 的 SVG/DXF 标准图纸。

<div class="hk-metrics-grid">
  <div class="hk-metric-card">
    <div class="hk-metric-value">1,690 / 76</div>
    <div class="hk-metric-label">已索引 TPDM 第三卷条文与结构化表格（3.8 MB 只读 SQLite）</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">98.9% / 100%</div>
    <div class="hk-metric-label">第三层智能体条文召回率与表格召回率（68 用例基准 v2.0）</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">100% / 0.0%</div>
    <div class="hk-metric-label">越界拒答准确率与核心事实矛盾率</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">157,372 · 1,327</div>
    <div class="hk-metric-label">香港实测交通标志点位与可下载 SVG/DXF 标准图纸</div>
  </div>
</div>

---

## 文档体系与组织原则

本站融合了 **Diátaxis**（按读者意图分层）、**arc42 + C4 模型**（系统架构多视图）、**MADR**（架构决策记录）以及 **LLM 智能体与 RAG 工程规范**，其中约 **70% 篇幅聚焦于核心 AI 助手**，约 **30% 覆盖配套静态工具、CAD 转换与数据构建流水线**。

![文档体系与阅读路径分支树图：从概览与快速部署分叉进入助手核心架构、评测与 CI、参考手册、架构决策记录及配套模块](../assets/images/docs-architecture-zh.svg#only-light)
![文档体系与阅读路径分支树图：从概览与快速部署分叉进入助手核心架构、评测与 CI、参考手册、架构决策记录及配套模块](../assets/images/docs-architecture-zh-dark.svg#only-dark)

### 推荐阅读路径

| 读者角色 | 建议阅读顺序 |
| --- | --- |
| **技术评审 / 架构与作品集审阅者** | [系统总体架构](assistant/architecture.md) → [LangGraph 智能体循环](assistant/agent-loop.md) → [TPDM 第三卷 RAG 引擎](assistant/tpdm-rag.md) → [护栏与确定性校验](assistant/guardrails.md) → [四层 RAG 评测体系与结果](evaluation/rag-benchmark.md) → [架构决策记录](adr/index.md) |
| **后端与 AI 贡献者** | [快速部署](getting-started/quickstart.md) → [智能体工具契约](reference/tools.md) → [HTTP API 接口参考](reference/api.md) → [数据与存储结构](reference/data-schemas.md) → [自动化测试与 CI](evaluation/testing-and-ci.md) |
| **数据与 CAD 维护者** | [数据构建与维护流水线](modules/data-pipelines.md) → [svg2dxf CAD 转换引擎](modules/svg2dxf-converter.md) → [实测标志交互地图](modules/interactive-map.md) → [标准图纸画廊](modules/drawing-gallery.md) |

---

## 核心子系统一览

| 子系统 | 核心职责 | 关键源码路径 |
| --- | --- | --- |
| **有界工具调用智能体** | LangGraph `StateGraph`（`model ⇄ tools ⇄ choose → verify → finish`）、预算控制、人机协同中断与 DeepSeek 高推理模式 | `src/svg2dxf/server/search_agent.py`、`agent.py`、`tools.py` |
| **TPDM 第三卷混合 RAG** | 离线 PyMuPDF 结构化解析 + 运行时不可变只读 SQLite FTS5 混合检索与 50+ 粤语词表 | `scripts/build_tpdm_index.py`、`src/svg2dxf/server/tpdm.py`、`data/tpdm.sqlite` |
| **空间检索与图纸目录** | HK1980→WGS84 地名解析（本地 + 地政总署 API）、自适应网格 Haversine 半径统计、经人工审核的双语图纸目录 | `src/svg2dxf/server/{places,geo,catalog}.py` |
| **确定性校验与数据驱动 UI** | 不透明句柄（`p1`/`c1`/`t1`）、数值与引用核查、最多 1 次有界自修复、确定性卡片与内嵌 Leaflet 小地图 | `src/svg2dxf/server/presentation.py`、`site/assets/{assistant,inline-map}.js` |
| **持久化会话存储** | 挂载于 Docker 命名卷（`assistant_history`）的独立 SQLite WAL 会话库与智能体记忆恢复 | `src/svg2dxf/server/session_store.py`、`src/svg2dxf/server/app.py` |
| **四层评测与校准框架** | 离线解析审计、纯检索 IR 指标、多轮智能体召回、TREC/CRAG LLM 评审与人工校准表 | `scripts/run_tpdm_benchmark.py`、`scripts/tpdm_bench/*`、`data/tpdm-benchmark-v2.json` |
| **配套工具与 CAD 转换器** | 静态图纸画廊、实测标志交互地图与 `svg2dxf`（Shapely / ezdxf）几何重构管线 | `site/{gallery,map}.html`、`src/svg2dxf/{cli,parser,geometry,dxf_writer,webapp}.py` |

!!! note "法规与工程免责声明"
    索引条文与表格均源自香港运输署《运输策划及设计手册》第三卷（2026 年 8 月版）及「数码化交通辅助设施图纸」开放数据。仅供技术参考与绘图辅助——正式工程呈交前请务必核对官方 PDF 原文与香港现行法例。
