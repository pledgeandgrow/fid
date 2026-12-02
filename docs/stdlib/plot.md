[All modules](index.md)

# plot -- Fides Documentation

Plots without Python (aiml-roadmap AI55): line, scatter, bar, histogram,
heatmap (an attention map, a confusion matrix) and image plots, and the
loss curve of a training run, written as SVG and as PNG by a Fides
program alone.

The first functions of the module (`plot_line`, `plot_bar`,
`plot_scatter`, `plot_html`, ...) write SVG text directly and are kept as
they were (tests/bootstrap/test_plot*.fd compare their output byte for
byte). The functions added on Nov 28 draw into a `PlotScene`, a list of
shapes in pixel coordinates, which `plot_svg` writes as SVG and
`plot_raster` draws into pixels for `plot_png` (8-bit RGB PNG; zlib from
`compress.fd`, level 6, and CRC-32 from `compress.fd`). Text in a PNG is
drawn with the module's own 5x7 bitmap font (printable ASCII; another
character is drawn as `?`; lower case without descenders).

```fides
use plot;

var o: PlotOpts = plot_opts("Loss");          // 640 x 420, defaults below
o.log_y = true;
val s: PlotScene = plot_loss_jsonl(read_file("train.jsonl") ?? "", "step", "loss", "val_loss", o);
plot_write_svg(&s, "loss.svg");
plot_write_png(&s, "loss.png");
```

## The plots

| Function | What |
|---|---|
| `plot_line_scene(xs, ys, o)` | a line through (xs[i], ys[i]) |
| `plot_scatter_scene(xs, ys, o)` | dots |
| `plot_bar_scene(values, labels, o)` | one bar per value, from 0 |
| `plot_histogram(data, bins, o)` | `bins` equal bins over [min, max]: the counts and edges of `numpy.histogram(data, bins)` (`plot_hist_counts`, `plot_hist_edges`) |
| `plot_heatmap(values, rows, cols, row_labels, col_labels, o)` | a matrix in matplotlib's viridis (`plot_colormap`: `colormaps["viridis"](t, bytes=True)`, its 256 colors), a color bar; `o.annotate` writes each cell's value (a confusion matrix) |
| `plot_image(pixels, h, w, channels, o)` | gray (1) or RGB (3) values in [0, 1], square pixels, no smoothing; in SVG an embedded PNG |
| `plot_loss_curve(steps, train, val_steps, val_loss, o)` | training loss and, when given, validation loss (dots), a legend; `o.log_y` plots log10 |
| `plot_loss_jsonl(text, step_key, train_key, val_key, o)` | the same from lines of JSON, one object per step (`{"step": 10, "loss": 0.52}`) |

`PlotOpts` (`plot_opts(title)`): `w`, `h` (640, 420), `title`, `x_label`,
`y_label`, `annotate`, `log_y`, `color` (0xRRGGBB). Axes get ticks at 1, 2
or 5 times a power of ten and a 5% margin around the data. A scene can be
built by hand too: `plot_scene(w, h)`, `plot_add_line / _rect / _circle /
_text / _poly / _image`.

Output: `plot_svg(&s) -> str`, `plot_raster(&s) -> Vec<i64>` (0xRRGGBB
row by row), `plot_png(&s)` / `plot_png_pixels(px, w, h, level)` (level 0
stores, 1..9 compress), `plot_write_svg`, `plot_write_png`,
`plot_base64`.

## What they look like

Written by `tests/ml/plot/plot_demo.fd` (emit and ccompile write the same
bytes); the SVG on the left as a browser draws it, the PNG on the right.

| | SVG | PNG |
|---|---|---|
| line | ![](plot/line.svg) | ![](plot/line.png) |
| scatter | ![](plot/scatter.svg) | ![](plot/scatter.png) |
| bar | ![](plot/bar.svg) | ![](plot/bar.png) |
| histogram | ![](plot/histogram.svg) | ![](plot/histogram.png) |
| heatmap (attention) | ![](plot/heatmap.svg) | ![](plot/heatmap.png) |
| heatmap (confusion matrix) | ![](plot/confusion.svg) | ![](plot/confusion.png) |
| image (gray) | ![](plot/image.svg) | ![](plot/image.png) |
| image (RGB) | ![](plot/image_rgb.svg) | ![](plot/image_rgb.png) |
| loss curve | ![](plot/loss.svg) | ![](plot/loss.png) |
| loss curve, log y | ![](plot/loss_log.svg) | ![](plot/loss_log.png) |

The loss curves are those of a logistic regression the demo trains itself
(300 steps of gradient descent, logged as `plot/loss.jsonl`), not the
MNIST runs of AI86, which do not exist yet.

## Tests

- `tests/ml/test_plot.fd` (123 cases; oracle `plot.json` from
  `gen_plot.py`): histogram counts and edges against `numpy.histogram`
  (values on edges, equal values, -0.0), viridis against matplotlib, base64
  against Python, a stored PNG byte for byte against one Python builds with
  `struct` and `zlib`, a level-6 PNG's IDAT inflated back, a 1:1 image
  rasterized to its own pixels, number formatting and SVG escaping. Passes
  on run, ccompile and emit.
- `bash tests/ml/plot/check.sh`: builds the demo on emit and ccompile;
  every SVG parses as XML, every PNG decodes with PIL to the pixels the
  program drew (its .ppm), and the two backends write the same bytes.

## API

- [plot_debug_header](#plot_debug_header) (function)
- [plot_debug_frame](#plot_debug_frame) (function)
- [plot_debug_combined](#plot_debug_combined) (function)
- [plot_line](#plot_line) (function)
- [plot_bar](#plot_bar) (function)
- [plot_scatter](#plot_scatter) (function)
- [plot_to_file](#plot_to_file) (function)
- [plot_html](#plot_html) (function)
- [plot_render_html](#plot_render_html) (function)
- [PlotOpts](#PlotOpts) (struct)
- [PlotScene](#PlotScene) (struct)
- [PLOT_START](#PLOT_START) (const)
- [PLOT_MIDDLE](#PLOT_MIDDLE) (const)
- [PLOT_END](#PLOT_END) (const)
- [PLOT_BLUE](#PLOT_BLUE) (const)
- [PLOT_ORANGE](#PLOT_ORANGE) (const)
- [PLOT_GREEN](#PLOT_GREEN) (const)
- [PLOT_RED](#PLOT_RED) (const)
- [PLOT_GRAY](#PLOT_GRAY) (const)
- [PLOT_LIGHT](#PLOT_LIGHT) (const)
- [PLOT_BLACK](#PLOT_BLACK) (const)
- [PLOT_WHITE](#PLOT_WHITE) (const)
- [plot_opts](#plot_opts) (function)
- [plot_scene](#plot_scene) (function)
- [plot_items](#plot_items) (function)
- [plot_add_line](#plot_add_line) (function)
- [plot_add_rect](#plot_add_rect) (function)
- [plot_add_circle](#plot_add_circle) (function)
- [plot_add_text](#plot_add_text) (function)
- [plot_add_poly](#plot_add_poly) (function)
- [plot_add_image](#plot_add_image) (function)
- [plot_fmt_fixed](#plot_fmt_fixed) (function)
- [plot_hex_color](#plot_hex_color) (function)
- [plot_colormap](#plot_colormap) (function)
- [plot_gray](#plot_gray) (function)
- [plot_line_scene](#plot_line_scene) (function)
- [plot_scatter_scene](#plot_scatter_scene) (function)
- [plot_bar_scene](#plot_bar_scene) (function)
- [plot_hist_edges](#plot_hist_edges) (function)
- [plot_hist_counts](#plot_hist_counts) (function)
- [plot_histogram](#plot_histogram) (function)
- [plot_heatmap](#plot_heatmap) (function)
- [plot_image](#plot_image) (function)
- [plot_loss_curve](#plot_loss_curve) (function)
- [plot_loss_jsonl](#plot_loss_jsonl) (function)
- [plot_svg](#plot_svg) (function)
- [plot_base64](#plot_base64) (function)
- [plot_raster](#plot_raster) (function)
- [plot_png_pixels](#plot_png_pixels) (function)
- [plot_png](#plot_png) (function)
- [plot_write_svg](#plot_write_svg) (function)
- [plot_write_png](#plot_write_png) (function)

## plot_debug_header

The SVG header alone (for testing and custom charts).

```fides
pub fn plot_debug_header(title: str) -> str {
```

**Parameters:**

- `title`: `str`

**Returns:** `str`

*Defined at line 121*

---

## plot_debug_frame

The axes and labels alone (for testing and custom charts).

```fides
pub fn plot_debug_frame(x_label: str, y_label: str) -> str {
```

**Parameters:**

- `x_label`: `str`
- `y_label`: `str`

**Returns:** `str`

*Defined at line 126*

---

## plot_debug_combined

An empty chart: header, frame and closing tag.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
val s = plot_debug_combined("T", "x", "y");
assert(str_starts_with(s, "<svg"));
assert(str_ends_with(s, "</svg>\n"));
var xs: Vec<f64> = Vec::new();
xs.push(0.0); xs.push(1.0); xs.push(2.0);
var ys: Vec<f64> = Vec::new();
ys.push(1.0); ys.push(4.0); ys.push(9.0);
val line = plot_line(xs, ys, "squares", "n", "n*n");
assert(str_contains(line, "squares"));
assert(str_contains(plot_html(line, "page"), "<svg"));
```

```fides
pub fn plot_debug_combined(title: str, x_label: str, y_label: str) -> str {
```

**Parameters:**

- `title`: `str`
- `x_label`: `str`
- `y_label`: `str`

**Returns:** `str`

*Defined at line 143*

---

## plot_line

Generate an SVG line plot from two data series.
data_x and data_y must be the same length (Vec<f64>).

```fides
pub fn plot_line(data_x: Vec<f64>, data_y: Vec<f64>, title: str, x_label: str, y_label: str) -> str {
```

**Parameters:**

- `data_x`: `Vec<f64>`
- `data_y`: `Vec<f64>`
- `title`: `str`
- `x_label`: `str`
- `y_label`: `str`

**Returns:** `str`

*Defined at line 179*

---

## plot_bar

Generate an SVG bar chart from values and labels.
data is Vec<f64>, labels is Vec<str>.

```fides
pub fn plot_bar(data: Vec<f64>, labels: Vec<str>, title: str) -> str {
```

**Parameters:**

- `data`: `Vec<f64>`
- `labels`: `Vec<str>`
- `title`: `str`

**Returns:** `str`

*Defined at line 235*

---

## plot_scatter

Generate an SVG scatter plot from two data series.
data_x and data_y must be the same length (Vec<f64>).

```fides
pub fn plot_scatter(data_x: Vec<f64>, data_y: Vec<f64>, title: str) -> str {
```

**Parameters:**

- `data_x`: `Vec<f64>`
- `data_y`: `Vec<f64>`
- `title`: `str`

**Returns:** `str`

*Defined at line 292*

---

## plot_to_file

Write an SVG string to a file.

```fides
pub fn plot_to_file(svg: str, path: str) -> void {
```

**Parameters:**

- `svg`: `str`
- `path`: `str`

**Returns:** `void`

*Defined at line 332*

---

## plot_html

Wrap an SVG string in a full HTML document.

```fides
pub fn plot_html(svg: str, title: str) -> str {
```

**Parameters:**

- `svg`: `str`
- `title`: `str`

**Returns:** `str`

*Defined at line 337*

---

## plot_render_html

Wrap an SVG string in HTML and write it to a file.

```fides
pub fn plot_render_html(svg: str, title: str, path: str) -> void {
```

**Parameters:**

- `svg`: `str`
- `title`: `str`
- `path`: `str`

**Returns:** `void`

*Defined at line 350*

---

## PlotOpts

Options of the scene plots; plot_opts gives the defaults.

```fides
pub struct PlotOpts {
```

**Fields:**

| Name | Type |
|------|------|
| `w` | `i64` |
| `h` | `i64` |
| `title` | `str` |
| `x_label` | `str` |
| `y_label` | `str` |
| `annotate` | `bool` |
| `log_y` | `bool` |
| `color` | `i64` |

*Defined at line 378*

---

## PlotScene

A drawing in pixel coordinates (origin top left), as parallel lists:
item i is kind[i] with its coordinates, colors, width and text.

```fides
pub struct PlotScene {
```

**Fields:**

| Name | Type |
|------|------|
| `w` | `i64` |
| `h` | `i64` |
| `kind` | `Vec<i64>` |
| `x0` | `Vec<f64>` |
| `y0` | `Vec<f64>` |
| `x1` | `Vec<f64>` |
| `y1` | `Vec<f64>` |
| `fill` | `Vec<i64>` |
| `stroke` | `Vec<i64>` |
| `sw` | `Vec<i64>` |
| `a1` | `Vec<i64>` |
| `a2` | `Vec<i64>` |
| `a3` | `Vec<i64>` |
| `txt` | `Vec<str>` |
| `pts` | `Vec<f64>` |
| `img` | `Vec<i64>` |

*Defined at line 391*

---

## PLOT_START

Text anchors of plot_add_text.

```fides
pub const PLOT_START: i64 = 0;
```

*Defined at line 418*

---

## PLOT_MIDDLE

```fides
pub const PLOT_MIDDLE: i64 = 1;
```

*Defined at line 419*

---

## PLOT_END

```fides
pub const PLOT_END: i64 = 2;
```

*Defined at line 420*

---

## PLOT_BLUE

Colors as 0xRRGGBB.

```fides
pub const PLOT_BLUE: i64 = 0x1f77b4;
```

*Defined at line 423*

---

## PLOT_ORANGE

```fides
pub const PLOT_ORANGE: i64 = 0xff7f0e;
```

*Defined at line 424*

---

## PLOT_GREEN

```fides
pub const PLOT_GREEN: i64 = 0x2ca02c;
```

*Defined at line 425*

---

## PLOT_RED

```fides
pub const PLOT_RED: i64 = 0xd62728;
```

*Defined at line 426*

---

## PLOT_GRAY

```fides
pub const PLOT_GRAY: i64 = 0x808080;
```

*Defined at line 427*

---

## PLOT_LIGHT

```fides
pub const PLOT_LIGHT: i64 = 0xe6e6e6;
```

*Defined at line 428*

---

## PLOT_BLACK

```fides
pub const PLOT_BLACK: i64 = 0x000000;
```

*Defined at line 429*

---

## PLOT_WHITE

```fides
pub const PLOT_WHITE: i64 = 0xffffff;
```

*Defined at line 430*

---

## plot_opts

The default options: 640x420 pixels, the title, no axis labels.

```fides
pub fn plot_opts(title: str) -> PlotOpts {
```

**Parameters:**

- `title`: `str`

**Returns:** `PlotOpts`

*Defined at line 433*

---

## plot_scene

An empty scene with a white background.

```fides
pub fn plot_scene(w: i64, h: i64) -> PlotScene {
```

**Parameters:**

- `w`: `i64`
- `h`: `i64`

**Returns:** `PlotScene`

*Defined at line 438*

---

## plot_items

The number of items in a scene.

```fides
pub fn plot_items(s: &PlotScene) -> i64 {
```

**Parameters:**

- `s`: `&PlotScene`

**Returns:** `i64`

*Defined at line 445*

---

## plot_add_line

A line from (x0, y0) to (x1, y1).

```fides
pub fn plot_add_line(s: &mut PlotScene, x0: f64, y0: f64, x1: f64, y1: f64, color: i64, width: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `x0`: `f64`
- `y0`: `f64`
- `x1`: `f64`
- `y1`: `f64`
- `color`: `i64`
- `width`: `i64`

*Defined at line 465*

---

## plot_add_rect

A rectangle (x, y, width, height); fill or stroke -1 for none.

```fides
pub fn plot_add_rect(s: &mut PlotScene, x: f64, y: f64, w: f64, h: f64, fill: i64, stroke: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `x`: `f64`
- `y`: `f64`
- `w`: `f64`
- `h`: `f64`
- `fill`: `i64`
- `stroke`: `i64`

*Defined at line 470*

---

## plot_add_circle

A filled circle.

```fides
pub fn plot_add_circle(s: &mut PlotScene, cx: f64, cy: f64, r: f64, fill: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `cx`: `f64`
- `cy`: `f64`
- `r`: `f64`
- `fill`: `i64`

*Defined at line 475*

---

## plot_add_text

Text whose baseline is at y; anchor PLOT_START, PLOT_MIDDLE or
PLOT_END; `vertical` turns it to read upwards (an axis label).

```fides
pub fn plot_add_text(s: &mut PlotScene, x: f64, y: f64, t: str, size: i64, anchor: i64, vertical: bool, color: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `x`: `f64`
- `y`: `f64`
- `t`: `str`
- `size`: `i64`
- `anchor`: `i64`
- `vertical`: `bool`
- `color`: `i64`

*Defined at line 481*

---

## plot_add_poly

A polyline through the points xs[i], ys[i] (pixel coordinates).

```fides
pub fn plot_add_poly(s: &mut PlotScene, xs: &Vec<f64>, ys: &Vec<f64>, color: i64, width: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `xs`: `&Vec<f64>`
- `ys`: `&Vec<f64>`
- `color`: `i64`
- `width`: `i64`

*Defined at line 490*

---

## plot_add_image

An image of iw x ih pixels (0xRRGGBB, row by row) drawn into the
rectangle (x, y, w, h), each pixel a block (no smoothing).

```fides
pub fn plot_add_image(s: &mut PlotScene, x: f64, y: f64, w: f64, h: f64, pixels: &Vec<i64>, iw: i64, ih: i64) {
```

**Parameters:**

- `s`: `&mut PlotScene`
- `x`: `f64`
- `y`: `f64`
- `w`: `f64`
- `h`: `f64`
- `pixels`: `&Vec<i64>`
- `iw`: `i64`
- `ih`: `i64`

*Defined at line 503*

---

## plot_fmt_fixed

v with `dec` digits after the point (rounded half away from zero).


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(plot_fmt_fixed(3.14159, 2), "3.14");
assert_eq(plot_fmt_fixed(-0.5, 0), "-1");
assert_eq(plot_fmt_fixed(2.0, 1), "2.0");
assert_eq(plot_fmt_fixed(-0.04, 1), "0.0");
```

```fides
pub fn plot_fmt_fixed(v: f64, dec: i64) -> str {
```

**Parameters:**

- `v`: `f64`
- `dec`: `i64`

**Returns:** `str`

*Defined at line 545*

---

## plot_hex_color

A color as "#rrggbb".

```fides
pub fn plot_hex_color(c: i64) -> str {
```

**Parameters:**

- `c`: `i64`

**Returns:** `str`

*Defined at line 603*

---

## plot_colormap

The viridis color of t in [0, 1] as matplotlib maps it to bytes
(colormaps["viridis"](t, bytes=True)): entry floor(t * 256) of the
256 colors, t < 0 the first, t >= 1 the last; a NaN gives the first.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(plot_colormap(0.0), 0x440154);
assert_eq(plot_colormap(1.0), 0xfde724);
assert_eq(plot_colormap(0.5), 0x20908c);
```

```fides
pub fn plot_colormap(t: f64) -> i64 {
```

**Parameters:**

- `t`: `f64`

**Returns:** `i64`

*Defined at line 647*

---

## plot_gray

Gray of v in [0, 1] (clamped) as 0xRRGGBB.

```fides
pub fn plot_gray(v: f64) -> i64 {
```

**Parameters:**

- `v`: `f64`

**Returns:** `i64`

*Defined at line 673*

---

## plot_line_scene

A line plot of ys against xs.

```fides
pub fn plot_line_scene(xs: Vec<f64>, ys: Vec<f64>, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `xs`: `Vec<f64>`
- `ys`: `Vec<f64>`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 851*

---

## plot_scatter_scene

A scatter plot of (xs[i], ys[i]).

```fides
pub fn plot_scatter_scene(xs: Vec<f64>, ys: Vec<f64>, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `xs`: `Vec<f64>`
- `ys`: `Vec<f64>`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 869*

---

## plot_bar_scene

A bar chart, one bar per value, labelled below.

```fides
pub fn plot_bar_scene(values: Vec<f64>, labels: Vec<str>, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `values`: `Vec<f64>`
- `labels`: `Vec<str>`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 885*

---

## plot_hist_edges

The bin edges of plot_hist_counts: bins + 1 values from min to max of
the data (numpy.histogram's default range; [x - 0.5, x + 0.5] when all
values are x).

```fides
pub fn plot_hist_edges(data: Vec<f64>, bins: i64) -> Vec<f64> {
```

**Parameters:**

- `data`: `Vec<f64>`
- `bins`: `i64`

**Returns:** `Vec<f64>`

*Defined at line 928*

---

## plot_hist_counts

The counts of `bins` equal bins over [min, max] of the data, as
numpy.histogram(data, bins) counts them: each bin holds its left edge,
the last also its right edge; NaNs are not counted.

```fides
pub fn plot_hist_counts(data: Vec<f64>, bins: i64) -> Vec<i64> {
```

**Parameters:**

- `data`: `Vec<f64>`
- `bins`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 950*

---

## plot_histogram

A histogram of the data in `bins` equal bins.

```fides
pub fn plot_histogram(data: Vec<f64>, bins: i64, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `data`: `Vec<f64>`
- `bins`: `i64`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 981*

---

## plot_heatmap

A heatmap of a rows x cols matrix (row by row): an attention map, or a
confusion matrix with o.annotate (each cell's value written in it).
Colors are viridis from the smallest value to the largest; a color bar
at the right shows the scale. Labels may be empty.

```fides
pub fn plot_heatmap(values: Vec<f64>, rows: i64, cols: i64, row_labels: Vec<str>, col_labels: Vec<str>, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `values`: `Vec<f64>`
- `rows`: `i64`
- `cols`: `i64`
- `row_labels`: `Vec<str>`
- `col_labels`: `Vec<str>`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 1009*

---

## plot_image

An image of h x w pixels, `channels` 1 (gray) or 3 (RGB) values per
pixel in [0, 1] (clamped), row by row; drawn as large as fits, square
pixels, no smoothing.

```fides
pub fn plot_image(pixels: Vec<f64>, h: i64, w: i64, channels: i64, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `pixels`: `Vec<f64>`
- `h`: `i64`
- `w`: `i64`
- `channels`: `i64`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 1075*

---

## plot_loss_curve

The loss curve of a training run: the training loss at `steps` and,
when val_steps is not empty, the validation loss at val_steps (dots
joined by a dashed-looking line), with a legend. o.log_y plots log10
of the losses.

```fides
pub fn plot_loss_curve(steps: Vec<f64>, train: Vec<f64>, val_steps: Vec<f64>, val_loss: Vec<f64>, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `steps`: `Vec<f64>`
- `train`: `Vec<f64>`
- `val_steps`: `Vec<f64>`
- `val_loss`: `Vec<f64>`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 1146*

---

## plot_loss_jsonl

The loss curve of a log of lines of JSON (one object per line, such
as {"step": 10, "loss": 0.52} or {"step": 100, "val_loss": 0.61}): the
lines holding step_key and train_key give the training curve, those
holding step_key and val_key the validation curve ("" for none).

```fides
pub fn plot_loss_jsonl(text: str, step_key: str, train_key: str, val_key: str, o: PlotOpts) -> PlotScene {
```

**Parameters:**

- `text`: `str`
- `step_key`: `str`
- `train_key`: `str`
- `val_key`: `str`
- `o`: `PlotOpts`

**Returns:** `PlotScene`

*Defined at line 1258*

---

## plot_svg

The scene as an SVG document.

```fides
pub fn plot_svg(s: &PlotScene) -> str {
```

**Parameters:**

- `s`: `&PlotScene`

**Returns:** `str`

*Defined at line 1297*

---

## plot_base64

Base64 (RFC 4648, with padding) of bytes.


*Example -- run as a test by `scripts/doctest.py`:*

```fides
assert_eq(plot_base64(str_bytes("Man")), "TWFu");
assert_eq(plot_base64(str_bytes("Ma")), "TWE=");
assert_eq(plot_base64(str_bytes("M")), "TQ==");
```

```fides
pub fn plot_base64(b: Vec<i64>) -> str {
```

**Parameters:**

- `b`: `Vec<i64>`

**Returns:** `str`

*Defined at line 1373*

---

## plot_raster

The scene drawn into s.w x s.h pixels (0xRRGGBB, row by row).

```fides
pub fn plot_raster(s: &PlotScene) -> Vec<i64> {
```

**Parameters:**

- `s`: `&PlotScene`

**Returns:** `Vec<i64>`

*Defined at line 1557*

---

## plot_png_pixels

A PNG file (8-bit RGB, no interlace) of w x h pixels 0xRRGGBB, row by
row. `level` is the zlib level: 0 stores (fast, large), 1..9 compress
(compress.fd's deflate_compress).

```fides
pub fn plot_png_pixels(px: Vec<i64>, w: i64, h: i64, level: i64) -> Vec<i64> {
```

**Parameters:**

- `px`: `Vec<i64>`
- `w`: `i64`
- `h`: `i64`
- `level`: `i64`

**Returns:** `Vec<i64>`

*Defined at line 1667*

---

## plot_png

The scene as a PNG file's bytes (zlib level 6).

```fides
pub fn plot_png(s: &PlotScene) -> Vec<i64> {
```

**Parameters:**

- `s`: `&PlotScene`

**Returns:** `Vec<i64>`

*Defined at line 1708*

---

## plot_write_svg

Writes the scene as SVG; true on success.

```fides
pub fn plot_write_svg(s: &PlotScene, path: str) -> bool {
```

**Parameters:**

- `s`: `&PlotScene`
- `path`: `str`

**Returns:** `bool`

*Defined at line 1713*

---

## plot_write_png

Writes the scene as PNG; true on success.

```fides
pub fn plot_write_png(s: &PlotScene, path: str) -> bool {
```

**Parameters:**

- `s`: `&PlotScene`
- `path`: `str`

**Returns:** `bool`

*Defined at line 1718*

---

*Generated by [scribe](https://fid-lang.org) -- Fides documentation generator*
