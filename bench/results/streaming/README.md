# Grain packet performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

Grain recorded a lower median time than FastNoise2 in **47 of 273** small workloads. It won 34 in both runs, lost 199 in both, and 40 changed order or tied. The median Grain/FastNoise2 time ratio was **1.627×**. The broad gap remains open.

[Interactive table](workloads.html) · [All timings by workload](workloads.csv) · [Run A](comparison.json) · [Starting build](before.json) · [Run B](repeat.json)

## What changed

Compared with Grain at [d450828](https://github.com/willramanand/grain/commit/d450828), [1398527](https://github.com/willramanand/grain/commit/1398527) improved 262 pooled medians. Both candidate runs beat the starting build on the same 262 workloads. The median of the per-workload speedups was **10.23×**. Grain's ratio to FastNoise2 fell in 267 cases. Counts and ratios describe this host, with each workload weighted equally.

| Workload group | Cases | Improved vs Grain | Median speedup | Median Grain / FN2 | Beat FN2 | Beat FN2 twice | All four passes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SuperSimplex | 7 | 7 | 13.04× | 1.97× | 0 | 0 | 0 |
| Cellular | 56 | 56 | 14.44× | 1.33× | 17 | 12 | 9 |
| Gradient grid warps | 21 | 21 | 9.31× | 2.85× | 0 | 0 | 0 |
| Simplex vector warps | 42 | 42 | 11.51× | 1.46× | 7 | 4 | 0 |
| SuperSimplex vector warps | 42 | 42 | 11.82× | 1.67× | 6 | 3 | 1 |
| Dynamic warp | 7 | 7 | 6.47× | 2.16× | 0 | 0 | 0 |
| Simplex fractals | 14 | 14 | 3.44× | 1.67× | 0 | 0 | 0 |
| Classic Perlin and simplex | 28 | 17 | 1.49× | 1.16× | 9 | 8 | 4 |
| Sine and Minkowski | 14 | 14 | 5.39× | 3.52× | 2 | 2 | 1 |
| Other generators | 42 | 42 | 7.31× | 1.88× | 6 | 5 | 4 |
| All | 273 | 262 | 10.23× | 1.63× | 47 | 34 | 19 |

## Method

The final order was candidate A, original build, candidate B. Each [unmodified paired runner](../../family-reference/README.md) alternated Grain first and FastNoise2 first, with three batches per pass, using seeds 0, 1337 and −1729. Each batch contains complete three-seed cycles. The three sessions recorded 69, 5 and 39 lower Grain medians respectively. We rebuilt the original package and measurement tools from the starting commit and checked its input hashes against the initial capture. Both builds used the same pinned Agni 0.9.0, FastNoise2 v1.1.1, FastSIMD, ClangCL and native library. Runs used Windows x64 on an Intel Core i9-13900K with AVX2, one thread pinned to logical CPU 6. Frequency and background load were uncontrolled.

Each final engine time is the median of its 12 normalized batch times from A and B. Starting Grain times use six. Smaller values win. A ratio of 1.5× means Grain took 50% more time. Speedup divides starting Grain time by final Grain time. The original comparison used 1,056 grid or tile outputs and 1,051 scattered positions. Tileable means a 2D tile evaluated through 4D coordinates. The two libraries produce different fields. The small-batch comparison is diagnostic and has no acceptance threshold. A small lead or an isolated regression is weak evidence with this sample count.

For each backend and seed, the runner checks every sample and both extrema against scalar Grain before timing. All 1,449 preflight digests agreed across passes and builds. FastNoise2 output digests also repeated within that implementation. The [audit and explorer generator](../../family-reference/progress.py) checks inputs, outputs and medians. Run `python -B bench/family-reference/progress.py bench/results/streaming` to regenerate the CSV and local HTML. No timing rows were removed.

## Differences between passes

A comparison of pass medians is sensitive to changes in host load. Grain took less time in **19** cases across all four passes and took more time or tied in all four in **148**. For the other cases the lead depended on the pass. The four pass ratios in the CSV use separate medians of three batches per engine. Changes in process order and host conditions cannot be separated here.

| Pass | First engine | Grain wins | Median Grain / FN2 | Grain vs A1 | FN2 vs A1 |
| --- | --- | ---: | ---: | ---: | ---: |
| A1 | Grain | 93 | 1.267× | 1.000× | 1.000× |
| A2 | FastNoise2 | 52 | 1.571× | 0.974× | 0.727× |
| B1 | Grain | 46 | 1.889× | 1.360× | 0.911× |
| B2 | FastNoise2 | 53 | 1.711× | 1.166× | 0.862× |

The last two columns compare each engine with its own first pass, taking the median of the per-workload time ratios. These measurements are descriptive. They do not establish how much any particular computer will gain.

## Largest remaining costs

The ten largest absolute gaps come from gradient-grid warps and SuperSimplex outer-product warps. The table ranks workloads by extra time per sample. A large percentage on a very cheap generator may matter less than a small percentage on an expensive one.

| Family | Shape | Grain ns | FN2 ns | Extra ns | Time ratio | Passes won |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| super_outer_independent | 4D positions | 187.274 | 99.152 | 88.122 | 1.889× | 1/4 |
| super_outer_progressive | 4D tileable | 175.434 | 99.937 | 75.497 | 1.755× | 0/4 |
| gradient_grid_progressive | 4D tileable | 76.306 | 20.957 | 55.349 | 3.641× | 0/4 |
| gradient_grid_progressive | 4D positions | 73.682 | 18.956 | 54.726 | 3.887× | 0/4 |
| gradient_grid_independent | 4D tileable | 74.008 | 22.881 | 51.126 | 3.234× | 0/4 |
| super_outer_progressive | 4D positions | 152.811 | 102.014 | 50.797 | 1.498× | 1/4 |
| gradient_grid_progressive | 4D grid | 70.630 | 20.516 | 50.114 | 3.443× | 0/4 |
| gradient_grid_independent | 4D grid | 71.350 | 22.497 | 48.853 | 3.171× | 1/4 |
| super_outer_independent | 3D positions | 80.996 | 33.269 | 47.727 | 2.435× | 1/4 |
| gradient_grid_independent | 4D positions | 74.110 | 27.849 | 46.261 | 2.661× | 0/4 |

## Where the time goes

- [Simplex tiles](../../../src/simplex.agni) fill short strips along the vertical axis when this saves packets. A final partial position packet overlaps a full group and hashes its own gradients. The compact gradient table covers only the disjoint full groups. [Tests](../../../tests/vector_graphs.agni) put a non-lattice outlier outside that rectangle for all seven tail lengths. [Perlin fractals](../../../src/bulk.agni) dispatch directly to their octave loop for AVX2 positions.

- [SuperSimplex and displacements](../../../src/support.agni) now traverse packed neighborhoods. The nearest-vertex test, multiple neighboring supports and direction normalization still cost work. A 4D gradient-grid displacement blends 16 corners in scalar order. Layered warps repeat the displacement at each frequency.
- [Cellular search](../../../src/search.agni) rejects rows using conservative bounds. Scattered points can keep a row active for only one lane. Manhattan and hybrid metrics have extra boundary checks. Ambiguous sites still require the ordered reference search.
- [Fused plans](../../../src/stream.agni) avoid interpreting each instruction for plain generators, fixed layers and common direct warps. Dynamic graphs still dispatch instructions. [Grid and tile traversal](../../../src/batches.agni) preserves coordinate rounding, validates position arrays before writes and handles seams and partial packets.
- [Sine and variable powers](../../../docs/rounding.md) use binary64 bounds and fall back on ambiguous lanes. Scattered sine cannot reuse one factor across a whole row. Variable-power distance normalizes its input and evaluates powers before the final root. These are implementation costs. The timings do not isolate the share attributable to each one.

## Regressions in the pooled comparison

| Family | Shape | Starting ns/sample | Final ns/sample | Change |
| --- | --- | ---: | ---: | ---: |
| perlin | 2D grid | 0.556 | 0.891 | +60.4% |
| simplex | 3D positions | 2.931 | 4.088 | +39.5% |
| perlin_ridged | 2D grid | 2.074 | 2.848 | +37.3% |
| simplex | 2D positions | 1.626 | 2.118 | +30.2% |
| perlin_fbm | 2D positions | 5.854 | 7.501 | +28.1% |
| perlin_ridged | 2D positions | 6.104 | 7.811 | +28.0% |
| perlin_fbm | 2D grid | 1.910 | 2.348 | +22.9% |
| perlin | 3D positions | 3.483 | 4.105 | +17.9% |
| perlin_fbm | 3D positions | 14.199 | 15.915 | +12.1% |
| perlin_ridged | 3D positions | 14.179 | 15.689 | +10.6% |
| perlin | 2D positions | 1.706 | 1.777 | +4.1% |

## Alternating build recheck

The 11 pooled regressions were concentrated in four classic families. We rechecked all 28 workloads in those families in [four adjacent pairs](../../family-reference/README.md#recheck-the-classic-fields), alternating which Grain build ran first. The timing corpus and pinned CPU were the same. Each pair used nine batches per build. The table shows the median of four candidate / starting time ratios for AVX2, with the number of pairs in which the candidate was faster.

Of the 11 pooled regressions, **1** remained slower by the median paired ratio and **0** had no faster pair. The only remaining median regression was 3D Perlin positions. Each build won two pairs. The [full results](classic.csv) and [raw observations](classic-trials.csv) include scalar and portable4. The recheck does not change any of the 273 scores.

| Family | Shape | Pooled change | Recheck change | Pairs faster |
| --- | --- | ---: | ---: | ---: |
| perlin | 3D positions | +17.9% | +2.2% | 2/4 |
| perlin | 2D grid | +60.4% | -1.7% | 3/4 |
| simplex | 3D positions | +39.5% | -2.0% | 3/4 |
| perlin_ridged | 2D grid | +37.3% | -2.2% | 3/4 |
| simplex | 2D positions | +30.2% | -3.0% | 3/4 |
| perlin_fbm | 2D positions | +28.1% | -3.0% | 4/4 |
| perlin_fbm | 2D grid | +22.9% | -3.5% | 4/4 |
| perlin | 2D positions | +4.1% | -4.9% | 4/4 |
| perlin_fbm | 3D positions | +12.1% | -5.0% | 4/4 |
| perlin_ridged | 3D positions | +10.6% | -5.5% | 4/4 |
| perlin_ridged | 2D positions | +28.0% | -7.8% | 4/4 |

## All 273 small workloads

Each cell is Grain time divided by FastNoise2 time. See the [CSV](workloads.csv) for absolute times, separate run ratios and change percentages.

| Family | 2D grid | 2D positions | 3D grid | 3D positions | 4D grid | 4D positions | Tileable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| cell_difference | 1.705× | 1.743× | 1.304× | 1.441× | 0.794× | 1.336× | 0.964× |
| cell_distance | 1.444× | 1.505× | 0.788× | 1.153× | 0.672× | 0.786× | 0.439× |
| cell_lookup | 2.525× | 2.377× | 1.462× | 1.320× | 0.796× | 0.818× | 0.503× |
| cell_product | 1.736× | 1.685× | 1.097× | 1.536× | 0.723× | 1.366× | 1.012× |
| cell_ratio | 2.173× | 2.219× | 1.249× | 2.208× | 0.780× | 1.660× | 1.057× |
| cell_second | 1.231× | 2.184× | 0.883× | 1.771× | 0.686× | 1.118× | 0.730× |
| cell_sum | 1.568× | 1.633× | 1.032× | 1.720× | 0.610× | 1.583× | 1.019× |
| cell_value | 1.982× | 1.978× | 1.454× | 2.003× | 0.900× | 1.357× | 0.600× |
| checkerboard | 3.005× | 4.415× | 2.088× | 4.014× | 1.340× | 3.639× | 1.553× |
| constant | 0.276× | 1.575× | 0.346× | 1.094× | 0.312× | 1.525× | 0.041× |
| distance | 1.370× | 1.206× | 1.323× | 1.343× | 0.869× | 1.478× | 1.653× |
| dynamic_warp | 3.455× | 3.727× | 2.157× | 2.163× | 1.812× | 1.864× | 1.399× |
| fbm | 2.335× | 1.687× | 1.192× | 1.223× | 1.662× | 1.448× | 1.832× |
| gradient | 2.075× | 1.895× | 1.374× | 2.310× | 0.803× | 2.261× | 1.736× |
| gradient_grid_independent | 2.591× | 2.670× | 2.450× | 2.610× | 3.171× | 2.661× | 3.234× |
| gradient_grid_progressive | 2.854× | 3.625× | 3.134× | 3.080× | 3.443× | 3.887× | 3.641× |
| gradient_grid_warp | 3.513× | 3.042× | 2.542× | 2.355× | 2.660× | 2.575× | 2.444× |
| minkowski | 4.039× | 4.116× | 3.157× | 3.684× | 3.960× | 3.355× | 2.437× |
| perlin | 0.633× | 1.544× | 0.662× | 0.996× | 1.193× | 1.476× | 1.116× |
| perlin_fbm | 0.356× | 1.112× | 0.689× | 1.016× | 1.150× | 1.184× | 1.176× |
| perlin_ridged | 0.488× | 1.714× | 0.756× | 1.026× | 1.462× | 1.377× | 1.459× |
| ridged | 2.031× | 2.164× | 1.489× | 1.313× | 1.627× | 2.167× | 2.058× |
| simplex | 0.866× | 1.341× | 0.880× | 1.290× | 1.866× | 1.954× | 1.906× |
| simplex_matrix_independent | 2.089× | 2.494× | 0.934× | 1.087× | 0.803× | 0.766× | 0.700× |
| simplex_matrix_progressive | 2.314× | 2.751× | 1.190× | 1.268× | 0.864× | 0.882× | 0.892× |
| simplex_matrix_warp | 3.127× | 2.449× | 1.301× | 1.166× | 1.337× | 1.033× | 1.044× |
| simplex_outer_independent | 2.286× | 2.543× | 2.520× | 1.945× | 1.543× | 1.443× | 1.477× |
| simplex_outer_progressive | 2.282× | 2.841× | 2.007× | 2.360× | 1.440× | 1.467× | 1.459× |
| simplex_outer_warp | 2.255× | 2.620× | 1.717× | 1.839× | 1.254× | 1.318× | 1.331× |
| sine | 1.224× | 8.467× | 0.877× | 8.340× | 0.941× | 8.265× | 1.200× |
| super_matrix_independent | 4.042× | 3.139× | 1.509× | 1.375× | 0.380× | 0.720× | 0.898× |
| super_matrix_progressive | 4.029× | 4.300× | 1.571× | 1.785× | 1.062× | 1.191× | 0.994× |
| super_matrix_warp | 3.200× | 3.259× | 1.059× | 1.459× | 0.597× | 1.188× | 0.965× |
| super_outer_independent | 3.369× | 3.622× | 2.063× | 2.435× | 1.175× | 1.889× | 1.278× |
| super_outer_progressive | 3.222× | 3.142× | 2.177× | 2.238× | 1.424× | 1.498× | 1.755× |
| super_outer_warp | 2.986× | 2.843× | 1.965× | 2.077× | 1.212× | 1.585× | 1.120× |
| super_simplex | 3.422× | 3.177× | 1.967× | 1.905× | 1.608× | 2.049× | 1.738× |
| value | 2.555× | 2.684× | 1.865× | 1.931× | 2.052× | 1.983× | 1.788× |
| white | 2.851× | 3.469× | 2.973× | 4.453× | 3.478× | 4.828× | 2.289× |

## Verification

- [First-party verification](../../../docs/streaming-verification.log) covered 11 packages, 15 test programs in debug and release with and without AVX2, both oracle suites, Studio and the native bindings.
- [Cross-target evidence](../../../docs/streaming-targets.json) covers six object formats and a separate 483-case portable 16-lane arithmetic run. Only Windows x64 ran natively. No native AVX-512 timing or ARM runtime result is claimed.
- [Debugger evidence](../../../probes/streaming.json) includes packet disassembly and no observed allocator requests in the cold, warm or rejected probe windows. That evidence covers the exercised paths.
- [Replay](replay.json) matched 6,293,091 samples per tested path. [Quality](quality.json) records the field checks, including the reference comparisons for the original workloads.

## Original grid qualification

The original suite uses larger grids and a [separate pinned reference](../../reference/README.md). Fast A met 10/10 limits and Fast B met 9/10. The B2 stretch case met its timing target in 2/2 sessions. The forced AVX2 strict diagnostic met 10/10 timing limits. These results describe the tested host and [workload mapping](../../../docs/benchmark-review.md). They do not qualify the 273 small workloads.

The runner restarted B2 B when a 19.54 ms batch fell below the 20 ms floor. Its [manifest](b2-b/run-manifest.json) retains all eight pairs from the interrupted attempt. Each scored or diagnostic set contains all 30 pairs from its completed attempt. Background load and processor frequency were uncontrolled. Individual slow batches affect the tail ratios.

### Dense 2D simplex timing variation

Fast B missed the 1.35 p95 limit. Both of the first two Grain batches exceeded 210 ms, while its median batch was about 70 ms. Fast A had unusually slow FastNoise2 batches. The p95 score divides each engine's second-largest batch time out of 30. Individual spikes can move the ratio in either direction. These data do not establish the cause of each spike.

Two additional isolated S2 sessions used the same automatic profile and CPU. Their manifests retain diagnostic status and their score files list the other nine cases as missing. Neither changes the two full scores. Times below are milliseconds per batch. Compare ratios across sessions because the calibrated cycle count varies.

| Session | Cycles | Grain median | Grain p95 | FN2 median | FN2 p95 | Median paired ratio | p95 ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [fast-a](fast-a/timings.csv) | 54 | 54.23 | 101.44 | 74.53 | 297.91 | 0.764 | 0.341 |
| [fast-b](fast-b/timings.csv) | 57 | 69.99 | 210.46 | 78.26 | 150.29 | 0.904 | 1.400 |
| [s2-a](s2-a/timings.csv) | 60 | 52.12 | 54.29 | 59.40 | 62.41 | 0.886 | 0.870 |
| [s2-b](s2-b/timings.csv) | 61 | 52.45 | 55.45 | 58.88 | 64.46 | 0.883 | 0.860 |

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the ratio of the separate nearest-rank p95 times must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. A and B are the two fast automatic runs. Both use the same executable, case order, CPU affinity and thresholds. All results are retained.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.713 | 1.427 | 1402.5 | 700.9 | 0.4825 | 0.4034–0.5418 | 0.6571 | 1.10 | within |
| P3 | 1.167 | 6.127 | 856.6 | 163.2 | 0.2502 | 0.2219–0.2631 | 0.4072 | 1.10 | within |
| S2 | 1.277 | 1.755 | 783.0 | 569.8 | 0.7641 | 0.7082–0.7922 | 0.3405 | 1.10 | within |
| S3 | 2.822 | 3.586 | 354.4 | 278.9 | 0.7665 | 0.7501–0.8099 | 0.7461 | 1.10 | within |
| F2 | 3.313 | 9.354 | 301.8 | 106.9 | 0.3475 | 0.3262–0.3631 | 0.3397 | 1.10 | within |
| F3 | 3.749 | 20.292 | 266.8 | 49.3 | 0.1863 | 0.1767–0.1955 | 0.7828 | 1.10 | within |
| R3 | 5.016 | 27.181 | 199.4 | 36.8 | 0.1771 | 0.1673–0.1890 | 0.1268 | 1.10 | within |
| T2 | 4.154 | 8.993 | 240.7 | 111.2 | 0.4550 | 0.4391–0.4719 | 0.5304 | 1.25 | within |
| H2 | 4.861 | 9.750 | 205.7 | 102.6 | 0.4998 | 0.4892–0.5099 | 0.8434 | 1.25 | within |
| C3 | 28.953 | 131.365 | 34.5 | 7.6 | 0.1950 | 0.1730–0.2512 | 0.2143 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.757 | 1.520 | 1320.7 | 658.0 | 0.4985 | 0.4859–0.5047 | 0.5621 | 1.10 | within |
| P3 | 1.106 | 4.672 | 904.0 | 214.1 | 0.2448 | 0.2230–0.2528 | 0.3221 | 1.10 | within |
| S2 | 1.561 | 1.746 | 640.5 | 572.8 | 0.9043 | 0.8485–0.9757 | 1.4003 | 1.10 | tail-over |
| S3 | 2.847 | 3.813 | 351.3 | 262.3 | 0.7759 | 0.7341–0.8411 | 1.3095 | 1.10 | within |
| F2 | 3.414 | 10.984 | 292.9 | 91.0 | 0.3554 | 0.3051–0.3729 | 0.3945 | 1.10 | within |
| F3 | 3.237 | 29.598 | 308.9 | 33.8 | 0.1309 | 0.1071–0.1560 | 0.2780 | 1.10 | within |
| R3 | 5.480 | 29.194 | 182.5 | 34.3 | 0.2068 | 0.1649–0.2421 | 0.4794 | 1.10 | within |
| T2 | 3.141 | 6.753 | 318.4 | 148.1 | 0.4292 | 0.4148–0.4510 | 0.3034 | 1.25 | within |
| H2 | 3.656 | 8.382 | 273.6 | 119.3 | 0.4912 | 0.4823–0.5158 | 0.5300 | 1.25 | within |
| C3 | 2.590 | 13.170 | 386.2 | 75.9 | 0.1971 | 0.1927–0.1995 | 0.1121 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 45.992 | 139.836 | 21.7 | 7.2 | 0.3126 | 0.2828–0.4049 | 0.4375 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.645 | 17.096 | 150.5 | 58.5 | 0.3627 | 0.3532–0.3869 | 0.4120 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.495 | 1.198 | 2019.1 | 834.7 | 0.4075 | 0.4026–0.4088 | 1.2401 | 1.10 | within |
| P3 | 8.069 | 35.988 | 123.9 | 27.8 | 0.2534 | 0.2326–0.2654 | 0.2811 | 1.10 | within |
| S2 | 1.123 | 1.594 | 890.3 | 627.4 | 0.6987 | 0.6928–0.7077 | 0.4067 | 1.10 | within |
| S3 | 2.255 | 3.115 | 443.5 | 321.1 | 0.7118 | 0.7045–0.7183 | 0.7424 | 1.10 | within |
| F2 | 3.324 | 11.838 | 300.9 | 84.5 | 0.2676 | 0.2338–0.3315 | 0.4008 | 1.10 | within |
| F3 | 2.583 | 12.282 | 387.2 | 81.4 | 0.2117 | 0.2091–0.2129 | 0.2485 | 1.10 | within |
| R3 | 3.561 | 15.659 | 280.8 | 63.9 | 0.2284 | 0.2239–0.2348 | 0.1620 | 1.10 | within |
| T2 | 2.626 | 7.184 | 380.9 | 139.2 | 0.3645 | 0.3593–0.3689 | 0.2366 | 1.25 | within |
| H2 | 3.196 | 7.539 | 312.9 | 132.6 | 0.4275 | 0.4242–0.4307 | 0.4775 | 1.25 | within |
| C3 | 2.537 | 11.549 | 394.1 | 86.6 | 0.2230 | 0.2192–0.2275 | 0.3202 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. Every pair from each completed attempt stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | P3 +16.8% | P3 +44.6% | 78 | H2 12.15× |
| fast-b | R3 -10.7% | S2 +24.8% | 99 | F3 5.95× |
| b2-a | B2 +35.5% | B2 +26.0% | 15 | B2 1.92× |
| b2-b | B2 +1.5% | B2 +5.8% | 8 | B2 12.94× |
| strict | P3 +4.7% | F2 -36.9% | 36 | P2 19.98× |
