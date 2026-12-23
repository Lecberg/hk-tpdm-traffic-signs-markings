# 香港交通标志与道路标记助手 — 使用与说明文档

欢迎阅读 **香港交通标志与道路标记助手（Hong Kong Traffic Signs & Road Markings Assistant）** 说明文档。这是一个有据可查的双语 AI 助手（界面支持 `English` 与 `繁體中文`），专为香港道路设计参考与标志查询而打造。

它将三类官方资料整合到同一个工作台：香港运输署《运输策划及设计手册》第三卷（*TPDM Volume 3*，2026 年 8 月版）、**157,372** 条全港实测交通标志记录，以及 **1,327** 份可直接用于 AutoCAD 的 SVG 和 DXF 标准图纸。

<div class="hk-metrics-grid">
  <div class="hk-metric-card">
    <div class="hk-metric-value">1,690 / 76</div>
    <div class="hk-metric-label">可检索的 TPDM 第三卷条文与表格（2026 年 8 月版）</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">98.9% / 100%</div>
    <div class="hk-metric-label">助手找全关键条文与表格的比例（68 题评测）</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">100% / 0.0%</div>
    <div class="hk-metric-label">超纲问题正确拒答率与事实矛盾率</div>
  </div>
  <div class="hk-metric-card">
    <div class="hk-metric-value">157,372 · 1,327</div>
    <div class="hk-metric-label">香港实测交通标志记录与可下载 SVG/DXF 标准图纸</div>
  </div>
</div>

---

## 文档阅读导航

本站按照「从日常使用到开发细节」的顺序编排。每一页都用通俗语言说明核心内容，并将代码路径、数据结构和底层参数收纳在可折叠的 **技术细节** 区块中，方便不同背景的访客按需查阅。

下图展示了文档的整体结构，从快速上手延伸到工作原理、准确度测试、配套工具、开发者参考与关键设计选择。

![文档阅读导航图：从快速上手延伸至助手工作原理、准确度与测试、配套工具、开发者参考与关键设计选择](../assets/images/docs-architecture-zh.svg#only-light)
![文档阅读导航图：从快速上手延伸至助手工作原理、准确度与测试、配套工具、开发者参考与关键设计选择](../assets/images/docs-architecture-zh-dark.svg#only-dark)

### 推荐阅读路径

| 你的需求 | 建议阅读顺序 |
| --- | --- |
| **首次访问 / 交通与土木从业者** | [助手使用指南](getting-started/assistant-guide.md) → [实测标志交互地图](modules/interactive-map.md) → [标准图纸画廊](modules/drawing-gallery.md) → [准确度评测结果](evaluation/rag-benchmark.md) |
| **想在自己电脑上运行** | [本地安装与启动](getting-started/quickstart.md) → [助手使用指南](getting-started/assistant-guide.md) → [配置与环境变量](reference/configuration.md) |
| **好奇 AI 如何保证不胡说** | [系统整体结构](assistant/architecture.md) → [AI 如何思考与核查答案](assistant/agent-loop.md) → [TPDM 手册检索原理](assistant/tpdm-rag.md) → [准确性与安全把关](assistant/guardrails.md) → [设计选择总览](adr/index.md) |
| **开发者与数据维护者** | [接口说明（API）](reference/api.md) → [助手内置查询工具](reference/tools.md) → [数据文件与存储格式](reference/data-schemas.md) → [数据更新与维护指南](modules/data-pipelines.md) → [自动化质量检查](evaluation/testing-and-ci.md) |

---

## 核心功能一览

| 模块 | 能帮你做什么 |
| --- | --- |
| **AI 分步问答工作流** | 按固定步数上限分步查询官方资料并组织回答；遇到重名地点或多项图纸候选时，会先暂停请你确认。 |
| **本地 TPDM 手册检索** | 在本地直接搜索 *TPDM 第三卷* 全部 764 页内容，支持条文编号、表格、标志代码（`TS`/`RM`）及 50 余条香港常用粤语道路术语。 |
| **地图查找与图纸目录** | 查找香港地名、统计 `0.01–5 公里` 内的实测路边标志数量，并检索 1,327 份标准图纸的 SVG/DXF 下载文件。 |
| **自动核查与固定数据卡片** | 回复发出前自动核对所有引用的条文与数字；表格、统计数、PDF 页码链接和内嵌小地图均直接由数据库生成，不由 AI 手写拼凑。 |
| **本地对话记录保存** | 将聊天记录私密保存在你自己的电脑上，重启后仍可搜索、重命名并接着昨天的上下文继续追问。 |
| **准确度评测体系** | 通过 68 道中英双语评测题，分别检验手册解析、关键词搜索、完整助手与最终答案的准确度和诚实度。 |
| **独立配套工具** | 附带无需安装的公开版 [实测标志交互地图](modules/interactive-map.md)、[标准图纸画廊](modules/drawing-gallery.md) 及离线 [SVG 转 DXF 转换工具](modules/svg2dxf-converter.md)。 |

??? info "技术细节：各子系统技术栈与源码路径"

    | 子系统 | 底层实现 | 关键源码路径 |
    | --- | --- | --- |
    | **有界工具调用智能体** | LangGraph `StateGraph`（`model ⇄ tools ⇄ choose → verify → finish`）、预算控制、HITL 人机中断与 DeepSeek 高推理模式 | `src/svg2dxf/server/search_agent.py`、`agent.py`、`tools.py` |
    | **TPDM 第三卷混合 RAG** | 离线 PyMuPDF 结构化解析 + 运行时不可变只读 SQLite FTS5 混合检索与 50+ 粤语词表 | `scripts/build_tpdm_index.py`、`src/svg2dxf/server/tpdm.py`、`data/tpdm.sqlite` |
    | **空间检索与图纸目录** | HK1980→WGS84 地名解析（本地 + 地政总署 API）、自适应网格 Haversine 半径统计、经人工审核的双语图纸目录 | `src/svg2dxf/server/{places,geo,catalog}.py` |
    | **确定性校验与数据驱动 UI** | 不透明句柄（`p1`/`c1`/`t1`）、数值与引用核查、最多 1 次有界自修复、确定性卡片与内嵌 Leaflet 小地图 | `src/svg2dxf/server/presentation.py`、`site/assets/{assistant,inline-map}.js` |
    | **持久化会话存储** | 挂载于 Docker 命名卷（`assistant_history`）的独立 SQLite WAL 会话库与智能体记忆恢复 | `src/svg2dxf/server/session_store.py`、`src/svg2dxf/server/app.py` |
    | **四层评测与校准框架** | 离线解析审计、纯检索 IR 指标、多轮智能体召回、TREC/CRAG LLM 评审与人工校准表 | `scripts/run_tpdm_benchmark.py`、`scripts/tpdm_bench/*`、`data/tpdm-benchmark-v2.json` |
    | **配套工具与 CAD 转换器** | 静态图纸画廊、实测标志交互地图与 `svg2dxf`（Shapely / ezdxf）几何重构管线 | `site/{gallery,map}.html`、`src/svg2dxf/{cli,parser,geometry,dxf_writer,webapp}.py` |

!!! note "法规与工程免责声明"
    索引条文与表格均源自香港运输署《运输策划及设计手册》第三卷（2026 年 8 月版），标志点位源自「数码化交通辅助设施图纸」开放数据。仅供工程参考与绘图辅助——正式工程呈交前请务必核对官方 PDF 原文与香港现行法例。
