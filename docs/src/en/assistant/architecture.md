# System Overview

This page explains how the different parts of the **Hong Kong Traffic Signs & Road Markings Assistant** fit together — from the public website anyone can browse to the private local app that runs the AI assistant on your own computer.

---

## 1. Four Guiding Principles

| Priority | Goal | How the App Achieves It |
| --- | --- | --- |
| **1** | **No Made-Up Facts** | The AI uses short reference codes instead of typing coordinates or page numbers from memory. An automatic fact-check verifies every number and citation, and all tables and map cards come straight from verified files. |
| **2** | **Simple to Run Locally** | No separate cloud database or heavy AI search server is needed. All manual clauses and map data ship as compact local files (just `3.8 MB` for the entire TPDM Volume 3 search file). |
| **3** | **Private & Local-Only** | When you run the assistant with Docker, it accepts connections only from your own computer, locks its program files as read-only, and keeps your API key and chat history private. |
| **4** | **One Shared Website** | The free public website (product guide, docs, map, and drawing gallery) and the local Docker app share the same web pages — running locally simply unlocks the AI Assistant tab. |

---

## 2. The Big Picture

The diagram below shows how you interact with the system across its three modes (the public website, the local Docker assistant, and the standalone CAD converter) and which outside services it talks to (your chosen AI provider and Hong Kong government map/place lookups).

![System overview diagram showing browser interactions, public vs local modes, and external AI and Hong Kong government services](../../assets/images/c4-system-context.svg#only-light)
![System overview diagram showing browser interactions, public vs local modes, and external AI and Hong Kong government services](../../assets/images/c4-system-context-dark.svg#only-dark)

---

## 3. How the Local Docker App Runs

When you start the app with Docker, two small isolated services run on your computer:

- **Web service (`web`):** The only part your browser connects to (`127.0.0.1:8517`). It serves the web pages, docs, drawings, and map tiles, and forwards assistant requests internally.
- **Assistant service (`backend`):** Runs privately behind the web service. It holds your AI API key from `.env`, searches the locked TPDM manual and map files, and saves your chat history in a separate local storage volume.

The diagram below shows how these two services connect on your machine.

![Local Docker deployment diagram showing the web service, assistant service, read-only manual data, and saved chat history volume](../../assets/images/c4-container-topology.svg#only-light)
![Local Docker deployment diagram showing the web service, assistant service, read-only manual data, and saved chat history volume](../../assets/images/c4-container-topology-dark.svg#only-dark)

---

## 4. Main Building Blocks Inside the Assistant

Inside the assistant service, responsibilities are split into clear parts: a web gateway that checks incoming requests, a step-by-step AI planner, an adapter for your chosen AI provider, eight dedicated lookup tools, and four local data stores (manual, places, surveyed signs, and saved chats).

![Backend building blocks diagram showing the web gateway, AI workflow, provider adapter, 8 lookup tools, and four local data stores](../../assets/images/c4-backend-components.svg#only-light)
![Backend building blocks diagram showing the web gateway, AI workflow, provider adapter, 8 lookup tools, and four local data stores](../../assets/images/c4-backend-components-dark.svg#only-dark)

---

## 5. Public Website vs. Local App

Both the public GitHub Pages site and the local Docker app serve the exact same web interface. A single tiny config flag (`api_enabled`) controls whether the AI Assistant tab is turned on:

| Where It Runs | Assistant Enabled? | What Visitors See |
| --- | :---: | --- |
| **Public Website (GitHub Pages)** | No | Product overview, bilingual documentation, standalone Interactive Sign Map, and Drawing Gallery — no install or API key required. |
| **Local Docker App (`localhost:8517`)** | Yes | Everything above **plus** the full AI Assistant tab, inline maps inside chat, saved chat history, and "Ask assistant" shortcuts on the Map and Gallery. |
| **Local Python Dev Server (`localhost:8518`)** | Yes | Same full Assistant features for developers editing the code directly. |

---

## 6. Privacy & Local Security

Because the local assistant holds your AI API key and saved chats, it applies strict local-only protections:

1. **Your computer only:** Rejects requests that do not come from `localhost` or `127.0.0.1`, protecting against external websites trying to reach your local port.
2. **Same-site protection:** Blocks other browser tabs or external websites from sending commands to your local assistant.
3. **Protected session cookies:** Browser session cookies cannot be read by scripts and are sent only back to your local app.
4. **Built-in pace limits:** Prevents runaway AI costs by capping simultaneous requests, per-minute requests, and hourly totals, and by avoiding duplicate replies if you accidentally click twice.
5. **Locked-down containers:** Both Docker services run as non-administrator users with read-only program files and strict memory limits.

??? info "Technical details: arc42/C4 notes, Gunicorn worker design, and security rules"

    - **Single-worker Gunicorn design:** `docker/backend.Dockerfile` deliberately runs Gunicorn with `--workers 1 --threads 4`. LangGraph's `InMemorySaver` stores active HITL interrupt checkpoints in process RAM while `SessionStore` persists completed and cancelled turns in SQLite WAL. Running 1 multi-threaded worker guarantees `POST /api/agent/resume` always reaches the process holding the suspended checkpoint without needing Redis.
    - **Runtime config switching:** Static GitHub Pages uses `site/runtime-config.json` (`{"api_enabled":false,"api_version":1}`). Docker overwrites it at build time with `docker/runtime-config.json` (`{"api_enabled":true,"api_version":1}`), and `scripts/run_agent_prototype.py` serves `api_enabled: true` dynamically.
    - **HTTP perimeter (`src/svg2dxf/server/app.py`, `docker/nginx.conf`):**
      - `before_request` host allow-list (`localhost` / `127.0.0.1`, else `403 invalid_host`)
      - Same-origin `Origin` `netloc` check on `POST`/`PUT`/`PATCH`/`DELETE` (`403 invalid_origin`)
      - `svgcad_session` cookie flags: `HttpOnly; SameSite=Strict; path=/api; max_age=3600`, plus `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`
      - `MAX_CONTENT_LENGTH = 64 KB` (Nginx `client_max_body_size 21m`), `BoundedSemaphore(2)` concurrent LLM slots, per-session lock (`429 turn_in_progress`), `5 req/min` per-session and `60 req/hr` global caps, and a 64-entry UUID `request_id` idempotency cache
    - **Container hardening (`compose.yaml`):** `read_only: true` root filesystems, `noexec,nosuid` tmpfs on `web`, `nosuid` tmpfs on `backend`, `pids_limit: 64`, `mem_limit: 1g`, and non-root execution (`uid 10001`).
