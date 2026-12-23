# 本地安装与启动

本指南介绍如何在你自己的电脑上运行完整的 **香港交通标志与道路标记助手**。最简单的方法是使用 **Docker**（一种把整套程序打包好的工具，一条命令就能启动）。

## 准备工作

- **推荐方式（完整版 AI 助手）：** 已安装 [Docker Desktop](https://www.docker.com/products/docker-desktop/)，并准备好一个 **AI 模型 API 密钥**（支持 DeepSeek、OpenAI、Vercel AI Gateway 或自建兼容接口）。
- **仅使用 CAD 转换工具（`svg2dxf`）：** 只需 Python `3.9+`，无需 Docker，也无需 AI 密钥。详见 [SVG 转 DXF 转换工具](../modules/svg2dxf-converter.md)。

---

## 推荐方式：用 Docker 一键启动

使用 Docker 会在你本机的 `http://localhost:8517` 私密运行整套应用，并在本地保存聊天记录，重启电脑也不会丢失。

### 第一步：下载项目并填写 AI 密钥

打开终端（Windows PowerShell、命令提示符或 macOS/Linux 终端），运行：

```bash
git clone https://github.com/Lecberg/hk-tpdm-traffic-signs-markings.git
cd hk-tpdm-traffic-signs-markings
cp .env.example .env
```

用任意文本编辑器打开刚生成的 `.env` 文件，填入你的模型密钥：

=== "DeepSeek（默认）"

    ```ini
    AI_PROVIDER=deepseek
    DEEPSEEK_API_KEY=your-deepseek-key
    DEEPSEEK_MODEL=deepseek-flash
    ```

    DeepSeek 为默认选项，遇到跨章节设计问题时会自动开启深度思考模式。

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

    `AI_GATEWAY_MODEL` 必须写成 `provider/model` 格式（例如 `openai/gpt-4.1-mini`）。

=== "其他 / 本地 AI 服务"

    ```ini
    AI_PROVIDER=custom
    CUSTOM_API_BASE_URL=http://host.docker.internal:11434/v1
    CUSTOM_API_KEY=local-placeholder
    CUSTOM_MODEL=qwen2.5:14b
    ```

    `CUSTOM_API_BASE_URL` 末尾不要加 `/chat/completions`，且所选模型必须支持多步工具调用。

### 第二步：构建并启动

```bash
docker compose up --build -d
```

首次构建大约需要一两分钟。完成后，在浏览器中打开：

- **AI 助手主界面：** `http://localhost:8517/assistant.html`
- **本地标准图纸画廊：** `http://localhost:8517/`
- **本地实测标志交互地图：** `http://localhost:8517/map.html`

### 第三步：日常操作（修改密钥与停止运行）

- **修改 `.env` 后**（例如更换密钥或模型），重新加载后端服务：

  ```bash
  docker compose up -d --force-recreate backend
  ```

- **停止运行，但保留已保存的聊天记录：**

  ```bash
  docker compose down
  ```

- **停止运行并彻底清空本地聊天记录：**

  ```bash
  docker compose down -v
  ```

!!! warning "仅限本机安全使用"
    本地服务只接受来自你本机（`localhost` / `127.0.0.1`）的访问，且 `.env` 中的密钥不会被上传。请勿将 `8517` 端口直接暴露到公网。

---

??? info "技术细节：Docker 容器结构、健康检查与本地 Python 开发模式"

    ### Docker 内部结构

    `compose.yaml` 启动两个只读加固容器，仅监听 `127.0.0.1:8517`：

    - `web`：无特权 Nginx 容器，提供产品主页、画廊、地图、助手前端与编译后的 `/docs/`，并将 `/api/*` 反向代理至 `backend:8000`。
    - `backend`：Gunicorn + Flask 运行 LangGraph 智能体、只读 `data/tpdm.sqlite`、空间与图纸目录引擎，并在命名卷 `assistant_history` 上持久化 SQLite WAL 会话记录。

    当 `AI_PROVIDER=deepseek` 时，`ChatCompletionsProvider` 会自动开启思考模式（`reasoning_effort="high"`、`thinking: {"type": "enabled"}`、`max_tokens=4096`），并在多步工具调用中保留 `reasoning_content`。

    两个容器通过健康检查（`GET /runtime-config.json` 与 `GET /api/health`）后，可用以下命令查看能力声明：

    ```bash
    curl -s http://127.0.0.1:8517/api/capabilities
    ```

    使用自定义 OpenAI 兼容模型时，建议运行 `scripts/eval_tpdm_rag.py --live` 与 `scripts/eval_agent.py` 验证多步工具调用稳定性。

    ### 本地 Python 开发模式（无需 Docker）

    需要 Python `3.10+`（推荐 `3.12`；LangGraph `1.2.12` 要求 Python ≥ 3.10）：

    ```bash
    python -m venv .venv
    # Linux / macOS: source .venv/bin/activate
    # Windows PowerShell: .\.venv\Scripts\Activate.ps1

    pip install -e ".[dev,agent,docs]"
    ```

    可选：将双语文档编译至 `site/docs`（已被 Git 忽略），即可在开发服务中访问 `/docs/`：

    ```bash
    mkdocs build --strict -d site/docs
    ```

    启动本地开发服务（设置 `SVG_CAD_SESSION_DB` 即可跨重启保存会话）：

    ```powershell
    $env:SVG_CAD_SESSION_DB = "tmp/sessions.sqlite"
    python scripts/run_agent_prototype.py --port 8518
    ```

    打开 `http://localhost:8518/assistant.html`。注意：`app.py` 会拒绝任何非 `localhost` / `127.0.0.1` 的 `Host` 请求头（`403 invalid_host`），并对 `POST`/`PUT`/`PATCH`/`DELETE` 强制执行同源 `Origin` 校验（`403 invalid_origin`）。

---

## 下一步

- 通过实例了解全部用法：[助手使用指南](assistant-guide.md)。
- 了解系统组成与安全设计：[系统整体结构](../assistant/architecture.md)。
- 查看全部配置参数：[配置与环境变量](../reference/configuration.md)。
