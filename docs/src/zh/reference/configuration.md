# 配置与环境变量

大多数人只需要修改 `.env` 文件里的 **两行内容**：选择 AI 服务商（`AI_PROVIDER`）并粘贴对应的 API 密钥。其余设置——本机端口、只读安全防护、本地聊天存储与超时上限——都已默认配好。

---

## 日常最常用的设置（`.env`）

| 设置项 | 常见取值 | 作用说明 |
| --- | --- | --- |
| `AI_PROVIDER` | `deepseek` *(默认)*、`openai`、`vercel`、`custom` | 选择驱动助手的 AI 服务商。 |
| 服务商密钥 | `DEEPSEEK_API_KEY`、`OPENAI_API_KEY`、`AI_GATEWAY_API_KEY` 或 `CUSTOM_API_KEY` | 你的私人接口密钥（Git 默认忽略，不会上传）。 |
| 模型名称 | `DEEPSEEK_MODEL`、`OPENAI_MODEL`、`AI_GATEWAY_MODEL` 或 `CUSTOM_MODEL` | 可选——使用 DeepSeek 或 OpenAI 时留空即可采用经过测试的默认模型。 |

修改 `.env` 后，执行下面这条命令即可生效：

```bash
docker compose up -d --force-recreate backend
```

---

??? info "技术细节：完整环境变量、Docker 服务参数、功能开关与 Python 依赖分组"

    ### 1. 完整环境变量（`src/svg2dxf/server/agent.py`、`compose.yaml`）

    | 变量 | 默认值 | 必填条件 | 说明 |
    | --- | --- | --- | --- |
    | `AI_PROVIDER` | `deepseek` | 启用助手时必填 | `deepseek`、`openai`、`vercel` 或 `custom` |
    | `DEEPSEEK_API_KEY` | `""` | `AI_PROVIDER=deepseek` | DeepSeek API 密钥 |
    | `DEEPSEEK_MODEL` | `deepseek-flash` | `AI_PROVIDER=deepseek` | DeepSeek 模型 ID（自动开启高推理思考模式，`max_tokens=4096`） |
    | `OPENAI_API_KEY` | `""` | `AI_PROVIDER=openai` | OpenAI API 密钥 |
    | `OPENAI_MODEL` | `gpt-4.1-mini` | `AI_PROVIDER=openai` | OpenAI 对话模型 |
    | `AI_GATEWAY_API_KEY` | `""` | `AI_PROVIDER=vercel` | Vercel AI Gateway 密钥（`https://ai-gateway.vercel.sh/v1`） |
    | `AI_GATEWAY_MODEL` | `""` | `AI_PROVIDER=vercel` | 必须使用 `provider/model` 格式（如 `openai/gpt-4.1-mini`） |
    | `CUSTOM_API_BASE_URL` | `""` | `AI_PROVIDER=custom` | HTTP/HTTPS 基础地址，末尾不含 `/chat/completions`，不含凭据/查询串/锚点 |
    | `CUSTOM_API_KEY` | `""` | `AI_PROVIDER=custom` | 接口密钥（本地 Ollama/vLLM 填任意非空占位符） |
    | `CUSTOM_MODEL` | `""` | `AI_PROVIDER=custom` | 自定义服务提供的模型 ID |
    | `SVG_CAD_SITE` | `<repo>/site`（`/app/site`） | 可选 | `index.json`、`map-data/`、`svgs/`、`dxfs/` 所在目录 |
    | `SVG_CAD_DATA` | `<repo>/data`（`/app/data`） | 可选 | `tpdm.sqlite`、`sign-metadata.json`、`places.json` 所在目录 |
    | `SVG_CAD_SESSION_DB` | `""` / `/var/lib/svgcad/sessions.sqlite` | 可选 | SQLite WAL 聊天历史文件路径；留空或 `:memory:` 则不跨重启保存 |
    | `XDG_CACHE_HOME` | `/tmp/cache`（Docker） | 可选 | 只读后端容器内的可写 tmpfs 缓存路径 |
    | `PYTHONDONTWRITEBYTECODE` | `"1"`（Docker） | 可选 | 禁止在只读根文件系统写入 `.pyc` |
    | `MKDOCS_SITE_URL` | `https://lecberg.github.io/hk-tpdm-traffic-signs-markings/docs/` | 可选 | 运行 `scripts/build_pages.py --site-url` 预览时可覆盖 |

    ### 2. Docker Compose 服务参数（`compose.yaml`）

    | 配置项 | `web`（`docker/web.Dockerfile`） | `backend`（`docker/backend.Dockerfile`） |
    | --- | --- | --- |
    | 基础镜像 | `nginxinc/nginx-unprivileged:1.27.5-alpine` | `python:3.12.8-slim`（非 root `appuser`，`uid 10001`） |
    | 网络暴露 | `127.0.0.1:8517 -> 8080`（仅回环） | `expose: 8000`（仅内部网桥） |
    | 文件系统 | `read_only: true`，`tmpfs /tmp:size=16m,noexec,nosuid` | `read_only: true`，`tmpfs /tmp:size=128m,nosuid` |
    | 持久化卷 | 无 | `assistant_history:/var/lib/svgcad` |
    | 资源限制 | 默认 | `pids_limit: 64`、`mem_limit: 1g` |
    | 超时链 | Nginx `proxy_read_timeout 105s`、`client_max_body_size 21m` | Gunicorn `--workers 1 --threads 4 --timeout 100`（`TURN_SECONDS = 90`） |
    | 健康检查 | `wget http://127.0.0.1:8080/runtime-config.json`（15s/3s/3） | `urllib http://127.0.0.1:8000/api/health`（15s/3s/3） |

    ### 3. 运行模式开关（`runtime-config.json`）

    - 公开 GitHub Pages（`site/runtime-config.json`）：`{"api_enabled": false, "api_version": 1}`。
    - 本地 Docker（`docker/runtime-config.json`）：`{"api_enabled": true, "api_version": 1}`（在构建 `web` 镜像时自动覆盖）。

    ### 4. Python 依赖安装分组（`pyproject.toml`）

    | 安装命令 | Python | 新增依赖 | 用途 |
    | --- | :---: | --- | --- |
    | `pip install -e .` | ≥ 3.9 | `svgelements`、`shapely`、`ezdxf`、`flask` | 独立 `svg2dxf` 命令行与 `svg2dxf-web` |
    | `pip install -e ".[agent]"` | ≥ 3.10 | `openai`、`gunicorn`、`pyproj`、`langgraph==1.2.12` | 本地助手后端（`run_agent_prototype.py`） |
    | `pip install -e ".[tpdm]"` | ≥ 3.10 | `pymupdf` | 从官方 PDF 重新构建 `data/tpdm.sqlite` |
    | `pip install -e ".[site]"` | ≥ 3.9 | `resvg-py`、`pillow` | 重新生成 WebP 画廊缩略图 |
    | `pip install -e ".[docs]"` | ≥ 3.10 | `mkdocs-material`、`mkdocs-static-i18n[material]`、`jieba` | 编译与预览本双语文档 |
    | `pip install -e ".[dev]"` | ≥ 3.9 | `pytest` | 运行离线自动化测试套件 |
