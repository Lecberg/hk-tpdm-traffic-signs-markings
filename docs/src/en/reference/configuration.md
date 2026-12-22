# Configuration & Deployment Reference

This page lists every environment variable, Docker Compose setting, Nginx proxy directive, and Python dependency extra governing the system.

---

## 1. Environment Variables (`.env` / `compose.yaml`)

### LLM Provider Selection (`src/svg2dxf/server/agent.py`)

| Variable | Default | Required When | Description |
| --- | --- | --- | --- |
| `AI_PROVIDER` | `deepseek` | Always (for Assistant) | One of `deepseek`, `openai`, `vercel`, or `custom` |
| `DEEPSEEK_API_KEY` | `""` | `AI_PROVIDER=deepseek` | DeepSeek API key |
| `DEEPSEEK_MODEL` | `deepseek-flash` | `AI_PROVIDER=deepseek` | DeepSeek model ID (automatically enables high-reasoning thinking mode, `max_tokens=4096`) |
| `OPENAI_API_KEY` | `""` | `AI_PROVIDER=openai` | OpenAI API key |
| `OPENAI_MODEL` | `gpt-4.1-mini` | `AI_PROVIDER=openai` | OpenAI chat completions model |
| `AI_GATEWAY_API_KEY` | `""` | `AI_PROVIDER=vercel` | Vercel AI Gateway key (`https://ai-gateway.vercel.sh/v1`) |
| `AI_GATEWAY_MODEL` | `""` | `AI_PROVIDER=vercel` | Must use `provider/model` format (e.g., `openai/gpt-4.1-mini`) |
| `CUSTOM_API_BASE_URL` | `""` | `AI_PROVIDER=custom` | HTTP/HTTPS base URL **without** trailing `/chat/completions`, no credentials/query/fragment |
| `CUSTOM_API_KEY` | `""` | `AI_PROVIDER=custom` | API key (use any non-empty placeholder for local Ollama/vLLM servers) |
| `CUSTOM_MODEL` | `""` | `AI_PROVIDER=custom` | Model ID served by the custom endpoint |

### Backend & Build Paths

| Variable | Default | Description |
| --- | --- | --- |
| `SVG_CAD_SITE` | `<repo>/site` (`/app/site` in Docker) | Directory containing `index.json`, `map-data/`, `svgs/`, `dxfs/` |
| `SVG_CAD_DATA` | `<repo>/data` (`/app/data` in Docker) | Directory containing `tpdm.sqlite`, `sign-metadata.json`, `places.json` |
| `SVG_CAD_SESSION_DB` | `""` (in-memory) / `/var/lib/svgcad/sessions.sqlite` (Docker) | File path for persistent SQLite WAL session history; empty or `:memory:` disables restart persistence |
| `XDG_CACHE_HOME` | `/tmp/cache` (Docker) | Writable tmpfs cache path inside read-only backend container |
| `PYTHONDONTWRITEBYTECODE` | `"1"` (Docker) | Prevents `.pyc` writes on read-only filesystem |
| `MKDOCS_SITE_URL` | `https://lecberg.github.io/hk-tpdm-traffic-signs-markings/docs/` | Optional override when running `scripts/build_pages.py --site-url ...` for local static previews |

---

## 2. Docker Compose Services (`compose.yaml`)

| Setting | `web` (`docker/web.Dockerfile`) | `backend` (`docker/backend.Dockerfile`) |
| --- | --- | --- |
| **Base Runtime Image** | `nginxinc/nginx-unprivileged:1.27.5-alpine` | `python:3.12.8-slim` (`uid 10001` non-root `appuser`) |
| **Network Exposure** | `127.0.0.1:8517 -> 8080` (loopback only) | `expose: 8000` (internal Docker bridge only) |
| **Filesystem** | `read_only: true`, `tmpfs /tmp:size=16m,noexec,nosuid` | `read_only: true`, `tmpfs /tmp:size=128m,nosuid` |
| **Persistent Volume** | None | `assistant_history:/var/lib/svgcad` |
| **Resource Limits** | Default | `pids_limit: 64`, `mem_limit: 1g` |
| **WSGI / Timeout Chain** | Nginx `proxy_read_timeout 105s`, `client_max_body_size 21m` | Gunicorn `--workers 1 --threads 4 --timeout 100` (Agent `TURN_SECONDS = 90`) |
| **Healthcheck** | `wget http://127.0.0.1:8080/runtime-config.json` (15s/3s/3) | `urllib http://127.0.0.1:8000/api/health` (15s/3s/3) |

---

## 3. Runtime Feature Flags (`runtime-config.json`)

- **Static GitHub Pages (`site/runtime-config.json`):** `{"api_enabled": false, "api_version": 1}` — hides Assistant navigation links and renders the Docker-edition notice on `assistant.html`.
- **Local Docker (`docker/runtime-config.json`):** `{"api_enabled": true, "api_version": 1}` — copied over `site/runtime-config.json` during `web.Dockerfile` build to activate the full Assistant UI.

---

## 4. Python Packaging Extras (`pyproject.toml`)

| Install Command | Python | Packages Added | Use Case |
| --- | :---: | --- | --- |
| `pip install -e .` | ≥ 3.9 | `svgelements`, `shapely`, `ezdxf`, `flask` | Standalone `svg2dxf` CLI & `svg2dxf-web` converter |
| `pip install -e ".[agent]"` | ≥ 3.10 | `openai`, `gunicorn`, `pyproj`, `langgraph==1.2.12` | Local Assistant API backend (`run_agent_prototype.py`) |
| `pip install -e ".[tpdm]"` | ≥ 3.10 | `pymupdf` | Rebuilding `data/tpdm.sqlite` from the official TPDM PDF |
| `pip install -e ".[site]"` | ≥ 3.9 | `resvg-py`, `pillow` | Regenerating WebP thumbnails (`scripts/build_thumbs.py`) |
| `pip install -e ".[docs]"` | ≥ 3.10 | `mkdocs-material`, `mkdocs-static-i18n[material]`, `jieba` | Building & serving this bilingual documentation portal |
| `pip install -e ".[dev]"` | ≥ 3.9 | `pytest` | Running the offline automated test suite |
