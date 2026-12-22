# 系统总体架构

本页采用 **arc42** 架构框架与 **C4 模型**（系统上下文、容器拓扑、组件拆解）描述整体系统设计，重点阐明双版本边界、只读加固容器栈与三大本地数据平面。

---

## 1. 质量目标与核心约束

| 优先级 | 质量目标 | 工程实现手段 |
| --- | --- | --- |
| **P1** | **零幻觉事实接地** | 不透明会话句柄（`p1`/`c1`/`t1`）、确定性 `_verify()` 数值与引用校验门、最多 1 次有界修复，以及纯工具数据构造 UI 卡片（`presentation.py`）。 |
| **P2** | **零额外基础设施依赖** | 无需外部向量数据库、Redis 或运行时 Embedding 服务；全部知识封装为静态 JSON 分片与 `3.8 MB` 只读 SQLite FTS5 文件。 |
| **P3** | **本机安全与隔离边界** | 双容器均启用 `read_only: true`、非 root（`uid 10001`）、内存与进程上限、仅限 `localhost` 主机头校验、同源 `Origin` 校验及 `HttpOnly; SameSite=Strict` Cookie。 |
| **P4** | **公网与本地双版本统一** | GitHub Pages 托管产品主页、双语技术文档与静态配套工具（`api_enabled: false`）；Docker 版在同一套前端代码上无缝激活完整 AI 助手。 |

---

## 2. C4 第一层 — 系统上下文（System Context）

```mermaid
flowchart LR
    Engineer["交通工程师 / 技术评审\n（浏览器）"]

    subgraph System["香港交通标志与道路标记系统"]
        StaticSite["GitHub Pages 静态版\n产品主页 + 双语技术文档\n+ 配套静态预览工具"]
        DockerStack["本地 Docker 完整版\n（127.0.0.1:8517）\n智能助手 + RAG + 历史持久化"]
        CLI["svg2dxf 命令行与本地 Web 工具\n（离线 Python 包）"]
    end

    LLM["云端 / 自定义大模型 API\n（DeepSeek / OpenAI / Vercel / Custom）"]
    Lands["香港地政总署 API\nlocationSearch + 地图底图瓦片"]
    TD["香港运输署\nTPDM 第三卷 PDF + DTAD 开放数据"]

    Engineer --> StaticSite
    Engineer --> DockerStack
    Engineer --> CLI
    DockerStack -->|"对话补全与工具调用"| LLM
    DockerStack -->|"兜底地名地理编码 (EPSG:2326)"| Lands
    Engineer -.->|"Leaflet 底图瓦片与 PDF 锚点"| Lands
    Engineer -.->|"官方 PDF 页码跳转"| TD
```

---

## 3. C4 第二层 — 容器与部署拓扑（Docker 完整版）

在 `compose.yaml` 中，只有 `web` 容器绑定到宿主机回环地址 `127.0.0.1:8517`。`backend` 容器仅暴露在内部 Docker 桥接网络上，且是唯一读取 `.env` 模型密钥的进程。

```mermaid
flowchart TB
    Browser["浏览器 (localhost:8517)"]

    subgraph Docker["Docker Compose 内部网络"]
        subgraph Web["web 容器 (nginx-unprivileged:1.27.5-alpine)\nread_only: true · tmpfs /tmp 16m"]
            Static["静态 HTML/CSS/JS\nindex.html, assistant.html, gallery.html, map.html"]
            DocsBundle["预编译 MkDocs 文档包\n/docs/ (EN) & /docs/zh/ (简体中文)"]
            RuntimeCfg["docker/runtime-config.json\n{api_enabled: true, api_version: 1}"]
            Proxy["Nginx 反向代理\n/api/* -> backend:8000 (105s 超时)"]
        end

        subgraph Backend["backend 容器 (python:3.12.8-slim · uid 10001)\nread_only: true · mem_limit: 1g · pids_limit: 64"]
            Gunicorn["Gunicorn (1 worker, 4 threads, 100s timeout)"]
            FlaskApp["Flask API (src/svg2dxf/server/app.py)"]
            Agent["LangGraph SearchAgent (search_agent.py)"]
            Planes["三大本地数据平面\ntpdm.sqlite (只读) · map-data/ · index.json"]
        end

        Vol[("Docker 命名卷\nassistant_history\n/var/lib/svgcad/sessions.sqlite (WAL)")]
    end

    Browser -->|"GET /, /assistant.html, /docs/*"| Static
    Browser -->|"GET /docs/*"| DocsBundle
    Browser -->|"GET /runtime-config.json"| RuntimeCfg
    Browser -->|"/api/*"| Proxy
    Proxy --> Gunicorn --> FlaskApp --> Agent --> Planes
    FlaskApp <--> Vol
```

!!! warning "为何 Gunicorn 采用单 Worker 多线程配置"
    `docker/backend.Dockerfile` 有意采用 `--workers 1 --threads 4`。LangGraph 的 `InMemorySaver` 将进行中的人机协同（HITL）中断检查点保存在进程内存中，而 `SessionStore` 将已完成或取消的对话持久化到 SQLite WAL。单 Worker 多线程确保 `POST /api/agent/resume` 总能命中持有挂起检查点的同一进程，从而免去引入 Redis 的运维成本。

---

## 4. C4 第三层 — 后端组件拆解

```mermaid
flowchart TB
    App["app.py\nHTTP 路由、安全网关、会话锁、限流、幂等缓存"]

    App --> SA["search_agent.py\nLangGraph StateGraph\nmodel / tools / choose / verify / finish"]
    App --> SS["session_store.py\nSQLite WAL 持久化与孤儿挂起清理"]
    App --> Pres["presentation.py\n确定性 UI 卡片与页面动作构建"]

    SA --> Prov["agent.py\nChatCompletionsProvider\n(DeepSeek / OpenAI / Vercel / Custom)\n与双语 _summary() 兜底摘要"]
    SA --> TB["tools.py\n8 工具注册表\n严格参数校验与不透明句柄"]

    TB --> TPDM["tpdm.py\nTpdmIndex (只读 SQLite FTS5)\n+ 香港粤语词表"]
    TB --> Places["places.py\nPlaceLookup\n(本地地名库 + 地政总署 EPSG:2326)"]
    TB --> Geo["geo.py\nMapData\n(自适应网格 Haversine 引擎)"]
    TB --> Cat["catalog.py\nCatalog\n(1,327 图纸 + 100 已审双语名称)"]
```

---

## 5. 双版本特性门控机制

GitHub Pages 与 Docker `web` 容器运行完全相同的 `site/` 前端代码，仅通过 `runtime-config.json` 切换运行模式：

| 部署环境 | `runtime-config.json` 来源 | 配置值 | 前端表现 |
| --- | --- | --- | --- |
| **GitHub Pages** | `site/runtime-config.json` | `{"api_enabled":false,"api_version":1}` | 隐藏助手导航入口；直接访问 `assistant.html` 展示 Docker 本地版引导；产品主页突出文档与 Docker 部署指引。 |
| **本地 Docker** | `docker/runtime-config.json`（构建时覆盖） | `{"api_enabled":true,"api_version":1}` | `landing.js` 与 `assistant.js` 显示 `[data-assistant-nav]`；`assistant.html` 加载 `/api/capabilities` 与历史侧边栏；地图与画廊激活问句跳转。 |
| **本地 Python 开发** | `scripts/run_agent_prototype.py` 动态路由 | `{"api_enabled":true,"api_version":1}` | 与 Docker 完整版行为一致（默认端口 `8518`）。 |

---

## 6. 横切安全边界

所有后端请求均需通过 `src/svg2dxf/server/app.py` 与 `docker/nginx.conf` 的多层防护：

1. **主机名白名单（`before_request`）：** 拒绝 `localhost` 与 `127.0.0.1` 之外的任何 `Host` 请求头（`403 invalid_host`），防止针对本地服务的 DNS 重绑定攻击。
2. **同源 `Origin` 校验：** 对 `POST`、`PUT`、`PATCH`、`DELETE` 请求，只要携带 `Origin` 请求头，其 `netloc` 必须与 `request.host` 严格一致（`403 invalid_origin`）。
3. **加固会话 Cookie（`after_request`）：** `svgcad_session` 设置 `HttpOnly`、`SameSite=Strict`、`path=/api`、`max_age=3600`，同时附带 `Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff`。
4. **请求体积、并发与限流保护：** API 层限制请求体 `MAX_CONTENT_LENGTH = 64 KB`（Nginx 限制 `21m`）；全局模型并发信号量 `BoundedSemaphore(2)`；单会话互斥锁（`429 turn_in_progress`）；限流 `5 次/分钟/会话` 与 `60 次/小时/全局`；64 条 UUID `request_id` 幂等快照缓存防止网络重试导致重复计费。
5. **容器只读加固：** `web` 与 `backend` 均采用只读根文件系统（`read_only: true`），Nginx 临时目录启用 `noexec,nosuid`，后端设置 `pids_limit: 64`、`mem_limit: 1g` 与非特权用户 `uid 10001`。
