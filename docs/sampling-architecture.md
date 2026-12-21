# Sampling architecture and performance evidence

[All 273 comparisons](../bench/results/sampling-architecture/README.md) · [Source at 3c4d5ed](https://github.com/willramanand/grain/tree/3c4d5ed) · [Verification](sampling-architecture-verification.log)

## What changed

The first pass changed position validation, cellular search, dense value interpolation and simplex support. The second pass changed gradient-grid warps, white noise, 2D vector corners, 4D gradient selection and simplex fractals. Neither pass changes the benchmark driver or the reference graphs.

### Validation and grid traversal

* [Position validation](../src/bulk.agni) accumulates the maximum absolute binary32 word separately for each axis. Positive finite values sort in magnitude order. Every infinity and NaN is above a finite limit after clearing the sign. On a failure, the scalar check starts at the beginning so that the first bad coordinate still determines the error. Invalid arrays can cost a full vector scan plus a scalar prefix. No output is written until validation succeeds.
* [Dense value noise](../src/generator_vectors.agni) keeps an eight-column strip fixed. All x-edge blends remain valid until the higher-axis lattice key changes. The column and seed are fixed and corners differ by fixed wrapping increments, so even a collision in the combined key gives the same edge hashes. Every row still computes its own y, z and w weights in order.
* [White noise](../src/batches.agni) extends the x and y hash chain across z, then extends the x, y and z chain across w. This trades contiguous row traversal for fewer serial mixer calls in 3D and 4D grids. An overlapping final packet stays within the row and duplicates only previously computed values.
* [Gradient-grid warps](../src/stream.agni) stage up to 32 packets at a time. A key change in any lane refreshes the full set of directions. Each octave begins with a fresh key. Later progressive layers in 3D and 4D use the general kernel because the moved coordinates can diverge. Each layer still uses its original seed, frequency, amplitude, rounding order and interpolation weights.
* [Simplex fBm and ridged](../src/simplex.agni) process up to 48 packets in octave order for 2D grids and positions and 3D grids. They bound each strip with the same two rounded scale operations as the samples. They use a 4-wide gradient table on each axis, an 8-wide table for larger 2D rectangles, or direct hashing when a neighbor could fall outside the table. Scattered 3D positions stayed on the direct path after a measured regression in the strip trial.

An alternating-build check exposed a checkerboard regression in 4D positions. The [previous release probe](https://github.com/willramanand/grain/blob/f986fab/probes/sampling-architecture.json) shows four calls to the index helper in the direct loop at 0xd1010. The corrected version at 0xd1b70 computes each axis with the existing grid term, then folds the parity with XOR. The new body contains four vector rounding instructions and no index helper calls. Either sign of zero converts to integer zero.

The caches are local to a single fill. No sample, direction, validation result or input address is retained across calls. The larger gradient-grid strip has two 32 × 4 × 32-byte coordinate arrays and 16 × 4 × 32 bytes of corner storage. These total 10 KiB before other locals and compiler spills.

### Cellular search

The AVX2 [search generator](../tools/search.py) uses a smaller first pass for uncached Euclidean and squared-Euclidean nearest queries in 3D and 4D with positive jitter. Each lane chooses the containing cell and its closer neighbor along each axis. Low-to-high x-fastest enumeration with strict comparison preserves the scalar tie order within that box.

Let t be the local query offset from the containing center, S the sum of squared offsets, and m the smallest absolute offset. Each component of t is in [−0.5, 0.5]. A center outside the box has at least one opposite step. This adds at least 1 + 2m to S, and the other axes cannot decrease S. By the triangle inequality the distance after displacing the site is at least √(S + 1 + 2m) − r in real arithmetic, where r ≤ 0.35.

The packet uses a 0.001 length margin. The sum of four squared odd bytes is at most 260100 and is exactly representable. Normalization involves a rounded square root, division and multiplication, with absolute displacement error below 0.000001 even allowing underflow. For first-ring candidates each component magnitude after displacement is below 1.851, and the squared sum stays below 14. Even 32 binary32 unit roundoffs at that scale are below 0.000027. The unadjusted lower bound is at least 0.65, so subtracting 0.001 reduces its square by at least 0.001299. Equality or uncertainty in any lane discards the partial result and runs the original search.

[Regression cases](../tests/search_review.agni) include a packet with one query at (0.5, 0, …). Seeds 332 in 3D and 31676 in 4D put the nearest site outside the initial box. The two-distance path instead visits higher-axis rows in near-to-far order independently per lane, retaining the original rank and exterior tests. It never uses the nearest-only exclusion rule.

### Vector kernels and remaining costs

The [support generator](../tools/support.py) separates ordinary simplex prefixes from SuperSimplex support. A two-bit entry records the direction of each pending subset step. Traversal consumes these entries in the original order. The 2D matrix and outer-product kernels share the linear first xor-shift of two salted hashes. The [4D gradient selector](../tools/packets.py) uses the high hash bits to identify the omitted component while retaining the order of the three signed additions.

The [Grain debugger report](../probes/sampling-architecture.json) contains 291 inspected procedures. The two 2D ordinary vector bodies at offsets 0x7d660 and 0x9f2f0 contain 278 and 254 instructions, respectively, with no helper calls. Both still have three vector square roots and three vector divisions. The probe detected no fused multiply-add in the inspected procedures and no allocation requests during the sampled cold, warm or rejected calls.

The [pinned FastNoise2 gradient warp](https://github.com/Auburn/FastNoise2/blob/903c1f2d2f9d53ddce94cd223f32727d9ab3aeaa/include/FastNoise/Generators/DomainWarp.inl) interpolates hash components and rescales the result. Its [AVX2 object](../probes/warp-reference.json) contains 26, 64 and 150 fused multiply-add or subtract instructions in the 2D, 3D and 4D gradient warp overloads, respectively. None of those overloads contains a vector square root or vector division. Grain normalizes each gradient-grid direction separately. Scattered inputs have fewer opportunities to reuse those directions. These counts describe different procedures and cannot be divided to predict a speedup.

Grain's [sine and power filters](rounding.md) also retain scalar fallback where the rounding interval is ambiguous. Replacing them with a lower-precision approximation or skipping the normalization step would change the field. None of those substitutions was used.

## Reproduce the checks

Use the pinned compiler and reference build from the [family comparison guide](../bench/family-reference/README.md). The native run needs the Windows SDK debugger, LLVM, CMake and ClangCL. The [target report](sampling-architecture-targets.json) covers object generation and a portable arithmetic test. It does not measure native AVX-512 or ARM execution.

~~~powershell
python -B tools/verify.py --oracle --native
python -B probes/check.py --agni .work/pin/bin/agni.exe
python -B tools/targets.py --portable16
python -B probes/warp_reference.py bench/results/sampling-architecture/comparison.json
~~~
