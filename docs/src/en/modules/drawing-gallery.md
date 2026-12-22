# Drawing Gallery

The standalone **Drawing Gallery** (`gallery.html`) provides a fast, searchable catalog of all **1,327** Hong Kong TPDM standard drawings (**1,176** Traffic Signs `TS_*` and **151** Road Markings `RM_*`) with one-click **SVG** and AutoCAD-ready **DXF** downloads.

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../gallery.html">Open Standalone Gallery ↗</a>
</div>

![Gallery of Hong Kong TPDM traffic sign drawings with SVG and DXF download buttons](../../assets/images/gallery-overview.png)

---

## 1. Performance & Asset Delivery Architecture

Serving 1,327 vector drawings and multi-hundred-kilobyte CAD files cleanly over static GitHub Pages relies on three build-time and client-side optimizations:

1. **Incremental Rendering (`site/assets/app.js`):** Loads `site/index.json`, `site/thumbs/index.json`, and `site/survey-counts.json` in parallel, then appends `BATCH = 60` cards per `IntersectionObserver` scroll step with staggered transitions.
2. **Pre-Rasterized WebP Thumbnails (`scripts/build_thumbs.py`):** Renders lightweight WebP previews (`site/thumbs/*.webp`) using `resvg-py` + `pillow` so scrolling does not force the browser to parse hundreds of complex SVG DOM trees; gracefully falls back to the raw SVG if a thumbnail is missing.
3. **Client-Side Gzipped DXF Decompression (`site/assets/dxf-download.js`):** GitHub Pages does not apply HTTP `Content-Encoding: gzip` to `image/vnd.dxf` responses (making complex signs like `TS_2714` cost ~924 KB uncompressed). `scripts/build_dxf_gz.py` pre-compresses `.dxf.gz` sidecar files (~8× smaller). On click, `dxf-download.js` fetches the `.dxf.gz`, checks the `0x1f 0x8b` gzip magic bytes, inflates via the browser's native `DecompressionStream("gzip")`, and triggers a clean `.dxf` download — falling back transparently to the plain `.dxf` href on older browsers or network errors.

---

## 2. Deep Links & Assistant Integration

- **URL Filters:** `gallery.html?cat=TS&q=115` preselects the Traffic Signs tab and populates the search box on load.
- **Map Links:** Every card with surveyed records in `site/survey-counts.json` links directly to `map.html?code=TS101`.
- **Assistant `show_gallery` Hand-Off:** Clicking **View in gallery** in the Docker Assistant stores the exact drawing codes in `sessionStorage` (`svgcad_gallery_codes`) and navigates to `gallery.html`, where `window.svgCadGallery.setExactCodes()` isolates those exact drawings.
- **Reverse Hand-Off:** In Docker mode, typing a natural-language question into the Gallery search bar reveals an **Ask assistant →** button jumping straight into a fresh turn at `assistant.html?ask=...`.
