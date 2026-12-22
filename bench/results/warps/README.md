# Gradient-grid and SuperSimplex performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

In the alternating-build test, 4D gradient-grid warps used **18.3% less time** and the other 4D cases with SuperSimplex used **26.6% less time** by median paired ratio. All 30 focused 4D cases improved on the previous Grain build by that measure. In 28 cases the candidate was faster in every pair. Grain beat FastNoise2 in 14 of the 30 by pooled median.

Gradient-grid warps remain the largest consistent 4D gap in this group. They took 2.37× as long as FastNoise2 at the median. The 4D SuperSimplex matrix warps took 0.65× as long and had lower pooled times in all nine cases. The reference itself varied substantially across runs. See the session table below before interpreting small differences.

[Interactive table](workloads.html) · [273 side-by-side results](workloads.csv) · [Focused pairs](warps.csv) · [Raw recheck](warps-trials.csv) · [Kernel design](../../../docs/warp-kernels.md)

## Focused results

Each row counts workload shapes. The first four result columns compare AVX2 Grain [1e651ed](https://github.com/willramanand/grain/commit/1e651ed) against [424cfb0](https://github.com/willramanand/grain/commit/424cfb0) in the focused recheck. The last three use the separate full-suite measurements. “Both runs” counts cases that took less time than starting Grain in each full candidate run. The FastNoise2 ratio divides Grain time by FastNoise2 time, so 2× means twice the time per sample.

| Field or warp | Cases | Median change | Faster median | Faster 4/4 | Faster 0/4 | Both runs | Grain / FN2 | Beat FN2 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4D · Gradient grid | 9 | -18.3% | 9 | 8 | 0 | 9 | 2.37× | 0 |
| 4D · SuperSimplex field | 3 | -23.6% | 3 | 3 | 0 | 2 | 1.44× | 0 |
| 4D · SuperSimplex matrix | 9 | -26.6% | 9 | 8 | 0 | 9 | 0.65× | 9 |
| 4D · SuperSimplex outer | 9 | -27.5% | 9 | 9 | 0 | 9 | 0.99× | 5 |
| **4D combined** | 30 | -24.1% | 30 | 28 | 0 | 29 | 1.03× | 14 |
| All dimensions · Gradient grid | 21 | -14.6% | 21 | 19 | 0 | 21 | 2.43× | 0 |
| All dimensions · SuperSimplex field | 7 | -11.0% | 7 | 6 | 0 | 4 | 1.95× | 0 |
| All dimensions · SuperSimplex matrix | 21 | -12.0% | 21 | 15 | 0 | 20 | 1.26× | 9 |
| All dimensions · SuperSimplex outer | 21 | -7.3% | 20 | 14 | 0 | 21 | 1.85× | 5 |
| **All dimensions combined** | 70 | -11.6% | 69 | 54 | 0 | 66 | 2.05× | 14 |

### Each 4D workload

Times are nanoseconds per output from the full runs. The last two columns come from the focused recheck. Tileable evaluates a 2D periodic tile with four coordinates.

| Family | Layout | Start | Grain | FN2 | Grain / FN2 | Recheck change | Pairs faster |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| gradient_grid_independent | grid | 62.76 | 40.44 | 18.33 | 2.21× | -25.4% | 4/4 |
| gradient_grid_independent | positions | 65.57 | 48.85 | 18.74 | 2.61× | -14.6% | 4/4 |
| gradient_grid_independent | tileable | 64.46 | 46.04 | 19.39 | 2.37× | -17.9% | 4/4 |
| gradient_grid_progressive | grid | 64.68 | 43.46 | 18.65 | 2.33× | -24.9% | 4/4 |
| gradient_grid_progressive | positions | 68.54 | 51.56 | 18.53 | 2.78× | -17.2% | 3/4 |
| gradient_grid_progressive | tileable | 68.02 | 50.58 | 19.56 | 2.59× | -18.7% | 4/4 |
| gradient_grid_warp | grid | 21.96 | 14.29 | 7.48 | 1.91× | -32.8% | 4/4 |
| gradient_grid_warp | positions | 26.56 | 17.70 | 7.38 | 2.40× | -16.2% | 4/4 |
| gradient_grid_warp | tileable | 24.17 | 16.97 | 8.26 | 2.05× | -18.3% | 4/4 |
| super_matrix_independent | grid | 141.67 | 90.31 | 143.57 | 0.63× | -19.3% | 3/4 |
| super_matrix_independent | positions | 248.96 | 93.33 | 150.28 | 0.62× | -28.9% | 4/4 |
| super_matrix_independent | tileable | 169.62 | 90.30 | 151.28 | 0.60× | -26.6% | 4/4 |
| super_matrix_progressive | grid | 170.63 | 95.21 | 158.57 | 0.60× | -24.6% | 4/4 |
| super_matrix_progressive | positions | 170.19 | 101.90 | 144.16 | 0.71× | -27.9% | 4/4 |
| super_matrix_progressive | tileable | 155.28 | 94.01 | 145.55 | 0.65× | -27.7% | 4/4 |
| super_matrix_warp | grid | 106.70 | 27.00 | 41.43 | 0.65× | -14.6% | 4/4 |
| super_matrix_warp | positions | 47.38 | 31.25 | 39.10 | 0.80× | -33.1% | 4/4 |
| super_matrix_warp | tileable | 32.42 | 26.76 | 39.89 | 0.67× | -14.0% | 4/4 |
| super_outer_independent | grid | 138.98 | 92.75 | 96.17 | 0.96× | -23.1% | 4/4 |
| super_outer_independent | positions | 170.85 | 99.38 | 95.20 | 1.04× | -31.8% | 4/4 |
| super_outer_independent | tileable | 130.18 | 96.15 | 94.55 | 1.02× | -27.6% | 4/4 |
| super_outer_progressive | grid | 265.62 | 97.11 | 98.37 | 0.99× | -19.8% | 4/4 |
| super_outer_progressive | positions | 461.11 | 100.64 | 96.90 | 1.04× | -29.7% | 4/4 |
| super_outer_progressive | tileable | 154.23 | 96.41 | 97.50 | 0.99× | -27.5% | 4/4 |
| super_outer_warp | grid | 31.94 | 26.77 | 27.22 | 0.98× | -16.6% | 4/4 |
| super_outer_warp | positions | 46.14 | 28.97 | 26.46 | 1.09× | -34.4% | 4/4 |
| super_outer_warp | tileable | 32.49 | 26.88 | 27.80 | 0.97× | -15.3% | 4/4 |
| super_simplex | grid | 45.29 | 15.24 | 10.61 | 1.44× | -23.6% | 4/4 |
| super_simplex | positions | 26.87 | 15.83 | 10.57 | 1.50× | -35.4% | 4/4 |
| super_simplex | tileable | 20.17 | 16.62 | 11.65 | 1.43× | -20.9% | 4/4 |

### Backend checks

Each backend used its own starting implementation. These ratios compare two versions of Grain. The FastNoise2 timings cover AVX2 only.

| Backend | Dimension | Cases | Median change | Faster median | Faster 4/4 | Faster 0/4 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| avx2 | 2D | 20 | -5.5% | 20 | 15 | 0 |
| avx2 | 3D | 20 | -7.5% | 19 | 11 | 0 |
| avx2 | 4D | 30 | -24.1% | 30 | 28 | 0 |
| portable4 | 2D | 20 | -0.1% | 10 | 3 | 2 |
| portable4 | 3D | 20 | -3.1% | 18 | 8 | 0 |
| portable4 | 4D | 30 | -6.8% | 25 | 15 | 0 |
| scalar | 2D | 20 | -2.2% | 13 | 2 | 0 |
| scalar | 3D | 20 | -1.5% | 13 | 1 | 0 |
| scalar | 4D | 30 | -2.3% | 19 | 3 | 0 |

### Slowest changes in the focused recheck

The ten highest candidate / starting ratios across the 70 AVX2 cases are shown below. A positive change means a longer median time. The range includes all four pairs.

| Family | Shape | Median change | Min change | Max change | Pairs faster |
| --- | --- | ---: | ---: | ---: | ---: |
| super_outer_warp | 3D positions | +5.1% | -13.8% | +21.4% | 1/4 |
| super_matrix_warp | 2D positions | -0.4% | -6.4% | +3.6% | 3/4 |
| super_outer_independent | 2D positions | -0.9% | -19.7% | +5.2% | 2/4 |
| super_simplex | 3D positions | -1.4% | -6.4% | +0.4% | 3/4 |
| super_outer_warp | 2D positions | -1.5% | -5.9% | +36.9% | 2/4 |
| super_matrix_warp | 2D grid | -1.9% | -4.5% | +0.1% | 3/4 |
| super_outer_progressive | 3D positions | -2.8% | -17.3% | +7.5% | 3/4 |
| super_outer_progressive | 3D grid | -3.2% | -8.4% | +1.4% | 3/4 |
| super_simplex | 3D grid | -3.2% | -11.1% | -1.8% | 4/4 |
| super_outer_warp | 3D grid | -3.3% | -6.2% | -1.8% | 4/4 |

### Confirmation of flagged positions

The initial focused run had one slower AVX2 median and two portable4 cases with no faster pair. A [separate confirmation](recheck.csv) covered all seven shapes in those three families, repeating the same four-pair protocol. The [raw observations](recheck-trials.csv) remain separate from the first run.

| Family | Shape | Backend | First change | Confirmation change | Faster pairs in confirmation |
| --- | --- | --- | ---: | ---: | ---: |
| gradient_grid_progressive | 2D positions | portable4 | +8.7% | +2.6% | 1/4 |
| super_outer_progressive | 2D positions | portable4 | +1.8% | +20.9% | 1/4 |
| super_outer_warp | 3D positions | avx2 | +5.1% | -5.9% | 4/4 |

The 3D outer-product AVX2 result reversed direction. The two portable4 cases stayed slower by median, with considerable variation in magnitude. The 2D portable gradient-grid kernel itself is unchanged. This experiment does not isolate the cause of either slowdown.

## Full 273-workload comparison

Grain took less time than the starting version in 237 pooled comparisons, including 163 in both candidate runs. It recorded a lower median than FastNoise2 in **52/273** comparisons and 24 across all four passes. The median Grain / FastNoise2 time ratio was **1.531×**. These are small-batch diagnostics using distinct output fields, with no acceptance threshold. The [previous grid qualification](../streaming/README.md#original-grid-qualification) applies to the prior build.

| Run | Grain wins vs FN2 | Median Grain / FN2 | Median FN2 time relative to the middle run |
| --- | ---: | ---: | ---: |
| [Candidate A](comparison.json) | 42 | 1.793× | 0.718× |
| [Starting build](before.json) | 111 | 1.233× | 1.000× |
| [Candidate B](repeat.json) | 55 | 1.441× | 0.719× |

## Method and interpretation

The [full runner](../../family-reference/README.md) ran on a Windows x64 Core i9-13900K, pinned to logical CPU 6, using Agni 0.9.0 and FastNoise2 v1.1.1. Background load and clock speed varied. All three runs alternate which engine goes first. Each pass has three batches with complete cycles of seeds 0, 1337 and −1729. Grids and tiles have 1,056 outputs, position arrays 1,051. The candidate and reference medians pool 12 batches per engine from A and B. The starting median uses six. Each workload has equal weight in group medians.

The same FastNoise2 implementation took about 28% less time in both candidate sessions than in the middle session by median workload ratio. Treat the full-suite change counts as observations, especially for unaffected workloads. Use the alternating-build data above to assess the effect of this change.

The [focused driver](../../family-reference/README.md#recheck-vector-warps-and-supersimplex) rebuilds the two archived versions and filters the driver to ten families. Each adjacent pair compares nine batches per workload and backend. The starting version runs first in pairs one and four and the candidate runs first in pairs two and three. Each case uses the median of the four ratios of median times. Reversing order limits some drift, but does not remove contention. Small changes or split wins are weak evidence. The two experiments answer different questions and all measurements remain available.

## What remains expensive

* **Gradient grid** can share corner directions for a packet with one lattice code. Scattered points and progressively displaced coordinates often require separate directions. A 4D layer still interpolates 16 corners in order and each distinct direction requires normalization.
* **SuperSimplex** now traverses each lane's possible neighbors in order. The longest queue determines how long a packet stays active. Projection tests, the lifted-root check and direction calculations still cost work. Each progressive layer depends on the preceding layer.
* **Shared costs** include input validation, preparing tile coordinates and sampling the underlying field after displacement. The timings include these costs and do not isolate their individual shares.

## Correctness evidence

- The [verification log](../../../docs/warps-verification.log) covers strict Agni checks, 15 test programs in four configurations, both oracle suites, Studio and the native interface.
- The [target report](../../../docs/warps-targets.json) covers six object targets plus 483 portable sixteen-lane cases. Native execution here covers Windows x64, without native AVX-512 or ARM measurements.
- The [debugger report](../../../probes/warps.json) records hardware floor instructions in the AVX2 kernels and no observed allocator requests in the sampled cold, warm and rejected windows.
- [Replay](replay.json) matched 6,293,091 samples per tested path. The [quality report](quality.json) records the original field checks. The full runs agree on all 1,449 preflight digests per pass. The focused runs also checked the scalar, portable4 and AVX2 digests against those preflights.
