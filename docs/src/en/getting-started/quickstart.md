# Install & Run Locally

Follow this guide to run the full **Hong Kong Traffic Signs & Road Markings Assistant** on your own computer. The easiest way is with **Docker** (a tool that packages and runs the whole app for you with one command).

## What You Need

- **Recommended (Full Assistant):** [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed, plus an **API key** (an access key from an AI provider such as DeepSeek, OpenAI, Vercel AI Gateway, or a local AI server).
- **Converter only (`svg2dxf`):** Python `3.9+` — no Docker and no AI key needed. See [SVG to DXF Converter](../modules/svg2dxf-converter.md).

---

## Recommended Setup: Run with Docker

Running with Docker starts everything privately on your own computer at `http://localhost:8517` and saves your chat history locally so it stays available after restarts.

### Step 1: Download the Project and Add Your AI Key

Open a terminal (Command Prompt, PowerShell, or macOS/Linux Terminal) and run:

```bash
git clone https://github.com/Lecberg/hk-tpdm-traffic-signs-markings.git
cd hk-tpdm-traffic-signs-markings
cp .env.example .env
```

Open the new `.env` file in any text editor and paste your AI provider key:

=== "DeepSeek (Default)"

    ```ini
    AI_PROVIDER=deepseek
    DEEPSEEK_API_KEY=your-deepseek-key
    DEEPSEEK_MODEL=deepseek-flash
    ```

    DeepSeek is the default option and automatically uses extended step-by-step reasoning for multi-part design questions.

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

    Always write `AI_GATEWAY_MODEL` as `provider/model` (for example, `openai/gpt-4.1-mini`).

=== "Other / Local AI Server"

    ```ini
    AI_PROVIDER=custom
    CUSTOM_API_BASE_URL=http://host.docker.internal:11434/v1
    CUSTOM_API_KEY=local-placeholder
    CUSTOM_MODEL=qwen2.5:14b
    ```

    Leave `/chat/completions` off the end of `CUSTOM_API_BASE_URL`. The model must support calling lookup tools across multiple steps.

### Step 2: Build and Start the App

```bash
docker compose up --build -d
```

The first build takes a minute or two. Once it finishes, open your browser to:

- **AI Assistant:** `http://localhost:8517/assistant.html`
- **Local Drawing Gallery:** `http://localhost:8517/`
- **Local Interactive Map:** `http://localhost:8517/map.html`

### Step 3: Everyday Controls (Updating Keys & Stopping)

- **After editing `.env`** (for example, changing your API key or model), restart the assistant service:

  ```bash
  docker compose up -d --force-recreate backend
  ```

- **Stop the app while keeping your saved chat history:**

  ```bash
  docker compose down
  ```

- **Stop the app and delete all saved chat history:**

  ```bash
  docker compose down -v
  ```

!!! warning "Keep It Local"
    The local app only accepts connections from your own computer (`localhost` / `127.0.0.1`) and keeps your `.env` API key private. Do not expose port `8517` to a public network.

---

??? info "Technical details: Docker architecture, health checks, and local Python dev mode"

    ### What Runs Inside Docker

    `compose.yaml` launches two read-only containers bound exclusively to `127.0.0.1:8517`:

    - `web`: Nginx unprivileged serving the Product Landing Page, Gallery, Map, Assistant UI, and compiled `/docs/`, while proxying `/api/*` to `backend:8000`.
    - `backend`: Gunicorn + Flask running the LangGraph agent, read-only `data/tpdm.sqlite`, spatial/catalog query planes, and writable SQLite WAL session history on the named `assistant_history` volume.

    When `AI_PROVIDER=deepseek`, `ChatCompletionsProvider` automatically enables thinking mode (`reasoning_effort="high"`, `thinking: {"type": "enabled"}`, `max_tokens=4096`) and preserves `reasoning_content` across multi-step tool turns.

    Verify container readiness via the health endpoints (`GET /runtime-config.json`, `GET /api/health`) and capability probe:

    ```bash
    curl -s http://127.0.0.1:8517/api/capabilities
    ```

    For custom OpenAI-compatible models, verify tool-calling reliability with `scripts/eval_tpdm_rag.py --live` and `scripts/eval_agent.py`.

    ### Local Python Development Mode (No Docker)

    Requires Python `3.10+` (`3.12` recommended; LangGraph `1.2.12` requires Python ≥ 3.10):

    ```bash
    python -m venv .venv
    # Linux / macOS: source .venv/bin/activate
    # Windows PowerShell: .\.venv\Scripts\Activate.ps1

    pip install -e ".[dev,agent,docs]"
    ```

    Optional: compile local documentation into `site/docs` (gitignored) so `/docs/` works on the dev server:

    ```bash
    mkdocs build --strict -d site/docs
    ```

    Start the dev server (setting `SVG_CAD_SESSION_DB` to persist chats across restarts):

    ```powershell
    $env:SVG_CAD_SESSION_DB = "tmp/sessions.sqlite"
    python scripts/run_agent_prototype.py --port 8518
    ```

    Open `http://localhost:8518/assistant.html`. Note that `app.py` rejects any non-`localhost` / non-`127.0.0.1` `Host` header (`403 invalid_host`) and enforces same-origin `Origin` headers on `POST`/`PUT`/`PATCH`/`DELETE` requests (`403 invalid_origin`).

---

## Next Steps

- Walk through example questions in [How to Use the Assistant](assistant-guide.md).
- See how the app is structured in [System Overview](../assistant/architecture.md).
- Browse all settings in [Settings & Setup Options](../reference/configuration.md).
