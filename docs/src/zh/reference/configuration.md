# 配置与环境变量

本页汇总系统全部环境变量、Docker Compose 资源与超时参数、Nginx 代理配置及 Python 可选依赖分组。

---

## 1. 环境变量（`.env` / `compose.yaml`）

### 大模型服务配置（`src/svg2dxf/server/agent.py`）

| 变量名 | 默认值 | 必填场景 | 说明 |
| --- | --- | --- | --- |
| `AI_PROVIDER` | `deepseek` | 启用助手时 | 可选 `deepseek`、`openai`、`vercel` 或 `custom` |
| `DEEPSEEK_API_KEY` | `""` | `AI_PROVIDER=deepseek` | DeepSeek API 密钥 |
| `DEEPSEEK_MODEL` | `deepseek-flash` | `AI_PROVIDER=deepseek` | DeepSeek 模型名（自动启用高推理思考模式，`max_tokens=4096`） |
| `OPENAI_API_KEY` | `""` | `AI_PROVIDER=openai` | OpenAI API 密钥 |
| `OPENAI_MODEL` | `gpt-4.1-mini` | `AI_PROVIDER=openai` | OpenAI Chat Completions 模型 |
| `AI_GATEWAY_API_KEY` | `""` | `AI_PROVIDER=vercel` | Vercel AI Gateway 密钥（`https://ai-gateway.vercel.sh/v1`） |
| `AI_GATEWAY_MODEL` | `""` | `AI_PROVIDER=vercel` | 必须采用 `provider/model` 格式（如 `openai/gpt-4.1-mini`） |
| `CUSTOM_API_BASE_URL` | `""` | `AI_PROVIDER=custom` | HTTP/HTTPS 基础 URL，**禁止**包含 `/chat/completions`、凭据、查询串或片段 |
| `CUSTOM_API_KEY` | `""` | `AI_PROVIDER=custom` | 密钥（无鉴权本地服务如 Ollama/vLLM 可填任意非空占位符） |
| `CUSTOM_MODEL` | `""` | `AI_PROVIDER=custom` | 自定义端点提供的模型名称 |

### 后端路径与文档构建变量

| 变量名 | 默认值 | 说明 |
| --- | --- | --- |
| `SVG_CAD_SITE` | `<repo>/site`（Docker 内 `/app/site`） | 存放 `index.json`、`map-data/`、`svgs/`、`dxfs/` 的静态目录 |
| `SVG_CAD_DATA` | `<repo>/data`（Docker 内 `/app/data`） | 存放 `tpdm.sqlite`、`sign-metadata.json`、`places.json` 的数据目录 |
| `SVG_CAD_SESSION_DB` | `""`（内存模式）/ `/var/lib/svgcad/sessions.sqlite`（Docker） | SQLite WAL 持久化会话库路径；留空或 `:memory:` 表示不跨重启持久化 |
| `XDG_CACHE_HOME` | `/tmp/cache`（Docker） | 只读后端容器内指向 tmpfs 的可写缓存路径 |
| `PYTHONDONTWRITEBYTECODE` | `"1"`（Docker） | 禁止在只读根文件系统写入 `.pyc` |
| `MKDOCS_SITE_URL` | `https://lecberg.github.io/hk-tpdm-traffic-signs-markings/docs/` | 本地静态预览时可通过 `scripts/build_pages.py --site-url ...` 覆盖 |

---

## 2. Docker Compose 服务参数（`compose.yaml`）

| 配置项 | `web`（`docker/web.Dockerfile`） | `backend`（`docker/backend.Dockerfile`） |
| --- | --- | --- |
| **基础镜像** | `nginxinc/nginx-unprivileged:1.27.5-alpine` | `python:3.12.8-slim`（非特权用户 `appuser`, `uid 10001`） |
| **网络暴露** | `127.0.0.1:8517 -> 8080`（仅本机回环） | `expose: 8000`（仅内部 Docker 桥接网络） |
| **文件系统** | `read_only: true`、`tmpfs /tmp:size=16m,noexec,nosuid` | `read_only: true`、`tmpfs /tmp:size=128m,nosuid` |
| **持久化卷** | 无 | `assistant_history:/var/lib/svgcad` |
| **资源配额** | 默认 | `pids_limit: 64`、`mem_limit: 1g` |
| **超时链对齐** | Nginx `proxy_read_timeout 105s`、`client_max_body_size 21m` | Gunicorn `--workers 1 --threads 4 --timeout 100`（智能体 `TURN_SECONDS = 90`） |
| **健康检查** | `wget http://127.0.0.1:8080/runtime-config.json`（15s/3s/3） | `urllib http://127.0.0.1:8000/api/health`（15s/3s/3） |

---

## 3. 运行时特性开关（`runtime-config.json`）

- **GitHub Pages 静态版（`site/runtime-config.json`）：** `{"api_enabled": false, "api_version": 1}` — 隐藏助手导航入口并在 `assistant.html` 展示 Docker 本地版引导页。
- **本地 Docker 版（`docker/runtime-config.json`）：** `{"api_enabled": true, "api_version": 1}` — 构建 `web` 镜像时覆盖写入，激活完整 AI 助手与跨页跳转。

---

## 4. Python 依赖分组（`pyproject.toml`）

| 安装命令 | Python 要求 | 附加依赖 | 适用场景 |
| --- | :---: | --- | --- |
| `pip install -e .` | ≥ 3.9 | `svgelements`、`shapely`、`ezdxf`、`flask` | 独立 `svg2dxf` 命令行与 `svg2dxf-web` 转换器 |
| `pip install -e ".[agent]"` | ≥ 3.10 | `openai`、`gunicorn`、`pyproj`、`langgraph==1.2.12` | 本地运行助手 Flask API 后端（`run_agent_prototype.py`） |
| `pip install -e ".[tpdm]"` | ≥ 3.10 | `pymupdf` | 从官方 PDF 重新构建 `data/tpdm.sqlite` |
| `pip install -e ".[site]"` | ≥ 3.9 | `resvg-py`、`pillow` | 批量生成画廊 WebP 缩略图（`scripts/build_thumbs.py`） |
| `pip install -e ".[docs]"` | ≥ 3.10 | `mkdocs-material`、`mkdocs-static-i18n[material]`、`jieba` | 构建与本地预览双语工程文档站 |
| `pip install -e ".[dev]"` | ≥ 3.9 | `pytest` | 运行离线自动化回归测试套件 |
