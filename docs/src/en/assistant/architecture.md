# System Architecture

This page documents the system using **arc42** sections and **C4 Model** views (Context, Containers, Components), emphasizing the dual-edition boundary, hardened Docker runtime, and three local data planes.

---

## 1. Quality Goals & Architectural Constraints

| Priority | Quality Goal | Engineering Realization |
| --- | --- | --- |
| **P1** | **Zero-Hallucination Grounding** | Opaque session handles (`p1`, `c1`, `t1`), deterministic `_verify()` number & citation checks, 1× bounded repair, and data-only UI cards (`presentation.py`). |
| **P2** | **Zero-Infrastructure Portability** | No vector database, no Redis, no external embedding runtime. All knowledge ships as static JSON split-cells and a `3.8 MB` read-only SQLite FTS5 file. |
| **P3** | **Localhost Security & Isolation** | Containers run `read_only: true`, non-root (`uid 10001`), bounded memory/PIDs, localhost-only host validation, same-origin `Origin` checks, and `HttpOnly; SameSite=Strict` cookies. |
| **P4** | **Dual-Edition Continuity** | Public GitHub Pages hosts the Product Introduction site, Bilingual Docs, and static companion previews with `api_enabled: false`; Docker enables the full AI Assistant on the exact same frontend codebase. |

---

## 2. C4 Level 1 — System Context

![C4 Level 1 System Context diagram showing Traffic Engineer browser interactions, three system editions, and external LLM and HKSAR APIs](../../assets/images/c4-system-context.svg#only-light)
![C4 Level 1 System Context diagram showing Traffic Engineer browser interactions, three system editions, and external LLM and HKSAR APIs](../../assets/images/c4-system-context-dark.svg#only-dark)

---

## 3. C4 Level 2 — Container & Deployment Topology (Docker Edition)

In Docker mode (`compose.yaml`), only `web` binds to the host loopback interface (`127.0.0.1:8517`). The `backend` container is isolated on the internal Docker bridge network and is the only process receiving LLM API keys from `.env`.

![C4 Level 2 Container and Deployment Topology showing Nginx web container, Python backend container, and persistent assistant_history SQLite WAL volume](../../assets/images/c4-container-topology.svg#only-light)
![C4 Level 2 Container and Deployment Topology showing Nginx web container, Python backend container, and persistent assistant_history SQLite WAL volume](../../assets/images/c4-container-topology-dark.svg#only-dark)

!!! warning "Single-Worker Gunicorn Design Choice"
    `docker/backend.Dockerfile` deliberately runs Gunicorn with `--workers 1 --threads 4`. LangGraph's `InMemorySaver` stores in-flight HITL interrupt checkpoints in process RAM while `SessionStore` persists completed/cancelled turns in SQLite WAL. Using 1 multi-threaded worker guarantees that `POST /api/agent/resume` always hits the exact process holding the suspended checkpoint without needing Redis.

---

## 4. C4 Level 3 — Backend Component Decomposition

![C4 Level 3 Backend Component Decomposition tree showing app.py gateway, orchestration, LLM adapter, 8-tool registry, and four local data engines](../../assets/images/c4-backend-components.svg#only-light)
![C4 Level 3 Backend Component Decomposition tree showing app.py gateway, orchestration, LLM adapter, 8-tool registry, and four local data engines](../../assets/images/c4-backend-components-dark.svg#only-dark)

---

## 5. Dual-Edition Feature Gating

Both the public GitHub Pages bundle and the Docker `web` container serve the **same** HTML/JS files from `site/`. Runtime mode is switched solely by `runtime-config.json`:

| Deployment Target | `runtime-config.json` Source | Value | Frontend Behavior |
| --- | --- | --- | --- |
| **GitHub Pages** | `site/runtime-config.json` | `{"api_enabled":false,"api_version":1}` | Assistant nav links stay `hidden`; visiting `assistant.html` directly shows a friendly Docker-edition notice; landing page shows Docker Quick Start. |
| **Local Docker** | `docker/runtime-config.json` (overwrites on image build) | `{"api_enabled":true,"api_version":1}` | `landing.js` & `assistant.js` reveal `[data-assistant-nav]`; `assistant.html` hydrates `/api/capabilities` and `/api/sessions`; Gallery & Map reveal sentence hand-off buttons. |
| **Local Python Dev** | Dynamic Flask route in `scripts/run_agent_prototype.py` | `{"api_enabled":true,"api_version":1}` | Identical to Docker mode on `http://localhost:8518`. |

---

## 6. Cross-Cutting Security Boundary

Every backend request passes through layered defenses implemented in `src/svg2dxf/server/app.py` and `docker/nginx.conf`:

1. **Host allow-list (`before_request`):** Rejects any non-`localhost` / non-`127.0.0.1` `Host` header (`403 invalid_host`), mitigating DNS rebinding attacks against local developer services.
2. **CSRF / Origin check:** On `POST`, `PUT`, `PATCH`, `DELETE`, if an `Origin` header is present, its `netloc` must exactly match `request.host` (`403 invalid_origin`).
3. **Hardened session cookies (`after_request`):** `svgcad_session` is issued with `HttpOnly`, `SameSite=Strict`, `path=/api`, `max_age=3600`, alongside `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.
4. **Payload & concurrency bounds:** `MAX_CONTENT_LENGTH = 64 KB` on the API (`21m` in Nginx), `BoundedSemaphore(2)` on concurrent LLM calls, per-session mutex locks (`429 turn_in_progress`), `5 req/min` per-session and `60 req/hr` global rate caps, and a 64-entry UUID `request_id` idempotency cache preventing duplicate LLM charges on retries.
5. **Container hardening:** `read_only: true` root filesystems on both `web` and `backend`, `noexec,nosuid` tmpfs for Nginx, `nosuid` tmpfs for backend cache, `pids_limit: 64`, `mem_limit: 1g`, and unprivileged execution (`uid 10001`).
