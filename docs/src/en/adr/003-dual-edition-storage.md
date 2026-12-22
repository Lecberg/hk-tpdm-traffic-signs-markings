# ADR-003: Dual-Edition Product/Docs Site & Split RO/RW SQLite Storage

- **Status:** Accepted
- **Scope:** `compose.yaml`, `docker/web.Dockerfile`, `docker/backend.Dockerfile`, `src/svg2dxf/server/session_store.py`, `.github/workflows/pages.yml`

## Context

The repository serves two distinct audiences:

1. **Public Web Visitors & Technical Reviewers** accessing GitHub Pages (`https://lecberg.github.io/hk-tpdm-traffic-signs-markings/`), where no backend server or LLM API key can be hosted safely.
2. **Local Traffic Engineers & Developers** running `docker compose up`, who need a hardened local AI Assistant with persistent multi-session history across container restarts and reboots.

At the same time, user chat history must remain strictly private (outside Git) and separate from the immutable `data/tpdm.sqlite` manual index inside a `read_only: true` backend container.

## Decision

1. **Unified Frontend + Runtime Feature Flag:** Serve a bilingual Product Introduction root (`site/index.html`), compiled Material for MkDocs portal (`/docs/` and `/docs/zh/`), and tucked-away static companion tools (`gallery.html`, `map.html`) from the exact same `site/` tree. Switch Assistant availability solely through `runtime-config.json` (`api_enabled: false` on GitHub Pages; overwritten to `true` by `docker/web.Dockerfile`).
2. **Split SQLite Storage Planes:** Keep `data/tpdm.sqlite` baked into the read-only image (`?mode=ro&immutable=1`) and mount a separate writable SQLite WAL database (`/var/lib/svgcad/sessions.sqlite`) on the named Docker volume `assistant_history`.
3. **Single-Worker Multi-Threaded Backend + Startup Orphan Recovery:** Run Gunicorn with `--workers 1 --threads 4` so LangGraph `InMemorySaver` HITL checkpoints stay in-process, while `SessionStore.cleanup_orphaned_waiting()` converts expired `waiting` turns to `cancelled` on restart.

## Consequences

- **Positive:** Zero drift between public and local UI codebases; zero server/hosting cost for the public site and bilingual docs; full container filesystem immutability (`read_only: true`) with durable user chat history.
- **Negative / Trade-offs:** Pending HITL choices cannot survive a mid-interrupt container restart (mitigated cleanly by orphan cleanup); scaling beyond 1 backend worker would require migrating LangGraph checkpoints from `InMemorySaver` to a SQLite/Postgres checkpointer.

## Rejected Alternatives

- **Exposing a Public Hosted LLM Backend:** Creates API key billing/abuse risk and shifts the tool away from local privacy.
- **Storing Sessions inside `data/tpdm.sqlite`:** Breaks `read_only: true` immutability and risks mixing private user chats with versioned reference data.
- **Committing Compiled MkDocs HTML into Git:** Pollutes repository diffs and git history; compiling cleanly in `pages.yml` and `web.Dockerfile` keeps the repository Markdown-only.
