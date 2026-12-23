# Why Public Site + Local App

## The Challenge

This project serves two kinds of visitors with different needs:

1. **Public web visitors** browsing the project website online — where hosting a live AI key publicly would expose the project owner to runaway API bills and abuse.
2. **Local users** running the full AI Assistant on their own computer — who want private API keys, locked-down security, and saved chat history that survives restarts without mixing personal chats into the official manual file.

## What We Chose

1. **One shared website, two modes:** Both the free public site (GitHub Pages) and the local Docker app run the exact same web pages. A single config switch turns the AI Assistant tab off on the public site and on when running locally.
2. **Two separate local data files:** The official *TPDM Volume 3* manual stays baked into the app in read-only mode, while your personal chat history lives in its own local storage volume outside Git.
3. **Simple single-process backend with clean restart recovery:** Keeping active choice prompts in memory avoids needing an extra server like Redis; if you restart mid-choice, startup cleanup marks that unfinished prompt as cancelled with a clear explanation.

## Benefits & Trade-Offs

- **Benefits:** Zero design drift between public and local websites, zero public hosting bill, strict read-only protection on the official manual, and private local chat history.
- **Trade-offs:** An open place/sign selection prompt cannot resume after a mid-prompt container restart (cleaned up cleanly on startup). Scaling to multiple server processes later would require storing active choice checkpoints in a shared database.

## Other Options We Considered

- **Hosting one public AI backend for everyone:** Creates serious API billing and abuse risk and takes privacy out of the user's hands.
- **Saving chats inside the manual database file:** Breaks read-only protection on official TPDM data and risks mixing private chats with shared reference files.
- **Checking generated HTML documentation into Git:** Clutters code history; building the site cleanly during automated deployment keeps the repository tidy.

??? info "Technical details: ADR-003 record & source scope"

    - **Status:** Accepted (`ADR-003: Dual-Edition Product/Docs Site & Split RO/RW SQLite Storage`)
    - **Scope:** `compose.yaml`, `docker/web.Dockerfile`, `docker/backend.Dockerfile`, `src/svg2dxf/server/session_store.py`, `.github/workflows/pages.yml`
    - **Implementation summary:** `runtime-config.json` toggles `api_enabled: false` (GitHub Pages `site/`) vs. `true` (Docker `web.Dockerfile`). `data/tpdm.sqlite` opens `?mode=ro&immutable=1`; `/var/lib/svgcad/sessions.sqlite` uses SQLite WAL on named volume `assistant_history`. Gunicorn runs `--workers 1 --threads 4` so LangGraph `InMemorySaver` checkpoints stay in-process, with `SessionStore.cleanup_orphaned_waiting()` running on startup.
