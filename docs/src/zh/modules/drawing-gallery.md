# 标准图纸画廊

**标准图纸画廊**（`gallery.html`）收录全部 **1,327** 份香港 TPDM 标准图纸——包括 **1,176** 份交通标志（`TS_*`）和 **151** 份道路标记（`RM_*`）——支持快速筛选，并一键下载 **SVG** 与 AutoCAD 可用的 **DXF** 文件。

<div class="hk-back-bar">
  <a class="hk-pill-link" href="../../../gallery.html">打开独立画廊 ↗</a>
</div>

![标准图纸画廊展示香港 TPDM 交通标志预览卡片及一键 SVG / DXF 下载按钮](../../assets/images/gallery-overview.png)

---

## 1. 浏览与下载方式

- **按大类切换：** 在 **全部**、**交通标志（`TS`）** 与 **道路标记（`RM`）** 之间一键切换。
- **快速查找：** 输入编号（`101`、`TS115`、`RM1001`）或已核验双语名称（*Stop*、*Give Way*、*停車*、*讓路*）。
- **一键下载两种格式：** 每张卡片都提供清晰矢量 **SVG**（适合汇报文档与矢量排版）以及可直接导入 AutoCAD 的 **DXF** 文件。
- **直达实测地图：** 只要该交通标志在运输署实测数据中有记录，卡片就会显示全港数量，点击即可在交互地图中查看分布。
- **可分享的筛选链接：** 使用类似 `gallery.html?cat=TS&q=115` 的网址可直接定位到指定分类和搜索词。

---

## 2. 为什么 1,327 张图纸依然秒开

虽然全部运行在静态网站上，画廊仍保持流畅：

- **滚动分批加载：** 随浏览进度分批显示卡片，不会一次性渲染上千张图形。
- **轻量预览缩略图：** 列表浏览时加载极小的预览图，减轻浏览器负担。
- **自动压缩传输 DXF（体积缩小约 8 倍）：** 下载时先传输压缩版本，再由浏览器自动解压还原为可直接打开的 `.dxf` 文件。

---

## 3. 与 AI 助手联动

- 在助手回答中点击 **View in gallery**，画廊会自动只筛选展示该回答提到的图纸。
- 在本地 Docker 版中，在画廊搜索框输入完整问句时会出现 **Ask assistant →** 按钮，一键跳转助手开启新对话。

---

??? info "技术细节：增量渲染、WebP 缩略图与客户端 `.dxf.gz` 解压"

    1. **增量渲染（`site/assets/app.js`）：** 并行拉取 `site/index.json`、`site/thumbs/index.json` 与 `site/survey-counts.json`，通过 `IntersectionObserver` 每次滚动追加 `BATCH = 60` 张卡片。
    2. **预生成 WebP 缩略图（`scripts/build_thumbs.py`）：** 使用 `resvg-py` + `pillow` 生成 `site/thumbs/*.webp`，缺失时自动回退原始 SVG。
    3. **客户端 `.dxf.gz` 解压（`site/assets/dxf-download.js`）：** GitHub Pages 不对 `image/vnd.dxf` 启用 HTTP gzip（如 `TS_2714` 未压缩约 924 KB）。`scripts/build_dxf_gz.py` 预生成约缩小 8 倍的 `.dxf.gz`；点击时 `dxf-download.js` 校验 `0x1f 0x8b` 魔数并用原生 `DecompressionStream("gzip")` 解压输出 `.dxf`，旧浏览器或异常时无缝回退明文 `.dxf`。
    4. **助手联动传参：** **View in gallery** 将编码写入 `sessionStorage`（`svgcad_gallery_codes`）并在画廊加载时调用 `window.svgCadGallery.setExactCodes()`；反向提问跳转至 `assistant.html?ask=...`。
