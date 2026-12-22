# Interactive Survey Map

The standalone **Interactive Survey Map** (`map.html`) lets engineers browse all **157,372** surveyed Transport Department traffic signs across Hong Kong directly in the browser — both on the static GitHub Pages site and inside Docker.

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../map.html">Open Standalone Map ↗</a>
</div>

![Interactive map showing 2,080 surveyed signs within 500 m of Mong Kok and per-drawing breakdown](../../assets/images/map-overview.png)

---

## 1. Adaptive Grid-Cell Tiling (`scripts/build_map_data.py`)

Hong Kong's sign density is highly skewed — a single `0.05° × 0.05°` cell over Kowloon (`2283_446`) holds `26,413` signs compared to a territory median of ~600. Loading a single GeoJSON bundle would freeze mobile browsers.

Instead, `build_map_data.py` streams Transport Department's `DTAD_TS_ABV_PT.kmz` (`doc.kml`) into compact spatial tiles:

1. Buckets points into `0.05°` cells keyed `floor(lon / 0.05)_floor(lat / 0.05)`.
2. Any cell exceeding `TARGET_BYTES = 200,000` uncompressed (~45 KB gzipped on the wire) is adaptively partitioned into an `n × n` grid (`n` up to `8`; currently `2×2` or `3×3` across 7 dense urban cells) written as `<x>_<y>_<i>-<j>.json`.
3. Writes `site/map-data/index.json` recording `cells` and `splits`, plus `site/map-codes.json` (per-cell code counts) and `site/survey-counts.json` (territory-wide totals per code) via `scripts/build_site_indexes.py`.
4. Both browser (`site/assets/map.js`, `inline-map.js`) and backend (`src/svg2dxf/server/geo.py`) mirror the exact same cell-splitting arithmetic, fetching only tiles intersecting the active viewport or search circle.

---

## 2. Frontend Architecture (`site/assets/map*.js`)

| Script | Responsibility |
| --- | --- |
| `site/assets/map.js` | Leaflet canvas/marker lifecycle, lazy split-cell loader, zoom-tier rendering (clusters → colored dots → proportionally scaled rotated SVG sign plates from `site/map-icons/`), URL hash (`#zoom/lat/lng`) and query (`?lat=&lng=&r=&code=&place=`) deep links, and sign popups linking to `gallery.html?q=<code>` |
| `site/assets/places.js` | Client-side place search over `site/places.json` + Lands Dept `locationSearch` fallback |
| `site/assets/map-search.js` | Unified combobox searching places, drawing codes, and verified bilingual names (`site/sign-names.json`), plus natural-language sentence detection for Assistant hand-offs |
| `site/assets/map-panel.js` | Draggable search radius circle (`250 m – 5 km`), right-click point inspection, and collapsible per-drawing breakdown sidebar |

---

## 3. Map ↔ Assistant Integration

- **In Docker mode (`api_enabled: true`):** Typing a natural-language question into the Map search box shows an **"Ask in Assistant tab"** suggestion routing to `assistant.html?ask=...`. Clicking **Open in Map tab ↗** inside any Assistant inline mini-map passes exact coordinates, radius, and drawing code directly to `map.html`.
- **In static GitHub Pages mode (`api_enabled: false`):** The Map works completely standalone with zero backend required; `assistant.js` keeps Assistant controls hidden.
