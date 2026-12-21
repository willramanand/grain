# AVX2 vector warps and scattered positions against FastNoise2

Grain won **110 of 273 comparisons (40.3%)** using the pooled median for each workload. The goal was at least 219 wins. The measured shortfall was **109**.

[Explore the timings offline](workloads.html) · [Download all rows](workloads.csv) · [Read the kernel notes](../../../docs/vector-positions.md)

## Repeatability

The [starting build](before.json) recorded 93 wins. The [new build](https://github.com/willramanand/grain/tree/585f78c) changes vector warp execution, packed position gradients, 4D Perlin projections, white noise and 3D cellular searches. It recorded 110 wins in [run A](comparison.json) and 110 in [run B](repeat.json). Only the two final runs contribute to the pooled count.

Grain won both runs in 103 cases, including 92 where it won every pass. It lost both in 156 cases. Host load and frequency varied, so the change in total wins between sessions cannot be attributed entirely to the implementation. The starting measurement is run A of the previous [sampling architecture report](../sampling-architecture/README.md). The previous pooled count across its two sessions was 91. Changes in the CSV use that single starting run.

The pooled Grain time was lower than the starting run in 236 cases. The unchanged FastNoise2 reference was faster in 223 cases, with a median change of -2.9% across workloads. The raw change in Grain time therefore gives a poor estimate of the effect of the code changes. The win count uses the reference measured in the same sessions as Grain.

| Scope | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| 2D grid | 39 | 15 | 16 | 1.223× |
| 2D positions | 39 | 1 | 1 | 1.778× |
| 3D grid | 39 | 18 | 18 | 1.081× |
| 3D positions | 39 | 13 | 12 | 1.171× |
| 4D grid | 39 | 26 | 22 | 0.760× |
| 4D positions | 39 | 16 | 16 | 1.083× |
| 4D tileable | 39 | 21 | 18 | 0.976× |
| All | 273 | 110 | 103 | 1.163× |

## Where time went

A ratio of 1.50 means that Grain took 50% longer. Each workload has equal weight. The ratio in the last column is the median of the individual time ratios.

| Family group | Cases | Pooled wins | Wins in both runs | Median Grain / FastNoise2 |
| --- | ---: | ---: | ---: | ---: |
| Basic fields | 35 | 19 | 18 | 0.959× |
| Cellular | 56 | 46 | 46 | 0.736× |
| Field-controlled warp | 7 | 0 | 0 | 1.271× |
| Gradient-grid warps | 21 | 0 | 0 | 1.765× |
| Lattice fields and fractals | 56 | 19 | 20 | 1.282× |
| Minkowski | 7 | 0 | 0 | 3.045× |
| Simplex matrix warps | 21 | 7 | 3 | 1.105× |
| Simplex outer warps | 21 | 0 | 0 | 1.587× |
| Sine | 7 | 2 | 2 | 1.024× |
| SuperSimplex matrix warps | 21 | 9 | 9 | 1.163× |
| SuperSimplex outer warps | 21 | 8 | 5 | 1.645× |

### Vector warps and scattered positions

The 112 warp cases include seven field-controlled warps. There are 48 cases in both requested groups. The union counts each workload once. The previous column uses the pooled [sampling architecture results](../sampling-architecture/README.md).

| Scope | Cases | Previous wins | Current wins | Won both current sessions | ≥1.5× FastNoise2 time |
| --- | ---: | ---: | ---: | ---: | ---: |
| All comparisons | 273 | 91 | 110 | 103 | 89 |
| Vector warps | 112 | 17 | 24 | 17 | 50 |
| Scattered positions | 117 | 23 | 30 | 29 | 54 |
| Scattered vector warps | 48 | 5 | 6 | 6 | 28 |
| Vector warps or scattered positions | 181 | 35 | 48 | 40 | 76 |
| Other workloads | 92 | 56 | 62 | 63 | 13 |

### Comparing pooled results

Across the same 273 cases, 24 previous losses became wins and 5 previous wins became losses. Grain won 30 of 117 positions cases, including 29 in both sessions. Even winning every grid and tile would require at least 63 wins on positions to reach 219.

These are measurements of short, warm workloads on one Windows host. A change of winner can reflect timing variation in either library. The [CSV](workloads.csv) retains all four pass ratios.

The five vector bases account for 105 cases across the three warp modes. Grain won 24 of those. Even winning all other 168 cases would require 51 vector-warp wins. There were 14 losses within 10% of FastNoise2.

### Distance to the target

When sorted by time ratio, workload 219 was super_outer_independent 3D positions at 1.766×. A hypothetical uniform speedup would have to exceed that factor to reach the goal at these reference timings. 45 cases took at least twice as long. This calculation describes the size of the measured gap and does not establish a performance limit.

| Largest relative gaps | Grain ns/sample | FastNoise2 ns/sample | Time change |
| --- | ---: | ---: | ---: |
| sine 4D positions | 6.759 | 1.054 | +541.3% |
| sine 3D positions | 5.157 | 0.858 | +501.2% |
| sine 2D positions | 3.556 | 0.620 | +473.6% |
| minkowski 2D positions | 16.165 | 4.115 | +292.8% |
| minkowski 2D grid | 15.966 | 4.197 | +280.4% |
| minkowski 3D positions | 23.920 | 7.174 | +233.4% |
| super_simplex 2D positions | 4.326 | 1.403 | +208.4% |
| minkowski 3D grid | 22.975 | 7.545 | +204.5% |
| minkowski 4D positions | 32.618 | 11.068 | +194.7% |
| minkowski 4D tileable | 33.950 | 11.569 | +193.5% |

The [vector warp kernels](../../../docs/vector-positions.md) retain square roots and division for gradient normalization. Progressive layers use the previous layer's displaced position. Scattered positions generally offer fewer shared lattice codes. Sine and Minkowski use [rounding checks](../../../docs/rounding.md) with scalar fallback for ambiguous lanes. Those operations remain in the measured paths. The timings do not isolate individual instruction costs.


## Did the Grain changes help?

A separate Grain-only experiment alternated [d7c8640](https://github.com/willramanand/grain/tree/d7c8640) and [585f78c](https://github.com/willramanand/grain/tree/585f78c) on CPU 6. The new build had a lower median time ratio in 207 of 273 cases. It was faster in at least five pairs in 142 cases and slower in at least five pairs in 24. The median change across the 273 ratios was -4.6%. The 4D Perlin grid changed by -52.5% relative to the starting build.

The groups overlap. Each percentage is the median of the workload changes.

| Scope | Cases | Lower median | Faster in ≥5 pairs | Slower in ≥5 pairs | Time change |
| --- | ---: | ---: | ---: | ---: | ---: |
| All vector warps | 112 | 110 | 98 | 0 | -12.8% |
| All positions | 117 | 96 | 66 | 8 | -5.0% |
| Warp positions | 48 | 47 | 42 | 0 | -12.7% |
| 4D Perlin grids and tiles | 6 | 6 | 6 | 0 | -40.6% |
| All workloads | 273 | 207 | 142 | 24 | -4.6% |

The table shows the five largest decreases followed by the five largest increases. Each pair compares two seven-batch medians in ns/sample. The time columns show the median of the six run medians. The percentage column uses the median of the six paired ratios, so it can differ from the ratio of the time columns. These short trials include scheduling and frequency variation. No result from this experiment contributes to the FastNoise2 win count.

| Workload | Starting ns/sample | Final ns/sample | Paired change | Faster pairs out of 6 |
| --- | ---: | ---: | ---: | ---: |
| perlin 4D tileable | 8.900 | 4.054 | -54.3% | 6 |
| perlin 4D grid | 7.920 | 3.802 | -52.5% | 6 |
| gradient_grid_independent 4D tileable | 40.824 | 21.397 | -47.6% | 6 |
| perlin_ridged 4D grid | 30.292 | 18.104 | -40.7% | 6 |
| perlin_ridged 4D tileable | 31.284 | 18.574 | -40.6% | 6 |
| cell_distance 2D positions | 4.890 | 5.314 | +8.4% | 1 |
| cell_distance 2D grid | 2.175 | 2.352 | +7.0% | 0 |
| perlin_ridged 2D grid | 1.956 | 2.089 | +6.3% | 1 |
| cell_value 4D grid | 15.356 | 15.847 | +5.2% | 1 |
| perlin_ridged 4D positions | 30.640 | 33.386 | +5.1% | 2 |

[Paired summary](paired-summary.csv) · [22,932 raw observations](pairs.csv) · [Audit script](paired.py)

The supplementary driver selects the same 39 families, validates against scalar, and times AVX2 only. To generate it, run the following on the report branch. Use an unused destination for the generated file.

~~~powershell
python -B bench/results/vector-positions/paired.py --driver .work/paired-driver.agni
.work/pin/bin/agni.exe fmt .work/paired-driver.agni
python -B bench/results/vector-positions/paired.py
~~~

For a fresh measurement, use two scratch copies of the indicated commits. In each copy place that formatted file at `bench/families/src/main.agni`. Build both consumers with the pinned compiler in release mode, locked and offline. Run each with arguments `7 fast` on logical CPU 6. Start the first pair with the older build and alternate starting order for six pairs. The generator only changes the supplementary consumer. The standard comparisons use the original runner in both commits.

## Evidence and reproduction

* The two final runs, [A](comparison.csv) and [B](repeat.csv), used the same source manifest, pinned Agni 0.9.0, the same FastNoise2 v1.1.1 library and the same single logical processor on Windows x64. Each session ran both engine orders, three batches per engine and pass, and seeds 0, 1337 and −1729. The two sessions provide 6,552 timed observations. Each pooled time is the median of 12 batches.
* All 1,449 Grain preflight digests per pass agreed with the starting build. The [verification log](../../../docs/vector-positions-verification.log) covers strict format, check and lint, debug and release tests with and without AVX2, numerical oracles, Studio and the native interface.
* [Debugger checks](../../../probes/vector-positions.json) examined 344 procedures and found no fused multiply-add instructions in the inspected bodies. No allocation requests were observed during the sampled cold, warm or rejected calls. [Cross-target results](../../../docs/vector-positions-targets.json) cover six object targets and portable 16-lane arithmetic. Native AVX-512 and ARM execution were not measured.
* The libraries implement different numerical fields. These diagnostics use the [same 39 mapped families](../../family-reference/README.md#graph-mapping) and seven shapes as previous comparisons. They do not establish interchangeable outputs or N6 qualification.

Run the [comparison driver](../../family-reference/README.md#reproduce-on-windows-x64) at [585f78c](https://github.com/willramanand/grain/commit/585f78c) for fresh measurements. From the repository root this command audits the archived inputs, verifies raw trials and digests, and regenerates the pooled CSV and offline viewer.

~~~powershell
python -B bench/family-reference/progress.py bench/results/vector-positions
~~~
