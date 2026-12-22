# ADR-003：双版本产品/文档站点与只读/可写双 SQLite 存储分离

- **状态：** 已采纳
- **涉及模块：** `compose.yaml`、`docker/web.Dockerfile`、`docker/backend.Dockerfile`、`src/svg2dxf/server/session_store.py`、`.github/workflows/pages.yml`

## 背景

项目同时面向两类访问场景：

1. **公网访客与技术评审：** 访问 GitHub Pages（`https://lecberg.github.io/hk-tpdm-traffic-signs-markings/`），该静态托管环境不能也不应暴露后端服务或个人模型 API Key。
2. **本地交通工程师与开发者：** 运行 `docker compose up` 使用完整 AI 助手，且需要多会话历史跨越容器重建与电脑重启持续保存。

同时，用户私密聊天记录必须留在 Git 仓库之外，并与 `read_only: true` 后端容器中的只读 `data/tpdm.sqlite` 彻底隔离。

## 决策

1. **统一前端 + 运行时特性门控：** 同一套 `site/` 目录承载双语产品介绍主页（`site/index.html`）、编译后的 Material for MkDocs 技术文档（`/docs/` 与 `/docs/zh/`）及折叠收纳的独立静态工具（`gallery.html`、`map.html`），仅凭 `runtime-config.json` 切换助手入口（GitHub Pages 为 `false`，`docker/web.Dockerfile` 构建时覆盖为 `true`）。
2. **双 SQLite 物理隔离：** `data/tpdm.sqlite` 打包进只读镜像（`?mode=ro&immutable=1`），用户会话持久化于独立命名卷 `assistant_history` 下的 `/var/lib/svgcad/sessions.sqlite`（`WAL` 模式）。
3. **单 Worker 多线程后端 + 启动自愈：** Gunicorn 采用 `--workers 1 --threads 4` 以将 LangGraph `InMemorySaver` HITL 检查点保留在同一进程内，并在重启时通过 `SessionStore.cleanup_orphaned_waiting()` 将残留 `waiting` 轮次自动转为 `cancelled`。

## 影响与权衡

- **收益：** 公网版与本地版前端零分叉、公网产品站与双语文档零服务器运维成本、后端容器完整保持只读加固且会话持久可靠。
- **代价：** 容器在 HITL 待选状态中途重启时挂起选择会过期（由自愈清理兜底）；未来若需扩展至多 Worker 水平部署，需将 `InMemorySaver` 替换为持久化 Checkpointer。

## 被否决方案

- **公网托管代理调用大模型：** 引入密钥滥用与账单失控风险，违背本地隐私优先定位。
- **将会话表写入 `data/tpdm.sqlite`：** 破坏只读根文件系统约束，并存在将私密对话混入版本库参考数据的风险。
- **把编译后的 MkDocs HTML 提交进 Git：** 污染仓库 Diff 与提交历史；改为在 `pages.yml` 与 `web.Dockerfile` 中自动严格构建更干净可控。
