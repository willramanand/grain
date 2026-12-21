# Vector warps and scattered positions

[Measurements for all 273 workloads](../bench/results/vector-positions/README.md) · [Library source](https://github.com/willramanand/grain/tree/cf46c40) · [Verification log](vector-positions-verification.log)

## Vector warps

The [AVX2 traversal](../src/batches.agni) groups up to 28 packets of eight points. Each strip holds the original points, displaced points and output values. The two four-axis arrays and the output need 252 vectors, or 8,064 bytes before other locals and compiler spills. The [warp evaluator](../src/stream.agni) selects the basis for the strip. Each octave processes all its packets before the next octave starts. The final source runs after all the displacement updates.

Independent layers take their coordinates from the original strip. Progressive layers read the last displaced coordinates. Frequency and source scale still round separately. A field-controlled warp computes its amplitude at the original coordinates and stores it temporarily in the output packets. Remapping, per-axis multiplication, displacement and final sampling keep their previous order.

Gradient-grid fills can keep a column fixed. On a torus this fixes both X and Y while Z and W change with the row. A complete key match in every lane lets a packet reuse its corner directions. The [generated strip kernel](../tools/support.py) can construct the corners for two distinct lattice keys using the low and high halves of an AVX2 register. It checks that the two keys cover every lane before using this path. If that check fails, it builds the directions separately. Keys start fresh for each octave. A one-to-three-column remainder can run vertically when there are at least eight rows. The last vertical packet may repeat valid samples and cannot include padding in the extrema.

The same generator now emits the projection and normalization arithmetic directly inside the AVX2 SuperSimplex neighbor loop. The scalar and vector modes use the existing subset order. The loop removes the current pending bit before either early exit. A skipped 4D subset still leaves the final root evaluation reachable.

## Scattered positions

[Perlin position fills](../src/perlin_positions.agni) obtain the bounds of complete packets during input validation. The final partial group is validated before any output write. The first octave can use a small gradient table when the point count and scaled bounds permit it.

| Domain | Minimum points | Maximum extent in cells | Representation |
| --- | ---: | --- | --- |
| 2D | 256 | 9 × 7 | A 10 × 8 vertex table. Each lane holds ten three-bit gradient codes. |
| 3D | 1,024 | 8 × 7 × 8 | A 9 × 8 × 9 vertex region. Each cell word packs eight four-bit corner codes. |

The 3D stage builds one XY plane at a time. Only seven of the eight Y slots can be addressed because the upper neighbor must be available. Separate first-octave bounds include both endpoints on every axis. Later octaves use direct hashes. A partial packet may include coordinates outside the table's bounds, so the overlapping final packet evaluates all its octaves directly. The tables are local to the fill. A wide input distribution uses direct hashing for the entire field.

The [white-noise path](../src/batches.agni) canonicalizes zero after scaling each axis and folds the bits into the hash in axis order. This preserves the key for negative zero and for negative inputs that underflow to zero.

## Cellular searches

For 2D nearest-site queries with nonzero jitter and a Euclidean or squared-Euclidean cost, the AVX2 search evaluates the four sites in the nearer box. It uses the [same distance bound](sampling-architecture.md#cellular-search) as the 3D and 4D searches. The result is accepted only if every lane beats the conservative lower bound for omitted sites. Otherwise the packet restarts with the full first ring. At (0.5, 0) with seed 184 and full jitter the winner has offsets (−1, −1), outside the initial box. A regression test puts this point in the last lane.

Dense cellular fills use the same vertical remainder traversal as the projection and gradient-grid kernels. The last one to three columns are evaluated directly when at least eight rows are available. The cached horizontal path still handles wider remainders and short grids.

The [search generator](../tools/search.py) specializes uncached AVX2 queries that need both distances. For each lane the first four rows cover the containing and nearer side on Y and Z. Every row visits all three X offsets. Only the five rows on opposite sides use the existing metric-specific lower bound. A row is skipped only when every lane's current second distance is strictly below its bound. Tied costs can still occupy both ranks. All nine rows together enumerate the entire first ring.

Changing the order is valid for the two distances because each step keeps the smallest two costs, including multiplicity. Queries that also return the winning site's identity retain their own tie rules. The original exterior checks still run for Manhattan and hybrid metrics. [Tests](../tests/search_review.agni) mix opposite orientations, cell boundaries and adjacent binary32 values around the center in a single packet.

## Four-dimensional Perlin

The [4D evaluator](../src/stream.agni) visits a fixed XY column in Z, W, Y order and writes samples to x-fastest output positions. Two-dimensional tiles embedded in four dimensions already have fixed XY within a column. The gradient omits one axis. The other three coefficients are signed units in axis order. Inserting a coefficient of zero at the omitted axis preserves the nonzero terms and their addition order. A zero sign can differ internally and is canonicalized at the output.

The evaluator stores the rounded XY contribution and the Z and W coefficients for each of 16 corners. A new column, octave, strip or grid Y coordinate invalidates the projection even if the hash is unchanged. A change in any lane's lattice key also triggers a refresh. The interpolation order remains X, Y, Z, W. [Differential tests](../tests/streaming.agni) check individual output bits, both extrema, guard values, layer counts, tile seams and partial packets against the scalar path.

## Code size and remaining costs

The [release inspection](../probes/vector-positions.json) and [previous inspection](../probes/sampling-architecture.json) cover the same nine SuperSimplex neighbor bodies and 72 AVX2 search bodies. Counts below sum the static instructions or bytes in those bodies. Loop iterations, execution frequency and time in callees are excluded.

| Inspected bodies | Previous build | This build |
| --- | ---: | ---: |
| Neighbor code size in bytes | 16,394 | 17,928 |
| Calls to the corner helper in neighbor bodies | 10 | 6 |
| Vector square roots in neighbor bodies | 10 | 14 |
| Vector divisions in neighbor bodies | 10 | 14 |
| Search code size in bytes | 172,719 | 196,769 |
| Maximum YMM stack stores in one search body | 57 | 102 |
| Maximum YMM stack reads in one search body | 58 | 182 |

Expanding the SuperSimplex loop moves arithmetic into the caller. The search changes trade a larger code footprint and more stack traffic in the largest bodies for fewer loop and row-bound decisions. The 15 inspected lattice specializations still include one with 86 YMM stack stores and 111 reads. These counts can identify candidates for reducing register pressure. They cannot attribute an elapsed-time difference to any individual instruction.

## Measurement limits

The [family driver](../bench/family-reference/README.md) runs the original 39 mapped families and seven shapes. Both engines are pinned to the same logical CPU. The supplementary paired runs compare Grain revisions separately. The two libraries use different fields. The results do not demonstrate numerical equivalence to FastNoise2 or N6 qualification.

The [earlier reference inspection](sampling-architecture.md#vector-kernels-and-remaining-costs) found no vector square root or division in the pinned FastNoise2 gradient warp overloads. Grain normalizes each generated direction. Poorly clustered positions reduce the number of shared keys. The [sine and power filters](rounding.md) retain a scalar fallback when rounding cannot be decided in SIMD. Removing those operations would need a separate numerical argument.

The [cross-target checks](vector-positions-targets.json) cover object generation and portable 16-lane arithmetic. They do not measure native AVX-512 or ARM performance.
