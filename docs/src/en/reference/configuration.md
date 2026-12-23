# Settings & Setup Options

Most people only ever need to edit **two lines** in `.env`: choosing an AI provider (`AI_PROVIDER`) and pasting their API key. Everything else — local ports, read-only security, saved chat history, and timeouts — comes pre-configured out of the box.

---

## Everyday Settings (`.env`)

| Setting | Common Values | What It Controls |
| --- | --- | --- |
| `AI_PROVIDER` | `deepseek` *(default)*, `openai`, `vercel`, `custom` | Which AI service powers the assistant. |
| Provider API key | `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `AI_GATEWAY_API_KEY`, or `CUSTOM_API_KEY` | Your private access key (never committed to Git). |
| Provider model | `DEEPSEEK_MODEL`, `OPENAI_MODEL`, `AI_GATEWAY_MODEL`, or `CUSTOM_MODEL` | Optional — leave blank to use the tested default model for DeepSeek or OpenAI. |

After changing `.env`, apply the update with:

```bash
docker compose up -d --force-recreate backend
```

---

??? info "Technical details: full environment variables, Docker settings, feature flags, and Python extras"

    ### 1. All Environment Variables (`src/svg2dxf/server/agent.py`, `compose.yaml`)

    | Variable | Default | Required When | Description |
    | --- | --- | --- | --- |
    | `AI_PROVIDER` | `deepseek` | Always (for Assistant) | `deepseek`, `openai`, `vercel`, or `custom` |
    | `DEEPSEEK_API_KEY` | `""` | `AI_PROVIDER=deepseek` | DeepSeek API key |
    | `DEEPSEEK_MODEL` | `deepseek-flash` | `AI_PROVIDER=deepseek` | DeepSeek model ID (enables high-reasoning thinking mode, `max_tokens=4096`) |
    | `OPENAI_API_KEY` | `""` | `AI_PROVIDER=openai` | OpenAI API key |
    | `OPENAI_MODEL` | `gpt-4.1-mini` | `AI_PROVIDER=openai` | OpenAI chat completions model |
    | `AI_GATEWAY_API_KEY` | `""` | `AI_PROVIDER=vercel` | Vercel AI Gateway key (`https://ai-gateway.vercel.sh/v1`) |
    | `AI_GATEWAY_MODEL` | `""` | `AI_PROVIDER=vercel` | Must use `provider/model` format (e.g., `openai/gpt-4.1-mini`) |
    | `CUSTOM_API_BASE_URL` | `""` | `AI_PROVIDER=custom` | HTTP/HTTPS base URL without trailing `/chat/completions`, no credentials/query/fragment |
    | `CUSTOM_API_KEY` | `""` | `AI_PROVIDER=custom` | API key (non-empty placeholder for local Ollama/vLLM) |
    | `CUSTOM_MODEL` | `""` | `AI_PROVIDER=custom` | Model ID served by the custom endpoint |
    | `SVG_CAD_SITE` | `<repo>/site` (`/app/site`) | Optional | Directory with `index.json`, `map-data/`, `svgs/`, `dxfs/` |
    | `SVG_CAD_DATA` | `<repo>/data` (`/app/data`) | Optional | Directory with `tpdm.sqlite`, `sign-metadata.json`, `places.json` |
    | `SVG_CAD_SESSION_DB` | `""` / `/var/lib/svgcad/sessions.sqlite` | Optional | SQLite WAL file path for chat history; empty or `:memory:` disables restart persistence |
    | `XDG_CACHE_HOME` | `/tmp/cache` (Docker) | Optional | Writable tmpfs cache directory inside read-only backend |
    | `PYTHONDONTWRITEBYTECODE` | `"1"` (Docker) | Optional | Prevents `.pyc` writes on read-only root filesystem |
    | `MKDOCS_SITE_URL` | `https://lecberg.github.io/hk-tpdm-traffic-signs-markings/docs/` | Optional | Override for `scripts/build_pages.py --site-url` previews |

    ### 2. Docker Compose Services (`compose.yaml`)

    | Setting | `web` (`docker/web.Dockerfile`) | `backend` (`docker/backend.Dockerfile`) |
    | --- | --- | --- |
    | Base image | `nginxinc/nginx-unprivileged:1.27.5-alpine` | `python:3.12.8-slim` (`uid 10001` non-root `appuser`) |
    | Network | `127.0.0.1:8517 -> 8080` (loopback only) | `expose: 8000` (internal Docker bridge only) |
    | Filesystem | `read_only: true`, `tmpfs /tmp:size=16m,noexec,nosuid` | `read_only: true`, `tmpfs /tmp:size=128m,nosuid` |
    | Volume | None | `assistant_history:/var/lib/svgcad` |
    | Limits | Default | `pids_limit: 64`, `mem_limit: 1g` |
    | Timeout chain | Nginx `proxy_read_timeout 105s`, `client_max_body_size 21m` | Gunicorn `--workers 1 --threads 4 --timeout 100` (`TURN_SECONDS = 90`) |
    | Healthcheck | `wget http://127.0.0.1:8080/runtime-config.json` (15s/3s/3) | `urllib http://127.0.0.1:8000/api/health` (15s/3s/3) |

    ### 3. Runtime Feature Flags (`runtime-config.json`)

    - Public GitHub Pages (`site/runtime-config.json`): `{"api_enabled": false, "api_version": 1}`.
    - Local Docker (`docker/runtime-config.json`): `{"api_enabled": true, "api_version": 1}` (copied over during `web.Dockerfile` build).

    ### 4. Python Packaging Extras (`pyproject.toml`)

    | Install Command | Python | Packages Added | Use Case |
    | --- | :---: | --- | --- |
    | `pip install -e .` | ≥ 3.9 | `svgelements`, `shapely`, `ezdxf`, `flask` | Standalone `svg2dxf` CLI & `svg2dxf-web` |
    | `pip install -e ".[agent]"` | ≥ 3.10 | `openai`, `gunicorn`, `pyproj`, `langgraph==1.2.12` | Local Assistant backend (`run_agent_prototype.py`) |
    | `pip install -e ".[tpdm]"` | ≥ 3.10 | `pymupdf` | Rebuilding `data/tpdm.sqlite` from PDF |
    | `pip install -e ".[site]"` | ≥ 3.9 | `resvg-py`, `pillow` | Regenerating WebP thumbnails |
    | `pip install -e ".[docs]"` | ≥ 3.10 | `mkdocs-material`, `mkdocs-static-i18n[material]`, `jieba` | Building & serving this documentation site |
    | `pip install -e ".[dev]"` | ≥ 3.9 | `pytest` | Running the offline test suite |
