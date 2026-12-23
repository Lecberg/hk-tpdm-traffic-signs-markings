# Updating the Data

If you only want to browse the website or run the assistant, **you never need to run the steps on this page** — all search indexes, drawings, and map tiles are already built and included.

This maintainer guide explains **when** and **how** to refresh the underlying data whenever Hong Kong Transport Department publishes updates or you want to verify more bilingual sign names.

---

## When to Run Each Update

| What Changed | What to Update |
| --- | --- |
| **New *TPDM Volume 3* PDF edition** | Rebuild the local manual search file (`data/tpdm.sqlite`) and run offline checks. |
| **New SVG drawings or Transport Department survey KML** | Regenerate DXF downloads, WebP thumbnails, map icons, map grid tiles, and browser lookup files. |
| **Verifying a new bilingual sign name** | Check the official TPDM PDF & Chinese source first, then record approval with the review script. |
| **Editing this documentation site** | Preview live locally or run a strict build check before pushing. |
| **Testing a new AI model provider** | Run the live smoke and accuracy checks before switching `.env`. |

---

## 1. Refreshing the TPDM Manual Search File

Download the new official PDF to `tmp/pdfs/TPDM_V3_2026.pdf` (this folder is kept out of Git), rebuild `data/tpdm.sqlite`, and run the zero-cost offline verification checks to confirm all chapters, key clauses, and tables parsed cleanly.

??? info "Runbook commands: rebuild `data/tpdm.sqlite`"

    ```bash
    pip install -e ".[tpdm]"
    python scripts/build_tpdm_index.py \
      --pdf tmp/pdfs/TPDM_V3_2026.pdf \
      --out data/tpdm.sqlite \
      --report data/tpdm-index-report.json

    # Zero-cost offline audit & tests
    python scripts/run_tpdm_benchmark.py --layers 1,2 --split all
    python -m pytest tests/test_tpdm_index.py tests/test_tpdm_agent.py -q
    ```

    The script writes `tpdm.sqlite.tmp` atomically, runs `ANALYZE` and `VACUUM`, and runs built-in spot checks (all 7 chapters present, `2.3.2.6`, 5-row `Table 2.3.2.1`, `2.3.2.20` code links).

---

## 2. Refreshing Drawings, Thumbnails & Map Data

Run these scripts in order whenever source SVGs (`svgs/`) or Transport Department's open-data survey map file (`DTAD_TS_ABV_PT.kmz`) change.

??? info "Runbook commands: rebuild gallery and map assets"

    ```bash
    # 1. Convert svgs/ -> site/dxfs/, copy SVGs, write site/index.json
    python scripts/build_site.py

    # 2. Pre-compress .dxf.gz sidecars for GitHub Pages (~8x smaller downloads)
    python scripts/build_dxf_gz.py

    # 3. Rasterize WebP gallery thumbnails (requires pip install -e ".[site]")
    python scripts/build_thumbs.py

    # 4. Generate tightly cropped sign plates for map markers
    python scripts/build_map_icons.py

    # 5. Partition Transport Department KML into adaptive 0.05 deg split cells
    python scripts/build_map_data.py path/to/doc.kml site/map-data

    # 6. Rebuild derived browser indexes (places.json, sign-names.json, map-codes.json, survey-counts.json)
    python scripts/build_site_indexes.py

    # 7. Verify site index consistency
    python -m pytest tests/test_site_indexes.py -q
    ```

---

## 3. Approving Human-Verified Bilingual Sign Names

Searchable bilingual names are added strictly through human verification — never from an unchecked AI guess. Currently **100** top signs are verified (covering **135,660** of **157,372** surveyed records), while the remaining **1,227** drawings stay searchable by code until reviewed.

1. Check the drawing preview and confirm its exact English and Traditional Chinese names against the official *TPDM Volume 3* PDF and Transport Department's Chinese pages.
2. Record the verified names with the approval script and rebuild the browser lookup indexes.

??? info "Runbook commands: approve a sign in `data/sign-metadata.json`"

    See `data/sign-review-queue.json` and `docs/metadata-review.md` for queued candidates.

    ```bash
    python scripts/approve_sign.py \
      --approve TS_115 \
      --name-en "No entry" \
      --name-zh-hant "不准駛入" \
      --reviewer "Your Name"

    python scripts/build_site_indexes.py
    python -m pytest tests/ -q
    ```

---

## 4. Previewing Documentation & Testing a New AI Model

??? info "Runbook commands: local docs preview and live model evaluation"

    ### Previewing This Documentation Locally

    ```bash
    pip install -e ".[docs]"

    # Live-reload authoring server
    mkdocs serve

    # Strict production build into site/docs (gitignored) for run_agent_prototype.py
    mkdocs build --strict -d site/docs
    python scripts/run_agent_prototype.py --port 8518
    ```

    ### Testing a New AI Provider

    Configure `AI_PROVIDER=custom` (with `CUSTOM_API_BASE_URL`, `CUSTOM_MODEL`, and `CUSTOM_API_KEY`) in `.env` — or add a preset in `src/svg2dxf/server/agent.py` — then validate tool calling, citations, and honest refusals:

    ```bash
    python scripts/eval_agent.py
    python scripts/eval_tpdm_rag.py --live
    python scripts/run_tpdm_benchmark.py --layers 3,4 --split dev --trials 1 --judge
    ```
