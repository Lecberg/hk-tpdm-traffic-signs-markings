# Quick Start

This tutorial gets the full **Hong Kong Traffic Signs & Road Markings Assistant** running locally with Docker (recommended) or directly in a Python virtual environment for backend development.

## Prerequisites

- **Docker Mode (Recommended):** Docker Desktop (or Docker Engine + Compose v2) and an API key for one supported LLM provider (`deepseek`, `openai`, `vercel`, or any OpenAI-compatible endpoint).
- **Local Python Dev Mode:** Python `3.10+` (`3.12` recommended; LangGraph `1.2.12` requires Python ≥ 3.10).
- **Converter-Only Mode (`svg2dxf`):** Python `3.9+`, no Docker and no API key required.

---

## Option 1: Docker Compose (Full Stack)

The Docker stack launches two hardened read-only containers bound exclusively to `127.0.0.1:8517`:

- `web`: Nginx unprivileged serving the Product Landing Page, Gallery, Map, Assistant UI, and compiled `/docs/`, while proxying `/api/*` to `backend:8000`.
- `backend`: Gunicorn + Flask running the LangGraph agent, read-only `data/tpdm.sqlite`, spatial/catalog query planes, and writable SQLite WAL session history on the named `assistant_history` volume.

### 1. Clone and Configure `.env`

```bash
git clone https://github.com/Lecberg/hk-tpdm-traffic-signs-markings.git
cd hk-tpdm-traffic-signs-markings
cp .env.example .env
```

Edit `.env` and enable one provider:

=== "DeepSeek (Default)"

    ```ini
    AI_PROVIDER=deepseek
    DEEPSEEK_API_KEY=your-deepseek-key
    DEEPSEEK_MODEL=deepseek-flash
    ```

    !!! tip "High-Reasoning Mode"
        When `AI_PROVIDER=deepseek`, `ChatCompletionsProvider` automatically enables thinking mode (`reasoning_effort="high"`, `thinking: {"type": "enabled"}`, `max_tokens=4096`) and preserves `reasoning_content` across multi-step tool turns.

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

    `AI_GATEWAY_MODEL` must use `provider/model` format; startup validation rejects bare model names.

=== "Custom OpenAI-Compatible"

    ```ini
    AI_PROVIDER=custom
    CUSTOM_API_BASE_URL=http://host.docker.internal:11434/v1
    CUSTOM_API_KEY=local-placeholder
    CUSTOM_MODEL=qwen2.5:14b
    ```

    `CUSTOM_API_BASE_URL` must omit `/chat/completions`. The chosen model must support multi-step OpenAI function/tool calling; verify candidates with `scripts/eval_tpdm_rag.py --live` and `scripts/eval_agent.py`.

### 2. Build and Launch

```bash
docker compose up --build -d
```

Wait for both health checks (`GET /runtime-config.json` and `GET /api/health`) to report healthy, then verify capabilities:

```bash
curl -s http://127.0.0.1:8517/api/capabilities
```

Open:

- **Assistant Workspace:** `http://localhost:8517/assistant.html`
- **Local Drawing Gallery:** `http://localhost:8517/`
- **Local Interactive Map:** `http://localhost:8517/map.html`

### 3. Reloading `.env` and Managing History

After changing `.env`, recreate only the backend container:

```bash
docker compose up -d --force-recreate backend
```

Stop containers **while keeping** saved SQLite sessions:

```bash
docker compose down
```

Stop containers **and wipe** the `assistant_history` named volume:

```bash
docker compose down -v
```

---

## Option 2: Local Python Development Mode (No Docker)

For iterating on Flask routes, LangGraph logic, or frontend scripts without rebuilding Docker images:

```bash
python -m venv .venv
# Linux / macOS: source .venv/bin/activate
# Windows PowerShell: .\.venv\Scripts\Activate.ps1

pip install -e ".[dev,agent,docs]"
```

Optional: build the local documentation bundle into `site/docs` (gitignored) so `/docs/` works on the dev server:

```bash
mkdocs build --strict -d site/docs
```

Run the development server (persisting sessions to `tmp/sessions.sqlite` if desired):

```powershell
$env:SVG_CAD_SESSION_DB = "tmp/sessions.sqlite"
python scripts/run_agent_prototype.py --port 8518
```

Open `http://localhost:8518/assistant.html`.

!!! warning "Localhost-Only Enforcement"
    `app.py` rejects any request whose `Host` header is not `localhost` or `127.0.0.1` (`403 invalid_host`) and enforces same-origin `Origin` headers on all `POST`/`PUT`/`PATCH`/`DELETE` requests (`403 invalid_origin`). Never expose port `8517` or `8518` directly to an untrusted network.

---

## Next Steps

- Learn every workflow in the [Assistant User Guide](assistant-guide.md).
- Inspect the container and security model in [System Architecture](../assistant/architecture.md).
- Review every variable and limit in [Configuration & Deployment](../reference/configuration.md).
