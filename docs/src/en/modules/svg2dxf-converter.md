# `svg2dxf` CAD Converter

The repository ships a standalone, zero-Docker Python package (`src/svg2dxf/`) that converts custom SVG traffic signs and road markings into **clean, fill-ready AutoCAD DXF R2010** files without overlapping lines, open boundary gaps, or broken hatch picks.

---

## 1. Three-Stage Geometric Pipeline

![svg2dxf Three-Stage Geometric Pipeline converting vector .svg files through parser.py, geometry.py, and dxf_writer.py into DXF R2010 CAD output](../../assets/images/svg2dxf-pipeline.svg#only-light)
![svg2dxf Three-Stage Geometric Pipeline converting vector .svg files through parser.py, geometry.py, and dxf_writer.py into DXF R2010 CAD output](../../assets/images/svg2dxf-pipeline-dark.svg#only-dark)

### Stage 1 — SVG Parsing & Adaptive Flattening (`src/svg2dxf/parser.py`)

- Parses SVG geometry via `svgelements`, applying nested transforms into one absolute coordinate space and flipping the Y-axis to CAD orientation.
- Flattens `CubicBezier`, `QuadraticBezier`, and `Arc` segments recursively (`_flatten_segment()`) by probing chord deviation at `t = 0.25, 0.50, 0.75` until deviation ≤ `curve_tol` (default `0.05`, max recursion depth `16`).
- Preserves subpath closure flags, computed fill/stroke RGB tuples, `stroke_width`, and `fill_rule` (`nonzero` vs `evenodd`).

### Stage 2 — Planar Region Reconstruction (`src/svg2dxf/geometry.py`)

- Converts subpath rings into valid Shapely polygons (`rings_to_polygon()`), honoring both `evenodd` (symmetric difference) and `nonzero` winding rules and repairing self-intersections with `make_valid()`.
- Snaps vertices onto a precision grid (`set_precision(..., grid_size=snap_tol)`, default `0.01`) so micro-gaps close and adjacent color regions share identical coincident boundaries.
- Applies painter's-algorithm z-order occlusion so fully hidden shapes vanish (`regions.dropped`) and redundant strokes around filled shapes are removed.
- Maintains a stacked paint list (`regions.stack`) in document z-order so large background hatches stay continuous without glyph-shaped holes at far zoom, while large white areas over colored backgrounds borrow the underlying border color (e.g., red/white sign edge convention).

### Stage 3 — DXF R2010 Writer (`src/svg2dxf/dxf_writer.py`)

Writes clean AutoCAD R2010 entities via `ezdxf`:

- **Layer naming:** `FILL_<CSS_COLOR>_<HEX>` (e.g., `FILL_RED_FF0000`) and `STROKE_<CSS_COLOR>_<HEX>` with RGB true-color attached both to the layer and directly on each entity (`true_color`) so colors survive layer moves.
- **Solid fills:** `HATCH` entities using `const.HATCH_STYLE_OUTERMOST` with explicit external and island polyline boundary paths.
- **Crisp outlines:** Closed hairline `LWPOLYLINE` loops (`lineweight: 0`) so boundaries never fatten when zooming in CAD viewers.

---

## 2. CLI Usage (`svg2dxf`)

Install the core package (Python `3.9+`, no AI/Docker extras needed):

```bash
pip install -e .
svg2dxf sign.svg
```

Convert a single file or batch-convert an entire folder:

```bash
svg2dxf svgs/ -o out_dxfs/ --scale 1.0 --curve-tol 0.05 --snap-tol 0.01
```

| Flag | Default | Description |
| --- | :---: | --- |
| `input` | *(required)* | Single `.svg` file or directory of `.svg` files |
| `-o`, `--output` | Beside input | Output `.dxf` path (single) or output directory (batch) |
| `--curve-tol` | `0.05` | Maximum curve-flattening chord error in SVG units |
| `--snap-tol` | `0.01` | Vertex snap grid closing micro-gaps and making shared edges coincident |
| `--scale` | `1.0` | Coordinate scale multiplier (e.g., SVG px → mm) |
| `--stroke-as-outline` | `False` | Buffer strokes by `stroke_width` into filled bands instead of centerlines |
| `-v`, `--verbose` | `False` | Print parser warnings (e.g., unoutlined `<text>` elements) |

---

## 3. Standalone Local Web UI (`svg2dxf-web`)

For drag-and-drop local conversion without the CLI (runs strictly on `127.0.0.1:8517`, max upload `20 MiB`, files never leave the machine):

```bash
svg2dxf-web
# Or on Windows: double-click start_converter.bat
```

Exposes `GET /` (embedded upload page `src/svg2dxf/static/index.html`) and `POST /convert` (returns `application/dxf` attachment + JSON conversion metrics in the `X-Convert-Stats` response header).
