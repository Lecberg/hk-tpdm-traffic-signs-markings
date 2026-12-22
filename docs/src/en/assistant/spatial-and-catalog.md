# Spatial & Catalog Subsystems

Alongside the TPDM Volume 3 SQLite index, the assistant relies on two deterministic local data planes: the **Spatial Survey Map Plane** (`places.py` + `geo.py`) and the **Drawing Catalog Plane** (`catalog.py`).

---

## 1. Place Resolution (`src/svg2dxf/server/places.py`)

`PlaceLookup` resolves English and Traditional Chinese Hong Kong place names to WGS84 points inside `HK = (22.1, 113.8, 22.65, 114.5)` using a two-tier cascade:

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PL</div>
<div>
<div class="hk-diagram-card__title">Place Resolution Cascade (places.py)</div>
<div class="hk-diagram-card__sub">Local gazetteer &amp; LRU fast paths before rate-limited HKSAR Lands Dept EPSG:2326 fallback</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>Input</span>
<span><i class="hk-dot hk-dot--teal"></i>Local &amp; Cache</span>
<span><i class="hk-dot hk-dot--green"></i>Return Exit</span>
<span><i class="hk-dot hk-dot--amber"></i>Rate Gate</span>
<span><i class="hk-dot hk-dot--purple"></i>External API &amp; CRS</span>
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

    Q(["Place Query<br/>1–120 chars"]):::inp

    subgraph LocalTier["Tier 1 · Local Fast Path"]
        direction TB
        Local["1. Local Gazetteer<br/>data/places.json<br/>(EN · 繁體 · aliases)"]:::loc
        Cache["2. In-Memory LRU Cache<br/>256 entries · 24h TTL"]:::loc
        OutLocal(["Up to 20 matches<br/>lookup_status='local'"]):::out
        OutCache(["Return cached result"]):::out
    end

    subgraph ExtTier["Tier 2 · Protected External Fallback"]
        direction LR
        Gate{{"Rate & Concurrency Gate<br/>30/min · 2 slots"}}:::gate
        Lands["3. Lands Dept API<br/>locationSearch<br/>4.0s · 1 MiB max"]:::ext
        Proj["pyproj Reprojection<br/>EPSG:2326 -> EPSG:4326"]:::ext
        Filter["HK BBox Check<br/>+ Dedup (5dp)"]:::ext
        OutExt(["Up to 10 matches<br/>lookup_status='external'"]):::out
    end

    Q --> Local
    Local -->|Hit| OutLocal
    Local -->|Miss| Cache
    Cache -->|Hit| OutCache
    Cache -->|Miss| Gate
    Gate --> Lands --> Proj --> Filter --> OutExt

    style LocalTier fill:#0e8a7d10,stroke:#14b8a6,stroke-dasharray:5 4
    style ExtTier fill:#7c3aed10,stroke:#8b5cf6,stroke-dasharray:5 4
```

</div>
</div>

### Operational Safeguards

- **Coordinate Reprojection:** Lands Department's GeoData API returns Hong Kong 1980 Grid coordinates (`x`, `y` in `EPSG:2326`). `PlaceLookup` initializes `Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)` once at startup and rounds valid outputs to 7 decimal places.
- **Ambiguity Handling in `tools.py`:** `_resolve_place()` checks exact normalized matches across `name_en`, `name_zh_hant`, and `aliases`. If exactly 1 candidate matches (or 1 exact match exists), it registers a `pN` handle silently; otherwise it triggers a `kind="place"` HITL interrupt with up to `MAX_CHOICES = 10` candidates.
- **Graceful Degradation:** Network timeouts, HTTP errors, or malformed JSON never crash the turn — they return `lookup_status: "unavailable"` or `"rate_limited"` so the agent can advise selecting a map pin instead.

---

## 2. Split-Cell Spatial Query Engine (`src/svg2dxf/server/geo.py`)

Surveyed Transport Department traffic signs (`157,372` records from `DTAD_TS_ABV_PT`) are pre-partitioned into `0.05° × 0.05°` grid cells under `site/map-data/`. Dense urban cells (such as Kowloon's `2283_446` holding `26,413` signs) are further split into `n × n` subcells (`2×2` or `3×3`, capped at `200 KB` uncompressed per file) recorded under `"splits"` in `site/map-data/index.json`.

### Query Execution (`MapData.query`)

1. **Scope Conversion (`app.py`):**
   - **Radius mode (`radius_km` in `[0.01, 5]`):** Computes a tight bounding box using `lat_delta = radius / 110.5` and `lon_delta = radius / (111.3 * cos(radians(lat)))`.
   - **Bounding-box mode:** Accepts `south`, `west`, `north`, `east` inside `HK`, capped at `0.1°` per side.
2. **Cell & Subcell Pruning:** Iterates only over grid cells `(x, y)` present in `index["cells"]` that intersect `bounds`. For split cells, checks each non-empty subcell `<i>-<j>` rectangle before reading disk.
3. **Cached Cell Loading:** `_read(key)` uses `@lru_cache(maxsize=12)` and strictly validates every `[code, lon, lat, angle]` row (finite floats, non-null string code). Missing or corrupted cells are recorded in `missing_cells` and set `data_complete: false` so both the model and UI explicitly disclose incomplete data.
4. **Exact Haversine Filtering:** Computes great-circle distance (`R = 6371.0088 km`) via `distance_km()` to filter points inside the exact circular radius.
5. **Deterministic Output:** Sorts matching rows by `(code, latitude, longitude, angle)`, computes exact `code_counts` across **all** matches (`matched_total`), truncates `returned_records` to `limit` (`50` for agent tool calls, up to `500` for direct `/api/map/query`), and attaches `available_drawings` (codes with downloadable SVG/DXF files) plus a SHA-256 `dataset_revision` hash.

---

## 3. Verified Bilingual Drawing Catalog (`src/svg2dxf/server/catalog.py`)

`Catalog` combines the generated manifest (`site/index.json`, `1,327` entries: `1,176` `TS` + `151` `RM`) with human-reviewed bilingual metadata (`data/sign-metadata.json`).

### Startup Validation

At Flask startup, `Catalog.__init__()` enforces strict data hygiene and **refuses to boot** if:

- Any metadata `code` is missing from `site/index.json` or duplicated.
- `review_status` is not `"verified"` or `"source_checked"`, or `source.url` is missing.
- Either `name_en` or `name_zh_hant` is empty or non-string, or alias lists contain non-strings.

### Metadata Visibility & Coverage

| Metadata Tier | Current Count | Public Descriptive Search? | Attached to API / Agent Responses? |
| --- | ---: | --- | --- |
| `verified` | **100** (covers `135,660 / 157,372` surveyed records) | Yes | Yes |
| `source_checked` | **0** | No (editor staging only) | No |
| `code_only` | **1,227** | By drawing code only (`TS101`, `RM1001`) | Code + viewBox + downloads only |

### Deterministic 4-Tier Search Ranking (`Catalog.search`)

Codes are normalized by stripping whitespace, underscores, and hyphens (`normalize_code("TS 101")` → `"TS101"`). Matches are ranked deterministically by `(rank, code)`:

| Rank | Match Condition |
| :---: | --- |
| `0` | Exact normalized drawing code (`TS101 == TS_101`) |
| `1` | Exact normalized text match on verified `name_en`, `name_zh_hant`, `aliases_en`, or `aliases_zh_hant` |
| `2` | Substring match on any verified bilingual name or alias |
| `3` | Substring match on normalized drawing code |
