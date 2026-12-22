# 实测标志交互地图

独立页面 **实测标志交互地图（`map.html`）** 支持在浏览器中直接探索全港 **157,372** 条香港运输署实测交通标志记录，同时兼容 GitHub Pages 静态部署与本地 Docker 环境。

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../../map.html">打开独立交互地图 ↗</a>
</div>

![实测标志交互地图展示旺角 500 米内 2,080 条交通标志及按图纸分类统计](../../assets/images/map-overview.png)

---

## 1. 自适应网格切分算法（`scripts/build_map_data.py`）

全港交通标志分布极度不均——九龙核心区单个 `0.05° × 0.05°` 网格（`2283_446`）就包含 `26,413` 条记录，而全港网格中位数仅约 600 条。直接下发单一大 JSON 文件会拖垮移动端浏览器。

`build_map_data.py` 将运输署 `DTAD_TS_ABV_PT.kmz`（`doc.kml`）流式切分为按需加载的空间瓦片：

1. 将点位按 `floor(lon / 0.05)_floor(lat / 0.05)` 归桶至 `0.05°` 基础网格。
2. 对未压缩体积超过 `TARGET_BYTES = 200,000`（在线路 gzip 后约 45 KB）的稠密网格，自动寻找最小因子 `n`（上限 `8`，当前 7 个高密度市区网格拆分为 `2×2` 或 `3×3`）拆分为 `<x>_<y>_<i>-<j>.json`。
3. 生成 `site/map-data/index.json` 登记 `cells` 与 `splits`，再由 `scripts/build_site_indexes.py` 派生 `site/map-codes.json`（逐格编码统计）与 `site/survey-counts.json`（全港各编码总数）。
4. 浏览器（`map.js`、`inline-map.js`）与 Python 后端（`geo.py`）采用完全一致的网格切分公式，仅拉取与当前视口或搜索圆相交的局部文件。

---

## 2. 前端模块职责（`site/assets/map*.js`）

| 脚本 | 核心职责 |
| --- | --- |
| `site/assets/map.js` | Leaflet 图层与标记生命周期、网格分片懒加载、三级缩放渲染（聚合簇 → 颜色圆点 → 旋转 SVG 标志牌）、URL Hash（`#zoom/lat/lng`）与参数（`?lat=&lng=&r=&code=&place=`）直达链接、弹窗跳转 `gallery.html?q=<code>` |
| `site/assets/places.js` | 基于 `site/places.json` 与地政总署 `locationSearch` 的前端地名检索 |
| `site/assets/map-search.js` | 统一搜索框：同时提示地名、图纸编码与已审双语名称（`site/sign-names.json`），并检测自然语言问句以触发助手跳转 |
| `site/assets/map-panel.js` | 可拖曳半径圆（`250 m – 5 km`）、右键任意点周边检查及可折叠图纸构成侧边栏 |

---

## 3. 地图与智能助手联动

- **Docker 模式（`api_enabled: true`）：** 在地图搜索框输入自然语言问句会显示 **“Ask in Assistant tab”** 建议并跳转 `assistant.html?ask=...`；在助手内嵌小地图点击 **Open in Map tab ↗** 会将圆心、半径与图纸编码精确传递至 `map.html`。
- **GitHub Pages 静态模式（`api_enabled: false`）：** 地图零后端独立运行，自动隐藏所有助手相关控件。
