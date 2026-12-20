# FastNoise2 family diagnostics

Compare 39 Grain workloads with independently constructed FastNoise2 v1.1.1 graphs. Each workload runs on an x-fastest grid and a position array in two, three and four dimensions, plus a 2D periodic tile embedded in four dimensions. The report contains 273 comparisons. It measures the cost of each library’s native implementation. It cannot establish numerical equivalence or an N6 pass.

## Reproduce on Windows x64

Use the ClangCL and CMake environment from [the pinned reference](../reference/README.md), Agni 0.9.0, Python 3.10+ and NumPy for CPU pinning. From the repository root, run the first command if the pinned release library is missing.

```powershell
./bench/reference/build.ps1
python -B bench/family-reference/compare.py --agni .work/pin/bin/agni.exe --cpu 6 --output .work/family-compare.json
```

Choose a logical CPU available on the host or omit `--cpu` for OS scheduling. The default ISA is AVX2. Use `--isa avx512` only on hardware supported by both builds. Each FastNoise2 node must resolve to the requested ISA. The runner verifies the FastNoise2 and FastSIMD checkouts and links the existing relaxed static library in `.work/ref-fast`. It records the library hash. Rebuild the pinned library after any change to its inputs.

The script builds both consumers in release mode, then runs Grain followed by FastNoise2, then FastNoise2 followed by Grain. The ordering alternates at suite granularity. The unmodified [Grain family runner](../families/README.md) measures every available backend and verifies scalar agreement. Only the selected ISA contributes to the comparison. With `--cpu`, the driver pins itself after building and verifies the inherited process mask of each child.

Each batch cycles seeds 0, 1337 and −1729. Calibration doubles from three calls until the elapsed time reaches 1 ms or the batch reaches 3,072 calls. Validation, construction and calibration are untimed. Bulk writes and extrema are consumed inside the timed loop. FastNoise2 validation checks repeatability, finite values and extrema for every buffer. Both suites must report complete cases and stable per-engine digests across passes.

The JSON contains matched raw observations, source and executable hashes, machine information, the exclusion list and summaries. The separate `grain_preflight_by_pass` array retains validation digests for all 69 Grain families on every available backend. Its two entries must agree. The companion CSV reports the median of six batches per engine by default, three per pass. Each batch contributes one observation in ns/sample. `grain_time_over_fastnoise2` divides the Grain median by the FastNoise2 median. A value of 1.25 means Grain took 25% longer. A value of 0.75 means Grain took 25% less time. Short warm batches, rotating backend order within Grain, different neighboring workloads and OS noise limit these diagnostics.

## Graph mapping

The [C++ consumer](main.cpp) reproduces the counts, world-space origins, modular position sequences and tile steps in the [Grain consumer](../families/src/main.agni). The 33 × 32 periodic case uses the public tiling APIs. Grain orders torus components as cosine-x, sine-x, cosine-y, sine-y. FastNoise2 uses cosine-x, cosine-y, sine-x, sine-y. Both use the same two physical periods. Grain processes each tile row separately, so 32 partial packets contribute to its cost. FastNoise2 flattens the tile into 1,056 samples, divisible by both eight and sixteen.

| Mapped recipes | Differences that affect interpretation |
| --- | --- |
| Perlin, simplex, SuperSimplex, value, white, sine and checkerboard | Hashes, gradients, support sets and arithmetic vary. Value uses quintic weights in Grain and cubic Hermite in FastNoise2. The latter scales white through a domain node and converts checkerboard coordinates to integers differently. |
| Constant, gradient, Euclidean and dynamic Minkowski distance | FastNoise2 samples the exponent at the point displacement. A domain offset restores query coordinates. Its SIMD power approximation differs from Grain’s scaled norm. |
| Eight basic cellular cases | Metrics, rank choices and distance combinations match. Lattice centers, hash, jitter radius, search extent and output scaling differ. FastNoise2 maps distance outputs to its default range. A seed offset cancels FastNoise2’s lookup source increment. |
| Perlin and simplex fBm and ridged | Four octaves, frequency ratio 2 and gain 0.5. FastNoise2 multiplies by the inverse amplitude sum in a graph node. Grain normalizes internally. |
| Gradient grid, simplex and SuperSimplex matrix and outer-product warps | Each runs as a single warp and four progressive or independent layers. FastNoise2 uses a normalized initial amplitude for fixed gain. Lattice directions, gradient constructions, scaling and seed sequences differ. |
| Dynamic single warp | Both use a simplex matrix, per-axis coefficients and value-derived amplitude. FastNoise2 combines the remap and scale into one affine range. |

## Exclusions

The other 30 Grain recipes lack equivalent controls in the pinned native nodes.

* Compact-support simplex has no independent counterpart.
* Fifteen scalar-source warp cases sample one scalar field separately for each axis. The native FastNoise2 warp sources produce vectors.
* Eight ranked cell cases use a spatially varying Minkowski exponent. Grain samples this once per query and FastNoise2 per candidate displacement. FastNoise2 lookup selects only the nearest site.
* Four weighted or dynamically controlled fractals and two dynamic multilayer warps require per-sample amplitude normalization. Substituting a fixed divisor would change the requested work.
