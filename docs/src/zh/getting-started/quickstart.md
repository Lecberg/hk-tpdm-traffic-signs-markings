# 快速部署

本指南介绍如何通过 **Docker Compose**（推荐）或本地 Python 虚拟环境启动完整的 **香港交通标志与道路标记助手**。

## 环境要求

- **Docker 部署（推荐）：** 安装 Docker Desktop（或 Docker Engine + Compose v2），并准备任意受支持模型服务的 API Key（`deepseek`、`openai`、`vercel` 或自定义 OpenAI 兼容端点）。
- **本地 Python 开发模式：** Python `3.10+`（推荐 `3.12`，`langgraph==1.2.12` 要求 Python ≥ 3.10）。
- **仅使用 CAD 转换器（`svg2dxf`）：** Python `3.9+`，无需 Docker 与模型 API Key。

---

## 方式一：Docker Compose（完整版，推荐）

Docker Compose 会启动两个只读加固容器，并仅绑定至本机回环地址 `127.0.0.1:8517`：

- `web`：无特权 Nginx 容器，提供产品主页、画廊、地图、助手界面及编译后的 `/docs/` 文档，并将 `/api/*` 反向代理至 `backend:8000`。
- `backend`：Gunicorn + Flask 运行 LangGraph 智能体、只读 `data/tpdm.sqlite`、空间/目录数据平面，以及挂载在命名卷 `assistant_history` 上的可写 SQLite WAL 会话库。

### 1. 克隆仓库并配置 `.env`

```bash
git clone https://github.com/Lecberg/hk-tpdm-traffic-signs-markings.git
cd hk-tpdm-traffic-signs-markings
cp .env.example .env
```

编辑 `.env` 并配置其中一种模型服务：

=== "DeepSeek（默认）"

    ```ini
    AI_PROVIDER=deepseek
    DEEPSEEK_API_KEY=your-deepseek-key
    DEEPSEEK_MODEL=deepseek-flash
    ```

    !!! tip "高推理思考模式"
        当 `AI_PROVIDER=deepseek` 时，`ChatCompletionsProvider` 会自动开启思考模式（`reasoning_effort="high"`、`thinking: {"type": "enabled"}`、`max_tokens=4096`），并在多步工具调用之间保留 `reasoning_content`。

=== "OpenAI"

    ```ini
    AI_PROVIDER=openai
    OPENAI_API_KEY=your-openai-key
    OPENAI_MODEL=gpt-4.1-mini
    ```

=== "Vercel AI Gateway"

    ```ini
    AI_PROVIDER=vercel
    AI_GATEWAY_API_KEY=your-gateway-key
    AI_GATEWAY_MODEL=openai/gpt-4.1-mini
    ```

    `AI_GATEWAY_MODEL` 必须使用 `provider/model` 格式，启动校验会拒绝不带前缀的模型名称。

=== "自定义 OpenAI 兼容服务"

    ```ini
    AI_PROVIDER=custom
    CUSTOM_API_BASE_URL=http://host.docker.internal:11434/v1
    CUSTOM_API_KEY=local-placeholder
    CUSTOM_MODEL=qwen2.5:14b
    ```

    `CUSTOM_API_BASE_URL` 必须省略末尾的 `/chat/completions`。所选模型须具备多步 OpenAI 工具调用能力，建议使用 `scripts/eval_tpdm_rag.py --live` 与 `scripts/eval_agent.py` 验证兼容性。

### 2. 构建并启动服务

```bash
docker compose up --build -d
```

等待健康检查（`GET /runtime-config.json` 与 `GET /api/health`）通过后，可验证服务能力：

```bash
curl -s http://127.0.0.1:8517/api/capabilities
```

浏览器访问：

- **智能助手工作台：** `http://localhost:8517/assistant.html`
- **本地标准图纸画廊：** `http://localhost:8517/`
- **本地实测标志地图：** `http://localhost:8517/map.html`

### 3. 重载配置与管理历史记录

修改 `.env` 后仅需重建后端容器：

```bash
docker compose up -d --force-recreate backend
```

停止容器并**保留**已保存的 SQLite 会话历史：

```bash
docker compose down
```

停止容器并**清空** `assistant_history` 数据卷：

```bash
docker compose down -v
```

---

## 方式二：本地 Python 开发模式（无 Docker）

适合调试 Flask 接口、LangGraph 图逻辑或前端页面而无需反复构建镜像：

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

pip install -e ".[dev,agent,docs]"
```

可选：将文档构建至本地 `site/docs`（已被 Git 忽略），即可在开发服务器中同步预览 `/docs/`：

```bash
mkdocs build --strict -d site/docs
```

启动本地开发服务器（设置 `SVG_CAD_SESSION_DB` 以启用持久化历史）：

```powershell
$env:SVG_CAD_SESSION_DB = "tmp/sessions.sqlite"
python scripts/run_agent_prototype.py --port 8518
```

随后打开 `http://localhost:8518/assistant.html`。

!!! warning "仅限本机访问校验"
    `app.py` 强制校验 `Host` 请求头必须为 `localhost` 或 `127.0.0.1`（否则返回 `403 invalid_host`），并对所有变更类请求（`POST`/`PUT`/`PATCH`/`DELETE`）执行同源 `Origin` 校验（`403 invalid_origin`）。切勿将 8517 或 8518 端口直接暴露到不可信网络。

---

## 下一步

- 查看核心交互流程：[助手使用指南](assistant-guide.md)
- 深入容器与安全边界：[系统总体架构](../assistant/architecture.md)
- 查阅全部环境变量与限流参数：[配置与环境变量](../reference/configuration.md)
