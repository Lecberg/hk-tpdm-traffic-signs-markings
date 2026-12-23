# Interactive Sign Map

The **Interactive Sign Map** (`map.html`) lets you explore all **157,372** surveyed Hong Kong Transport Department traffic signs right in your browser — whether you visit the public website or run the local Docker app.

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../map.html">Open Standalone Map ↗</a>
</div>

![Interactive map showing 2,080 surveyed signs within 500 m of Mong Kok and breakdown by sign code](../../assets/images/map-overview.png)

---

## 1. What You Can Do on the Map

- **Search by place, sign code, or name:** Type a Hong Kong place (*Mong Kok*, *旺角*), a drawing code (`TS101`), or a verified sign name (*Stop*, *停車*) in the top search bar.
- **Inspect any area with a draggable circle:** Adjust the search radius from `250 m` up to `5 km` and open the side panel to see an instant breakdown of every sign code inside that circle.
- **Right-click anywhere:** Drop a point anywhere in Hong Kong to inspect nearby signs immediately.
- **Street-level detail:** Zoom out to see regional clusters, zoom to district level for colored dots, and zoom to street level to see rotated traffic sign icons showing which way each sign faces. Click any sign to download its **SVG** or **DXF** drawing or jump to it in the Drawing Gallery.
- **Share exact map views:** The page URL automatically updates with your coordinates, radius, and sign filter so you can bookmark or share an exact view.

---

## 2. Why It Loads Fast Even on Phones

Urban Hong Kong packs tens of thousands of signs into dense districts like Kowloon, so loading one giant file would freeze a mobile browser. Instead, the map splits Hong Kong into small regional grid tiles and only downloads the tiles currently visible on your screen.

---

## 3. Working Together with the AI Assistant

- **On the public website:** The map works completely standalone with no install or account required.
- **In the local Docker app:** Typing a full question into the map search box shows an **Ask in Assistant tab** shortcut that sends your question straight to the Assistant. Likewise, clicking **Open in Map tab ↗** inside any Assistant mini-map opens the exact same area and sign filter here.

---

??? info "Technical details: adaptive grid tiling and map frontend scripts"

    ### Adaptive Grid-Cell Tiling (`scripts/build_map_data.py`)

    Hong Kong's sign density is highly skewed — a single `0.05° × 0.05°` cell over Kowloon (`2283_446`) holds `26,413` signs vs. a territory median of ~600. `build_map_data.py` streams Transport Department's `DTAD_TS_ABV_PT.kmz` (`doc.kml`) into compact spatial tiles:

    1. Buckets points into `0.05°` cells keyed `floor(lon / 0.05)_floor(lat / 0.05)`.
    2. Any cell exceeding `TARGET_BYTES = 200,000` uncompressed (~45 KB gzipped) is partitioned into an `n × n` grid (`n` up to `8`; currently `2×2` or `3×3` across 7 dense urban cells) written as `<x>_<y>_<i>-<j>.json`.
    3. Writes `site/map-data/index.json` (`cells` + `splits`), plus `site/map-codes.json` and `site/survey-counts.json` via `scripts/build_site_indexes.py`.
    4. Both browser (`site/assets/map.js`, `inline-map.js`) and backend (`src/svg2dxf/server/geo.py`) mirror the exact same cell-splitting arithmetic.

    ### Frontend Scripts (`site/assets/map*.js`)

    | Script | Responsibility |
    | --- | --- |
    | `site/assets/map.js` | Leaflet canvas/marker lifecycle, lazy split-cell loader, zoom-tier rendering (clusters → dots → proportionally scaled rotated SVG plates from `site/map-icons/`), URL hash (`#zoom/lat/lng`) & query (`?lat=&lng=&r=&code=&place=`) deep links, and gallery popups (`gallery.html?q=<code>`) |
    | `site/assets/places.js` | Client-side place lookup over `site/places.json` + Lands Dept `locationSearch` fallback |
    | `site/assets/map-search.js` | Unified combobox searching places, codes, and verified bilingual names (`site/sign-names.json`), plus natural-language sentence detection for Assistant hand-offs |
    | `site/assets/map-panel.js` | Draggable search radius circle (`250 m – 5 km`), right-click inspection, and collapsible per-drawing breakdown sidebar |
