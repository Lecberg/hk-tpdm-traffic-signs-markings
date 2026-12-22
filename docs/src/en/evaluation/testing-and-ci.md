# Testing & CI Pipeline

Every code change is verified across three offline layers — **Python unit/integration tests**, **headless Playwright UI checks**, and **strict documentation + Docker validation** — before hitting live LLM benchmarks.

---

## 1. Automated Offline Test Suite (`tests/`)

The `pytest` suite runs completely offline (zero API keys, zero network calls) using deterministic fakes (`tests/fakes.py`) alongside the real `data/tpdm.sqlite`, `site/index.json`, and `site/map-data/` indexes.

| Test Module | Scope & What It Verifies |
| --- | --- |
| `tests/test_search_agent.py` | LangGraph state transitions, tool budgets, opaque handle enforcement, `unsupported_numbers()`, 1× repair loop, deterministic fallback |
| `tests/test_tpdm_agent.py` | TPDM RAG tool execution, citation handle expansion, clean abstention suppression, brevity gate, DeepSeek `reasoning_content` forwarding |
| `tests/test_tpdm_index.py` | `TS`/`RM` vs. `TC` extraction, borderless multiline table normalization, read-only SQLite URI queries, Cantonese glossary expansion, `/api/tpdm/*` routes |
| `tests/test_tpdm_benchmark.py` | 4-layer benchmark metric math (Recall@K, MRR, NDCG, CRAG, pass^k), Layer 1 audit invariants, judge response parsing |
| `tests/test_agent_workflow.py` | Multi-turn `/api/agent/search`, `/resume`, `/cancel`, context validation, `show_gallery` / `open_map` presentation cards |
| `tests/test_session_history.py` | SQLite WAL persistence across simulated backend restarts, `cleanup_orphaned_waiting()`, session search/rename/delete/clear, pruning |
| `tests/test_server.py` | Flask perimeter security (`Host` check, `Origin` check, cookies, `MAX_CONTENT_LENGTH`), `/api/capabilities`, `/api/signs`, `/api/map/query`, provider env validation |
| `tests/test_place_lookup.py` | Local gazetteer matching, Lands Dept mock response + `EPSG:2326 → EPSG:4326` transform, HK bbox rejection, LRU caching, rate limits |
| `tests/test_site_indexes.py` | Guarantees `site/places.json`, `site/sign-names.json`, `site/map-codes.json`, and `site/survey-counts.json` match their generators and leak zero internal reviewer fields |
| `tests/test_pipeline.py` | `svg2dxf` parser, Shapely planar region reconstruction, gap snapping, z-order occlusion, and DXF R2010 solid hatch output |
| `tests/test_webapp.py` | Standalone `svg2dxf-web` Flask upload validation and DXF download response |
| `tests/test_docs_structure.py` | Enforces 1:1 English ↔ Simplified Chinese doc parity, image link resolution, `mkdocs.yml` nav completeness, gallery relocation link integrity, and `README.md` metric sync |

Run the entire suite locally:

```bash
pip install -e ".[dev,agent,docs]"
python -m pytest tests/ -q
```

---

## 2. Offline Playwright End-to-End UI Verification

Two deterministic Playwright harnesses boot an ephemeral local Flask/static server and abort all external URLs so browser checks run offline with zero API cost:

### Docker Assistant & Landing Check (`scripts/check_agent_ui.py`)

Uses an `OfflineModel` simulator driving real LangGraph + real catalog/map data to verify:

- Product landing page (`/`) shows the Docker Assistant nav tab, keeps `gallery.html`/`map.html` out of the primary header, and renders the collapsed companion drawer.
- `map.html` reveals the Assistant nav tab and sentence hand-off suggestion.
- `assistant.html` executes spatial queries, HITL place disambiguation (`Tuen Mun`), inline Leaflet mini-maps, multi-turn follow-ups (`1 km`), multi-place comparisons (`Mong Kok` vs `Tsim Sha Tsui` — 2 inline maps in one turn), session history switching, and `RM_1001` road-marking handling.
- `gallery.html` sentence search hands off cleanly to `assistant.html?ask=...`, executes once, cleans `?ask=` from the URL, and persists across page reloads.

### Static GitHub Pages Map Check (`scripts/check_map_ui.py`)

Serves `site/` with `api_enabled: false` (mirroring GitHub Pages) to verify map cell loading, URL query deep-links (`?lat=...&lng=...&r=0.5&place=Mong+Kok`), dark theme rendering, and complete absence of Assistant UI controls in static mode.

```bash
python scripts/check_agent_ui.py
python scripts/check_map_ui.py
```

---

## 3. Live Provider Smoke Tests

Before adopting a new LLM provider or model in `.env`, validate multi-step tool calling and RAG faithfulness:

```bash
python scripts/eval_agent.py
python scripts/eval_tpdm_rag.py --live
```

---

## 4. GitHub Actions CI & Pages Workflows

| Workflow | Trigger | Checks / Artifacts |
| --- | --- | --- |
| **`.github/workflows/test.yml`** | Every push & pull request | Python 3.12 → `pip install -e '.[dev,agent,docs]'` → `pytest tests/ -q` → `mkdocs build --strict -d /tmp/docs-site` → `docker compose config --quiet` |
| **`.github/workflows/pages.yml`** | Push to `main` touching `site/**`, `docs/src/**`, `mkdocs.yml`, or `pyproject.toml` (plus manual dispatch) | Copies `site/` → `_pages/`, compiles bilingual MkDocs strictly into `_pages/docs/`, writes `.nojekyll`, and deploys via `actions/deploy-pages@v4` |
