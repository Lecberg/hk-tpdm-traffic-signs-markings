# ADR-004：确定性数据驱动 UI 卡片与内嵌 Leaflet 小地图

- **状态：** 已采纳
- **涉及模块：** `src/svg2dxf/server/presentation.py`、`site/assets/assistant.js`、`site/assets/inline-map.js`

## 背景

在工程问答助手中，如果要求大模型用 Markdown 手写大型参数表、下载链接、坐标明细或区域统计，极易出现链接损坏、漏行错列或数值抄录误差；同时若每次查完位置都要跳转独立地图页，也会打断多轮追问与跨区对比体验。

## 决策

彻底分离 **自然语言结论摘要** 与 **结构化事实呈现**：

1. **确定性呈现层（`presentation.py`）：** 所有结构化前端区块（`tpdm` 条文/表格卡片、`map` 统计汇总、`signs` 下载卡片、`places` 列表、`notice` 提示）及页面动作（`open_map`、`show_gallery`）均**仅由经核验的工具输出（`Outcome.cards`）构造**，绝不从模型 Markdown 中正则抽取。
2. **对话内嵌 Leaflet 小地图（`inline-map.js`）：** 直接在回复卡片内渲染交互式小地图（支持空间查询的 **Show on map** 展开及 HITL 地点歧义编号标记），复用与 `map.html` 相同的自适应网格数据与 SVG 标志牌。

## 影响与权衡

- **收益：** 表格（如 `Table 2.3.2.1`）、官方 PDF `#page=N` 链接、SVG/DXF 下载地址与实测统计值与后端数据 100% 一致；用户可在同一对话线程中直观对比多个地点而不丢失上下文。
- **代价：** 前端渲染脚本（`assistant.js`、`inline-map.js`）需与 `presentation.py` 区块契约保持同步（由 `tests/test_agent_workflow.py` 与 `scripts/check_agent_ui.py` 自动化守护）。

## 被否决方案

- **纯 Markdown 文本回复：** 迫使模型逐行抄录大表，既拉高 Token 延迟与出错率，也缺乏交互式空间探索能力。
- **每次空间查询强制跳转 `map.html`：** 破坏多地点对比与连续追问（如 *“Compare Mong Kok and Tsim Sha Tsui”*）的对话连贯性。
