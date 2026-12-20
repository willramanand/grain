# Grain

Grain evaluates procedural noise in native Agni. Prepare a field once, inspect a point, then fill a caller-owned tile, volume or set of positions. The package under [src](src) has no external runtime or benchmark dependency.

**Tested on Agni 0.9.0, Windows x64.** On a Core i9-13900K pinned to logical CPU 6, dense 2D simplex missed the FastNoise2 p95 limit in session A. Sessions B, C and D met all ten timing limits. The fused B2 stretch passed separately. The two libraries produce different fields. See the [performance report](bench/results/gradients/README.md), [tested matrix](docs/delivery.md) and [numerical limits](docs/numerics-v1.md).

## Run a first tile

From this repository in PowerShell 7, install the verified compiler and matching standard library privately under `.work/pin` and run the [external consumer](examples/basic/src/main.agni).

```powershell
./tools/pin.ps1
$a = (Resolve-Path .work/pin/bin/agni.exe).Path
& $a run --release --manifest-path examples/basic
```

The example exits with zero after checking its first sample and range. For a separate Agni project, add `grain = { path = "../grain" }` under `[dependencies]` in `agni.toml`, adjusting the relative path, and run `agni fetch` with the pin.

```agni
module main;

import grain;

fn tile(): void fails grain::Error {
    let hills = grain::perlin(64.0);
    let field = try hills.prepare2({});
    var heights: f32[289] = [0.0; 289];
    let grid = grain::Grid2 {
        x: { origin: -16, count: 17 },
        y: { origin: -8, count: 17 }
    };
    let span = try field.fill_grid(&mut heights, grid, 1337);
    let corner = try field.sample(-16.0, -8.0, 1337);
    assert(heights[0] == corner);
    if let bounds = span {
        assert(bounds.min < bounds.max);
    }
    return ok();
}

fn main(): i32 {
    return match tile() {
        ok() => 0,
        err(problem) => problem.exit_code(),
    };
}
```

## Build a field

| Operation | Semantics |
| --- | --- |
| `perlin(size)`, `simplex(size)` | Gradient fields in two or three dimensions. Larger finite positive sizes broaden features. The reflected 3D simplex variant has [small jumps at certain boundaries](docs/numerics-v1.md). |
| `fbm(size, settings)`, `ridged(size, settings)` | Perlin octaves. Set `octaves` to 1–16. Defaults are `gain: 0.5`, `lacunarity: 2.0` and `normalized: true`. Valid gain is 0–1 and lacunarity 1–4. |
| `constant(value)`, `add`, `mul`, `min`, `max` | Combine finite scalar outputs pointwise. Binary methods take the other noise by shared reference. |
| `clamp(low, high)`, `remap(low, high, start, end)` | Clamp explicitly or extrapolate an affine map. A remap requires distinct source endpoints. |
| `transform({scale: 2.0, x: 3.5})` | Scale every input coordinate, then add the offsets. Omitted offsets are zero. |
| `prepare2({})`, `prepare3({})` | Validate and snapshot the recipe. The default profile is `.strict` with automatic bulk backend selection. |
| `describe()` | Read the resolved backend, lane count, required feature, plan kind, input and output bounds, evaluation count and scratch requirements. |

The [showcase](examples/showcase/src/main.agni) includes a signed mask with a fused evaluation path. The same shape works with other valid sizes and octave settings.

```agni
let a = grain::fbm(256.0, { octaves: 6 });
let b = grain::ridged(64.0, { octaves: 5 });
let c = grain::perlin(128.0);
let product = b.mul(&c);
let terrain = a.add(&product);
let field = try terrain.prepare2({ profile: .fast });
```

## Sampling rules

- `sample` accepts field coordinates and a signed 32-bit seed. `sample_index` accepts a grid and local indices. `fill_grid` writes x first, then y, then z. Derive neighboring tiles from signed global indices. The grid evaluator adds each local index to its integer origin before applying the step and offset.
- Each `Axis` has a required `count` and defaults to origin zero, step one and offset zero. The inclusive index limit is ±1,048,576. Positive finite steps and all transformed coordinates must pass the [precision and range checks](docs/numerics-v1.md). Input offsets may be fractional.
- `fill_positions` takes the output first, then read-only x, y and optional z slices, then the seed. Every slice must have the same length. All input validation precedes writes. Empty fills return an absent `Range`. Other successful fills return `min` and `max`.
- Both profiles currently use the same arithmetic. `.scalar`, `.portable4` and `.avx2` force a bulk backend. Unsupported requests return an error. General graphs support all three bulk backends. The point method always uses scalar math. A caller may share a plan across workers with separate outputs.
- There is no implicit seed or mutable global field. Persist the numerical recipe with `encode2` or `encode3` and save the seed and grid separately. See [wire format and plan limits](docs/recipes.md).

## Verify or inspect

```powershell
python tools/verify.py
python tools/verify.py --oracle
python probes/check.py
```

The first command runs the offline package checks, strict lint and format checks, documentation validation, tests, sample programs, replay and scorer tests. The full oracle adds NumPy and requires AVX2 on this pin. The probe driver additionally uses the Windows SDK debugger for allocation and instruction evidence. See [compiler notes](docs/compiler.md), [oracle methods](tests/oracle/README.md) and [benchmark reproduction](bench/reference/README.md).

To inspect the tile, run the showcase in a fresh output directory. It writes `tile.f32`, `tile.pgm`, `tile.binding` and `tile.grain` there. The grayscale preview maps the fixed interval [−1, 1] to [0, 255].

```powershell
& $a build --release --manifest-path examples/showcase
$demo = (Resolve-Path examples/showcase/.agni/build/release/showcase.exe).Path
$folder = New-Item -ItemType Directory -Path ".work/demo-$(New-Guid)"
Push-Location $folder
try {
    & $demo
    & $demo replay
} finally {
    Pop-Location
}
```
