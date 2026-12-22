# Portable4 positions and gradient-grid performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

Against 2a38afa, portable4 took less time in all 45 position workloads and all 21 gradient-grid workloads by median paired time. The median reductions were 54.9% and 66.4%, respectively. Both previously slower 2D position cases also beat 424cfb0 in all four pairs.

AVX2 gradient grids used 3.2% less time at the median. Across all 105 AVX2 vector warps the median increased 1.4%. The [4D simplex-matrix follow-up](#checking-the-avx2-simplex-matrix-slowdown) examines the one AVX2 case that lost every pair. FastNoise2 remained ahead on all 21 AVX2 gradient grids in the separate 273-workload session.

## Two previously slower position cases

These are 2D position arrays using the portable4 backend. The candidate is [4e65a08](https://github.com/willramanand/grain/commit/4e65a08). Each row comes from a separate comparison against either the [immediately preceding version](https://github.com/willramanand/grain/commit/2a38afa) or the [earlier version used to identify the regressions](https://github.com/willramanand/grain/commit/424cfb0). Negative time changes mean less time per sample.

| Progressive warp | Starting version | Start ns/sample | Candidate ns/sample | Paired change | Faster pairs |
| --- | --- | ---: | ---: | ---: | ---: |
| gradient_grid_progressive | 2a38afa | 166.95 | 48.50 | -69.6% | 4/4 |
| gradient_grid_progressive | 424cfb0 | 127.18 | 45.07 | -64.5% | 4/4 |
| super_outer_progressive | 2a38afa | 181.80 | 85.64 | -53.2% | 4/4 |
| super_outer_progressive | 424cfb0 | 160.55 | 80.81 | -49.7% | 4/4 |

Absolute times are medians of four pass medians per build. The percentage is the median of the four individual time ratios, so it can differ from dividing the two time columns. All four ratios are available for each [previous version comparison](vector.csv) and [earlier baseline comparison](flagged.csv).

## Confirmation and combined result

We repeated the entire 105-workload comparison after seeing variation in AVX2 position timings. Both runs used the same two builds, CPU, families, pair order and counts. The [second run](confirmation.csv) and [its observations](confirmation-trials.csv) are archived separately. Neither the original nor the confirmation removes slow batches.

Each run contributes four ratios per workload. The combined change uses the median of all eight ratios for each workload, then the median over the indicated cases. Negative values mean the candidate took less time. The older baseline comparison uses its own four pairs and is excluded from the combined numbers.

| Backend and scope | Cases | Run 1 | Run 2 | Combined | Faster median | Faster 8/8 | Faster 0/8 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| portable4 · gradient grid all | 21 | -65.0% | -67.0% | -66.4% | 21 | 21 | 0 |
| portable4 · gradient grid 2D | 6 | -70.4% | -71.4% | -70.8% | 6 | 6 | 0 |
| portable4 · gradient grid 3D | 6 | -63.2% | -65.6% | -64.0% | 6 | 6 | 0 |
| portable4 · gradient grid 4D | 9 | -64.5% | -63.4% | -65.4% | 9 | 9 | 0 |
| portable4 · positions | 45 | -56.1% | -57.9% | -54.9% | 45 | 43 | 0 |
| portable4 · all warps | 105 | -53.4% | -57.9% | -54.3% | 105 | 100 | 0 |
| avx2 · gradient grid all | 21 | -5.3% | -3.8% | -3.2% | 16 | 1 | 0 |
| avx2 · gradient grid 2D | 6 | -3.0% | -2.2% | -2.5% | 5 | 0 | 0 |
| avx2 · gradient grid 3D | 6 | -4.3% | -5.3% | -5.6% | 4 | 1 | 0 |
| avx2 · gradient grid 4D | 9 | -9.2% | -11.9% | -9.2% | 7 | 0 | 0 |
| avx2 · positions | 45 | +1.3% | +6.6% | +2.3% | 9 | 0 | 0 |
| avx2 · all warps | 105 | +0.1% | +2.7% | +1.4% | 35 | 1 | 1 |
| scalar · gradient grid all | 21 | -0.1% | -3.2% | -1.3% | 13 | 0 | 0 |
| scalar · gradient grid 2D | 6 | -0.7% | -3.9% | -2.9% | 5 | 0 | 0 |
| scalar · gradient grid 3D | 6 | +3.5% | -5.1% | +1.0% | 2 | 0 | 0 |
| scalar · gradient grid 4D | 9 | -2.7% | -2.6% | -2.9% | 6 | 0 | 0 |
| scalar · positions | 45 | +0.4% | +4.0% | +3.6% | 13 | 0 | 0 |
| scalar · all warps | 105 | +0.3% | +3.9% | +2.3% | 38 | 0 | 1 |

### The two portable4 position cases and the AVX2 gradient grids

| Backend | Family | Shape | Run 1 | Run 2 | Combined time change | Faster pairs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| portable4 | gradient_grid_progressive | 2D positions | -69.6% | -75.3% | -75.1% | 8/8 |
| portable4 | super_outer_progressive | 2D positions | -53.2% | -60.1% | -54.9% | 8/8 |
| avx2 | gradient_grid_independent | 2D grid | +0.4% | -5.0% | -2.5% | 5/8 |
| avx2 | gradient_grid_independent | 2D positions | +3.1% | +1.7% | +3.1% | 3/8 |
| avx2 | gradient_grid_independent | 3D grid | -5.3% | -17.0% | -11.0% | 7/8 |
| avx2 | gradient_grid_independent | 3D positions | +2.8% | +1.9% | +2.8% | 2/8 |
| avx2 | gradient_grid_independent | 4D grid | -11.9% | -2.1% | -8.2% | 5/8 |
| avx2 | gradient_grid_independent | 4D positions | -2.4% | +1.1% | +0.7% | 3/8 |
| avx2 | gradient_grid_independent | 4D tileable | -21.7% | -13.4% | -15.2% | 6/8 |
| avx2 | gradient_grid_progressive | 2D grid | -3.0% | -3.1% | -3.1% | 6/8 |
| avx2 | gradient_grid_progressive | 2D positions | -3.7% | -3.8% | -3.8% | 4/8 |
| avx2 | gradient_grid_progressive | 3D grid | -8.7% | -10.3% | -10.3% | 8/8 |
| avx2 | gradient_grid_progressive | 3D positions | +1.8% | +0.2% | +1.2% | 4/8 |
| avx2 | gradient_grid_progressive | 4D grid | -7.5% | -12.2% | -9.4% | 6/8 |
| avx2 | gradient_grid_progressive | 4D positions | +11.9% | -11.9% | +0.2% | 3/8 |
| avx2 | gradient_grid_progressive | 4D tileable | -8.1% | -18.7% | -15.4% | 7/8 |
| avx2 | gradient_grid_warp | 2D grid | -3.0% | -1.1% | -1.8% | 6/8 |
| avx2 | gradient_grid_warp | 2D positions | -11.8% | -1.3% | -2.5% | 6/8 |
| avx2 | gradient_grid_warp | 3D grid | -12.6% | -9.9% | -9.9% | 7/8 |
| avx2 | gradient_grid_warp | 3D positions | -3.4% | -0.6% | -1.2% | 5/8 |
| avx2 | gradient_grid_warp | 4D grid | -9.2% | -11.7% | -9.2% | 7/8 |
| avx2 | gradient_grid_warp | 4D positions | -9.2% | +0.2% | -3.2% | 6/8 |
| avx2 | gradient_grid_warp | 4D tileable | -24.1% | -14.0% | -15.9% | 7/8 |

### Remaining slowdowns

The following table lists every SIMD case where the median time was higher in both runs. A backend is omitted if no case met that criterion. Isolated changes in this shared-host test do not identify a cause.

| Backend | Family | Shape | Run 1 | Run 2 | Combined time change | Faster pairs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| avx2 | simplex_matrix_independent | 4D grid | +41.3% | +15.4% | +30.8% | 0/8 |
| avx2 | simplex_outer_independent | 2D positions | +9.3% | +40.8% | +27.4% | 1/8 |
| avx2 | simplex_outer_independent | 2D grid | +2.3% | +37.3% | +27.1% | 1/8 |
| avx2 | simplex_matrix_progressive | 4D tileable | +2.7% | +25.8% | +22.9% | 2/8 |
| avx2 | super_matrix_warp | 3D grid | +2.9% | +27.4% | +20.8% | 2/8 |
| avx2 | super_matrix_progressive | 3D positions | +20.0% | +14.0% | +20.0% | 2/8 |
| avx2 | simplex_matrix_warp | 3D positions | +10.3% | +22.4% | +17.8% | 2/8 |
| avx2 | simplex_matrix_independent | 2D positions | +20.0% | +16.4% | +16.5% | 1/8 |
| avx2 | simplex_outer_independent | 4D positions | +8.4% | +20.8% | +16.1% | 2/8 |
| avx2 | simplex_outer_independent | 3D grid | +5.0% | +24.5% | +14.9% | 2/8 |
| avx2 | simplex_outer_independent | 4D tileable | +3.6% | +21.3% | +13.4% | 1/8 |
| avx2 | super_outer_independent | 2D positions | +2.4% | +31.6% | +12.8% | 2/8 |
| avx2 | simplex_matrix_warp | 4D positions | +20.6% | +6.2% | +9.5% | 1/8 |
| avx2 | simplex_matrix_independent | 4D tileable | +0.9% | +38.4% | +9.0% | 2/8 |
| avx2 | simplex_outer_independent | 3D positions | +8.2% | +12.3% | +8.2% | 2/8 |
| avx2 | super_matrix_progressive | 4D grid | +6.5% | +15.0% | +8.1% | 2/8 |
| avx2 | simplex_matrix_warp | 4D tileable | +20.0% | +4.2% | +8.0% | 1/8 |
| avx2 | super_matrix_progressive | 2D positions | +16.8% | +1.2% | +7.0% | 2/8 |
| avx2 | simplex_matrix_independent | 2D grid | +0.2% | +21.7% | +5.8% | 2/8 |
| avx2 | simplex_matrix_progressive | 4D grid | +6.1% | +5.0% | +5.2% | 1/8 |
| avx2 | super_outer_independent | 3D positions | +4.1% | +13.9% | +5.2% | 2/8 |
| avx2 | super_outer_independent | 4D positions | +4.3% | +21.2% | +4.3% | 2/8 |
| avx2 | simplex_matrix_progressive | 3D grid | +8.8% | +3.5% | +3.9% | 1/8 |
| avx2 | simplex_matrix_independent | 4D positions | +1.1% | +8.3% | +3.3% | 3/8 |
| avx2 | gradient_grid_independent | 2D positions | +3.1% | +1.7% | +3.1% | 3/8 |
| avx2 | super_outer_independent | 4D tileable | +2.3% | +15.9% | +3.0% | 1/8 |
| avx2 | gradient_grid_independent | 3D positions | +2.8% | +1.9% | +2.8% | 2/8 |
| avx2 | simplex_matrix_progressive | 2D positions | +1.3% | +2.7% | +2.7% | 3/8 |
| avx2 | simplex_matrix_progressive | 2D grid | +14.5% | +0.3% | +2.6% | 2/8 |
| avx2 | super_matrix_progressive | 4D tileable | +2.2% | +1.4% | +2.2% | 1/8 |
| avx2 | super_matrix_independent | 4D grid | +2.1% | +1.4% | +2.1% | 2/8 |
| avx2 | simplex_matrix_progressive | 3D positions | +2.0% | +6.6% | +2.0% | 2/8 |
| avx2 | super_matrix_independent | 3D positions | +1.9% | +10.8% | +1.9% | 2/8 |
| avx2 | simplex_matrix_independent | 3D positions | +2.3% | +1.3% | +1.6% | 4/8 |
| avx2 | super_matrix_progressive | 4D positions | +4.2% | +1.5% | +1.6% | 2/8 |
| avx2 | simplex_matrix_warp | 4D grid | +4.1% | +0.5% | +1.4% | 3/8 |
| avx2 | simplex_outer_warp | 2D grid | +1.3% | +4.6% | +1.3% | 3/8 |
| avx2 | simplex_outer_progressive | 4D tileable | +1.2% | +6.6% | +1.2% | 3/8 |
| avx2 | gradient_grid_progressive | 3D positions | +1.8% | +0.2% | +1.2% | 4/8 |
| avx2 | super_outer_independent | 2D grid | +0.7% | +1.0% | +0.7% | 2/8 |
| avx2 | super_outer_independent | 3D grid | +0.3% | +20.2% | +0.3% | 4/8 |
| avx2 | super_matrix_independent | 2D positions | +0.1% | +0.9% | +0.1% | 4/8 |

## Gradient-grid warps in the first run

These comparisons use 2a38afa as the starting point. Each dimension combines direct, progressive and independent warps. A 4D case can be a grid, positions or a 2D tile evaluated with four coordinates. The change column is the median of the per-workload paired changes. Each workload has the same weight.

| Backend | Dimension | Cases | Time change | Faster median | Faster 4/4 | Faster 0/4 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| portable4 | 2D | 6 | -70.4% | 6 | 6 | 0 |
| portable4 | 3D | 6 | -63.2% | 6 | 6 | 0 |
| portable4 | 4D | 9 | -64.5% | 9 | 9 | 0 |
| portable4 | All | 21 | -65.0% | 21 | 21 | 0 |
| avx2 | 2D | 6 | -3.0% | 4 | 0 | 0 |
| avx2 | 3D | 6 | -4.3% | 4 | 1 | 0 |
| avx2 | 4D | 9 | -9.2% | 8 | 2 | 1 |
| avx2 | All | 21 | -5.3% | 16 | 3 | 1 |
| scalar | 2D | 6 | -0.7% | 3 | 0 | 0 |
| scalar | 3D | 6 | +3.5% | 2 | 0 | 0 |
| scalar | 4D | 9 | -2.7% | 6 | 0 | 3 |
| scalar | All | 21 | -0.1% | 11 | 0 | 3 |

### Change by workload

The percentages below use the same four pairs against 2a38afa. Portable4 measures both the new execution path and the grid kernel. AVX2 already had a fused path. This comparison does not isolate the cost of a single instruction or attribute all gains to normalization.

| Gradient grid | Shape | Portable4 | Faster pairs | AVX2 | Faster pairs |
| --- | --- | ---: | ---: | ---: | ---: |
| independent | 2D grid | -74.1% | 4/4 | +0.4% | 2/4 |
| independent | 2D positions | -72.4% | 4/4 | +3.1% | 1/4 |
| independent | 3D grid | -65.2% | 4/4 | -5.3% | 3/4 |
| independent | 3D positions | -65.0% | 4/4 | +2.8% | 1/4 |
| independent | 4D grid | -66.7% | 4/4 | -11.9% | 3/4 |
| independent | 4D positions | -61.8% | 4/4 | -2.4% | 2/4 |
| independent | 4D tileable | -69.6% | 4/4 | -21.7% | 3/4 |
| progressive | 2D grid | -71.2% | 4/4 | -3.0% | 3/4 |
| progressive | 2D positions | -69.6% | 4/4 | -3.7% | 2/4 |
| progressive | 3D grid | -67.2% | 4/4 | -8.7% | 4/4 |
| progressive | 3D positions | -61.4% | 4/4 | +1.8% | 2/4 |
| progressive | 4D grid | -64.5% | 4/4 | -7.5% | 3/4 |
| progressive | 4D positions | -53.4% | 4/4 | +11.9% | 0/4 |
| progressive | 4D tileable | -67.7% | 4/4 | -8.1% | 3/4 |
| warp | 2D grid | -61.1% | 4/4 | -3.0% | 3/4 |
| warp | 2D positions | -64.7% | 4/4 | -11.8% | 3/4 |
| warp | 3D grid | -55.7% | 4/4 | -12.6% | 3/4 |
| warp | 3D positions | -53.0% | 4/4 | -3.4% | 3/4 |
| warp | 4D grid | -61.7% | 4/4 | -9.2% | 3/4 |
| warp | 4D positions | -57.5% | 4/4 | -9.2% | 4/4 |
| warp | 4D tileable | -65.9% | 4/4 | -24.1% | 4/4 |

## Broader vector-warp check in the first run

All five vector bases were exercised in three layering modes and seven shapes per backend. Scalar results help show run-to-run variation because its algorithm is unchanged. See [all 315 comparisons](vector.csv) and [22,680 observations](vector-trials.csv).

| Backend | Layout | Cases | Time change | Faster median | Faster 4/4 | Faster 0/4 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| portable4 | grid | 45 | -51.0% | 45 | 45 | 0 |
| portable4 | positions | 45 | -56.1% | 45 | 45 | 0 |
| portable4 | tileable | 15 | -62.6% | 15 | 15 | 0 |
| portable4 | All | 105 | -53.4% | 105 | 105 | 0 |
| avx2 | grid | 45 | -0.4% | 25 | 1 | 4 |
| avx2 | positions | 45 | +1.3% | 20 | 1 | 6 |
| avx2 | tileable | 15 | +0.9% | 7 | 2 | 3 |
| avx2 | All | 105 | +0.1% | 52 | 4 | 13 |
| scalar | grid | 45 | +0.4% | 20 | 0 | 4 |
| scalar | positions | 45 | +0.4% | 22 | 1 | 9 |
| scalar | tileable | 15 | -1.0% | 8 | 2 | 3 |
| scalar | All | 105 | +0.3% | 50 | 3 | 16 |

### Largest timing increases

The table lists the five largest median time increases per SIMD backend when present. A range spanning zero means the sign changed or a pair tied. Load and frequency varied. Differences in unchanged code can include scheduling and layout effects.

| Backend | Workload | Shape | Median change | Min change | Max change | Faster pairs |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| avx2 | simplex_matrix_independent | 4D grid | +41.3% | +1.7% | +54.3% | 0/4 |
| avx2 | simplex_matrix_warp | 4D positions | +20.6% | +6.7% | +40.4% | 0/4 |
| avx2 | simplex_matrix_warp | 4D tileable | +20.0% | +0.2% | +32.3% | 0/4 |
| avx2 | simplex_matrix_independent | 2D positions | +20.0% | +1.6% | +39.3% | 0/4 |
| avx2 | super_matrix_progressive | 3D positions | +20.0% | +1.0% | +28.5% | 0/4 |

## Checking the AVX2 simplex-matrix slowdown

The independent 4D simplex-matrix grid was slower in eight of eight comparisons. Its corner routine also uses the direction helper. To test whether splitting the squared length into two sums affected it, we built a third variant. This variant used the two partial sums only in gradient grids and kept the earlier sequential sum in simplex and SuperSimplex corners. The arithmetic in both orders is exact.

The [fixed-call diagnostic](matrix-isolation.csv) used only this 4D grid, pinned to the same logical processor. Each of the six build orders ran twice in the first series and four times in the second. Each process timed 25 batches of 144 calls with 1,056 samples per call. All 2,700 rows carried the expected preflight digest of 1464476163. Elapsed time is the median batch time per sample. Windows process cycles include startup, preflight and output. Each cell below gives the median change from 2a38afa within the same group of three processes.

| Groups | 4e65a08 time | 4e65a08 cycles | Grid-only time | Grid-only cycles |
| --- | ---: | ---: | ---: | ---: |
| First 12 | +6.2% | +8.4% | +18.5% | +0.1% |
| Next 24 | +7.5% | +6.4% | +1.3% | +0.8% |
| All 36 | +6.9% | +7.3% | +3.6% | +0.8% |

We also compared the grid-only experiment directly with 4e65a08 across all 105 vector workloads. The [four-pair summary](grid-only.csv) and [raw batches](grid-only-trials.csv) use 4e65a08 as **before** and grid-only as **after**. Negative changes favor the experiment. The variant used the same source files except for the generated `src/support.agni` (SHA-256 `ab72bbda0f71d629297b7e3f87c306209ed18b3f63db2612ffffb4a7df479c8d`). Its direction helper had a compile-time flag to select the accumulation order.

| Family | AVX2 | Portable4 | Scalar |
| --- | ---: | ---: | ---: |
| simplex_matrix | -3.8% | -3.7% | -3.8% |
| simplex_outer | +0.6% | -0.2% | -0.4% |
| super_matrix | +4.3% | +4.9% | +11.4% |
| super_outer | +2.9% | +2.8% | +2.8% |
| gradient_grid | -3.9% | -4.6% | -8.1% |
| All vector warps | -0.02% | -0.3% | -0.7% |

For the independent AVX2 4D simplex-matrix grid alone the experiment changed time by -2.4% and won two of four pairs against 4e65a08. The individual changes ranged from −28.5% to +82.6%. Even the unchanged scalar gradient grids shifted by −8.1% in this run. The cycle counts suggest that sum order can affect this code, but the additional specialization did not reliably recover the loss. We kept the shared helper in 4e65a08. The AVX2 slowdown remains unresolved.

## FastNoise2 comparison

One [matched AVX2 session](comparison.json) ran the [273-workload suite](comparison.csv) against FastNoise2 v1.1.1. Each case includes two passes with opposite engine order and three batches per engine per pass. A ratio above 1 means Grain took longer. This comparison uses different numerical fields and does not qualify the original N6 grid limits.

| Scope | Cases | Median Grain / FastNoise2 | Grain wins |
| --- | ---: | ---: | ---: |
| 2D gradient grid | 6 | 2.518× | 0 |
| 3D gradient grid | 6 | 2.324× | 0 |
| 4D gradient grid | 9 | 2.015× | 0 |
| All gradient grid | 21 | 2.272× | 0 |
| Whole suite | 273 | 1.490× | 54 |

## Method and evidence

* The [focused runner](../../family-reference/README.md#verify-the-portable4-regressions-and-gradient-grid-changes) checked archived library sources and the compiler against each full-run manifest. The test host was Windows x64 on a Core i9-13900K, using Agni 0.9.0, one thread pinned to logical CPU 6. Processor frequency and other activity were uncontrolled.
* Each of four adjacent pairs used nine batches per build per case. Starting Grain ran first in the first and last pairs. The candidate ran first in the middle two. Each batch covered whole cycles of seeds 0, 1337 and −1729, with 1,051 positions or 1,056 grid or tile samples per call. The [older baseline trials](flagged-trials.csv) include both flagged families in all shapes and three backends.
* [Kernel notes](../../../docs/warp-kernels.md) explain the shared interpolation path, exact partial sums and validation order. [Position tests](../../../tests/streaming.agni) cover error order, tails, guards and direct sources. [Gradient tests](../../../tests/support_review.agni) cover component extremes and lattice code selection.
* [Agni verification](../../../docs/portable-grid-verification.log) covers 11 strict package checks, four runs of the 15 test programs, both oracle suites, Studio and the native interface. All 1,449 preflight digests matched per pass across revisions. [Replay](replay.json) matched 6,293,091 samples per exercised path. [Quality](quality.json) records the field checks.
* [Debugger inspection](../../../probes/portable-grid.json) includes the four-lane validator and both shared-plane implementations. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target checks](../../../docs/portable-grid-targets.json) cover six object targets and 483 sixteen-lane portable cases. This host did not run native AVX-512 or ARM tests.
