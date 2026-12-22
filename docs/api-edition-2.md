# API Edition 2 pass

This pass renamed and reshaped the public Agni interface. Seeds and the output of every remaining generator are the same as before. Old names have no aliases. The simplex generator that jumped in 3D and 4D was deleted, and **`simplex` now builds the one without jumps**, so code that keeps calling it gets different 3D and 4D values. See [Removed names](#removed-names).

The caller below was written first, and the interface was changed until it read well.

```agni
module main;

import grain as g;
import grain::Noise;

fn run() fails g::Error {
    let flow = Noise::vector(24.0, .simplex_matrix);
    let hills = Noise::perlin_fbm(64.0, { octaves: 4 }).warp(&flow, 2.0);

    // Point, tile and row.
    let plane = try hills.prepare2();
    let height = try plane.sample(3.5, -8.0, 1337);
    var tile: f32[64] = [0.0; 64];
    let span = try plane.fill_grid(&mut tile, { x: { count: 8 }, y: { count: 8 } }, 1337);
    try plane.fill_grid(tile[0..8], { x: { count: 8 }, y: { count: 1 } }, 1337);

    // Volume.
    let space = try hills.prepare3();
    var volume: f32[64] = [0.0; 64];
    let grid = g::Grid3 { x: { count: 4 }, y: { count: 4 }, z: { count: 4 } };
    try space.fill_grid(&mut volume, grid, 1337);

    // Persist and restore.
    let bytes = try hills.encode2();
    let saved = try g::Recipe::decode(bytes.as_slice());
    let again = try saved.prepare2();
    assert(try again.sample(3.5, -8.0, 1337) == height);
    if let range = span {
        assert(range.min <= range.max);
    }
    return ok();
}

fn main(): i32 {
    return match run() {
        ok() => 0,
        err(problem) => problem.exit_code(),
    };
}
```

## Construction

Functions that make a value belong to its type.

| Before | After | Reason |
| --- | --- | --- |
| `perlin`, `constant`, `value`, `super_simplex`, `white`, `checkerboard`, `sine`, `cellular_value`, `cellular_lookup`, `gradient`, `distance`, `vector` | `Noise::` plus the same name | Associated constructors |
| `fbm(size, settings)`, `ridged(size, settings)` | `Noise::perlin_fbm`, `Noise::perlin_ridged` | Name the source. The methods `fbm` and `ridged` layer any field. |
| `continuous(size)` | `Noise::simplex` | The only simplex generator left |
| `cellular_distance(size, s)`, `cellular_distances(size, s, result)` | `Noise::cellular_distance(size, s, result = .first)` | One operation with a default |
| `components(x, y, z, w)` | `Noise::from_components` | Conversion from parts |
| `distance_to(x, y, z, w, metric)` | `Noise::distance_by` | `_by` marks field-valued controls throughout |
| `minkowski(center, power)` | `Noise::minkowski_distance` | Says what is measured |
| `cells(...)` | `Cells::new(size, metric, jitter, size_jitter)`, `Cells::minkowski(size, jitter, size_jitter, power)` | Associated constructors. Only a Minkowski norm reads an exponent. |
| `decode(bytes)` | `Recipe::decode(bytes)` | Associated constructor |

### Removed names

| Removed | Replacement | Reason |
| --- | --- | --- |
| `simplex` with squared support 0.6 | `Noise::simplex` | Samples [jumped between adjacent inputs](numerics-v1.md#continuity) in 3D and 4D. The 2D values are unchanged. |
| `.simplex_matrix`, `.simplex_outer` with squared support 0.6 | The same names | Same jumps. Now built on the continuous support, with new recipe numbers. |
| `Noise::continuous_simplex` | `Noise::simplex` | Same generator, bytes and samples under the plain name |
| `Metric.minkowski` | `.euclidean`, or `Noise::minkowski_distance` and `Cells::minkowski` for an exponent | It had a fixed exponent of two, so it duplicated `.euclidean`. |
| `power` argument of `Cells::new` | `Cells::minkowski` | Every other metric ignored it |
| `Profile`, `Options.profile`, `Recipe.profile()`, the `profile` argument of `encode2`, `encode3` and `encode4`, `GrainInfo.profile` in C | None needed | `.strict` and `.fast` ran the same arithmetic on every path. No kernel, dispatch or evaluation code read the option. |
| `Options`, the argument of `Noise.prepare2`, `prepare3` and `prepare4` | A `Backend` argument with the default `.auto`: `prepare2()` or `prepare2(.scalar)` | Without the profile it held only the backend. `Recipe` already took it this way. |
| `Noise.ping_pong_by(&frequency)` | `mul(&frequency).ping_pong(1.0)` | It was exactly this pair |
| `displace3` in 2D | `offset_by` for each axis, or `warp` with `Noise::from_components` | It ignored the z source. Preparation now returns `invalid_parameter`. |
| Functions `perlin`, `constant`, `value`, `super_simplex`, `white`, `checkerboard`, `sine`, `cellular_value`, `cellular_lookup`, `cellular_distance`, `cellular_distances`, `gradient`, `distance`, `vector`, `fbm`, `ridged`, `continuous`, `components`, `distance_to`, `minkowski`, `cells`, `decode` | The associated constructors [above](#construction) | A value's constructors belong to its type |
| `Axes`, `Kind`, `modulo`, `dynamic_fbm`, `dynamic_ridged`, `displace`, `rgba8`, `Backend.available()`, `Recipe.dimension()`, `Recipe.numerical_profile()`, the `clamped` argument of `remap_by` | The new names [below](#operations-and-types) | Naming rules |
| `Description.profile`, `requires_avx2`, `requires_avx512`, `workspace_bytes`, `workspace_alignment` | `backend` and `scratch_bytes()` where still useful | They repeated another member or never changed |
| Error case `length` | `coordinate_length`, `output_length` | See [Errors](#errors) |

Recipes that contain a deleted generator [fail to decode](recipes.md#retired-numbers). Rebuild them with the replacement. Recipes that used a dropped option [either keep their samples or give a typed error](recipes.md#dropped-options).

## Operations and types

| Before | After | Reason |
| --- | --- | --- |
| `Noise.modulo` | `Noise.rem` | The result truncates toward zero, so it is a remainder |
| `Noise.dynamic_fbm`, `Noise.dynamic_ridged` | `fbm_by`, `ridged_by` | Same `_by` rule |
| `Noise.remap_by(..., clamped: bool)` | `remap_by`, `remap_clamped_by` | A bare `true` at the call says nothing |
| `Noise.displace(x, y, z)` | `displace3` | Pairs with `displace4` |
| `Axes` | `PerAxis` | `Axis` is a sampling axis. Omitted values are still zero. |
| `scale_axes(Axes)` | `scale_axes(AxisFactors)` | Omitted factors are now one. **They used to be zero**, which flattened the axis. |
| `offset_by(axis: i32, ...)`, `remove_dimension(axis: i32)` | `Coordinate` (`.x`, `.y`, `.z`, `.w`) | Rules out numbers that name no axis |
| `rgba8(out, samples, low, high)` | `fill_rgba8(out, samples, range: Range)` | Same verb as other caller-buffer writes. Fills return `Range?`, so unwrap it first. A constant field has equal limits, which are rejected, so the caller supplies display limits then. |
| `Recipe.dimension()` | `dimensions()` | Match `Description` |
| `encode2/3/4(profile)` | `encode2/3/4()` | There is one arithmetic |
| `warp_by(..., Axes)`, `warp_layers(..., Axes, ...)` | `AxisFactors` | Omitted factors are now one. **They used to be zero**, so `{}` silently did nothing. Pass zero to leave an axis alone. |
| `Transform { scale, x, y, z }` | `Transform { scale, x, y, z, w }` | A 4D field had no way to offset w here |
| `Recipe.prepare2/3/4(backend)` | `backend` defaults to `.auto` | Same default as `Noise.prepare2/3/4` |
| `Backend.available()` | `is_available()` | Predicate name |
| `Kind` | `PlanKind` | Too broad at package scope |
| `Description.requires_avx2`, `requires_avx512` | Removed | `backend` already says it |
| `Description.workspace_bytes`, `workspace_alignment` | Removed | Always described an empty workspace. Use `scratch_bytes()`. |

Parameters named `size`, `g`, `t`, `lo`, `hi`, `a` and `b` are now `feature_size`, `grid`, `transform`, `low`, `high`, `first` and `second`.

## Errors

| Before | After | Reason |
| --- | --- | --- |
| `length { axis, expected, actual }` | `coordinate_length { axis, expected, actual }`, `output_length { expected, actual }` | The output used an axis number one past the last coordinate |
| `invalid_parameter { node: 0 }` from `rgba8` | `invalid_range`, `invalid_sample { index }` | There is no node. The caller learns which sample failed. |
| No text | `Error` implements `fmt::Describe` | Printable without a match in every caller |

Exit codes are the same: both length errors return 6, and the two conversion errors return 1.

## Left as is

- **One `Error` enum.** Preparing, sampling and decoding are usually handled together, and the C status codes map to it one to one. Each function documents which cases it can return.
- **An explicit seed on every sample and fill.** The same plan serves many seeds.
- **`2`, `3` and `4` suffixes** on fields, grids, preparation and encoding. Each has a different coordinate count, checked at compile time.
- **Output first in fills.** Every bulk entry point agrees on it.
- **Method names for arithmetic.** Operands are borrowed graphs and each call adds a node, so operators would hide work.
- **`warp_progressive` and `warp_independent`** next to `warp_layers(..., layering, ...)`. The short forms take plain numbers. For the same reason `warp` stays next to one-octave layers, and `fbm`, `ridged`, `weighted_fbm` and `weighted_ridged` stay next to `fbm_by` and `ridged_by`.
- **`displace4` and `Noise::from_components` in 2D and 3D** do not read the sources for missing axes. They always take four, and the shorter dimensions use them for simultaneous offsets.
- **`invalid_axis` for a bad local index** in `sample_index`. It already carries the axis.
- **The C functions and status codes.** The one change is that `GrainInfo` lost its `profile` member, so `grain_abi_version` returns 2 and callers must rebuild with the new header.

## Hot paths

The API pass changed no kernel, schedule or grid traversal. Batch entry points take the same slices and allocate nothing. The differences around them are a smaller `Description` inside each plan, length checks that build a different error on failure, and `fill_rgba8` reading its limits from a `Range`. Timed against the revision before it, the API pass caused no regression. One AVX2 row, cell_lookup on a 3D grid, measured 5.6 percent slower without a code change, and it is level with the baseline in the final build. The [Agni 0.10 comparison](../bench/results/agni-0.10/README.md) separates it from the compiler and the later simplex support change.
