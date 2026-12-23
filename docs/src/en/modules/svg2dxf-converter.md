# SVG to DXF Converter

Need to convert your own custom SVG traffic sign or road marking into an AutoCAD file? This project includes a standalone **SVG to DXF converter** (`svg2dxf`) that runs locally with Python `3.9+` — **no Docker and no AI key required**.

It produces clean, solid-fill **AutoCAD DXF R2010** files without overlapping double lines, tiny open gaps, or broken fill hatches.

---

## 1. Two Easy Ways to Use It

### Option A: Drag-and-Drop Local Web Page (No Commands Needed)

Install once, then launch the built-in private upload page on your own computer (`http://127.0.0.1:8517` — your files never leave your machine):

```bash
pip install -e .
svg2dxf-web
```

On Windows, you can also simply double-click `start_converter.bat`. Drag in any `.svg` file (up to `20 MB`) and download the ready-to-use `.dxf`.

### Option B: Command Line (Single File or Whole Folder)

Convert one drawing (writes `sign.dxf` right next to `sign.svg`):

```bash
svg2dxf sign.svg
```

Or batch-convert an entire folder of SVGs at once:

```bash
svg2dxf svgs/ -o out_dxfs/
```

---

## 2. How the Conversion Keeps Drawings Clean for AutoCAD

Ordinary SVG converters often leave open gaps or stacked duplicate lines that make CAD hatching fail. `svg2dxf` cleans every drawing in three steps, shown below:

![Three-stage SVG to DXF conversion diagram: reading vector shapes, cleaning overlaps and snapping gaps, and writing AutoCAD layers and solid fills](../../assets/images/svg2dxf-pipeline.svg#only-light)
![Three-stage SVG to DXF conversion diagram: reading vector shapes, cleaning overlaps and snapping gaps, and writing AutoCAD layers and solid fills](../../assets/images/svg2dxf-pipeline-dark.svg#only-dark)

1. **Read & straighten curves:** Reads all SVG shapes, applies scale/rotation transforms, flips the vertical axis to match CAD coordinates, and converts smooth curves into clean line segments.
2. **Close gaps & remove hidden overlaps:** Snaps neighboring vertices together so tiny gaps close cleanly, removes shapes completely hidden behind top layers, and keeps background fills continuous without leaving ragged holes.
3. **Write tidy AutoCAD layers & solid fills:** Organizes every color onto its own named layer (for example, `FILL_RED_FF0000`), writes true-color solid fills, and draws crisp hairline outlines that stay sharp at any zoom level.

---

??? info "Technical details: parser tolerances, Shapely region logic, CLI flags, and web API"

    ### Pipeline Internals (`src/svg2dxf/`)

    - **Stage 1 (`parser.py`):** Parses geometry via `svgelements`; recursively flattens `CubicBezier`, `QuadraticBezier`, and `Arc` segments (`_flatten_segment()`) probing chord deviation at `t = 0.25, 0.50, 0.75` until ≤ `curve_tol` (default `0.05`, max depth `16`); preserves closure, RGB fill/stroke, `stroke_width`, and `fill_rule` (`nonzero` vs. `evenodd`).
    - **Stage 2 (`geometry.py`):** Builds valid Shapely polygons (`rings_to_polygon()` + `make_valid()`), snaps vertices (`set_precision(..., grid_size=snap_tol)`, default `0.01`), runs painter's-algorithm z-order occlusion (`regions.dropped`), and preserves continuous background hatches in `regions.stack` (borrowing underlying border colors for large white areas over colored backgrounds).
    - **Stage 3 (`dxf_writer.py`):** Writes AutoCAD R2010 via `ezdxf`: layers `FILL_<CSS_COLOR>_<HEX>` and `STROKE_<CSS_COLOR>_<HEX>` with RGB `true_color` on both layer and entity, `HATCH` (`const.HATCH_STYLE_OUTERMOST`), and closed hairline `LWPOLYLINE` loops (`lineweight: 0`).

    ### CLI Flags

    ```bash
    svg2dxf svgs/ -o out_dxfs/ --scale 1.0 --curve-tol 0.05 --snap-tol 0.01
    ```

    | Flag | Default | Description |
    | --- | :---: | --- |
    | `input` | *(required)* | Single `.svg` file or directory of `.svg` files |
    | `-o`, `--output` | Beside input | Output `.dxf` path (single) or output directory (batch) |
    | `--curve-tol` | `0.05` | Max curve-flattening chord error in SVG units |
    | `--snap-tol` | `0.01` | Vertex snap grid closing micro-gaps and aligning shared edges |
    | `--scale` | `1.0` | Coordinate scale multiplier (e.g., SVG px → mm) |
    | `--stroke-as-outline` | `False` | Buffer strokes by `stroke_width` into filled bands instead of centerlines |
    | `-v`, `--verbose` | `False` | Print parser warnings (e.g., unoutlined `<text>` elements) |

    ### Local Web UI Endpoints (`src/svg2dxf/webapp.py`)

    Binds strictly to `127.0.0.1:8517` (max upload `20 MiB`). Exposes `GET /` (`src/svg2dxf/static/index.html`) and `POST /convert` (returns `application/dxf` attachment + JSON stats in the `X-Convert-Stats` header).
