# 地图查找与图纸目录

除了 *TPDM 第三卷* 设计手册外，助手还整合了另外两份本地香港资料：**覆盖 157,372 条实测路边标志的地图统计库**，以及 **全部 1,327 份标准交通标志与路面标记图纸目录**。

---

## 1. 查找香港地点

当你用英文或繁体中文提到香港的地区、街道或地标时，助手分两步快速定位：

1. **优先查内置本地地名表：** 先匹配香港常见区域与地标（以及 24 小时内查过的地点缓存），几乎瞬间返回。
2. **补充查询香港地政总署官方接口：** 如果本地表没有（例如具体街道或屋苑名称），会调用香港地政总署的官方地点搜索服务，把返回的香港方格坐标换算成通用 GPS 经纬度，并确认坐标确实位于香港境内。

<div class="hk-diagram-card" markdown="1">
<div class="hk-diagram-card__head">
<div class="hk-diagram-card__title-wrap">
<div class="hk-diagram-card__icon">PL</div>
<div>
<div class="hk-diagram-card__title">香港地名查找流程</div>
<div class="hk-diagram-card__sub">优先走内置地名表与缓存，未命中时再经安全限流查询地政总署官方接口</div>
</div>
</div>
<div class="hk-diagram-legend">
<span><i class="hk-dot hk-dot--blue"></i>输入地名</span>
<span><i class="hk-dot hk-dot--teal"></i>本地表与缓存</span>
<span><i class="hk-dot hk-dot--green"></i>返回结果</span>
<span><i class="hk-dot hk-dot--amber"></i>安全限流</span>
<span><i class="hk-dot hk-dot--purple"></i>地政总署查询</span>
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

    Q(["输入香港地名<br/>英文或繁体中文"]):::inp

    subgraph LocalTier["第一步 · 本地快速查找"]
        direction TB
        Local["1. 内置香港地名表<br/>（常见区域与地标）"]:::loc
        Cache["2. 近期查询缓存<br/>（保留 24 小时）"]:::loc
        OutLocal(["直接返回本地匹配"]):::out
        OutCache(["直接返回缓存结果"]):::out
    end

    subgraph ExtTier["第二步 · 官方接口补充查找"]
        direction LR
        Gate{{"超时与频率保护"}}:::gate
        Lands["3. 香港地政总署<br/>地点搜索接口"]:::ext
        Proj["香港方格坐标<br/>换算为通用经纬度"]:::ext
        Filter["校验香港范围<br/>并去除重复点"]:::ext
        OutExt(["返回官方匹配结果"]):::out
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

- **重名时请你确认：** 若一个地名对应多个候选地点且没有唯一精确匹配，助手会暂停并在小地图上标出最多 10 个带编号图钉的选项供你点选。
- **断网或超时也不崩溃：** 外部接口暂时不可用时，助手会如实说明并建议你直接在地图上点选位置。

---

## 2. 快速准确统计附近实测标志

香港运输署开放数据集共有 **157,372** 条实测交通标志记录。由于九龙等闹市密度极高，系统提前把全港切分成一个个小区域网格文件，查询时只读取与你搜索圆相交的那几个小文件。

当你查询某个半径（`10 米` 至 `5 公里`）内的标志时：

1. 系统先挑出覆盖该搜索范围的局部网格文件。
2. 逐点计算到圆心的精确地面距离，只保留落在圆圈内部的标志。
3. 汇总**全部**命中标志的精确总数与各图纸编号分布，在内嵌小地图上加载代表点位；如果某个网格文件缺失，也会明确提示，绝不隐瞒数据不完整。

---

## 3. 标准图纸目录（1,327 份标志与标记）

图纸目录收录全部 **1,327** 份香港 TPDM 标准图纸（**1,176** 份交通标志 `TS_*` 与 **151** 份道路标记 `RM_*`），每份均支持一键下载 **SVG** 与 AutoCAD **DXF** 文件。

### 经人工核验的双语名称

为了避免错误标注误导查询，只有经过人工对照香港运输署官方资料核对后的标志，才会开放中英文名称搜索：

| 名称核验级别 | 图纸数量 | 支持按名称搜索？ | 展示在助手回答中？ |
| --- | ---: | :---: | :---: |
| **已人工核验双语名称** | **100** *(覆盖 157,372 条实测记录中的 135,660 条)* | 是（英 / 繁中） | 是 |
| **仅保留编号** | **1,227** | 按编号查询（如 `TS101`、`RM1001`） | 展示编号与 SVG/DXF 下载 |

搜索会自动忽略空格、连字符和下划线（输入 `TS 101`、`TS-101` 或 `TS_101` 都能命中 `TS_101`），并按「编号精确命中 → 已核验名称精确命中 → 名称包含命中 → 编号包含命中」的顺序稳定排序。

---

??? info "技术细节：坐标转换、自适应网格切分与启动一致性校验"

    - **地名查找（`src/svg2dxf/server/places.py`）：**
      - 本地地名库：`data/places.json`（最多 `20` 条，`lookup_status="local"`）。
      - 内存 LRU 缓存：`256` 条，`24h` 过期。
      - 地政总署 `locationSearch`：`4.0 s` 超时、`1 MiB` 上限、`30 次/分`、`2` 并发，按 5 位小数去重，最多 `10` 条（`lookup_status="external"`）。
      - 坐标转换：启动时初始化 `pyproj.Transformer.from_crs("EPSG:2326", "EPSG:4326", always_xy=True)`，保留 7 位小数并校验位于 `HK = (22.1, 113.8, 22.65, 114.5)` 内。
    - **自适应网格空间查询（`src/svg2dxf/server/geo.py`）：**
      - 网格单元为 `0.05° × 0.05°`（存放在 `site/map-data/`）；高密度网格（如九龙 `2283_446` 含 `26,413` 条）进一步拆分为 `2×2` 或 `3×3` 子格（未压缩 ≤ `200 KB`），记录在 `site/map-data/index.json` 的 `"splits"` 中。
      - 半径外包框按 `lat_delta = radius / 110.5`、`lon_delta = radius / (111.3 * cos(radians(lat)))` 计算；矩形查询单边上限 `0.1°`。
      - `_read(key)` 使用 `@lru_cache(maxsize=12)` 校验 `[code, lon, lat, angle]`；缺失或损坏网格会写入 `missing_cells` 并将 `data_complete` 置为 `false`。
      - 采用精确 Haversine 球面距离（`R = 6371.0088 km`），按 `(code, latitude, longitude, angle)` 确定性排序，返回上限为 `50`（助手）/ `500`（`/api/map/query`），并附带 SHA-256 `dataset_revision`。
    - **目录启动校验与排序（`src/svg2dxf/server/catalog.py`）：**
      - 启动时若发现 `data/sign-metadata.json` 中存在不在 `site/index.json` 的编码、重复项、非法 `review_status`（非 `"verified"` / `"source_checked"`）、缺失 `source.url` 或空名称/非法别名，Flask 会直接拒绝启动。
      - 四级排序 `(rank, code)`：`0` 标准化编码精确匹配 → `1` 已核验双语名称/别名精确匹配 → `2` 名称/别名子串匹配 → `3` 编码子串匹配。
