# SVG 转 DXF 转换工具

如果你有自己绘制的 SVG 交通标志或道路标记，想直接放进 AutoCAD 编辑，项目自带了一款独立的本地转换工具（`svg2dxf`）。只需 Python `3.9+`，**不需要 Docker，也不需要任何 AI 密钥**。

它能输出干净的实心填充 **AutoCAD DXF R2010** 文件，不会出现重影叠线、微小断口或填充失效的问题。

---

## 1. 两种简单的使用方式

### 方式一：本地拖拽网页（不用记命令）

安装一次后，在本机启动私密拖拽转换页面（运行在 `http://127.0.0.1:8517`，文件完全不会上传到任何服务器）：

```bash
pip install -e .
svg2dxf-web
```

在 Windows 上也可以直接双击项目根目录的 `start_converter.bat`。把 `.svg` 文件（最大 `20 MB`）拖进网页，立刻下载可直接打开的 `.dxf`。

### 方式二：命令行（单文件或批量文件夹）

转换单个文件（在 `sign.svg` 同目录生成 `sign.dxf`）：

```bash
svg2dxf sign.svg
```

或一次批量转换整个文件夹：

```bash
svg2dxf svgs/ -o out_dxfs/
```

---

## 2. 转换工具如何保证 AutoCAD 图纸干净好用

普通 SVG 转换器常留下未闭合的小缝隙或层层叠压的废线，导致 CAD 里没法正常填充。`svg2dxf` 分三步把图形整理干净：

![SVG 转 DXF 三阶段处理流程图：解析矢量图形、清理重叠并闭合缝隙、按颜色分层输出 AutoCAD 实心填充](../../assets/images/svg2dxf-pipeline-zh.svg#only-light)
![SVG 转 DXF 三阶段处理流程图：解析矢量图形、清理重叠并闭合缝隙、按颜色分层输出 AutoCAD 实心填充](../../assets/images/svg2dxf-pipeline-zh-dark.svg#only-dark)

1. **读取图形并化曲为直：** 解析所有 SVG 矢量路径，处理缩放/旋转并翻转纵轴以符合 CAD 坐标系，把平滑曲线转换成精度可控的折线段。
2. **闭合微缝并清理遮挡：** 将相邻边界顶点精准吸附对齐以消除微小断口，删掉被上层完全盖住的不可见图形，同时保持底色填充连贯不破洞。
3. **按颜色分层写出 AutoCAD 实体：** 每种颜色自动放进独立命名的图层（如 `FILL_RED_FF0000`），写入真彩色实心填充和极细外轮廓线，在 CAD 中无论怎么缩放都清晰锐利。

---

??? info "技术细节：曲线容差、Shapely 平面重构、命令行参数与 Web 接口"

    ### 管线内部实现（`src/svg2dxf/`）

    - **阶段 1（`parser.py`）：** 通过 `svgelements` 解析几何；`_flatten_segment()` 在 `t = 0.25, 0.50, 0.75` 处递归细分 `CubicBezier`、`QuadraticBezier` 与 `Arc` 至弦高误差 ≤ `curve_tol`（默认 `0.05`，最大深度 `16`）；保留闭合状态、RGB 填充/描边、`stroke_width` 与 `fill_rule`（`nonzero` / `evenodd`）。
    - **阶段 2（`geometry.py`）：** 用 Shapely 生成有效多边形（`rings_to_polygon()` + `make_valid()`），经 `set_precision(..., grid_size=snap_tol)`（默认 `0.01`）吸附顶点，按画家算法遮挡剔除（`regions.dropped`），并在 `regions.stack` 中保留连贯底色填充（彩色底上的大块白色区域自动沿用底色边缘）。
    - **阶段 3（`dxf_writer.py`）：** 通过 `ezdxf` 写入 AutoCAD R2010：图层命名 `FILL_<CSS_COLOR>_<HEX>` 与 `STROKE_<CSS_COLOR>_<HEX>`，图层与实体均带 RGB `true_color`，实心填充采用 `HATCH`（`const.HATCH_STYLE_OUTERMOST`），轮廓采用闭合 `LWPOLYLINE`（`lineweight: 0`）。

    ### 命令行选项

    ```bash
    svg2dxf svgs/ -o out_dxfs/ --scale 1.0 --curve-tol 0.05 --snap-tol 0.01
    ```

    | 参数 | 默认值 | 说明 |
    | --- | :---: | --- |
    | `input` | *(必填)* | 单个 `.svg` 文件或 `.svg` 所在目录 |
    | `-o`, `--output` | 与输入同目录 | 输出 `.dxf` 路径或输出目录 |
    | `--curve-tol` | `0.05` | 曲线细分最大弦高误差（SVG 单位） |
    | `--snap-tol` | `0.01` | 顶点吸附网格精度，闭合微缝并使公共边重合 |
    | `--scale` | `1.0` | 坐标缩放倍率（如 SVG 像素转毫米） |
    | `--stroke-as-outline` | `False` | 按 `stroke_width` 将描边扩展为实心带，而非中心线 |
    | `-v`, `--verbose` | `False` | 打印解析告警（例如未转曲的 `<text>` 文本） |

    ### 本地网页转换接口（`src/svg2dxf/webapp.py`）

    仅绑定 `127.0.0.1:8517`（上传上限 `20 MiB`），提供 `GET /`（`src/svg2dxf/static/index.html`）与 `POST /convert`（返回 `application/dxf` 附件并在 `X-Convert-Stats` 头附带转换统计 JSON）。
