# Data & Indexing Pipelines

This maintainer guide documents the offline pipelines that build `data/tpdm.sqlite`, the static gallery/map assets, human-verified bilingual sign metadata, and the local documentation bundle.

---

## 1. Rebuilding the TPDM Volume 3 SQLite Index

Whenever Hong Kong Transport Department publishes a new edition of *TPDM Volume 3*, download the official PDF to `tmp/pdfs/TPDM_V3_2026.pdf` (gitignored) and run:

```bash
pip install -e ".[tpdm]"
python scripts/build_tpdm_index.py \
  --pdf tmp/pdfs/TPDM_V3_2026.pdf \
  --out data/tpdm.sqlite \
  --report data/tpdm-index-report.json
```

The build runs atomic temporary-file writing (`tpdm.sqlite.tmp` → `tpdm.sqlite`), `ANALYZE`, `VACUUM`, and automated spot checks (all 7 chapters present, `2.3.2.6`, 5-row `Table 2.3.2.1`, `2.3.2.20` code links). Immediately follow with the zero-cost offline Layers 1 & 2 audit:

```bash
python scripts/run_tpdm_benchmark.py --layers 1,2 --split all
python -m pytest tests/test_tpdm_index.py tests/test_tpdm_agent.py -q
```

---

## 2. Regenerating Gallery, Thumbnails, DXF-gz & Survey Map Data

Run in order whenever source SVGs (`svgs/`) or Transport Department open-data KML (`DTAD_TS_ABV_PT.kmz`) change:

```bash
# 1. Convert svgs/ -> site/dxfs/, copy SVGs, write site/index.json
python scripts/build_site.py

# 2. Pre-compress .dxf.gz sidecars for GitHub Pages (~8x smaller downloads)
python scripts/build_dxf_gz.py

# 3. Rasterize WebP gallery thumbnails (requires pip install -e ".[site]")
python scripts/build_thumbs.py

# 4. Generate tightly cropped sign plates for Leaflet map markers
python scripts/build_map_icons.py

# 5. Partition Transport Department KML into adaptive 0.05 deg split cells
python scripts/build_map_data.py path/to/doc.kml site/map-data

# 6. Rebuild derived browser indexes (places.json, sign-names.json, map-codes.json, survey-counts.json)
python scripts/build_site_indexes.py

# 7. Verify site index consistency
python -m pytest tests/test_site_indexes.py -q
```

---

## 3. Human-Verified Bilingual Sign Metadata Workflow

Public semantic search (`search_signs`) uses **only** entries with `review_status: "verified"` in `data/sign-metadata.json`. Currently **100** top signs are verified (covering `135,660` of `157,372` surveyed records); the remaining `1,227` drawings stay code-only until reviewed.

To approve a new sign from `data/sign-review-queue.json` (see also `docs/metadata-review.md`):

1. Inspect the drawing preview and confirm its exact English and Traditional Chinese names against the official TPDM Volume 3 PDF and Transport Department Chinese source. Never approve from an AI guess alone.
2. Run the approval script with the exact verified names:

   ```bash
   python scripts/approve_sign.py \
     --approve TS_115 \
     --name-en "No entry" \
     --name-zh-hant "不准駛入" \
     --reviewer "Your Name"
   ```

3. Rebuild browser indexes and re-index TPDM bilingual tags if desired:

   ```bash
   python scripts/build_site_indexes.py
   python -m pytest tests/ -q
   ```

---

## 4. Building & Previewing This Documentation Locally

```bash
pip install -e ".[docs]"

# Option A: Live-reload authoring server
mkdocs serve

# Option B: Strict production build into site/docs (gitignored) for testing with run_agent_prototype.py
mkdocs build --strict -d site/docs
python scripts/run_agent_prototype.py --port 8518
# Open http://localhost:8518/ and http://localhost:8518/docs/
```

---

## 5. Adding or Evaluating a New LLM Provider

1. Set `AI_PROVIDER=custom` with `CUSTOM_API_BASE_URL`, `CUSTOM_MODEL`, and `CUSTOM_API_KEY` in `.env` (or add a named preset to `settings` in `src/svg2dxf/server/agent.py`).
2. Confirm multi-step tool calling, citation handle adherence, and clean abstention using the evaluation scripts:

   ```bash
   python scripts/eval_agent.py
   python scripts/eval_tpdm_rag.py --live
   python scripts/run_tpdm_benchmark.py --layers 3,4 --split dev --trials 1 --judge
   ```
