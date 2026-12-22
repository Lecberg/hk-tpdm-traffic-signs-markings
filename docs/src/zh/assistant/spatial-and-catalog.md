# 空间检索与图纸目录

除 TPDM 第三卷 SQLite 索引外，智能体还依赖两大确定性本地数据平面：**实测标志空间查询平面**（`places.py` + `geo.py`）与 **标准图纸目录平面**（`catalog.py`）。

---

## 1. 香港地名解析（`src/svg2dxf/server/places.py`）

`PlaceLookup` 通过两级级联策略将英文与繁体中文香港地名解析为 `HK = (22.1, 113.8, 22.65, 114.5)` 范围内的 WGS84 坐标点：

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PL</div>
<div>
<div class="hk-diagram-card__title">香港地名三级解析流水线（places.py）</div>
<div class="hk-diagram-card__sub">优先命中本地地名库与进程 LRU 缓存，未命中时经限流门控回退至香港地政总署 API</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>查询入口</span>
<span><i class="hk-dot hk-dot--teal"></i>本地与缓存</span>
<span><i class="hk-dot hk-dot--green"></i>结果返回</span>
<span><i class="hk-dot hk-dot--amber"></i>限流门控</span>
<span><i class="hk-dot hk-dot--purple"></i>外部 API 与转投影</span>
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

    Q(["地名查询<br/>1–120 字符"]):::inp

    subgraph LocalTier["第一层 · 本地极速路径"]
        direction TB
        Local["1. 本地地名库<br/>data/places.json<br/>（英文、繁体及别名）"]:::loc
        Cache["2. 进程内 LRU 缓存<br/>256 条 · 24 小时 TTL"]:::loc
        OutLocal(["最多返回 20 条<br/>lookup_status='local'"]):::out
        OutCache(["直接返回缓存结果"]):::out
    end

    subgraph ExtTier["第二层 · 限流外部兜底"]
        direction LR
        Gate{{"限流与并发控制<br/>30 次/分 · 2 并发槽"}}:::gate
        Lands["3. 香港地政总署 API<br/>locationSearch<br/>4.0s · 1 MiB 上限"]:::ext
        Proj["pyproj 坐标转换<br/>EPSG:2326 -> EPSG:4326"]:::ext
        Filter["香港边界框校验<br/>+ 5 位小数去重"]:::ext
        OutExt(["最多返回 10 条<br/>lookup_status='external'"]):::out
    end

    Q --> Local
    Local -->|命中| OutLocal
    Local -->|未命中| Cache
    Cache -->|命中| OutCache
    Cache -->|未命中| Gate
    Gate --> Lands --> Proj --> Filter --> OutExt

    style LocalTier fill:#0e8a7d10,stroke:#14b8a6,stroke-dasharray:5 4
    style ExtTier fill:#7c3aed10,stroke:#8b5cf6,stroke-dasharray:5 4
```

</div>
</div>

### 运行保障机制

- **坐标投影转换：** 香港地政总署 GeoData 接口返回香港 1980 方格网坐标（`EPSG:2326`）。`PlaceLookup` 在启动时初始化 `Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)`，并将合法结果保留 7 位小数。
- **歧义判定（`tools.py`）：** `_resolve_place()` 会检查 `name_en`、`name_zh_hant` 与 `aliases` 的精确归一化匹配。仅当存在唯一匹配项（或唯一精确匹配项）时才静默注册 `pN` 句柄；否则触发 `kind="place"` 人机协同中断（最多列出 `MAX_CHOICES = 10` 个候选点）。
- **优雅降级：** 外部超时、网络断开或异常 JSON 绝不中断对话，而是返回 `lookup_status: "unavailable"` 或 `"rate_limited"`，由智能体引导用户改用地图选点。

---

## 2. 自适应网格空间查询引擎（`src/svg2dxf/server/geo.py`）

来自运输署 `DTAD_TS_ABV_PT` 的 `157,372` 条实测交通标志被预切分为 `0.05° × 0.05°` 网格文件存放于 `site/map-data/`。高密度市区网格（例如九龙 `2283_446` 单格高达 `26,413` 条）进一步自适应细分为 `2×2` 或 `3×3` 子网格（单文件未压缩上限 `200 KB`），并在 `site/map-data/index.json` 的 `"splits"` 中登记。

### 查询流程（`MapData.query`）

1. **查询范围换算（`app.py`）：**
   - **半径模式（`radius_km` ∈ `[0.01, 5]`）：** 通过 `lat_delta = radius / 110.5` 与 `lon_delta = radius / (111.3 * cos(radians(lat)))` 生成紧致外接矩形。
   - **矩形框模式：** 校验 `south`、`west`、`north`、`east` 均位于香港边界框内且单边跨度 ≤ `0.1°`。
2. **网格与子网格裁剪：** 仅遍历与 `bounds` 相交且存在于 `index["cells"]` 中的网格；若网格已拆分，则进一步按 `<i>-<j>` 子矩形裁剪，避免读取无关文件。
3. **带校验的 LRU 读取：** `_read(key)` 使用 `@lru_cache(maxsize=12)` 缓存热点分片，并逐条校验 `[code, lon, lat, angle]` 合法性。任何缺失或损坏的分片会记入 `missing_cells` 并将 `data_complete` 置为 `false`，向模型与前端透明披露数据不完整状态。
4. **精确 Haversine 距离过滤：** 使用地球平均半径 `6371.0088 km` 计算大圆距离 `distance_km()`，严格筛出圆内记录。
5. **确定性排序与统计：** 按 `(code, latitude, longitude, angle)` 稳定排序，在**全量命中记录**上统计 `matched_total` 与 `code_counts`，仅将返回的明细点位 `returned_records` 截断至 `limit`（智能体工具为 `50`，直接调用 `/api/map/query` 最高 `500`），并附带可下载图纸列表 `available_drawings` 与数据集 SHA-256 摘要 `dataset_revision`。

---

## 3. 经人工核验的双语图纸目录（`src/svg2dxf/server/catalog.py`）

`Catalog` 将自动构建的图纸清单（`site/index.json`，共 `1,327` 份：`1,176` `TS` + `151` `RM`）与人工审核的双语元数据（`data/sign-metadata.json`）组合索引。

### 启动期强校验

Flask 启动时 `Catalog.__init__()` 会严格审计数据，遇到以下任意情况立即拒绝启动：

- 元数据中出现 `site/index.json` 不存在的图纸编码或重复编码；
- `review_status` 不在 `{"verified", "source_checked"}` 集合内，或缺少权威来源 `source.url`；
- `name_en` / `name_zh_hant` 缺失或非字符串，或别名列表中包含非字符串。

### 元数据覆盖度与公开策略

| 审核层级 | 当前数量 | 是否参与语义搜索 | 是否注入 API / 智能体结果 |
| --- | ---: | --- | --- |
| `verified` | **100**（覆盖 `135,660 / 157,372` 条实测标志） | 是 | 是 |
| `source_checked` | **0** | 否（仅编审暂存） | 否 |
| `code_only` | **1,227** | 仅支持按图纸编号查询（如 `TS101`、`RM1001`） | 仅返回编号、viewBox 与下载路径 |

### 四级确定性搜索排序（`Catalog.search`）

编号归一化规则去除空格、下划线与连字符（`normalize_code("TS 101")` → `"TS101"`），结果按 `(rank, code)` 稳定排序：

| Rank | 命中条件 |
| :---: | --- |
| `0` | 归一化图纸编码精确相等（`TS101 == TS_101`） |
| `1` | 精确命中已审条目的 `name_en`、`name_zh_hant`、`aliases_en` 或 `aliases_zh_hant` |
| `2` | 子串命中已审条目的中英文名称或别名 |
| `3` | 子串命中归一化图纸编码 |
