# Grain field guide

A `Noise` is an owned expression. Build the graph once and call `prepare2`, `prepare3` or `prepare4` at the boundary of the application. Prepared fields are immutable and keep their own execution plan. Use point sampling for inspection and contiguous grids or separate coordinate slices for bulk work.

## A repeating terrain texture

This function uses a vector field to bend four octaves of continuous simplex. The first row and column are unique samples. The index immediately beyond the rectangle wraps back to its beginning.

```agni
module main;

import grain as g;

fn texture() fails g::Error {
    let shape = g::continuous(12.0).fbm({ octaves: 4 });
    let flow = g::vector(24.0, .simplex_matrix);
    let terrain = shape.warp_progressive(&flow, 2.0, { octaves: 2 });
    let field = try terrain.prepare4({});
    let tile = g::Tile2 { width: 64, height: 32 };
    var heights: f32[2048] = [0.0; 2048];
    let span = try field.fill_tileable(&mut heights, tile, 1337);
    let wrapped = try field.sample_tileable(tile, -1, 32, 1337);
    assert(wrapped.to_bits() == heights[63].to_bits());
    assert(span.min < span.max);
    var pixels: u32[2048] = [0; 2048];
    try g::rgba8(&mut pixels, &heights, span.min, span.max);
    assert((pixels[0] >> 24) == 255);
    return ok();
}

fn main(): i32 {
    return match texture() {
        ok() => 0,
        err(e) => e.exit_code(),
    };
}
```

Each period forms a circle with radius `(count / τ) * step`. The two pairs of coordinates are the radii times cosine and sine of the wrapped angles. Indices are reduced modulo their positive period in signed integer arithmetic before conversion to binary32. Counts range from 1 to 2²⁴ inclusive. Both steps must be finite and positive, and the resulting radii must be positive and within the plan's domain. A tile is one complete period. A discontinuous field, such as white noise, still has internal discontinuities.

For an animated slice supply a `Grid4` with a single w index and vary its offset. The shape is ordered x, y, z, w with x fastest. `fill_positions` takes one equally long slice for each coordinate. Use `sample_index` to reproduce the grid's arithmetic. Grid and positions calls accept empty outputs and return an absent range. A tile requires nonzero periods. The output is unchanged on validation failure. A 4D output length error uses axis 4 and the w slice uses axis 3.

## Choose a source

| Source | Behavior |
| --- | --- |
| `perlin(size)`, `simplex(size)` | Preserve the original 2D and 3D algorithms. The 4D gradient has one zero component and three signed unit components. Classic simplex retains possible jumps at rank boundaries in 3D and 4D. |
| `continuous(size)` | Keeps the original 2D simplex and uses squared support ½ in 3D and 4D. Use it when switching the ranked corners must drop only zero-weight terms. |
| `super_simplex(size)` | Sums all supported vertices of a denser simplex neighborhood. More expensive than the ranked variant. |
| `value(size)` | Interpolates signed lattice values with a quintic curve. |
| `white(size)` | Hashes the bits of scaled binary32 coordinates, canonicalizing both zeros. |
| `checkerboard(size)`, `sine(size)` | Signed alternating cells or the product of the sines of scaled coordinates. A sine period is τ times the feature size. |
| `constant(value)`, `gradient(weights)` | A constant or a weighted sum of active coordinates. The omitted components of an `Axes` record default to zero. |
| `distance(center, metric)`, `distance_to(x,y,z,w,metric)` | Distance from fixed or field-valued coordinates. Use `minkowski(center, &power)` for a varying exponent. The simple Minkowski selector uses exponent two. |

Sizes are positive in world units. `seed_offset` advances the incoming signed seed with wrapping arithmetic. Use `remap` for output ranges and `clamp` to constrain extrapolation. A prepared field's `output_bound` is conservative. Measure actual extrema from the output range if a display should use the full contrast.

## Cells and Voronoi lookup

The simple entries are `cellular_value`, `cellular_distance`, `cellular_distances` and `cellular_lookup`. They use the closest two ranks. For four ranks supply three controls. A constant is a field.

```agni
let jitter = g::constant(1.0);
let sizes = g::value(80.0).abs();
let power = g::constant(1.5);
let sites = g::cells(16.0, .minkowski, &jitter, &sizes, &power);
let edges = sites.distances(.first, .second, .difference);
let tint = sites.lookup(.third, &g::value(32.0));
let mosaic = tint.mul(&edges);
```

The search ranks sites by Euclidean, squared, Manhattan, hybrid (L1 plus squared), max-axis or Minkowski cost. Grid jitter and size jitter saturate to [0,1]. The exponent saturates to [1,16]. Each cell contributes a site at its center shifted along a deterministic hashed direction by 0.35 times the grid jitter. Site size multiplies the cost by one plus a uniform fraction times size jitter. For Euclidean distance the square root follows ranking. Lookup evaluates a child at the selected site in world units and shares the search across all components.

`distances(a, b, result)` selects the distance at rank a or b, absolute difference, sum, product or a/b. A ratio needs b beyond the nearest site because the closest distance may be zero. A zero-jitter site may have exact ties. Traversal order breaks ties deterministically. See [independent numerical checks](../tests/parity_oracle/README.md) and [edge cases](../tests/edge_cases.agni).

## Layers and vector fields

`fbm(size, settings)` and `ridged(size, settings)` retain the original Perlin octave implementation. Methods on a `Noise` sample the complete expression at each octave. For example, `g::value(32.0).ridged({ octaves: 3 })` is a ridged value field.

- The first octave has frequency and amplitude one. Each later octave multiplies frequency by lacunarity, advances the seed by one, and multiplies amplitude by gain. Valid settings are 1–16 octaves, lacunarity in [1,4], gain in [0,1].
- Ridge maps each sample to `1 - 2*abs(sample)`. `weighted_fbm` and `weighted_ridged` additionally scale the next amplitude by a blend from one to `clamp((layer+1)/2,0,1)`. The amount is the strength. The dynamic variants read gain and strength from fields at the original point and saturate both to [0,1].
- With normalization enabled, the accumulated value is divided by the sum of the amplitudes actually used. Defaults are gain 0.5, lacunarity 2 and normalization on.
- `warp` reads one displacement vector. `warp_progressive` evaluates each layer at the newly displaced point. `warp_independent` evaluates all layers at the original point with different frequencies. All axes of a layer see the same input. A scalar source gets distinct component seeds, `seed + 4*layer + axis`. A vector source gets `seed + 4*layer` for the whole vector.
- `warp_by` reads amplitude from another field. `warp_layers` also accepts a gain field, axis multipliers, a fractal policy and either layering mode. Its field gain replaces the scalar gain. The normalization divisor uses the geometric sum of gains. Chaining `weight_warp(&strength)` scales each later amplitude by an additional factor of `1 - saturate(strength)*saturate(length(previousVector))`. At strength zero the output is unchanged.
- `vector` constructs a Hermite-interpolated gradient grid, a simplex vector or a SuperSimplex vector. The matrix variants reflect local displacement about a hashed normal and apply independent signs. The outer variants project onto a normalized gradient, then scale a separately hashed direction. Use `components` for four custom fields. A scalar use reads x. Coordinate and cache wrappers preserve the vector when used as the warp input. Scalar arithmetic reads the first component.

## Compose and transform

| Group | Operations |
| --- | --- |
| Arithmetic | `add`, `sub`, `mul`, `div`, `modulo`, `pow`, `powi`, `abs`, `signed_sqrt` |
| Selection | `min`, `max`, `smooth_min`, `smooth_max`, their `_by` radius variants, `clamp`, `blend`, `fade`, `fade_curve` |
| Shaping | `remap`, `terrace`, `ping_pong` and their `_by` field variants |
| Coordinates | `transform`, `scale_axes`, `offset_axes`, `offset_by`, `displace`, `displace4`, `rotate`, `improve_plane`, `add_dimension`, `remove_dimension` |
| Reuse | `seed_offset`, `cache` |

Division, remainder and dynamic remapping require a proven nonzero divisor. Remainder follows truncation toward zero. General power takes a nonnegative base, excluding zero for negative exponents. Integer power accepts signed bases and exponents 0–32. Signed square root preserves the input sign. Regular smooth min/max require a positive radius. The dynamic versions give a hard selection for nonpositive radius. `fade` accepts either threshold order, uses a midpoint for equal thresholds and offers linear, Hermite and quintic interpolation. `blend` saturates the weight. Terrace uses a positive step and smoothing from zero to one. Ping-pong reflects the scaled input at every integer. Output conversion `rgba8` writes clamped opaque grayscale words with red in the low byte, rounding ties upward. A numeric field always holds floating-point samples.

Rotation angles are radians. `improve_plane` orients XY or XZ relative to a lattice diagonal in three or more dimensions. `offset_by` changes one zero-based coordinate. `displace` shifts up to three axes simultaneously. `displace4` includes w. Adding a dimension appends the value of a field evaluated at the original point, while removing one closes the gap in the remaining coordinates. Every intermediate dimension must lie in 2–4.

## Execution and persistence

The [builder](../src/recipe.agni) interns identical recipe nodes. The [planner](../src/program.agni) lowers domain changes and octave loops to instructions once. It reuses a scalar subexpression in the same coordinate-register and seed context. Explicit `cache()` also retains earlier scalar contexts across intervening evaluations of the node. Vector caches retain the last matching context. These are execution-plan optimizations. No sampled data survives between calls. A last-use pass reuses registers. Each vector packet runs through the graph before final output is stored.

Preparation bounds all intermediate spans for a symmetric input box, reducing its extent as necessary. A bound is deliberately conservative. For example, a divisor that depends on correlated fields can be rejected even if it never vanishes in practice. Check `describe().input_limit` before planning a large grid. The limits are 256 graph records, depth 32, 4,096 base evaluations, 65,536 visits and instructions each, and 256 live temporary registers. Plan construction may allocate. Sampling takes caller-owned output. `scratch_bytes()` reports the schedule register array, excluding call frames, spills, kernel locals and tile coordinate staging. A periodic fill stages two 71-float horizontal arrays and two 64-float vertical arrays. The extra seven horizontal entries let an AVX2 load cross a period boundary.

On AVX2, the planner also records plain generator domains, fixed fractals, direct vector warps and simple cellular lookups that can run without the temporary register array. The instruction stream still defines the scalar evaluation, resource checks and numerical bounds. Other graphs share the packed grid traversal and periodic row handling. Only validated active lanes are written. See the [rounding analysis](rounding.md) for distance and sine evaluation.

Portable4 fuses direct vector warps and checks four positions at a time. Gradient-grid warps can reuse normalized directions when portable4 samples share one lattice code or when a 3D or 4D AVX2 packet fits the endpoint codes. SuperSimplex visits the remaining neighbors in order within each lane, even when lanes need different subsets. See [warp kernels](warp-kernels.md) for the selection rules, rounding margin and tests.

Use `encode2`, `encode3` or `encode4`, then `decode` and the matching preparation method. Keep the seed, coordinates, sampling shape and display settings with the application. See [wire records](recipes.md), [backend verification](target-support.md), [Studio](../tools/studio/README.md) and [tested examples](../tests/advanced.agni).
