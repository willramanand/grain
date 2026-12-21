# AVX2 sampling architecture against FastNoise2

Grain won **99 of 273 comparisons (36.3%)** using the pooled median for each workload. The goal was at least 219 wins. The measured shortfall was **120**.

[Explore the timings offline](workloads.html) · [Download all rows](workloads.csv) · [Read the kernel notes](../../../docs/sampling-architecture.md)

## Repeatability

The [starting build](before.json) recorded 80 wins. An [intermediate build](initial.json) at [639d9e8](https://github.com/willramanand/grain/commit/639d9e8) with revised position validation, cellular search, dense value grids and simplex support recorded 96. The final build adds gradient-grid strips, planar vector kernels, 4D gradient selection, white-noise hash reuse and simplex fractal strips. It recorded 99 wins in [run A](comparison.json) and 102 in [run B](repeat.json). Only the two final runs contribute to the pooled count.

Grain won both runs in 92 cases, including 78 where it won every pass. It lost both in 164 cases. Host load and frequency varied, so the change in total wins between sessions cannot be attributed entirely to the implementation. The starting measurement is run A of the previous [bulk throughput report](../bulk-throughput/README.md). The previous pooled count across its two sessions was 82. Changes in the CSV use that single starting run.

The pooled Grain time was lower than the starting run in all 273 cases. The unchanged FastNoise2 reference was also faster in 272 cases, with a median time reduction of 31.3% across workloads. This makes the raw change in Grain time a poor estimate of the effect of the code changes. The win count uses the reference measured in the same sessions as Grain.

| Scope | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| 2D grid | 39 | 18 | 16 | 1.275× |
| 2D positions | 39 | 1 | 1 | 1.984× |
| 3D grid | 39 | 18 | 18 | 1.208× |
| 3D positions | 39 | 6 | 6 | 1.310× |
| 4D grid | 39 | 21 | 21 | 0.960× |
| 4D positions | 39 | 17 | 14 | 1.060× |
| 4D tileable | 39 | 18 | 16 | 1.095× |
| All | 273 | 99 | 92 | 1.215× |

## Where time went

A ratio of 1.50 means that Grain took 50% longer. Each workload has equal weight. The ratio in the last column is the median of the individual time ratios.

| Family group | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| Basic fields | 35 | 21 | 19 | 0.929× |
| Cellular | 56 | 42 | 42 | 0.713× |
| Field-controlled warp | 7 | 1 | 0 | 1.395× |
| Gradient-grid warps | 21 | 0 | 0 | 1.984× |
| Lattice fields and fractals | 56 | 12 | 11 | 1.293× |
| Minkowski | 7 | 0 | 0 | 3.138× |
| Simplex matrix warps | 21 | 2 | 2 | 1.210× |
| Simplex outer warps | 21 | 0 | 0 | 1.926× |
| Sine | 7 | 4 | 3 | 0.990× |
| SuperSimplex matrix warps | 21 | 9 | 9 | 1.125× |
| SuperSimplex outer warps | 21 | 8 | 6 | 1.779× |

### Comparing pooled results

Across the same 273 cases, 24 previous losses became wins and 7 previous wins became losses. Grain won 24 of 117 positions cases, including 21 in both sessions. Even winning every grid and tile would require at least 63 wins on positions to reach 219.

These are measurements of short, warm workloads on one Windows host. A change of winner can reflect timing variation in either library. The [CSV](workloads.csv) retains all four pass ratios.

### Distance to the target

When sorted by time ratio, workload 219 was simplex_outer_independent 3D grid at 1.995×. A hypothetical uniform speedup would have to exceed that factor to reach the goal at these reference timings. 53 cases took at least twice as long. This calculation describes the size of the measured gap and does not establish a performance limit.

| Largest relative gaps | Grain ns/sample | FastNoise2 ns/sample | Time change |
| --- | ---: | ---: | ---: |
| sine 4D positions | 7.192 | 1.100 | +554.0% |
| sine 3D positions | 5.292 | 0.907 | +483.8% |
| sine 2D positions | 3.813 | 0.662 | +476.2% |
| minkowski 2D positions | 17.213 | 4.252 | +304.8% |
| minkowski 2D grid | 17.274 | 4.394 | +293.1% |
| checkerboard 4D positions | 0.812 | 0.232 | +249.8% |
| minkowski 3D positions | 26.762 | 7.772 | +244.3% |
| gradient_grid_progressive 2D positions | 19.548 | 5.740 | +240.6% |
| super_matrix_progressive 2D grid | 35.632 | 11.070 | +221.9% |
| super_matrix_progressive 2D positions | 35.299 | 11.055 | +219.3% |

The [vector warp kernels](../../../docs/sampling-architecture.md#vector-kernels-and-remaining-costs) retain square roots and division for gradient normalization. Progressive layers use the previous layer's displaced position. Scattered positions generally offer fewer shared lattice codes. Sine and Minkowski use [rounding checks](../../../docs/rounding.md) with scalar fallback for ambiguous lanes. Those operations remain in the measured paths. The timings do not isolate individual instruction costs.

## Evidence and reproduction

* The two final runs, [A](comparison.csv) and [B](repeat.csv), used the same source manifest, pinned Agni 0.9.0, the same FastNoise2 v1.1.1 library and the same single logical processor on Windows x64. Each session ran both engine orders, three batches per engine and pass, and seeds 0, 1337 and −1729. The two sessions provide 6,552 timed observations. Each pooled time is the median of 12 batches. The [intermediate measurements](initial.csv) stay separate.
* All 1,449 Grain preflight digests per pass agreed with the starting build. The [verification log](../../../docs/sampling-architecture-verification.log) covers strict format, check and lint, debug and release tests with and without AVX2, numerical oracles, Studio and the native interface.
* [Debugger checks](../../../probes/sampling-architecture.json) examined 290 procedures and found no fused multiply-add instructions in the inspected bodies. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target results](../../../docs/sampling-architecture-targets.json) cover six object targets and portable 16-lane arithmetic. Native AVX-512 and ARM execution were not measured.
* The libraries implement different numerical fields. These diagnostics use the [same 39 mapped families](../../family-reference/README.md#graph-mapping) and seven shapes as previous comparisons. They do not establish interchangeable outputs or N6 qualification.

Run the [comparison driver](../../family-reference/README.md#reproduce-on-windows-x64) at [11142b6](https://github.com/willramanand/grain/commit/11142b6) for fresh measurements. From the repository root this command audits the archived inputs, verifies raw trials and digests, and regenerates the pooled CSV and offline viewer.

~~~powershell
python -B bench/family-reference/progress.py bench/results/sampling-architecture
~~~
