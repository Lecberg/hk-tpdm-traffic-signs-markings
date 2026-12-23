# 系统整体结构

本页说明 **香港交通标志与道路标记助手** 各个部分如何协同工作——从任何人都能直接访问的公开网页，到在你自己电脑上私密运行的本地 AI 助手。

---

## 1. 四项核心设计原则

| 优先级 | 目标 | 实现方式 |
| --- | --- | --- |
| **1** | **杜绝凭空编造** | AI 只使用简短引用编号，绝不凭记忆手写坐标或页码；回复发出前经过自动核查，所有表格和地图卡片都直接来自核验过的本地数据。 |
| **2** | **开箱即用、轻量运行** | 不需要额外搭建云端数据库或庞大的向量搜索服务器。整本 *TPDM 第三卷* 索引仅 `3.8 MB`，全部资料随项目自带。 |
| **3** | **私密且仅限本机** | 本地 Docker 运行时只接受来自你本机的访问，程序目录设为只读锁定，API 密钥和聊天记录都安全留在本地。 |
| **4** | **网页版与本地版同源** | 公开网页版（介绍页、文档、交互地图和图纸画廊）与本地版共用同一套前端界面，在本地启动后自动解锁 AI 助手标签页。 |

---

## 2. 全局概览

下图展示了访客与系统三种运行形态（公开网页版、本地 Docker 完整版、独立 CAD 转换工具）之间的交互，以及系统会连接哪些外部服务（你配置的 AI 模型接口与香港政府地名/底图服务）。

![系统全局概览图：展示浏览器交互、三种运行形态以及外部 AI 与香港政府数据服务](../../assets/images/c4-system-context-zh.svg#only-light)
![系统全局概览图：展示浏览器交互、三种运行形态以及外部 AI 与香港政府数据服务](../../assets/images/c4-system-context-zh-dark.svg#only-dark)

---

## 3. 本地 Docker 版如何运行

用 Docker 启动后，你电脑上会运行两个相互隔离的轻量服务：

- **网页服务（`web`）：** 唯一向本机浏览器开放的入口（`127.0.0.1:8517`），负责提供网页、文档、图纸与地图切片，并将助手请求转发给内部服务。
- **助手服务（`backend`）：** 隐藏在内部网络中，单独读取 `.env` 里的 AI 密钥，查询只读锁定的 TPDM 手册和地图数据，并把聊天记录保存在独立的本地存储卷中。

下图展示了这两个本地服务之间的连接关系。

![本地 Docker 部署图：展示网页服务、助手服务、只读手册数据与持久化聊天记录存储卷](../../assets/images/c4-container-topology-zh.svg#only-light)
![本地 Docker 部署图：展示网页服务、助手服务、只读手册数据与持久化聊天记录存储卷](../../assets/images/c4-container-topology-zh-dark.svg#only-dark)

---

## 4. 助手内部的主要模块

助手服务内部职责分明：最外层是负责安全检查的请求入口，中间是分步思考工作流与 AI 模型适配器，下层是 8 个专用查询工具和 4 个本地数据模块（手册、地名、实测标志、聊天记录）。

![助手内部模块结构图：展示请求入口、AI 工作流、模型适配器、8 个查询工具与四个本地数据模块](../../assets/images/c4-backend-components-zh.svg#only-light)
![助手内部模块结构图：展示请求入口、AI 工作流、模型适配器、8 个查询工具与四个本地数据模块](../../assets/images/c4-backend-components-zh-dark.svg#only-dark)

---

## 5. 公开网页版与本地完整版的区别

公开 GitHub Pages 网站与本地 Docker 应用运行的是同一套页面文件，仅靠一个开关配置（`api_enabled`）决定是否开启 AI 助手：

| 运行位置 | 是否开启 AI 助手 | 访客可见内容 |
| --- | :---: | --- |
| **公开网页版（GitHub Pages）** | 否 | 产品简介、双语文档、独立的实测标志交互地图与标准图纸画廊——无需安装，也无需密钥。 |
| **本地 Docker 版（`localhost:8517`）** | 是 | 包含以上全部内容，**并开启** 完整 AI 助手界面、对话内嵌小地图、本地聊天记录以及地图/画廊里的「向助手提问」入口。 |
| **本地 Python 开发版（`localhost:8518`）** | 是 | 与本地 Docker 版功能一致，方便开发者直接调试代码。 |

---

## 6. 隐私与本机安全防护

因为本地助手保管着你的 AI 密钥和历史对话，系统内置了多层本地安全保护：

1. **只响应本机访问：** 拒绝任何并非来自 `localhost` 或 `127.0.0.1` 的请求，防止外部网页探测或冒充本机地址。
2. **阻止跨站操作：** 拦截其他网站或外部标签页向你的本地助手发起修改请求。
3. **会话凭证保护：** 浏览器会话凭证不允许脚本读取，且仅在访问本机服务时发送。
4. **防刷与防重复计费：** 限制并发数、每分钟及每小时请求上限，并自动识别重复提交，避免一次误点扣两次模型费用。
5. **只读容器隔离：** 两个 Docker 服务均以普通非管理员权限运行，程序目录只读锁定，并设置了内存与进程数上限。

??? info "技术细节：Gunicorn 单进程设计与安全边界参数"

    - **为什么 Gunicorn 使用单进程多线程：** `docker/backend.Dockerfile` 刻意使用 `--workers 1 --threads 4`。LangGraph 的 `InMemorySaver` 将进行中的 HITL 中断检查点保存在进程内存中，而 `SessionStore` 将已完成/已取消轮次写入 SQLite WAL。单进程多线程确保 `POST /api/agent/resume` 总能命中持有挂起检查点的同一进程，无需引入 Redis。
    - **双版本切换机制：** 公开 GitHub Pages 使用 `site/runtime-config.json`（`{"api_enabled":false,"api_version":1}`）；Docker 构建时用 `docker/runtime-config.json`（`{"api_enabled":true,"api_version":1}`）覆盖；本地开发脚本 `scripts/run_agent_prototype.py` 动态返回 `api_enabled: true`。
    - **HTTP 安全边界（`src/svg2dxf/server/app.py`、`docker/nginx.conf`）：**
      - `before_request` 校验 `Host` 仅限 `localhost` / `127.0.0.1`（否则 `403 invalid_host`）
      - `POST`/`PUT`/`PATCH`/`DELETE` 校验 `Origin` 的 `netloc` 与 `request.host` 一致（否则 `403 invalid_origin`）
      - `svgcad_session` Cookie 设置 `HttpOnly; SameSite=Strict; path=/api; max_age=3600`，并附带 `Cache-Control: no-store` 与 `X-Content-Type-Options: nosniff`
      - API 请求体上限 `MAX_CONTENT_LENGTH = 64 KB`（Nginx `client_max_body_size 21m`）、全局 `BoundedSemaphore(2)` 模型并发槽、单会话互斥锁（`429 turn_in_progress`）、单会话 `5 次/分钟` 与全局 `60 次/小时` 限流，以及 64 条 UUID `request_id` 幂等缓存
    - **容器加固（`compose.yaml`）：** 根文件系统 `read_only: true`、`web` 挂载 `noexec,nosuid` tmpfs、`backend` 挂载 `nosuid` tmpfs、`pids_limit: 64`、`mem_limit: 1g`，并以非 root 用户（`uid 10001`）运行。
