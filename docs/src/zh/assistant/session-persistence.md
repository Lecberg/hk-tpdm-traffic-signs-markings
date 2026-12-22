# 会话持久化与前端交互

助手提供全屏多会话对话工作台（`site/assistant.html`），所有对话历史与智能体上下文均可跨越页面刷新、容器重建与宿主机重启持续保留，同时保证只读规范库的完全不可变性。

---

## 1. 双库分离与 SQLite WAL 设计（`src/svg2dxf/server/session_store.py`）

用户会话数据与官方参考规范库在物理存储层面严格隔离：

| 数据库 | Docker 容器内路径 | 挂载与访问模式 | 用途 |
| --- | --- | --- | --- |
| **参考规范库** | `/app/data/tpdm.sqlite` | 打包进只读镜像，`mode=ro&immutable=1` | 静态 TPDM 第三卷条文、表格、图号与 FTS5 索引 |
| **会话历史库** | `/var/lib/svgcad/sessions.sqlite` | 命名卷 `assistant_history`，可写 `WAL` 模式 | 保存多会话记录、完整轮次 JSON 及服务端 `agent_memory` |

### SQLite 参数与并发策略

- 仅使用 Python 标准库 `sqlite3` 并通过 `threading.Lock` 串行化写访问（`check_same_thread=False`）。
- 启动时配置 `PRAGMA foreign_keys = ON`、`PRAGMA busy_timeout = 5000`；文件型数据库额外启用 `PRAGMA journal_mode = WAL` 与 `PRAGMA synchronous = NORMAL`。
- 未设置 `SVG_CAD_SESSION_DB`（如单元测试或临时开发模式）时优雅退化为 `:memory:`（`persistent = False`），并通过 `/api/capabilities` 汇报 `agent.survives_restart: false`。

### 会话生命周期与懒加载恢复（`app.py`）

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">SL</div>
<div>
<div class="hk-diagram-card__title">会话生命周期与懒加载恢复（app.py）</div>
<div class="hk-diagram-card__sub">热内存命中、SQLite WAL 懒加载恢复与冷启动新建及淘汰路径</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>请求入口</span>
<span><i class="hk-dot hk-dot--amber"></i>缓存判断</span>
<span><i class="hk-dot hk-dot--teal"></i>SQLite 恢复</span>
<span><i class="hk-dot hk-dot--green"></i>活跃会话</span>
<span><i class="hk-dot hk-dot--purple"></i>新建与淘汰</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
flowchart TD
    classDef req fill:#2563eb24,stroke:#3b82f6,stroke-width:2px,font-weight:bold
    classDef dec fill:#d9770626,stroke:#f59e0b,stroke-width:2px,font-weight:bold
    classDef db fill:#0e8a7d26,stroke:#14b8a6,stroke-width:2px
    classDef ok fill:#16a34a26,stroke:#22c55e,stroke-width:2px,font-weight:bold
    classDef cold fill:#7c3aed26,stroke:#8b5cf6,stroke-width:2px

    Req(["浏览器请求<br/>Cookie: svgcad_session"]):::req
    CacheCheck{"内存 sessions 字典<br/>是否存在?"}:::dec
    Touch["热命中：刷新 seen 活跃时间戳"]:::ok
    Hydrate[("SessionStore.get_session<br/>(sid, max_turns=20)")]:::db
    LoadMem["将 turns 与 agent_memory<br/>懒加载恢复至内存会话表"]:::ok
    Create["生成 24 字节 urlsafe 新 sid<br/>+ prune_oldest(max_saved=200, ttl=3600)"]:::cold

    Req --> CacheCheck
    CacheCheck -->|是| Touch
    CacheCheck -->|否| Hydrate
    Hydrate -->|命中| LoadMem
    Hydrate -->|未命中| Create
```

</div>
</div>

- **自动命名与重命名：** 首条用户消息通过 `auto_title(message, max_len=64)` 生成标题；用户可随时通过 `PATCH /api/sessions/<id>` 内联重命名（`1–120` 字符）。
- **安全淘汰策略：** `prune_oldest(max_saved=200, min_age_seconds=3600, exclude_ids=busy_ids)` 仅当总数超过 200 时淘汰最旧的非活跃会话，且永不驱逐正持有会话锁的活跃请求。
- **脱敏存储：** 内部 LangGraph 线程 ID（`thread_id`）在写入 `payload_json` 与返回 HTTP 响应前均由 `public_agent_turn()` 剔除。
- **孤儿挂起轮次自愈：** 由于 LangGraph `InMemorySaver` 仅存于进程内存，`SessionStore.__init__()` 在每次后端启动时自动调用 `cleanup_orphaned_waiting()`，将重启前残留的 `status='waiting'` 轮次转为 `cancelled` 并附带中英文超时提示。

---

## 2. 智能体记忆恢复与地图范围同步

每个会话在 `sessions.memory_json` 中持久化一份紧凑上下文：

```json
{
  "places": {"p1": {"name_en": "Mong Kok", "latitude": 22.320104, "longitude": 114.171488, "...": "..."}},
  "evidence": {"c1": {"kind": "clause", "clause_range": "2.3.2.6–2.3.2.18", "...": "..."}},
  "current": {"place": {"...": "..."}, "radius_km": 1.0, "code": "TS_101"},
  "turns": [{"message": "Stop signs near Mong Kok", "answer": "..."}]
}
```

- **滑动窗口上限：** `SearchAgent.describe()` 最多保留最近 `12` 个地点句柄、`12` 个规范证据句柄与最近 `4` 轮问答（`MEMORY_PLACES`、`MEMORY_EVIDENCE`、`MEMORY_TURNS`），使次日重新打开历史会话依然可以直接追问（如 *“Make it 1 km”*）。
- **前端手动地图范围优先（`current_search()`）：** 当请求附带来自地图页的 `context.scope`（用户手动拖曳半径圈或切换筛选标签）时，`current_search()` 会以页面当前范围覆盖旧的 `memory["current"]`，并在圆心坐标误差 ≤ `1e-6` 度时沿用原已确认地名。

---

## 3. 前端工作台架构（`site/assets/assistant.js` 与 `inline-map.js`）

前端完全基于原生 JavaScript（IIFE 模块）与共享 CSS 变量构建，无任何前端打包工具链依赖：

### 能力探测与多页协同

`assistant.js` 同时服务于 `assistant.html`、`map.html` 与 `gallery.html`：

1. 拉取 `runtime-config.json`（`cache: 'no-store'`）；若 `api_enabled !== true`，在 `assistant.html` 展示 Docker 本地版引导页并停止初始化。
2. 揭示 `[data-assistant-nav]` 导航入口并拉取 `GET /api/capabilities`。
3. 在 `gallery.html` 与 `map.html` 监听搜索框输入，通过 `looksLikeSentence()` 识别自然语言问句（≥ 3 个词或包含 `near`、`tpdm`、`visibility`、`附近`、`條文`、`標記` 等关键词），弹出 **Ask assistant →** 跳转至 `assistant.html?ask=...`。
4. 在 `assistant.html` 初始化可折叠历史侧边栏（`GET /api/sessions`），若 URL 携带 `?ask=` 则自动发起新对话并立即通过 `history.replaceState` 清理查询参数，防止刷新重复发送。

### 可复用内嵌 Leaflet 小地图（`site/assets/inline-map.js`）

`inline-map.js` 直接在聊天轮次卡片内挂载独立的 Leaflet 地图实例，服务两类场景：

- **空间统计卡片（`type: "map"`）：** 复用与 `map.html` 完全一致的 `site/map-data/` 自适应分片与 `site/map-icons/` 标志牌 SVG，支持聚合簇 → 圆点 → 旋转 SVG 标志牌三级缩放、**Re-center**、**Expand / Compact** 以及 **Open in Map tab ↗**（传递 `lat`、`lng`、`r`、`code`、`place` 参数）。
- **地点歧义澄清（`pending.kind === "place"`）：** 与候选按钮同步渲染带编号大头针的小地图，便于直观定位选择。
- **标志弹窗联动：** 点击小地图中的任一标志牌，可查看编码、朝向角箭头、直接下载 **SVG / DXF** 或跳转 `gallery.html?q=<code>`。
