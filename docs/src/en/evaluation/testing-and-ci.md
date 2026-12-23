# Automated Checks

Before any update goes live, the project runs automated checks across every layer — **106 offline logic tests**, **real browser walkthrough checks**, **live AI sanity tests**, and **automatic publishing checks on GitHub**.

---

## 1. 106 Offline Logic Tests

An automated test suite verifies the core rules of the app completely offline (no internet and no AI billing needed), covering:

- **Assistant workflow & fact-checking:** Verifies step limits, reference codes, number checking, one-retry repair, and clean out-of-scope refusals.
- **TPDM manual search:** Verifies clause/table parsing, `TS`/`RM` vs. statutory `TC` code separation, Cantonese term lookups, and read-only access.
- **Place lookup & sign counting:** Verifies Hong Kong boundary checks, grid tile counts, and verified bilingual sign names.
- **Saved chats & security:** Verifies chat history survives simulated restarts, cleans up interrupted prompts, and enforces local-only access.
- **CAD converter & documentation:** Verifies clean AutoCAD DXF output, English/Chinese doc parity, working links and images, and matching headline numbers.

---

## 2. Automated Browser Click-Through Checks

Two automated browser scripts open the real web pages locally (with external internet blocked) and simulate real visitor actions:

- **Local Assistant check:** Tests the landing page, asking location questions, picking an ambiguous place (`Tuen Mun`), opening inline mini-maps, expanding a follow-up to `1 km`, comparing two districts in one turn, switching saved chats, and jumping from the Gallery or Map into the Assistant.
- **Public Map check:** Tests the static public map (no local server), verifying grid tile loading, shareable map links, dark mode, and that local-only Assistant buttons stay cleanly hidden.

---

## 3. Live AI Provider Checks

Whenever someone connects a new AI model in `.env`, two quick live scripts test whether that model can handle multi-step tool lookups, follow citation rules, and decline out-of-scope questions reliably.

---

## 4. Automatic Checks on GitHub

Every code update pushed to GitHub automatically runs:

1. **Test workflow:** Installs dependencies, runs all 106 offline tests, builds both English and Simplified Chinese documentation in strict mode (catching any broken link), and validates the Docker configuration.
2. **Website publishing workflow:** Builds the public site, Drawing Gallery, Interactive Sign Map, and bilingual docs, then publishes them to GitHub Pages.

---

??? info "Technical details: test modules, Playwright commands, and GitHub workflows"

    ### Offline `pytest` Suite (`tests/`)

    ```bash
    pip install -e ".[dev,agent,docs]"
    python -m pytest tests/ -q
    ```

    | Test Module | What It Verifies |
    | --- | --- |
    | `tests/test_search_agent.py` | LangGraph transitions, tool budgets, opaque handles, `unsupported_numbers()`, 1× repair, deterministic fallback |
    | `tests/test_tpdm_agent.py` | TPDM tool calls, handle expansion, clean abstention suppression, brevity gate, DeepSeek `reasoning_content` forwarding |
    | `tests/test_tpdm_index.py` | `TS`/`RM` vs. `TC` extraction, borderless multiline table normalization, read-only SQLite URI, Cantonese glossary, `/api/tpdm/*` |
    | `tests/test_tpdm_benchmark.py` | 4-layer benchmark math (Recall@K, MRR, NDCG, CRAG, `pass^k`), Layer 1 invariants, judge parsing |
    | `tests/test_agent_workflow.py` | Multi-turn `/api/agent/search`, `/resume`, `/cancel`, context validation, `show_gallery` / `open_map` cards |
    | `tests/test_session_history.py` | SQLite WAL restart persistence, `cleanup_orphaned_waiting()`, search/rename/delete/clear, pruning |
    | `tests/test_server.py` | Perimeter security (`Host`, `Origin`, cookies, `MAX_CONTENT_LENGTH`), `/api/capabilities`, `/api/signs`, `/api/map/query`, provider validation |
    | `tests/test_place_lookup.py` | Local gazetteer, mocked Lands Dept `EPSG:2326 → EPSG:4326`, HK bbox rejection, LRU cache, rate limits |
    | `tests/test_site_indexes.py` | Verifies generated browser indexes (`site/*.json`) match generators and strip internal reviewer fields |
    | `tests/test_pipeline.py` | `svg2dxf` parser, Shapely planar reconstruction, gap snapping, z-order occlusion, DXF R2010 solid hatch |
    | `tests/test_webapp.py` | Standalone `svg2dxf-web` Flask upload validation and DXF download response |
    | `tests/test_docs_structure.py` | 1:1 EN/ZH doc parity, image & internal link resolution, `mkdocs.yml` nav completeness, gallery relocation links, `README.md` metric sync |

    ### Offline Playwright & Live Smoke Commands

    ```bash
    # Offline headless browser harnesses (uses OfflineModel simulator, aborts external URLs)
    python scripts/check_agent_ui.py
    python scripts/check_map_ui.py

    # Live LLM provider verification
    python scripts/eval_agent.py
    python scripts/eval_tpdm_rag.py --live
    ```

    ### GitHub Actions Workflows

    - **`.github/workflows/test.yml`:** Triggered on every push/PR — Python 3.12 → `pip install -e '.[dev,agent,docs]'` → `pytest tests/ -q` → `mkdocs build --strict -d /tmp/docs-site` → `docker compose config --quiet`.
    - **`.github/workflows/pages.yml`:** Triggered on pushes to `main` touching `site/**`, `docs/src/**`, `mkdocs.yml`, or `pyproject.toml` (plus manual dispatch) — assembles `_pages/`, builds bilingual MkDocs strictly into `_pages/docs/`, writes `.nojekyll`, and deploys via `actions/deploy-pages@v4`.
