# Map Search & Drawing Catalog

Alongside the *TPDM Volume 3* manual, the assistant draws on two more built-in Hong Kong datasets: a **location & surveyed sign counter** covering **157,372** roadside traffic signs, and a **drawing catalog** of all **1,327** standard signs and road markings.

---

## 1. Finding Hong Kong Places

When you ask about a district, street, or landmark in English or Traditional Chinese, the assistant finds its exact Hong Kong coordinates in two fast steps:

1. **Instant local list first:** Checks a built-in list of common Hong Kong districts and landmarks (plus a short memory cache of recent lookups).
2. **Official Lands Department lookup (fallback):** If the place is not on the local list (such as a specific road or estate), it queries the Hong Kong Lands Department's official location search service, converts the returned Hong Kong grid coordinates into standard GPS coordinates, and verifies the point falls inside Hong Kong.

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PL</div>
<div>
<div class="hk-diagram-card__title">How Hong Kong Place Search Works</div>
<div class="hk-diagram-card__sub">Checks the built-in local list and recent cache first before calling the Hong Kong Lands Department API</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>Place Name</span>
<span><i class="hk-dot hk-dot--teal"></i>Local &amp; Cache</span>
<span><i class="hk-dot hk-dot--green"></i>Result</span>
<span><i class="hk-dot hk-dot--amber"></i>Speed Limit</span>
<span><i class="hk-dot hk-dot--purple"></i>Lands Dept Lookup</span>
</div>
</div>
<div class="hk-diagram-card__body" markdown="1">

```mermaid
flowchart LR
    classDef inp fill:#2563eb24,stroke:#3b82f6,stroke-width:2px,font-weight:bold
    classDef loc fill:#0e8a7d26,stroke:#14b8a6,stroke-width:2px
    classDef gate fill:#d9770626,stroke:#f59e0b,stroke-width:2px,font-weight:bold
    classDef ext fill:#7c3aed26,stroke:#8b5cf6,stroke-width:2px
    classDef out fill:#16a34a26,stroke:#22c55e,stroke-width:2px,font-weight:bold

    Q(["Place Name<br/>EN or 繁體中文"]):::inp

    subgraph LocalTier["Step 1 · Instant Local Lookup"]
        direction TB
        Local["1. Built-in HK Places<br/>(districts &amp; landmarks)"]:::loc
        Cache["2. Recent Lookup Cache<br/>(kept for 24 hours)"]:::loc
        OutLocal(["Return local matches"]):::out
        OutCache(["Return saved result"]):::out
    end

    subgraph ExtTier["Step 2 · Official Government Fallback"]
        direction LR
        Gate{{"Safety &amp; Speed Limit"}}:::gate
        Lands["3. HK Lands Dept<br/>Location Search"]:::ext
        Proj["Convert HK Grid<br/>to Standard GPS"]:::ext
        Filter["Check Inside HK<br/>&amp; Remove Duplicates"]:::ext
        OutExt(["Return official matches"]):::out
    end

    Q --> Local
    Local -->|Found| OutLocal
    Local -->|Not found| Cache
    Cache -->|Found| OutCache
    Cache -->|Not found| Gate
    Gate --> Lands --> Proj --> Filter --> OutExt

    style LocalTier fill:#0e8a7d10,stroke:#14b8a6,stroke-dasharray:5 4
    style ExtTier fill:#7c3aed10,stroke:#8b5cf6,stroke-dasharray:5 4
```

</div>
</div>

- **When multiple places match:** If more than one location fits your query (and no single exact match stands out), the assistant pauses and lets you pick from up to 10 choices shown with numbered pins on a mini-map.
- **When internet is slow or offline:** If the external Lands Department service is unreachable, the assistant never crashes — it explains the lookup was unavailable and suggests dropping a pin on the map instead.

---

## 2. Counting Surveyed Signs Quickly and Accurately

Transport Department's open dataset contains **157,372** surveyed traffic sign records across Hong Kong. Because urban areas like Kowloon pack tens of thousands of signs into a small area, the data is split ahead of time into small regional grid files so the app only loads the tiles overlapping your search circle.

When you ask for signs within a radius (from `10 metres` up to `5 kilometres`):

1. The app selects only the grid tiles touching your search circle.
2. It calculates the exact distance from the center point to every sign in those tiles and keeps only signs inside your circle.
3. It tallies exact counts across **all** matching signs (broken down by drawing code), shows up to 50 individual records on the inline mini-map, and flags if any data tile was missing so incomplete counts are never hidden.

---

## 3. Standard Drawing Catalog (1,327 Signs & Markings)

The drawing catalog lists all **1,327** standard Hong Kong TPDM drawings (**1,176** traffic signs `TS_*` and **151** road markings `RM_*`), each with one-click **SVG** and AutoCAD **DXF** downloads.

### Human-Reviewed Bilingual Names

To make sure search never returns mislabeled signs, descriptive English and Traditional Chinese names are added **only after manual verification** against official Transport Department sources:

| Name Coverage Tier | Drawings | Searchable by Name? | Included in Assistant Answers? |
| --- | ---: | :---: | :---: |
| **Verified bilingual names** | **100** *(covers 135,660 of 157,372 surveyed signs)* | Yes (EN & 繁體中文) | Yes |
| **Code-only drawings** | **1,227** | By code (`TS101`, `RM1001`) | Code + SVG/DXF downloads |

Searches ignore spaces, hyphens, and underscores (so `TS 101`, `TS-101`, and `TS_101` all match `TS_101`), ranking exact code matches first, followed by exact verified names, partial name matches, and partial code matches.

---

??? info "Technical details: coordinate projection, split-cell grid math, and catalog startup checks"

    - **Place lookup (`src/svg2dxf/server/places.py`):**
      - Local gazetteer: `data/places.json` (up to `20` matches, `lookup_status="local"`).
      - In-memory LRU cache: `256` entries, `24h` TTL.
      - Lands Dept `locationSearch` fallback: `4.0 s` timeout, `1 MiB` max payload, `30 req/min`, `2` concurrent slots, deduplicated to 5 decimal places, up to `10` matches (`lookup_status="external"`).
      - Reprojection: `pyproj.Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)` initialized once at startup, rounded to 7 dp, checked against `HK = (22.1, 113.8, 22.65, 114.5)`.
    - **Split-cell spatial engine (`src/svg2dxf/server/geo.py`):**
      - Grid size `0.05° × 0.05°` under `site/map-data/`. Dense cells (e.g. Kowloon `2283_446` with `26,413` signs) are partitioned into `2×2` or `3×3` subcells (`≤ 200 KB` uncompressed) listed under `"splits"` in `site/map-data/index.json`.
      - Radius bounding box: `lat_delta = radius / 110.5`, `lon_delta = radius / (111.3 * cos(radians(lat)))`; bbox queries capped at `0.1°` per side inside `HK`.
      - `_read(key)` uses `@lru_cache(maxsize=12)` validating `[code, lon, lat, angle]` rows; corrupted/missing files populate `missing_cells` and set `data_complete: false`.
      - Exact Haversine filtering (`R = 6371.0088 km`), deterministic sort by `(code, latitude, longitude, angle)`, `limit = 50` (agent) / up to `500` (`/api/map/query`), plus SHA-256 `dataset_revision`.
    - **Catalog validation & ranking (`src/svg2dxf/server/catalog.py`):**
      - Refuses to boot Flask if any entry in `data/sign-metadata.json` is missing from `site/index.json`, duplicated, has invalid `review_status` (not `"verified"` or `"source_checked"`), lacks `source.url`, or has empty/non-string `name_en`/`name_zh_hant`/aliases.
      - 4-tier deterministic rank `(rank, code)`: `0` exact normalized code → `1` exact normalized verified name/alias → `2` substring on verified name/alias → `3` substring on normalized code.
