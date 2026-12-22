# `svg2dxf` CAD 转换引擎

仓库内置独立、零 Docker 依赖的 Python 工具包（`src/svg2dxf/`），可将自定义 SVG 交通标志与道路标记转换为**无重线、无微缝、自带实体填充的 AutoCAD DXF R2010** 图纸。

---

## 1. 三阶段几何重构管线

```mermaid
flowchart LR
    SVG["输入 .svg"] --> P["1. parser.py\n自适应弦误差曲线离散\n变换烘焙 + CAD Y 轴翻转"]
    P --> G["2. geometry.py\nShapely 精度网格捕捉\nfill-rule 多边形构建\n画家算法 Z 序遮挡消除"]
    G --> W["3. dxf_writer.py\nDXF R2010 模型空间\n实体 HATCH + 零线宽 LWPOLYLINE\n真彩色 FILL_* / STROKE_* 图层"]
    W --> DXF["输出 .dxf"]
```

### 阶段一 — SVG 解析与自适应曲线离散（`src/svg2dxf/parser.py`）

- 基于 `svgelements` 展开所有嵌套变换到统一绝对坐标系，并翻转 Y 轴以匹配 CAD 坐标方向。
- `_flatten_segment()` 对 `CubicBezier`、`QuadraticBezier`、`Arc` 曲线在 `t = 0.25, 0.50, 0.75` 三点递归探测最大弦偏离，直至误差 ≤ `curve_tol`（默认 `0.05`，最大递归深度 `16`）。
- 完整保留子路径闭合标记、填充/描边 RGB 颜色、`stroke_width` 与 `fill_rule`（`nonzero` / `evenodd`）。

### 阶段二 — 平面区域重构与遮挡去重（`src/svg2dxf/geometry.py`）

- `rings_to_polygon()` 按 `evenodd`（对称差）或 `nonzero` 规则构造 Shapely 多边形，并调用 `make_valid()` 自动修复自相交环。
- 通过 `set_precision(..., grid_size=snap_tol)`（默认 `0.01`）将顶点吸附到精度网格，闭合微小缝隙并使相邻色块共享完全重合的边界。
- 按文档 Z 序执行画家算法遮挡差分，剔除完全被遮挡的隐藏图元（`regions.dropped`）及与填充边界冗余的描边。
- 同时维护保留绘制堆叠顺序的 `regions.stack`，使大面积底色填充保持连续（远距缩放不因文字镂空产生锯齿），并遵循标志制图惯例令压在彩色底板上的大块白色图形借用底色作为外轮廓色。

### 阶段三 — DXF R2010 输出（`src/svg2dxf/dxf_writer.py`）

使用 `ezdxf` 写入标准 R2010 DXF：

- **语义化图层命名：** 自动映射至 `FILL_<CSS颜色名>_<HEX>`（如 `FILL_RED_FF0000`）与 `STROKE_<CSS颜色名>_<HEX>`，同时将 RGB 真彩色写入图层与实体自身（`true_color`），确保更换图层后色彩不丢失。
- **实体填充（`HATCH`）：** 采用 `const.HATCH_STYLE_OUTERMOST` 样式并显式区分外边界与岛洞路径。
- **精细边界线：** 写入闭合零线宽（`lineweight: 0`）的 `LWPOLYLINE`，防止在 CAD 视图缩放时线宽变粗遮挡细节。

---

## 2. 命令行用法（`svg2dxf`）

仅需 Python `3.9+`（无需安装 AI 或 Docker 依赖）：

```bash
pip install -e .
svg2dxf sign.svg
```

支持单文件或整目录批量转换：

```bash
svg2dxf svgs/ -o out_dxfs/ --scale 1.0 --curve-tol 0.05 --snap-tol 0.01
```

| 参数 | 默认值 | 说明 |
| --- | :---: | --- |
| `input` | *（必填）* | 单个 `.svg` 文件或包含 `.svg` 的文件夹 |
| `-o`, `--output` | 输入同目录 | 输出 `.dxf` 路径（单文件）或输出目录（批量） |
| `--curve-tol` | `0.05` | 曲线离散最大弦误差（SVG 单位） |
| `--snap-tol` | `0.01` | 顶点捕捉网格间距，用于闭合微缝与重合共享边 |
| `--scale` | `1.0` | 坐标缩放倍率（例如将 SVG 像素换算为毫米） |
| `--stroke-as-outline` | `False` | 按描边宽度将线条缓冲为填充带而非中心线 |
| `-v`, `--verbose` | `False` | 输出解析器告警（例如未转曲的 `<text>` 文本元素） |

---

## 3. 独立本地 Web 转换界面（`svg2dxf-web`）

提供无需命令行的本地拖拽转换界面（仅监听 `127.0.0.1:8517`，最大上传 `20 MiB`，文件全程不离开本机）：

```bash
svg2dxf-web
# Windows 用户也可直接双击仓库根目录的 start_converter.bat
```

提供 `GET /`（内置 `src/svg2dxf/static/index.html`）与 `POST /convert`（返回 `application/dxf` 下载附件并在 `X-Convert-Stats` 响应头中附带转换统计 JSON）。
