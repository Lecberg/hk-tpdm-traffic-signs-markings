# 标准图纸画廊

独立页面 **标准图纸画廊（`gallery.html`）** 提供全套 **1,327** 份香港 TPDM 标准图纸的快速检索与预览（包含 **1,176** 份交通标志 `TS_*` 与 **151** 份道路标记 `RM_*`），支持一键下载 **SVG** 与 AutoCAD 可用的 **DXF** 文件。

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../../gallery.html">打开独立图纸画廊 ↗</a>
</div>

![香港 TPDM 交通标志图纸画廊界面，带 SVG 与 DXF 下载按钮](../../assets/images/gallery-overview.png)

---

## 1. 静态性能与文件传输优化

在纯静态 GitHub Pages 上流畅承载 1,327 张矢量图与大体积 CAD 下载依赖三项优化：

1. **增量分批渲染（`site/assets/app.js`）：** 并行加载 `site/index.json`、`site/thumbs/index.json` 与 `site/survey-counts.json`，借助 `IntersectionObserver` 按每批 `BATCH = 60` 张卡片渐进追加。
2. **预光栅化 WebP 缩略图（`scripts/build_thumbs.py`）：** 使用 `resvg-py` + `pillow` 离线生成轻量 WebP 预览图（`site/thumbs/*.webp`），避免滚动时浏览器解析数百棵复杂 SVG DOM 树；缩略图缺失时自动回退至原 SVG。
3. **浏览器端 Gzip DXF 透明解压（`site/assets/dxf-download.js`）：** GitHub Pages 默认不对 `image/vnd.dxf` 启用 HTTP gzip 压缩（复杂标志如 `TS_2714` 原始大小达 924 KB）。`scripts/build_dxf_gz.py` 在旁侧生成压缩比约 8× 的 `.dxf.gz` 文件；用户点击下载时，`dxf-download.js` 拉取 `.dxf.gz`，校验 `0x1f 0x8b` 魔数后通过浏览器原生 `DecompressionStream("gzip")` 就地解压并保存为标准 `.dxf`；遇到不支持该 API 的旧浏览器或异常则自动回退直下原 `.dxf`。

---

## 2. 深度链接与助手双向联动

- **URL 参数预筛：** `gallery.html?cat=TS&q=115` 在加载时自动切换至交通标志分页并填入过滤词。
- **地图直达：** 凡在 `site/survey-counts.json` 中有实测记录的图纸卡片均附带直达 `map.html?code=TS101` 的入口。
- **助手 `show_gallery` 动作：** 在 Docker 助手中点击 **View in gallery** 会将精确图纸编码写入 `sessionStorage`（`svgcad_gallery_codes`）并跳转 `gallery.html`，通过 `window.svgCadGallery.setExactCodes()` 仅展示命中的图纸集合。
- **反向问句跳转：** Docker 模式下，在画廊搜索框输入自然语言问句会出现 **Ask assistant →** 按钮，直接带参进入 `assistant.html?ask=...`。
