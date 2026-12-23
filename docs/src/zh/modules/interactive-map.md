# 实测标志交互地图

**实测标志交互地图**（`map.html`）让你在浏览器中直接浏览香港运输署全港 **157,372** 条实测交通标志点位——无论访问公开网页版还是本地 Docker 版都能直接使用。

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../map.html">打开独立地图 ↗</a>
</div>

![实测标志交互地图展示旺角 500 米范围内 2,080 条标志及各编号分布统计](../../assets/images/map-overview.png)

---

## 1. 在地图上可以做什么

- **按地名、编号或名称搜索：** 在顶部搜索框输入香港地点（如 *Mong Kok*、*旺角*）、图纸编号（`TS101`）或已核验名称（*Stop*、*停車*）。
- **拖动半径圆查看统计：** 自由拖动 `250 米` 至 `5 公里` 的搜索范围，在侧边栏实时查看圆圈内各类标志的数量分布。
- **任意位置右键点查：** 在地图上任意处右键点击，即可立即查看周边标志。
- **随缩放自动切换精细度：** 缩小时显示聚合数字，中缩放显示圆点，放大到街道级时会显示按真实朝向旋转的交通标志牌；点击任意标志即可下载 **SVG** / **DXF** 或跳转到图纸画廊。
- **可分享的精准链接：** 地址栏会自动同步坐标、半径和编号筛选条件，方便收藏或发给同事查看同一位置。

---

## 2. 为什么在手机上也很流畅

香港闹市（如九龙）在很小范围内就集中了数万个标志，如果一次性加载全港数据会让手机浏览器卡死。因此地图提前把全港切分成一个个小区域网格文件，只按需加载你屏幕范围内看到的那几块。

---

## 3. 与 AI 助手联动

- **在公开网页版：** 地图完全独立可用，无需安装或登录。
- **在本地 Docker 版：** 在地图搜索框输入完整问句时，会自动出现 **Ask in Assistant tab** 入口一键转交助手；反过来，点击助手内嵌小地图里的 **Open in Map tab ↗** 也会带着相同位置和筛选条件直接打开这里。

---

??? info "技术细节：自适应网格切分与地图前端脚本"

    ### 自适应网格切分（`scripts/build_map_data.py`）

    香港标志密度极不均匀——九龙单个 `0.05° × 0.05°` 网格（`2283_446`）就有 `26,413` 条记录，而全港中位数仅约 600 条。`build_map_data.py` 流式解析运输署 `DTAD_TS_ABV_PT.kmz`（`doc.kml`）：

    1. 按 `floor(lon / 0.05)_floor(lat / 0.05)` 划分 `0.05°` 基础网格。
    2. 未压缩体积超过 `TARGET_BYTES = 200,000`（约 45 KB gzip）的高密度网格自动细分为 `n × n` 子格（`n` 最大 `8`，当前 7 个高密度网格为 `2×2` 或 `3×3`），输出 `<x>_<y>_<i>-<j>.json`。
    3. 写入 `site/map-data/index.json`（`cells` 与 `splits`），并由 `scripts/build_site_indexes.py` 生成 `site/map-codes.json` 与 `site/survey-counts.json`。
    4. 前端（`site/assets/map.js`、`inline-map.js`）与后端（`src/svg2dxf/server/geo.py`）共享完全一致的切分算法。

    ### 前端脚本分工（`site/assets/map*.js`）

    | 脚本 | 职责 |
    | --- | --- |
    | `site/assets/map.js` | Leaflet 渲染与标记生命周期、分片懒加载、三级缩放渲染（聚合 → 圆点 → 按比例旋转的 `site/map-icons/` SVG 标志牌）、URL 锚点（`#zoom/lat/lng`）与参数直链（`?lat=&lng=&r=&code=&place=`）及画廊弹窗跳转（`gallery.html?q=<code>`） |
    | `site/assets/places.js` | 本地 `site/places.json` 检索 + 地政总署 `locationSearch` 兜底 |
    | `site/assets/map-search.js` | 融合地名、编号与已核验双语名称（`site/sign-names.json`）的统一搜索框，以及自然语言问句检测与助手跳转 |
    | `site/assets/map-panel.js` | 可拖拽搜索半径圆（`250 m – 5 km`）、右键点查与可折叠的按编号统计侧边栏 |
