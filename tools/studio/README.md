# Grain Studio

Studio edits native Grain recipes and displays a sampled XY slice as
a color map or terrain mesh. It also samples density volumes for 3D
and 4D fields. The sampler is a small [Agni consumer](../../examples/studio/src/main.agni).
The editor, command line and Python interface all run that same program.
No browser code evaluates a noise kernel.

## Start

Use the [pinned toolchain](../../README.md) and Python 3.10 or newer.
Run these commands from the repository root.

```powershell
$a = (Resolve-Path .work/pin/bin/agni.exe).Path
& $a build --release --offline --locked --manifest-path examples/studio
python tools/studio/studio.py serve
```

Open the printed `http://127.0.0.1:…` address in a current browser. To
use a fixed port append `--port 8620`. Press Ctrl+C to stop the server.
It binds only to IPv4 loopback, without authentication. Anyone on that
machine can read the most recently previewed recipe while the server runs.
Keep it local. It needs no JavaScript packages or remote assets.

## Edit a field

1. Start with Highlands or open a preset. **Import** accepts a binary
   `.grain` file and validates it with Grain before replacing the graph.
2. Drag a node header to move the node. Drag empty space to pan and use
   the wheel or ± to zoom. **Fit** centers the graph. **Arrange** lays
   out dependencies from left to right. On a narrow screen scroll down
   to the preview and sampling panel.
3. Select a node and edit its parameters in the lower panel. Numeric
   edits apply on Enter or loss of focus. Adding a node connects the
   selected node to its first compatible input. To replace a link,
   click an output socket on the right and then a destination socket
   on the left. Alternatively choose a source in the inspector.
   Domain sockets accept a Transform domain node or world coordinates.
   Field sockets accept scalar values. Escape cancels a pending link.
4. Choose **Use as output** to preview a branch. Only ancestors of that
   output are exported. Connecting a gain or weight field overrides
   the corresponding constant on a source fractal. Use Ctrl+Z and Ctrl+Shift+Z for graph
   history. The graph remains in browser memory until you export it.
5. Set the seed, spacing and coordinate offsets. Select 3D for a fixed
   Z slice or 4D for fixed Z and W. The first sample is at the given
   offsets. In 4D, **Tileable** instead wraps the XY grid onto a torus
   in four dimensions. Each axis samples one period without duplicating
   the endpoint. Resolution times spacing sets the period per axis.
   The footer reports backend, lane count, evaluation count,
   live slots, local scratch and native fill time. Hover there for
   coordinate and value bounds. Use the backend selector to request
   a specific implementation. Unsupported choices fail preparation.
6. In **Map**, move over a pixel to read the unmodified sample. Drag
   to pan and use the wheel to zoom around the pointer on untiled maps. In
   **Terrain**, drag to orbit the height surface. This is a triangulated
   XY slice, including for higher-dimensional fields. The browser
   uses up to 240 vertices per axis at rest and 72 while dragging.
   **Fit range** maps the sampled extrema to the palette. Turn it off
   for a fixed −1 to 1 display range. PNG saves the current canvas,
   including display colors or mesh lighting. F32 saves the full raw
   raster or volume. Neither display setting affects the field.
7. **Export .grain** saves the latest valid connected graph with its
   dimension and profile. The seed, view, palette and node positions are
   independent of the [recipe](../../docs/recipes.md). Invalid edits
   leave the previous image dimmed and disable export until corrected.
   **Recipe text** copies or imports standard padded Base64 of the same
   bytes. Imported text is validated by Grain. This text format is specific
   to Grain and does not consume FastNoise2 node strings.

## Explore a volume

Choose **Volume**, **Dual surface** or **Voxels**, and a density
level. Drag to orbit. Scroll or press **−Z** or **+Z** to sample a new
window one quarter of the volume width away. Changing X, Y, Z or W
also resamples the field. Changing the level rebuilds geometry from
the current native samples. The palette follows Z elevation. Each
window is a cube of 24, 40, 56 or 72 samples per side. The dual
surface places a vertex on each connected patch of a cell, using
interpolated edge crossings. Voxel mode places it at the cell center.
Boundary faces stay open. A volume requires at least three axes and
cannot be combined with the 4D torus.

## Profile a graph

**Profile** requests a separate 48 × 48 preview for each field node
as a standalone output in the current dimension. Nodes with disconnected
inputs or needing a different input dimension can be unavailable here.
Select a node for timing details. Each number covers one native fill
including upstream dependencies. It excludes process startup, decoding,
preparation and transfer. One fill is a diagnostic sample and is sensitive
to machine load. Profiling leaves the live recipe unchanged and issues
requests sequentially.

## Use from another process

```powershell
python tools/studio/studio.py render fixtures/replay/tile.grain surface.f32 --side 128 --seed 1337 --step 1 --x -127.25 --y -63.5
```

Pass a new output path. Existing files are left alone. Successful
renders print one JSON object to stdout with the plan, grid side and
sample extrema. A nonzero exit indicates an error. The binary is
`side × side × depth` little-endian IEEE binary32 values, contiguous with x
fastest, then y and z. Use `--z` and `--w` to select higher-dimensional
slices and `--depth` to sample consecutive slices spaced by `--step`.
Depth defaults to one. For example, `--side 40 --depth 40 --backend scalar`
samples a 40³ volume using scalar evaluation. The returned `fill_ns` value
is elapsed native fill time in nanoseconds.
For a 4D recipe, `--tileable` (Python `View(tileable=True)`) selects
the torus. Leave all four offsets at zero when using this option.
The default side is 160, seed 1337, step 1 and all offsets zero.
Each request starts a native process in an isolated temporary directory.
Preview limits are 1–1,024 samples per axis, 1,048,576 samples total and
30 seconds per render.
For production loops prepare a native field once and call `fill_grid`.

For Python, from `tools/studio` after building the sampler, run

```python
from pathlib import Path
from struct import iter_unpack
from studio import View, sample

data = Path("../../fixtures/replay/tile.grain").read_bytes()
plan, raw = sample(data, View(side=64, seed=-1729, x=20.25))
values = [v for v, in iter_unpack("<f", raw)]
assert len(values) == 64 * 64
assert plan["min"] == min(values)
```

A running engine can poll `GET /latest.grain` on the printed loopback
address for the last successful preview across all editor tabs. Before
the first preview the endpoint responds with 404. Save the response
`ETag` and send it in `If-None-Match` on subsequent GETs. A 304 keeps
the existing graph. On a 200, decode and prepare the response bytes
before replacing the live field. The ETag depends only on the recipe
bytes. Use the engine's own seed and view.

## Verify

After building the sampler run the following from `tools/studio`.
JavaScript tests use Node.js 18+ and its standard test runner.

```powershell
python -m unittest -v test_studio
node --test graph.test.mjs interop.test.mjs
```

The tests cover frozen replay pixels, CLI output, 4D slices, tileable
sampling at different resolutions, node errors, analytic volume samples,
mesh connectivity, request validation, the live endpoint, typed
connections, binary and text round trips, preset rendering and native
admission of each operation in its supported dimensions. They leave
the workspace fixtures unchanged.
