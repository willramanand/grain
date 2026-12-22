# Grain

Grain is a procedural noise library for Agni. Build a field from generators, transforms and operators. Prepare it once, then sample points, grids, positions or repeating textures in caller-owned memory. The [native library](src) has no external runtime or benchmark dependency.

**Status: experimental.** The version is below 1.0.0, and the API can change in any revision. Pin a revision and read [what changed](docs/api-edition-2.md) before you move it.

**Start with the [field guide](docs/fields.md) or [open Grain Studio](tools/studio/README.md).** Studio edits graphs, renders 2D slices and 3D volumes, profiles individual nodes and exports Grain recipes. It uses the same Agni sampler as application code.

| What you need | Where to look |
| --- | --- |
| Simplex, SuperSimplex, value, white, cellular and distance fields | [Choose a generator](docs/fields.md#choose-a-source) |
| Fractals over arbitrary graphs, animated coordinates and vector warps | [Layer and transform fields](docs/fields.md#layers-and-vector-fields) |
| Repeating textures, RGBA8 and 4D grids | [Run a texture example](docs/fields.md#a-repeating-terrain-texture) |
| Binary recipes and compatibility | [Read the wire format](docs/recipes.md) |
| Native C or foreign language access | [Build a shared library](bindings/native/README.md) · [Use the sampler from Python](tools/studio/README.md#use-from-another-process) |
| Target support and performance | [CPU dispatch](docs/target-support.md) · [Agni 0.10.1 timings](bench/results/agni-0.10.1/README.md) · [Measured workloads](bench/results/vector-positions/README.md) · [Verification](docs/vector-positions-verification.log) |

Grain uses its own gradients, seeds, numerical conventions and recipe format. On the tested Windows x64 host with Agni 0.9.0 and the earlier simplex generator, Grain recorded a lower pooled median time than FastNoise2 in 114 of 273 small AVX2 comparisons. It won both sessions in 105. Host load varied and the two libraries produce different fields. See [the measurements](bench/results/vector-positions/README.md), [offline explorer](bench/results/vector-positions/workloads.html), [vector warps and scattered positions](docs/vector-positions.md), [prior measurements](bench/results/sampling-architecture/README.md) and [earlier grid qualification](bench/results/streaming/README.md#original-grid-qualification).

## Install

Grain needs Agni 0.10.1. Add it to a project by git revision, with the full commit hash of the revision you tested.

```powershell
agni add grain --git https://github.com/willramanand/grain.git --rev <commit>
```

For a local checkout, use `agni add grain --path ../grain` instead.

## Run a first tile

From this repository in PowerShell 7, install the verified compiler and matching standard library privately under `.work/pin` and run the [external consumer](examples/basic/src/main.agni).

```powershell
./tools/pin.ps1
$a = (Resolve-Path .work/pin/bin/agni.exe).Path
& $a run --release --manifest-path examples/basic
```

The example exits with zero after checking its first sample and range.

```agni
module main;

import grain;
import grain::Noise;

fn tile(): void fails grain::Error {
    let hills = Noise::perlin(64.0);
    let field = try hills.prepare2();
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
| `Noise::perlin(size)`, `Noise::simplex(size)` | Gradient fields in two through four dimensions. Larger finite positive sizes broaden features. Both are [continuous](docs/numerics-v1.md#continuity). |
| `Noise::perlin_fbm(size, settings)`, `Noise::perlin_ridged(size, settings)` | Perlin octaves. Set `octaves` to 1–16. Defaults are `gain: 0.5`, `lacunarity: 2.0` and `normalized: true`. Valid gain is 0–1 and lacunarity 1–4. |
| `Noise::constant(value)`, `add`, `mul`, `min`, `max` | Combine finite scalar outputs pointwise. Binary methods take the other noise by shared reference. |
| `clamp(low, high)`, `remap(low, high, start, end)` | Clamp explicitly or extrapolate an affine map. A remap requires distinct source endpoints. |
| `transform({scale: 2.0, x: 3.5})` | Scale every input coordinate, then add the `x`, `y`, `z` and `w` offsets. Omitted offsets are zero. |
| `prepare2()`, `prepare3()`, `prepare4()` | Validate and snapshot the recipe. The bulk backend is selected automatically unless you name one, as in `prepare2(.scalar)`. |
| `describe()` | Read the resolved backend, lane count, plan kind, input and output bounds, evaluation count and scratch requirements. |

The [showcase](examples/showcase/src/main.agni) includes a signed mask with a fused evaluation path. The same shape works with other valid sizes and octave settings.

```agni
let a = Noise::perlin_fbm(256.0, { octaves: 6 });
let b = Noise::perlin_ridged(64.0, { octaves: 5 });
let c = Noise::perlin(128.0);
let product = b.mul(&c);
let terrain = a.add(&product);
let field = try terrain.prepare2();
```

## Sampling rules

- `sample` accepts field coordinates and a signed 32-bit seed. `sample_index` accepts a grid and local indices. `fill_grid` writes x first, then y, z and w when present. Derive neighboring tiles from signed global indices. The grid evaluator adds each local index to its integer origin before applying the step and offset.
- Each `Axis` has a required `count` and defaults to origin zero, step one and offset zero. The inclusive index limit is ±1,048,576. Positive finite steps and all transformed coordinates must pass the [precision and range checks](docs/numerics-v1.md). Input offsets may be fractional.
- `fill_positions` takes the output first, then read-only x, y and any z and w slices, then the seed. Every slice must have the same length. All input validation precedes writes. Empty fills return an absent `Range`. Other successful fills return `min` and `max`.
- Every backend uses the same arithmetic and gives the same bits. `.scalar`, `.portable4`, `.avx2` and `.avx512` force a bulk backend. Unsupported requests return an error. Automatic dispatch chooses AVX2 when available and portable4 otherwise. The point method always uses scalar math. A caller may share a plan across workers with separate outputs.
- There is no implicit seed or mutable global field. Persist the numerical recipe with `encode2`, `encode3` or `encode4` and save the seed and grid separately. See [wire format and plan limits](docs/recipes.md).

## Verify or inspect

```powershell
python tools/verify.py
python tools/verify.py --oracle --native
python probes/check.py
python tools/targets.py --portable16
```

The first command runs the offline package checks, first-party lint and format checks, documentation validation, tests, sample programs, replay and scorer tests. Studio checks require Node.js 18 or newer. The full oracle adds NumPy and requires AVX2 on this pin. The optional native interface tests use CMake and C11. The probe driver additionally uses the Windows SDK debugger for allocation and instruction evidence. See [compiler notes](docs/compiler.md), [original](tests/oracle/README.md) and [extended oracle methods](tests/parity_oracle/README.md) and [benchmark reproduction](bench/reference/README.md).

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

## License

Grain is under the [MIT license](LICENSE), Copyright (c) 2026 Will Ramanand. The repository contains no third-party or ported source code, so no other notice applies. FastNoise2 and FastSIMD appear only as an external benchmark reference. The benchmark scripts fetch them on request, and nothing from them is stored here or linked into the library.
