# Drawing Gallery

The **Drawing Gallery** (`gallery.html`) is a searchable catalog of all **1,327** standard Hong Kong TPDM drawings — **1,176** Traffic Signs (`TS_*`) and **151** Road Markings (`RM_*`) — with instant **SVG** and AutoCAD-ready **DXF** downloads.

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../gallery.html">Open Standalone Gallery ↗</a>
</div>

![Drawing Gallery showing Hong Kong TPDM traffic sign previews with one-click SVG and DXF download buttons](../../assets/images/gallery-overview.png)

---

## 1. How to Browse and Download

- **Filter by category:** Switch between **All**, **Traffic Signs (`TS`)**, and **Road Markings (`RM`)**.
- **Search fast:** Type any code (`101`, `TS115`, `RM1001`) or verified sign name (*Stop*, *Give Way*, *停車*, *讓路*).
- **One-click downloads:** Every card lets you download a crisp **SVG** vector file (for documents, slides, or illustration tools) or a clean **DXF** file ready to open in AutoCAD.
- **Check real-world counts:** Whenever a traffic sign appears in Transport Department's surveyed dataset, the card shows its territory-wide count and links straight to those locations on the Interactive Sign Map.
- **Share filtered views:** URLs like `gallery.html?cat=TS&q=115` open straight to that category and search term.

---

## 2. Fast Loading & Smaller CAD Downloads

Even with 1,327 drawings on a static website, the gallery stays fast by:

- **Loading cards as you scroll** in small batches rather than rendering all 1,327 drawings at once.
- **Showing lightweight preview thumbnails** while scrolling instead of parsing heavy vector graphics off-screen.
- **Compressing large DXF files (~8× smaller)** during download and unpacking them automatically in your browser so you receive a ready-to-open `.dxf` file in a fraction of a second.

---

## 3. Working Together with the AI Assistant

- Clicking **View in gallery** on an Assistant answer opens the Gallery filtered to the exact drawing codes from that answer.
- In the local Docker app, typing a full question into the Gallery search bar displays an **Ask assistant →** button to jump straight into a new chat.

---

??? info "Technical details: incremental rendering, WebP thumbnails, and `.dxf.gz` downloads"

    1. **Incremental rendering (`site/assets/app.js`):** Fetches `site/index.json`, `site/thumbs/index.json`, and `site/survey-counts.json` in parallel, appending `BATCH = 60` cards per `IntersectionObserver` scroll step.
    2. **Pre-rasterized thumbnails (`scripts/build_thumbs.py`):** Generates lightweight WebP previews (`site/thumbs/*.webp`) using `resvg-py` + `pillow`, falling back transparently to raw SVGs if a thumbnail is missing.
    3. **Client-side gzipped DXF decompression (`site/assets/dxf-download.js`):** Because GitHub Pages does not apply HTTP `Content-Encoding: gzip` to `image/vnd.dxf` responses (complex signs like `TS_2714` reach ~924 KB uncompressed), `scripts/build_dxf_gz.py` builds `.dxf.gz` sidecars (~8× smaller). On click, `dxf-download.js` verifies the `0x1f 0x8b` gzip magic bytes, inflates via native `DecompressionStream("gzip")`, and triggers a clean `.dxf` download — falling back to plain `.dxf` on older browsers or network errors.
    4. **Assistant hand-off storage:** Clicking **View in gallery** stores target codes in `sessionStorage` (`svgcad_gallery_codes`) and invokes `window.svgCadGallery.setExactCodes()` on load; reverse hand-off routes to `assistant.html?ask=...`.
