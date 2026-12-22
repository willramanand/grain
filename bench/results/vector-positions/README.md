# AVX2 vector warps and scattered positions against FastNoise2

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

Grain won **114 of 273 comparisons (41.8%)** using the pooled median for each workload. The goal was at least 219 wins. The measured shortfall was **105**.

[Explore the timings offline](workloads.html) · [Download all rows](workloads.csv) · [Read the kernel notes](../../../docs/vector-positions.md)

## Repeatability

The [starting build](before.json) recorded 93 wins. The [new build](https://github.com/willramanand/grain/tree/cf46c40) changes vector warp execution, packed position gradients, 4D Perlin projections, white noise and cellular searches. It recorded 115 wins in [run A](comparison.json) and 117 in [run B](repeat.json). Only the two final runs contribute to the pooled count. The [intermediate report](https://github.com/willramanand/grain/tree/2012125/bench/results/vector-positions) recorded 110 pooled wins before the 2D nearest-site and cellular tail changes. Its six alternating pairs identified regressions in 2D cellular distance.

Grain won both runs in 105 cases, including 88 where it won every pass. It lost both in 146 cases. Host load and frequency varied, so the change in total wins between sessions cannot be attributed entirely to the implementation. The starting measurement is run A of the previous [sampling architecture report](../sampling-architecture/README.md). The previous pooled count across its two sessions was 91. Changes in the CSV use that single starting run.

The pooled Grain time was lower than the starting run in 228 cases. The unchanged FastNoise2 reference was faster in 185 cases, with a median change of -1.7% across workloads. The raw change in Grain time therefore gives a poor estimate of the effect of the code changes. The win count uses the reference measured in the same sessions as Grain.

| Scope | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| 2D grid | 39 | 16 | 14 | 1.285× |
| 2D positions | 39 | 2 | 1 | 1.767× |
| 3D grid | 39 | 18 | 18 | 1.040× |
| 3D positions | 39 | 13 | 10 | 1.235× |
| 4D grid | 39 | 27 | 26 | 0.780× |
| 4D positions | 39 | 17 | 15 | 1.083× |
| 4D tileable | 39 | 21 | 21 | 0.917× |
| All | 273 | 114 | 105 | 1.145× |

The pooled median is calculated from all 12 batches per engine, independently of the two session medians. A workload can win in both sessions and lose when all observations are pooled, or the reverse.

## Where time went

A ratio of 1.50 means that Grain took 50% longer. Each workload has equal weight. The ratio in the last column is the median of the individual time ratios.

| Family group | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| Basic fields | 35 | 20 | 17 | 0.955× |
| Cellular | 56 | 47 | 45 | 0.715× |
| Field-controlled warp | 7 | 1 | 1 | 1.170× |
| Gradient-grid warps | 21 | 0 | 0 | 1.836× |
| Lattice fields and fractals | 56 | 19 | 17 | 1.267× |
| Minkowski | 7 | 0 | 0 | 3.157× |
| Simplex matrix warps | 21 | 7 | 5 | 1.113× |
| Simplex outer warps | 21 | 0 | 0 | 1.600× |
| Sine | 7 | 3 | 3 | 1.025× |
| SuperSimplex matrix warps | 21 | 9 | 9 | 1.137× |
| SuperSimplex outer warps | 21 | 8 | 8 | 1.588× |

### Vector warps and scattered positions

The 112 warp cases include seven field-controlled warps. There are 48 cases in both requested groups. The union counts each workload once. The previous column uses the pooled [sampling architecture results](../sampling-architecture/README.md).

| Scope | Cases | Previous wins | Current wins | Won both current sessions | ≥1.5× FastNoise2 time |
| --- | ---: | ---: | ---: | ---: | ---: |
| All comparisons | 273 | 91 | 114 | 105 | 86 |
| Vector warps | 112 | 17 | 25 | 23 | 49 |
| Scattered positions | 117 | 23 | 32 | 26 | 54 |
| Scattered vector warps | 48 | 5 | 7 | 6 | 27 |
| Vector warps or scattered positions | 181 | 35 | 50 | 43 | 76 |
| Other workloads | 92 | 56 | 64 | 62 | 10 |

### Comparing pooled results

Across the same 273 cases, 26 previous losses became wins and 3 previous wins became losses. Grain won 32 of 117 positions cases, including 26 in both sessions. Even winning every grid and tile would require at least 63 wins on positions to reach 219.

These are measurements of short, warm workloads on one Windows host. A change of winner can reflect timing variation in either library. The [CSV](workloads.csv) retains all four pass ratios.

The five vector bases account for 105 cases across the three warp modes. Grain won 24 of those. Even winning all other 168 cases would require 51 vector-warp wins. There were 14 losses within 10% of FastNoise2.

### Distance to the target

When sorted by time ratio, workload 219 was ridged 2D positions at 1.767×. A hypothetical uniform speedup would have to exceed that factor to reach the goal at these reference timings. 39 cases took at least twice as long. This calculation describes the size of the measured gap and does not establish a performance limit.

| Largest relative gaps | Grain ns/sample | FastNoise2 ns/sample | Time change |
| --- | ---: | ---: | ---: |
| sine 4D positions | 6.753 | 1.102 | +512.7% |
| sine 2D positions | 3.818 | 0.631 | +504.6% |
| sine 3D positions | 5.190 | 0.925 | +461.1% |
| minkowski 2D grid | 16.570 | 4.060 | +308.2% |
| minkowski 2D positions | 16.030 | 4.125 | +288.6% |
| minkowski 3D positions | 24.313 | 7.232 | +236.2% |
| minkowski 3D grid | 23.748 | 7.523 | +215.7% |
| minkowski 4D positions | 35.340 | 11.261 | +213.8% |
| super_simplex 2D positions | 4.320 | 1.396 | +209.6% |
| minkowski 4D tileable | 35.096 | 11.592 | +202.8% |

The [vector warp kernels](../../../docs/vector-positions.md) retain square roots and division for gradient normalization. Progressive layers use the previous layer's displaced position. Scattered positions generally offer fewer shared lattice codes. Sine and Minkowski use [rounding checks](../../../docs/rounding.md) with scalar fallback for ambiguous lanes. Those operations remain in the measured paths. The timings do not isolate individual instruction costs.


## Did the Grain changes help?

A separate Grain-only experiment alternated [d7c8640](https://github.com/willramanand/grain/tree/d7c8640) and [cf46c40](https://github.com/willramanand/grain/tree/cf46c40) on CPU 6. The new build had a lower median time ratio in 221 of 273 cases. It was faster in at least five pairs in 151 cases and slower in at least five pairs in 18. The median change across the 273 ratios was -6.5%. The 4D Perlin grid changed by -51.5% relative to the starting build.

The groups overlap. Each percentage is the median of the workload changes.

| Scope | Cases | Lower median | Faster in ≥5 pairs | Slower in ≥5 pairs | Time change |
| --- | ---: | ---: | ---: | ---: | ---: |
| All vector warps | 112 | 109 | 89 | 0 | -11.1% |
| All positions | 117 | 98 | 70 | 6 | -6.7% |
| Warp positions | 48 | 48 | 39 | 0 | -11.9% |
| 4D Perlin grids and tiles | 6 | 6 | 6 | 0 | -45.5% |
| All workloads | 273 | 221 | 151 | 18 | -6.5% |

The table shows the five largest decreases followed by the five largest increases. Each pair compares two seven-batch medians in ns/sample. The time columns show the median of the six run medians. The percentage column uses the median of the six paired ratios, so it can differ from the ratio of the time columns. These short trials include scheduling and frequency variation. No result from this experiment contributes to the FastNoise2 win count.

| Workload | Starting ns/sample | Final ns/sample | Paired change | Faster pairs out of 6 |
| --- | ---: | ---: | ---: | ---: |
| perlin 4D grid | 7.633 | 3.726 | -51.5% | 6 |
| perlin 4D tileable | 8.341 | 4.080 | -51.2% | 6 |
| perlin_ridged 4D tileable | 35.332 | 18.303 | -47.9% | 6 |
| gradient_grid_independent 4D tileable | 41.360 | 22.275 | -47.1% | 6 |
| perlin_fbm 4D tileable | 32.617 | 19.227 | -43.0% | 6 |
| constant 2D grid | 0.046 | 0.057 | +25.7% | 0 |
| constant 3D grid | 0.044 | 0.055 | +24.9% | 0 |
| checkerboard 2D positions | 0.264 | 0.304 | +15.0% | 1 |
| simplex 3D grid | 2.252 | 2.394 | +6.6% | 1 |
| sine 2D grid | 0.722 | 0.762 | +6.6% | 2 |

[Paired summary](paired-summary.csv) · [22,932 raw observations](pairs.csv) · [Audit script](paired.py)

The supplementary driver selects the same 39 families, validates against scalar, and times AVX2 only. To generate it, run the following on the report branch. Use an unused destination for the generated file.

~~~powershell
python -B bench/results/vector-positions/paired.py --driver .work/paired-driver.agni
.work/pin/bin/agni.exe fmt .work/paired-driver.agni
python -B bench/results/vector-positions/paired.py
~~~

For a fresh measurement, use two scratch copies of the indicated commits. In each copy place that formatted file at `bench/families/src/main.agni`. Build both consumers with the pinned compiler in release mode, locked and offline. Run each with arguments `7 fast` on logical CPU 6. Start the first pair with the older build and alternate starting order for six pairs. The generator only changes the supplementary consumer. The standard comparisons use the original runner in both commits.

### Regressions in the alternating builds

After the cellular follow-up, 2D nearest-distance time was 8.1% lower on grids and 33.8% lower on scattered positions than in the starting build. The following 18 workloads took longer in at least five of six pairs. The smallest absolute differences are sensitive to timing variation. Paired measurements alone cannot identify the cause.

| Workload | Starting ns/sample | Final ns/sample | Paired change | Slower pairs out of 6 |
| --- | ---: | ---: | ---: | ---: |
| constant 2D grid | 0.046 | 0.057 | +25.7% | 6 |
| constant 3D grid | 0.044 | 0.055 | +24.9% | 6 |
| checkerboard 2D positions | 0.264 | 0.304 | +15.0% | 5 |
| simplex 3D grid | 2.252 | 2.394 | +6.6% | 5 |
| sine 4D grid | 0.762 | 0.802 | +5.9% | 5 |
| cell_product 2D positions | 5.605 | 5.887 | +5.4% | 6 |
| simplex 2D grid | 1.188 | 1.247 | +3.8% | 5 |
| simplex 4D positions | 5.040 | 5.263 | +3.8% | 5 |
| white 2D grid | 0.341 | 0.348 | +2.1% | 5 |
| constant 4D grid | 0.056 | 0.057 | +2.0% | 6 |
| checkerboard 2D grid | 0.203 | 0.208 | +1.9% | 5 |
| checkerboard 3D grid | 0.198 | 0.201 | +1.6% | 5 |
| cell_difference 4D positions | 37.953 | 37.392 | +1.4% | 5 |
| distance 2D grid | 0.243 | 0.246 | +1.1% | 5 |
| gradient 3D grid | 0.197 | 0.198 | +1.1% | 5 |
| distance 2D positions | 0.256 | 0.258 | +1.1% | 6 |
| gradient 2D positions | 0.220 | 0.222 | +1.0% | 6 |
| distance 3D grid | 0.236 | 0.237 | +0.3% | 5 |

The three pooled wins against FastNoise2 that became losses were distance 2D positions, simplex 2D grid and simplex_matrix_warp 4D tileable. The competing library also ran in different sessions, so these changes in winner need not coincide with slower times in the alternating builds.

## Evidence and reproduction

* The two final runs, [A](comparison.csv) and [B](repeat.csv), used the same source manifest, pinned Agni 0.9.0, the same FastNoise2 v1.1.1 library and the same single logical processor on Windows x64. Each session ran both engine orders, three batches per engine and pass, and seeds 0, 1337 and −1729. The two sessions provide 6,552 timed observations. Each pooled time is the median of 12 batches.
* All 1,449 Grain preflight digests per pass agreed with the starting build. The [verification log](../../../docs/vector-positions-verification.log) covers strict format, check and lint, debug and release tests with and without AVX2, numerical oracles, Studio and the native interface.
* [Debugger checks](../../../probes/vector-positions.json) examined 350 procedures and found no fused multiply-add instructions in the inspected bodies. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target results](../../../docs/vector-positions-targets.json) cover six object targets and portable 16-lane arithmetic. Native AVX-512 and ARM execution were not measured.
* The libraries implement different numerical fields. These diagnostics use the [same 39 mapped families](../../family-reference/README.md#graph-mapping) and seven shapes as previous comparisons. They do not establish interchangeable outputs or N6 qualification.

Run the [comparison driver](../../family-reference/README.md#reproduce-on-windows-x64) at [cf46c40](https://github.com/willramanand/grain/commit/cf46c40) for fresh measurements. From the repository root this command audits the archived inputs, verifies raw trials and digests, and regenerates the pooled CSV and offline viewer.

~~~powershell
python -B bench/family-reference/progress.py bench/results/vector-positions
~~~
