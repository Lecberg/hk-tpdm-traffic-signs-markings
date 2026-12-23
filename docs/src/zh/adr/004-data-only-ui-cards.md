# 为什么用固定数据卡片与内嵌地图

## 面临的难题

如果让 AI 用纯文本手动抄写大表格、下载链接、坐标和标志数量，很容易出现链接失效、漏行或数字抄错。而且每次问完一个地点都要跳转到另一个地图标签页，会打断思路——尤其是想同屏对比两个区域的时候。

## 我们的选择

我们把 **AI 总结文案** 与 **精确数据展示** 彻底分开：

1. **直接由数据库生成固定卡片：** AI 只负责写简明结论。所有条文原文卡、完整数据表（如 `Table 2.3.2.1`）、官方 PDF 页码链接、标志统计数和 SVG/DXF 下载按钮，全部由后端直接从核验后的查询数据渲染，不经 AI 转抄。
2. **对话内嵌交互小地图：** 点击 **Show on map**（或地点重名时查看候选图钉），小地图直接在当前回复里展开，复用与全屏地图一致的切片与标志图标。

## 优点与取舍

- **优点：** 表格内容、PDF 链接、下载路径和统计数字与后台数据 **100%** 一致；不用来回切标签页，就能在一次对话里直观对比两个区域的地图。
- **取舍：** 前端卡片渲染代码需要与后端卡片结构保持同步（已由自动化逻辑测试和浏览器测试兜底守护）。

## 放弃的备选方案

- **只输出纯文本 Markdown：** 逼着 AI 逐字重抄大表格，既慢又费钱还容易出错，而且无法交互浏览地图。
- **每次查地点都跳转到独立地图页：** 会打断像 *“对比旺角和尖沙咀的停车标志”* 这样的连续追问体验。

??? info "技术细节：ADR-004 记录与源码范围"

    - **状态：** Accepted（`ADR-004: Deterministic Data-Only UI Cards & Embedded Inline Mini-Maps`）
    - **涉及源码：** `src/svg2dxf/server/presentation.py`、`site/assets/assistant.js`、`site/assets/inline-map.js`
    - **实现要点：** `present(tool_results)` 仅根据 `Outcome.cards` 构造 `tpdm`、`map`、`signs`、`places`、`notice` 块及 `open_map`、`show_gallery` 动作；`inline-map.js` 复用 `site/map-data/` 网格分片与 `site/map-icons/` SVG 挂载 Leaflet 小地图，契约一致性由 `tests/test_agent_workflow.py` 与 `scripts/check_agent_ui.py` 保障。
