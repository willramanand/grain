# Grain and FastNoise2 v1.1.1

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**All ten original uniform-grid limits passed in both fast sessions.** The separate B2 graph met both stretch limits, and the single forced AVX2 diagnostic met the ten primary limits. In the broader small-batch diagnostic Grain recorded a lower median time in **4 of 273** matched cases. The workloads have different shapes, algorithms and timing protocols. The original result does not establish a general speed advantage.

[Open the offline explorer](families.html) · [Comparison CSV](comparison.csv) · [Reproduction](../../family-reference/README.md) · [Numerical evidence](../../../docs/parity-review.md)

## Small batches and periodic fields

The [Grain-only suite](../../families/README.md) measures 69 recipes on seven shapes each. Each profile covers 1,449 cases with nine rounds per backend and 13,041 total observations. The [strict](families-strict.json) and [fast](families-fast.json) records use the harness at `922600f`. The [matched runs](comparison.json) subsequently reset the validation buffers to NaN before every fill. The saved preflight digests match the original records for all 1,449 combinations in both profiles. The fill verification also compares all samples against scalar output and recomputes min and max.

The matched diagnostic runs 39 recipes on AVX2 in both libraries. The other 30 have [control or algorithm differences](../../family-reference/README.md#exclusions) that prevent a defensible match. Each grid or tile has 1,056 samples and each position set has 1,051. The periodic column measures 2D output from a 4D source. Each cell is Grain time divided by FastNoise2 time, using each library's median of six batches. Below one favors Grain.

Both matched comparisons used Windows x64 and the same Core i9-13900K with CPU 6 affinity. The separate Grain-only suites used OS scheduling. The matched family comparison alternated whole suites, three rounds per order. It uses different noise functions, compiler settings and SIMD strategies. The ratios are diagnostic. There is no confidence interval or acceptance threshold for this matrix.

| Family | 2D grid | 2D positions | 3D grid | 3D positions | 4D grid | 4D positions | Periodic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cell_difference | 52.988× | 57.262× | 23.696× | 23.740× | 13.324× | 11.570× | 11.793× |
| cell_distance | 53.489× | 56.526× | 21.158× | 21.712× | 9.273× | 9.095× | 9.774× |
| cell_lookup | 39.524× | 40.606× | 17.804× | 17.617× | 7.854× | 7.572× | 8.431× |
| cell_product | 52.572× | 53.949× | 20.963× | 19.869× | 9.847× | 9.367× | 9.907× |
| cell_ratio | 51.683× | 56.044× | 21.043× | 21.245× | 9.538× | 8.787× | 9.771× |
| cell_second | 53.583× | 56.931× | 21.217× | 20.770× | 9.576× | 8.992× | 9.792× |
| cell_sum | 57.266× | 61.031× | 23.337× | 25.463× | 11.863× | 13.119× | 14.610× |
| cell_value | 49.211× | 51.649× | 23.896× | 23.900× | 10.322× | 9.765× | 10.749× |
| checkerboard | 49.456× | 38.324× | 43.956× | 36.611× | 37.997× | 53.257× | 13.652× |
| constant | 5.156× | 5.523× | 3.791× | 3.445× | 21.750× | 19.863× | 6.080× |
| distance | 28.254× | 19.147× | 24.246× | 18.653× | 22.298× | 25.057× | 10.742× |
| dynamic_warp | 26.440× | 26.416× | 15.988× | 17.372× | 11.485× | 12.033× | 12.554× |
| fbm | 9.333× | 9.649× | 5.580× | 5.113× | 6.711× | 6.530× | 7.500× |
| gradient | 34.332× | 23.558× | 25.535× | 19.128× | 22.620× | 25.921× | 11.230× |
| gradient_grid_independent | 40.742× | 42.663× | 33.720× | 33.693× | 33.066× | 33.871× | 41.846× |
| gradient_grid_progressive | 39.258× | 39.703× | 33.411× | 33.054× | 33.622× | 33.994× | 40.144× |
| gradient_grid_warp | 26.340× | 25.856× | 20.381× | 19.968× | 22.887× | 23.113× | 26.306× |
| minkowski | 40.838× | 40.589× | 23.326× | 25.979× | 17.373× | 18.465× | 20.664× |
| perlin | 0.462× | 0.828× | 1.590× | 1.164× | 3.524× | 3.301× | 3.533× |
| perlin_fbm | 0.459× | 1.462× | 1.291× | 1.073× | 3.248× | 3.246× | 3.987× |
| perlin_ridged | 0.504× | 1.503× | 1.343× | 1.095× | 3.803× | 3.796× | 4.425× |
| ridged | 11.477× | 11.603× | 6.344× | 5.957× | 7.183× | 7.154× | 8.142× |
| simplex | 1.304× | 1.163× | 1.147× | 1.156× | 5.386× | 5.080× | 4.761× |
| simplex_matrix_independent | 50.137× | 49.111× | 20.598× | 21.994× | 14.741× | 15.820× | 19.588× |
| simplex_matrix_progressive | 43.976× | 44.710× | 20.047× | 21.390× | 13.906× | 16.089× | 19.729× |
| simplex_matrix_warp | 31.725× | 33.003× | 15.509× | 16.574× | 11.105× | 13.327× | 13.826× |
| simplex_outer_independent | 37.490× | 41.211× | 32.834× | 34.298× | 16.741× | 19.261× | 23.007× |
| simplex_outer_progressive | 37.070× | 39.478× | 31.478× | 33.035× | 17.077× | 19.193× | 22.632× |
| simplex_outer_warp | 28.960× | 28.759× | 22.119× | 21.684× | 12.350× | 15.460× | 15.385× |
| sine | 23.837× | 23.883× | 25.647× | 27.167× | 25.402× | 21.624× | 18.408× |
| super_matrix_independent | 60.514× | 58.712× | 21.277× | 22.843× | 12.343× | 13.434× | 14.735× |
| super_matrix_progressive | 53.091× | 55.531× | 20.864× | 21.590× | 11.853× | 12.536× | 14.643× |
| super_matrix_warp | 40.328× | 43.179× | 16.590× | 18.941× | 9.660× | 11.142× | 10.492× |
| super_outer_independent | 52.493× | 51.672× | 31.445× | 33.402× | 16.481× | 20.629× | 21.377× |
| super_outer_progressive | 47.419× | 53.862× | 31.521× | 32.677× | 17.850× | 20.098× | 21.329× |
| super_outer_warp | 36.919× | 37.247× | 23.379× | 24.759× | 13.785× | 17.562× | 16.167× |
| super_simplex | 66.817× | 58.707× | 32.642× | 38.322× | 26.042× | 38.321× | 32.313× |
| value | 10.149× | 8.670× | 9.097× | 8.240× | 7.645× | 6.973× | 6.495× |
| white | 29.059× | 21.372× | 25.006× | 21.014× | 23.706× | 33.869× | 14.360× |

The [pilot](comparison-pilot.json) recorded 8 lower Grain medians. The C++ build issued MSB8029 for using the system temporary directory. The final build moved to a private project work directory. Input hashes for all files except that driver match across runs. Grain was lower in both runs for 3 cases and higher in both for 264. The remaining 6 changed direction. Some verification work ran on separate logical CPUs during diagnostics. Clocks were uncontrolled.

Only the 2D Perlin, Perlin fBm and ridged Perlin grids recorded lower Grain medians in both matched runs. The largest ratio in the final run was 66.82× for a 2D SuperSimplex grid. The higher ratios can include different support sizes, arithmetic and search work as well as implementation overhead.

Use `python bench/families/report.py bench/results/parity` to validate the stored medians, check the validation digests across the independent and matched suites, and regenerate the offline HTML report. Download or open it locally to use the filters. The matched source is at `7c82659`.

### Remaining costs

- SuperSimplex enumerates the support neighborhood. Cellular search ranks candidates and prunes by distance. Both still perform scalar work within vector packets. Vector warp bases also evaluate per lane, and layered warps repeat that cost. These are candidates for profiling. The ratios alone cannot assign the cost to one operation.
- General 4D plans execute a prepared instruction stream. Bare 2D and 3D revision 1 kernels can take specialized paths. The public positions interface validates inputs before writing. Short rows and small arrays give less opportunity to amortize fixed costs.
- The torus implementation stages coordinates in blocks and submits rows separately. At width 33, an eight-lane backend processes five packets per row, or 1,280 lanes for 1,056 samples. FastNoise2 handles the same sample count in flattened packets. Grain's partial lanes duplicate the last valid point and only the requested results are stored.

## Original N6 comparison

The two automatic sessions, two B2 sessions and one strict diagnostic use [the original cases](../../../docs/benchmark-review.md). The [build and reproduction guide](../../reference/README.md) describes the reference checkout. The measured candidate revision is `922600f`. Measurements compare direct C++ FastNoise2 and the Agni consumer on CPU 6. Both resolved to AVX2 on this machine. Both libraries run a full public fill with extrema. The original kit uses equivalent-work class W. See the [replay receipts](replay.json) and [quality report](quality.json). All calibration checks passed and no pairs were discarded. The host was shared, with no clock lock or thermal telemetry. The stability table shows why a single run should not be treated as a fixed ratio.

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the ratio of the separate nearest-rank p95 times must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. A and B are the two fast automatic runs. Both use the same executable, case order, CPU affinity and thresholds. All results are retained.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.439 | 1.629 | 2275.3 | 613.9 | 0.2711 | 0.2685–0.2746 | 0.3686 | 1.10 | within |
| P3 | 0.825 | 3.340 | 1211.9 | 299.4 | 0.2477 | 0.2434–0.2511 | 0.2363 | 1.10 | within |
| S2 | 1.107 | 1.261 | 903.6 | 792.8 | 0.8767 | 0.8731–0.8849 | 0.9045 | 1.10 | within |
| S3 | 2.168 | 2.819 | 461.3 | 354.7 | 0.7683 | 0.7607–0.7718 | 0.7949 | 1.10 | within |
| F2 | 2.061 | 9.066 | 485.1 | 110.3 | 0.2268 | 0.2252–0.2284 | 0.2331 | 1.10 | within |
| F3 | 2.532 | 12.755 | 395.0 | 78.4 | 0.1979 | 0.1967–0.2019 | 0.2146 | 1.10 | within |
| R3 | 3.531 | 16.147 | 283.2 | 61.9 | 0.2192 | 0.2160–0.2225 | 0.2290 | 1.10 | within |
| T2 | 2.570 | 6.147 | 389.1 | 162.7 | 0.4198 | 0.4150–0.4231 | 0.3967 | 1.25 | within |
| H2 | 3.213 | 14.123 | 311.3 | 70.8 | 0.2282 | 0.2258–0.2293 | 0.2453 | 1.25 | within |
| C3 | 2.480 | 12.850 | 403.3 | 77.8 | 0.1959 | 0.1934–0.2090 | 0.2177 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.420 | 1.035 | 2381.9 | 966.6 | 0.4063 | 0.4039–0.4116 | 0.4190 | 1.10 | within |
| P3 | 0.814 | 3.332 | 1229.2 | 300.1 | 0.2475 | 0.2415–0.2516 | 0.2568 | 1.10 | within |
| S2 | 1.096 | 1.246 | 912.8 | 802.2 | 0.8778 | 0.8703–0.8820 | 0.8822 | 1.10 | within |
| S3 | 2.112 | 3.061 | 473.6 | 326.7 | 0.6898 | 0.6845–0.6942 | 0.6523 | 1.10 | within |
| F2 | 1.970 | 13.122 | 507.6 | 76.2 | 0.1496 | 0.1484–0.1504 | 0.1483 | 1.10 | within |
| F3 | 2.522 | 12.673 | 396.4 | 78.9 | 0.2006 | 0.1974–0.2022 | 0.2204 | 1.10 | within |
| R3 | 3.476 | 15.890 | 287.7 | 62.9 | 0.2187 | 0.2163–0.2209 | 0.1976 | 1.10 | within |
| T2 | 2.528 | 8.723 | 395.6 | 114.6 | 0.2967 | 0.2923–0.3057 | 0.3434 | 1.25 | within |
| H2 | 3.190 | 6.286 | 313.5 | 159.1 | 0.5048 | 0.4957–0.5092 | 0.4634 | 1.25 | within |
| C3 | 2.619 | 13.146 | 381.9 | 76.1 | 0.2011 | 0.1944–0.2120 | 0.2246 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 4.348 | 12.882 | 230.0 | 77.6 | 0.3401 | 0.3349–0.3463 | 0.3513 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 4.505 | 12.220 | 222.0 | 81.8 | 0.3657 | 0.3615–0.3718 | 0.3759 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.415 | 1.140 | 2411.3 | 877.3 | 0.3665 | 0.3631–0.3687 | 0.3907 | 1.10 | within |
| P3 | 1.034 | 3.743 | 967.0 | 267.2 | 0.2783 | 0.2721–0.2862 | 0.2793 | 1.10 | within |
| S2 | 1.267 | 1.708 | 789.5 | 585.5 | 0.7363 | 0.7274–0.7472 | 0.7593 | 1.10 | within |
| S3 | 2.426 | 2.991 | 412.3 | 334.4 | 0.8055 | 0.7712–0.8304 | 0.7974 | 1.10 | within |
| F2 | 2.591 | 9.050 | 385.9 | 110.5 | 0.2862 | 0.2839–0.2918 | 0.3057 | 1.10 | within |
| F3 | 3.066 | 14.283 | 326.2 | 70.0 | 0.2180 | 0.2147–0.2246 | 0.2282 | 1.10 | within |
| R3 | 4.279 | 20.066 | 233.7 | 49.8 | 0.2129 | 0.2104–0.2167 | 0.2336 | 1.10 | within |
| T2 | 3.110 | 9.085 | 321.5 | 110.1 | 0.3462 | 0.3426–0.3491 | 0.3583 | 1.25 | within |
| H2 | 3.974 | 9.243 | 251.6 | 108.2 | 0.4290 | 0.4225–0.4363 | 0.4272 | 1.25 | within |
| C3 | 3.516 | 15.769 | 284.4 | 63.4 | 0.2209 | 0.2185–0.2268 | 0.2434 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | F3 +2.6% | C3 +9.9% | 7 | R3 2.65× |
| fast-b | H2 +1.5% | C3 +10.0% | 3 | C3 1.61× |
| b2-a | B2 +1.2% | B2 +1.2% | 0 | B2 1.11× |
| b2-b | B2 +0.8% | B2 +0.9% | 1 | B2 1.55× |
| strict | C3 -2.0% | P3 -12.7% | 2 | F2 1.45× |
