# 对话记录保存与界面

在本地运行助手时，你的历史对话会自动保存在电脑上，刷新页面、重启 Docker 或关机重启都不会丢失——同时你的私密聊天记录与只读锁定的官方手册完全分开存放。

---

## 1. 两份相互隔离的本地文件（官方手册 vs. 个人聊天）

把「官方参考资料」和「个人聊天记录」分成两个独立文件，既安全又方便管理：

| 本地文件 | 是否只读锁定 | 保存内容 |
| --- | :---: | --- |
| **TPDM 官方手册文件** | 是（只读锁定） | *TPDM 第三卷* 条文、表格与图号索引，运行期间绝不会被修改。 |
| **本地聊天记录文件** | 否（独立本地存储卷） | 你的历史对话、回复卡片与近期追问上下文——完全私密留在本地，不进入代码仓库。 |

---

## 2. 历史对话如何加载与记住上下文

每次打开助手页面，系统会自动接回当前会话，或按你在侧边栏点选的历史条目重新载入：

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">CH</div>
<div>
<div class="hk-diagram-card__title">历史对话加载流程</div>
<div class="hk-diagram-card__sub">优先沿用内存中已打开的会话，重启后从本地磁盘恢复，否则自动开启新对话</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>你的浏览器</span>
<span><i class="hk-dot hk-dot--amber"></i>检查会话</span>
<span><i class="hk-dot hk-dot--teal"></i>本地历史文件</span>
<span><i class="hk-dot hk-dot--green"></i>就绪可用</span>
<span><i class="hk-dot hk-dot--purple"></i>新建对话</span>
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

    Req(["打开页面或发送提问"]):::req
    CacheCheck{"已在内存中<br/>打开？"}:::dec
    Touch["继续使用当前对话"]:::ok
    Hydrate[("从本地历史文件<br/>查找该对话")]:::db
    LoadMem["恢复历史消息与<br/>近期追问上下文"]:::ok
    Create["开启新对话并自动清理<br/>超过 200 条的最旧记录"]:::cold

    Req --> CacheCheck
    CacheCheck -->|是| Touch
    CacheCheck -->|否| Hydrate
    Hydrate -->|找到| LoadMem
    Hydrate -->|未找到| Create
```

</div>
</div>

### 贴心的日常细节

- **自动生成标题：** 第一条提问会自动截取成简洁的侧边栏标题，之后你随时可以手动重命名。
- **隔天也能继续追问：** 除了保存可见问答外，系统还会记住近期查过的地点、翻过的手册条文、当前地图筛选范围和最近 4 轮对话——明天重新打开旧对话，直接说 *“改成 1 公里”* 或 *“它配什么路面标记？”* 照样能接上。
- **同步地图视野：** 如果你先在交互地图上拖动了搜索圆或筛选了标志编号，再向助手提问，助手会自动采用你眼前的地图范围。
- **自动维护容量：** 最多保留 **200** 条历史会话（超出后只清理最久未用的空闲对话），并在服务重启时自动将未完成的旧确认框标记为已取消。

---

## 3. 跨页面协同的轻量化前端

前端不依赖笨重框架，用同一套轻量脚本把三个页面自然串联起来：

- **自动识别运行模式：** 页面加载时会检查本地助手服务是否开启。在公开的 GitHub Pages 网页上，助手入口会自动隐藏；直接访问 `assistant.html` 也会看到友好的本地运行指引。
- **一键跳转提问：** 在 **实测标志交互地图** 或 **标准图纸画廊** 的搜索框输入完整问句时，会自动出现 **Ask assistant →** 按钮，点一下就能带着问题新建助手对话。
- **对话内嵌小地图：** 在地点统计卡片点击 **Show on map**（或地点重名需要挑选图钉时），小地图直接在当前对话中展开，复用与独立大地图完全一致的切片和标志图标；点击任意标志还能看朝向角、下载 SVG/DXF 或跳转图纸画廊。

---

??? info "技术细节：SQLite WAL 参数、`memory_json` 结构与前端脚本机制"

    - **双库隔离（`src/svg2dxf/server/session_store.py`）：**
      - 参考手册库：`/app/data/tpdm.sqlite`（随镜像打包，`mode=ro&immutable=1`）。
      - 会话历史库：Docker 命名卷 `assistant_history` 下的 `/var/lib/svgcad/sessions.sqlite`，由 `threading.Lock` 保护（`check_same_thread=False`），开启 `PRAGMA foreign_keys = ON`、`PRAGMA busy_timeout = 5000`、`PRAGMA journal_mode = WAL` 与 `PRAGMA synchronous = NORMAL`。
      - 未设置 `SVG_CAD_SESSION_DB` 时自动回退至 `:memory:`（`persistent = False`，`/api/capabilities` 返回 `agent.survives_restart: false`）。
    - **生命周期与清理（`src/svg2dxf/server/app.py`）：**
      - 生成 24 字节 urlsafe `svgcad_session` ID；`auto_title(message, max_len=64)`；重命名走 `PATCH /api/sessions/<id>`（`1–120` 字符）。
      - `prune_oldest(max_saved=200, min_age_seconds=3600, exclude_ids=busy_ids)` 跳过正在执行的会话。
      - `public_agent_turn()` 从 `payload_json` 和 HTTP 响应中剥离内部 LangGraph `thread_id`。
      - 启动时 `SessionStore.__init__()` 自动调用 `cleanup_orphaned_waiting()` 清理因内存 `InMemorySaver` 丢失而失效的 `waiting` 轮次。
    - **服务端 `memory_json` 结构（`SearchAgent.describe()`）：**
      ```json
      {
        "places": {"p1": {"name_en": "Mong Kok", "latitude": 22.320104, "longitude": 114.171488}},
        "evidence": {"c1": {"kind": "clause", "clause_range": "2.3.2.6–2.3.2.18"}},
        "current": {"place": {"...": "..."}, "radius_km": 1.0, "code": "TS_101"},
        "turns": [{"message": "Stop signs near Mong Kok", "answer": "..."}]
      }
      ```
      保留上限：`MEMORY_PLACES=12`、`MEMORY_EVIDENCE=12`、`MEMORY_TURNS=4`，恢复时加载最多 `20` 轮可见对话。来自 `map.html` 的 `context.scope` 经 `current_search()` 覆盖旧 `memory["current"]`（坐标差 ≤ `1e-6` 度时保留原地名）。
    - **前端脚本（`site/assets/assistant.js`、`site/assets/inline-map.js`）：** 原生 JS IIFE；拉取 `runtime-config.json`（`cache: 'no-store'`），显示 `[data-assistant-nav]`，用 `looksLikeSentence()` 识别自然语言问句，用 `history.replaceState` 清理 `?ask=`，内嵌 Leaflet 小地图支持直链 `map.html?lat=...&lng=...&r=...&code=...&place=...` 与 `gallery.html?q=...`。
