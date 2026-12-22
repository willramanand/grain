# AVX2 bulk throughput against FastNoise2

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

Grain won **82 of 273 comparisons (30.0%)** using the pooled median for each workload. The goal was at least 219 wins. The measured shortfall was **137**.

[Explore the timings offline](workloads.html) · [Download all rows](workloads.csv) · [Read the kernel notes](../../../docs/bulk-throughput.md)

## Repeatability

The [starting build](before.json) recorded 54 wins. An [intermediate build](initial.json) with direct loops, warp fusion and specialized cellular searches recorded 63. The final build adds reuse of cellular displacements down dense rows. It recorded 80 wins in [run A](comparison.json) and 85 in [run B](repeat.json). Only the two final runs contribute to the pooled count.

Grain won both runs in 73 cases, including 57 where it won every pass. It lost both in 181 cases. Host load and frequency varied, so the change in total wins between sessions cannot be attributed entirely to the implementation. The starting measurement is from the previous [portable-grid report](../portable-grid/README.md).

| Scope | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| 2D grid | 39 | 16 | 15 | 2.006× |
| 2D positions | 39 | 1 | 1 | 2.259× |
| 3D grid | 39 | 17 | 17 | 1.177× |
| 3D positions | 39 | 2 | 1 | 1.442× |
| 4D grid | 39 | 20 | 18 | 0.978× |
| 4D positions | 39 | 8 | 6 | 1.300× |
| 4D tileable | 39 | 18 | 15 | 1.044× |
| All | 273 | 82 | 73 | 1.338× |

## Where time went

A ratio of 1.50 means that Grain took 50% longer. Each workload has equal weight. The ratio in the last column is the median of the individual time ratios.

| Family group | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| Basic fields | 35 | 17 | 16 | 1.010× |
| Cellular | 56 | 34 | 32 | 0.837× |
| Field-controlled warp | 7 | 0 | 0 | 1.301× |
| Gradient-grid warps | 21 | 0 | 0 | 2.352× |
| Lattice fields and fractals | 56 | 9 | 8 | 1.433× |
| Minkowski | 7 | 0 | 0 | 3.226× |
| Simplex matrix warps | 21 | 6 | 4 | 1.126× |
| Simplex outer warps | 21 | 0 | 0 | 1.798× |
| Sine | 7 | 2 | 2 | 1.081× |
| SuperSimplex matrix warps | 21 | 9 | 9 | 1.118× |
| SuperSimplex outer warps | 21 | 5 | 2 | 1.813× |

### Change from the starting build

The pooled Grain time was lower in 167 cases and higher in 106. This is a cross-session comparison. The table uses each workload's change from the earlier build, then takes the median across workloads. Negative changes mean less time per sample.

| Group | Workloads | Median change | Lower time |
| --- | ---: | ---: | ---: |
| Basic fields | 35 | -29.0% | 29 |
| Cellular | 56 | -19.4% | 56 |
| Field-controlled warp | 7 | -30.2% | 7 |
| Gradient-grid warps | 21 | +2.0% | 7 |
| Other generators and fractals | 70 | -0.4% | 37 |
| Other vector warps | 84 | +1.5% | 31 |

Position sampling accounted for 106 losses in 117 cases, including 41 where Grain took more than twice as long. Even winning every grid and tile would require at least 63 position wins to reach 219.

We also tried computing the 4D Perlin gradients once per coherent cube, aggregating validation masks across the full position array, and processing two packets at a time in the general position loop. These trials gave mixed results or regressions. The published build excludes all three. Neither the benchmark consumers nor their reference graphs changed.

### Distance to the target

When sorted by time ratio, workload 219 was ridged 2D positions at 2.212×. A hypothetical uniform speedup would have to exceed that factor to reach the goal at these reference timings. 71 cases took at least twice as long. This calculation describes the size of the measured gap and does not establish a performance limit.

| Largest relative gaps | Grain ns/sample | FastNoise2 ns/sample | Time change |
| --- | ---: | ---: | ---: |
| sine 4D positions | 12.045 | 1.638 | +635.2% |
| sine 3D positions | 8.581 | 1.310 | +555.0% |
| sine 2D positions | 6.217 | 1.031 | +503.2% |
| white 4D positions | 2.775 | 0.757 | +266.8% |
| minkowski 2D positions | 25.429 | 6.992 | +263.7% |
| minkowski 2D grid | 25.508 | 7.038 | +262.4% |
| super_matrix_progressive 2D positions | 52.654 | 14.989 | +251.3% |
| super_simplex 2D positions | 7.582 | 2.254 | +236.4% |
| white 3D positions | 2.110 | 0.637 | +231.2% |
| minkowski 3D positions | 37.310 | 11.313 | +229.8% |

The [vector warp kernels](../../../docs/warp-kernels.md) retain square roots and division for gradient normalization. Progressive layers use the previous layer's displaced position. Scattered positions generally offer fewer shared lattice codes. Sine and Minkowski use [rounding checks](../../../docs/rounding.md) with scalar fallback for ambiguous lanes. Those operations remain in the measured paths. The timings do not isolate individual instruction costs.

## Evidence and reproduction

* [Run A](comparison.csv) and [run B](repeat.csv) used the same source manifest, pinned Agni 0.9.0, the same FastNoise2 v1.1.1 library and the same single logical processor on Windows x64. Each session ran both engine orders, three batches per engine and pass, and seeds 0, 1337 and −1729. The two sessions provide 6,552 timed observations. Each pooled time is the median of 12 batches. The [intermediate measurements](initial.csv) stay separate.
* All 1,449 Grain preflight digests per pass agreed with the starting build. The [verification log](../../../docs/bulk-throughput-verification.log) covers strict format, check and lint, debug and release tests with and without AVX2, numerical oracles, Studio and the native interface.
* [Debugger checks](../../../probes/bulk-throughput.json) examined 255 procedures and found no fused multiply-add instructions in the inspected bodies. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target results](../../../docs/bulk-throughput-targets.json) cover six object targets and portable 16-lane arithmetic. Native AVX-512 and ARM execution were not measured.
* The libraries implement different numerical fields. These diagnostics use the [same 39 mapped families](../../family-reference/README.md#graph-mapping) and seven shapes as previous comparisons. They do not establish interchangeable outputs or N6 qualification.

Run the [comparison driver](../../family-reference/README.md#reproduce-on-windows-x64) at [67ff818](https://github.com/willramanand/grain/commit/67ff818) for fresh measurements. From the repository root this command audits the archived inputs, verifies raw trials and digests, and regenerates the pooled CSV and offline viewer.

~~~powershell
python -B bench/family-reference/progress.py bench/results/bulk-throughput
~~~
