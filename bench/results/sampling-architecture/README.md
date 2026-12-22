# AVX2 sampling architecture against FastNoise2

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

Grain won **91 of 273 comparisons (33.3%)** using the pooled median for each workload. The goal was at least 219 wins. The measured shortfall was **128**.

[Explore the timings offline](workloads.html) · [Download all rows](workloads.csv) · [Read the kernel notes](../../../docs/sampling-architecture.md)

## Repeatability

The [starting build](before.json) recorded 80 wins. An [intermediate build](initial.json) at [639d9e8](https://github.com/willramanand/grain/commit/639d9e8) with revised position validation, cellular search, dense value grids and simplex support recorded 96. A [second build](https://github.com/willramanand/grain/blob/f986fab/bench/results/sampling-architecture/README.md) added gradient-grid strips, planar vector kernels, 4D gradient selection, white-noise hash reuse and simplex fractal strips. It won 99 of 273 pooled comparisons. The final build also folds checkerboard parity directly in the positions loop. It recorded 93 wins in [run A](comparison.json) and 89 in [run B](repeat.json). Only the two final runs contribute to the pooled count.

Grain won both runs in 81 cases, including 74 where it won every pass. It lost both in 172 cases. Host load and frequency varied, so the change in total wins between sessions cannot be attributed entirely to the implementation. The starting measurement is run A of the previous [bulk throughput report](../bulk-throughput/README.md). The previous pooled count across its two sessions was 82. Changes in the CSV use that single starting run.

The pooled Grain time was lower than the starting run in 273 cases. The unchanged FastNoise2 reference was faster in 272 cases, with a median change of -33.7% across workloads. The raw change in Grain time therefore gives a poor estimate of the effect of the code changes. The win count uses the reference measured in the same sessions as Grain.

| Scope | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| 2D grid | 39 | 16 | 13 | 1.174× |
| 2D positions | 39 | 2 | 1 | 2.036× |
| 3D grid | 39 | 16 | 16 | 1.205× |
| 3D positions | 39 | 6 | 5 | 1.402× |
| 4D grid | 39 | 19 | 18 | 1.005× |
| 4D positions | 39 | 15 | 13 | 1.114× |
| 4D tileable | 39 | 17 | 15 | 1.103× |
| All | 273 | 91 | 81 | 1.248× |

## Where time went

A ratio of 1.50 means that Grain took 50% longer. Each workload has equal weight. The ratio in the last column is the median of the individual time ratios.

| Family group | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| Basic fields | 35 | 20 | 18 | 0.925× |
| Cellular | 56 | 39 | 39 | 0.737× |
| Field-controlled warp | 7 | 0 | 0 | 1.387× |
| Gradient-grid warps | 21 | 0 | 0 | 1.965× |
| Lattice fields and fractals | 56 | 12 | 9 | 1.284× |
| Minkowski | 7 | 0 | 0 | 3.242× |
| Simplex matrix warps | 21 | 5 | 2 | 1.200× |
| Simplex outer warps | 21 | 0 | 0 | 1.876× |
| Sine | 7 | 3 | 2 | 1.020× |
| SuperSimplex matrix warps | 21 | 9 | 9 | 1.287× |
| SuperSimplex outer warps | 21 | 3 | 2 | 1.703× |

### Comparing pooled results

Across the same 273 cases, 18 previous losses became wins and 9 previous wins became losses. Grain won 23 of 117 positions cases, including 19 in both sessions. Even winning every grid and tile would require at least 63 wins on positions to reach 219.

These are measurements of short, warm workloads on one Windows host. A change of winner can reflect timing variation in either library. The [CSV](workloads.csv) retains all four pass ratios.

The five vector-warp families account for 105 cases. Grain won 17 of those. Even winning all other 168 cases would require 51 vector-warp wins. There were 20 losses within 10% of FastNoise2.

### Distance to the target

When sorted by time ratio, workload 219 was value 3D positions at 2.011×. A hypothetical uniform speedup would have to exceed that factor to reach the goal at these reference timings. 56 cases took at least twice as long. This calculation describes the size of the measured gap and does not establish a performance limit.

| Largest relative gaps | Grain ns/sample | FastNoise2 ns/sample | Time change |
| --- | ---: | ---: | ---: |
| sine 4D positions | 6.781 | 1.057 | +541.5% |
| sine 3D positions | 5.205 | 0.869 | +499.3% |
| sine 2D positions | 3.620 | 0.632 | +473.1% |
| minkowski 2D grid | 19.177 | 4.041 | +374.5% |
| minkowski 2D positions | 17.827 | 4.069 | +338.2% |
| minkowski 3D positions | 27.931 | 7.190 | +288.5% |
| gradient_grid_progressive 2D positions | 19.342 | 5.634 | +243.3% |
| minkowski 4D grid | 36.829 | 11.360 | +224.2% |
| minkowski 4D tileable | 37.007 | 11.623 | +218.4% |
| minkowski 4D positions | 34.862 | 11.051 | +215.4% |

The [vector warp kernels](../../../docs/sampling-architecture.md#vector-kernels-and-remaining-costs) retain square roots and division for gradient normalization. Progressive layers use the previous layer's displaced position. Scattered positions generally offer fewer shared lattice codes. Sine and Minkowski use [rounding checks](../../../docs/rounding.md) with scalar fallback for ambiguous lanes. Those operations remain in the measured paths. The timings do not isolate individual instruction costs.

## Did the Grain changes help?

A separate Grain-only experiment alternated [199a544](https://github.com/willramanand/grain/tree/199a544) and [3c4d5ed](https://github.com/willramanand/grain/tree/3c4d5ed) on CPU 6. The new build had a lower median time ratio in 204 of 273 cases. It was faster in at least five pairs in 132 cases and slower in at least five pairs in 15. The median change across the 273 ratios was -3.0%. The 4D checkerboard positions case that prompted the last fix changed by -8.7% relative to the starting build.

The table shows the five largest decreases followed by the five largest increases. Each pair compares two seven-batch medians in ns/sample. The time columns show the median of the six run medians. The percentage column uses the median of the six paired ratios, so it can differ from the ratio of the time columns. These short trials include scheduling and frequency variation. No result from this experiment contributes to the FastNoise2 win count.

| Workload | Starting ns/sample | Final ns/sample | Paired change | Faster pairs out of 6 |
| --- | ---: | ---: | ---: | ---: |
| gradient_grid_progressive 2D grid | 18.543 | 6.917 | -62.7% | 6 |
| white 4D grid | 2.093 | 0.794 | -62.4% | 6 |
| white 3D grid | 1.575 | 0.613 | -61.4% | 6 |
| value 4D grid | 3.648 | 1.413 | -61.3% | 6 |
| cell_value 4D positions | 38.347 | 17.113 | -55.3% | 6 |
| cell_difference 2D grid | 2.662 | 3.125 | +10.4% | 2 |
| super_outer_warp 3D grid | 18.897 | 19.317 | +6.4% | 2 |
| cell_second 3D grid | 8.094 | 8.728 | +5.8% | 0 |
| minkowski 2D positions | 17.245 | 17.763 | +5.4% | 2 |
| simplex_matrix_progressive 4D tileable | 48.690 | 52.269 | +5.1% | 0 |

[Paired summary](paired-summary.csv) · [22,932 raw observations](pairs.csv) · [Audit script](paired.py)

The supplementary driver selects the same 39 families, validates against scalar, and times AVX2 only. To generate it, run the following on the report branch. Use an unused destination for the generated file.

~~~powershell
python -B bench/results/sampling-architecture/paired.py --driver .work/paired-driver.agni
.work/pin/bin/agni.exe fmt .work/paired-driver.agni
python -B bench/results/sampling-architecture/paired.py
~~~

For a fresh measurement, use two scratch copies of the indicated commits. In each copy place that formatted file at `bench/families/src/main.agni`. Build both consumers with the pinned compiler in release mode, locked and offline. Run each with arguments `7 fast` on logical CPU 6. Start the first pair with the older build and alternate starting order for six pairs. The generator only changes the supplementary consumer. The standard comparisons use the original runner in both commits.

## Evidence and reproduction

* The two final runs, [A](comparison.csv) and [B](repeat.csv), used the same source manifest, pinned Agni 0.9.0, the same FastNoise2 v1.1.1 static library and the same single logical processor on Windows x64. The freshly linked C++ executables have different hashes. The Grain executable hashes match. The individual JSON reports retain these identities and the per-pass output digests. Each session ran both engine orders, three batches per engine and pass, and seeds 0, 1337 and −1729. The two sessions provide 6,552 timed observations. Each pooled time is the median of 12 batches. The [intermediate measurements](initial.csv) stay separate.
* All 1,449 Grain preflight digests per pass agreed with the starting build. The [verification log](../../../docs/sampling-architecture-verification.log) covers strict format, check and lint, debug and release tests with and without AVX2, numerical oracles, Studio and the native interface.
* [Debugger checks](../../../probes/sampling-architecture.json) examined 291 procedures and found no fused multiply-add instructions in the inspected bodies. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target results](../../../docs/sampling-architecture-targets.json) cover six object targets and portable 16-lane arithmetic. Native AVX-512 and ARM execution were not measured.
* The libraries implement different numerical fields. These diagnostics use the [same 39 mapped families](../../family-reference/README.md#graph-mapping) and seven shapes as previous comparisons. They do not establish interchangeable outputs or N6 qualification.

Run the [comparison driver](../../family-reference/README.md#reproduce-on-windows-x64) at [3c4d5ed](https://github.com/willramanand/grain/commit/3c4d5ed) for fresh measurements. From the repository root this command audits the archived inputs, verifies raw trials and digests, and regenerates the pooled CSV and offline viewer.

~~~powershell
python -B bench/family-reference/progress.py bench/results/sampling-architecture
~~~
