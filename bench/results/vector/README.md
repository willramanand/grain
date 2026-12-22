# Vector schedules and grid performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

This report describes the [previous vector build](https://github.com/willramanand/grain/tree/72f7ca01f7842d8f622e0d7908b840d319bcc8b8). Use that checkout for its source, compiler probes and verification logs.

**All ten primary cases met their limits in both fast sessions.**
The separate B2 stretch also passed twice. All ten cases passed again
with reversed workload order. The largest upper time ratio for the
two original sessions was 1.013 for S2 against 1.10. In the reverse
run it reached 1.038. Both intervals include parity. For H2, the 17×17
tile, the original two median time ratios were 0.495 and 0.514.

[FastNoise2 measurements](#per-case-measurements) · [Grain revisions](#grain-compared-with-the-previous-n6-build) · [Simplex repeat](#simplex-repeat) · [Memory](#reused-and-rotating-outputs)

## What changed

Of 28 additional comparisons against [the earlier Grain build](../n6-rows/README.md),
26 intervals fall below parity. Sparse S2 is inconclusive. Dense S3
was slower in the initial session and indistinguishable from parity on
repeat. The two Grain builds use the same updated benchmark runner.

- **Simplex.** The AVX2 2D rank test reuses one sign mask for displacement
  and corner selection. The dense S2 grid took 8.2% less time. The 3D
  grid took 10.3% more time in the initial session. The repeat gave
  a 0.8% reduction with an interval spanning parity. Sparse 3D grids,
  partial groups and positions improved in both sessions. The [known 3D rank discontinuity](../../../docs/numerics-v1.md)
  remains part of this numerical revision.
- **Partial groups.** Short simplex rows use padded lanes and exact-length
  writes. The two 15-wide cases took 73–76% less time. The final column
  can run vertically for nonfused Perlin strips. H2 took 17% less time.
- **General graphs.** [Four](../../../src/schedule4.agni) and
  [eight](../../../src/schedule8.agni) lanes share the validated graph
  and its slot schedule. The two representative graphs achieved
  7.2–11.0× the previous throughput. A large AVX2 plan now reserves
  24,672 local array bytes. Each instruction still dispatches per group.
- **Arbitrary inputs.** Checking eight positions at once retains the
  original error order through scalar checks of an invalid group.
  Perlin position fills took 38–43% less time on the measured batches.
  Sparse grids can change lattice cells every step and lose gradient reuse.
- **Registers and memory.** Preparing z keys, displacements and fade
  weights together increases depth scratch by 512 bytes. Static YMM
  stores through RSP decreased in the depth loop and shallow fallback
  but increased in the planar dispatcher and standalone 3D simplex
  evaluator. The grid procedure inlines work, so the standalone counts
  cannot explain the initial dense S3 slowdown.

## Measurement scope

Release `9a43ccc` used Agni 0.9.0 on an i9-13900K running Windows 11
build 26300. Each side ran one worker on logical CPU 6, with verified
affinity and aligned output. Both automatically selected AVX2. The
[direct C++ reference](../../reference/README.md) used FastNoise2 v1.1.1
with [pinned FastSIMD and ClangCL](../reference-build.json). The fast
reference allows FMA. Grain uses separate products and sums.

The [independent review](../../../docs/vector-review.md) supports
equivalent work (W). The libraries generate distinct fields. The
[quality screen](quality.json) raised no flags and [replay](replay.json)
matched all 6,293,091 sample words per tested Grain path. Grid timings
exclude plan creation, preflight and transport. Frequencies were unlocked,
the machine was shared and no thermal data was collected. Confidence
intervals describe variation within these runs. They cannot predict
speed on other machines.

## Per-case measurements

The [workload definitions](../../Grain-Benchmark-Kit/contract.json)
specify P for Perlin, S for simplex and F for Perlin fBm. The suffix
gives the dimension. Those 2D fields use 512×512 grids and 3D fields
use 64³. R3 is ridged Perlin on 32×32×128. T2 and H2 are 16×16 and
17×17 fBm tiles. C3 is a 16×16×512 fBm column. B2 combines fBm with
ridged Perlin multiplied by a signed Perlin mask on a 512×512 grid.

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. Only the two fast automatic primary runs count toward the ten-case qualification.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.743 | 1.427 | 1345.6 | 700.8 | 0.5149 | 0.5085–0.5225 | 0.5406 | 1.10 | within |
| P3 | 1.113 | 4.243 | 898.5 | 235.7 | 0.2579 | 0.2473–0.2708 | 0.2601 | 1.10 | within |
| S2 | 1.366 | 1.400 | 732.1 | 714.3 | 0.9781 | 0.9273–0.9959 | 0.8769 | 1.10 | within |
| S3 | 2.850 | 3.581 | 350.9 | 279.2 | 0.8120 | 0.7826–0.8443 | 0.8203 | 1.10 | within |
| F2 | 2.249 | 7.086 | 444.7 | 141.1 | 0.3382 | 0.3296–0.3473 | 0.3678 | 1.10 | within |
| F3 | 3.450 | 16.424 | 289.8 | 60.9 | 0.2094 | 0.1982–0.2154 | 0.2178 | 1.10 | within |
| R3 | 3.784 | 17.939 | 264.3 | 55.7 | 0.2167 | 0.2083–0.2292 | 0.2244 | 1.10 | within |
| T2 | 3.326 | 7.747 | 300.7 | 129.1 | 0.4341 | 0.4022–0.4557 | 0.4532 | 1.25 | within |
| H2 | 4.676 | 9.061 | 213.9 | 110.4 | 0.4951 | 0.4733–0.5463 | 0.5270 | 1.25 | within |
| C3 | 3.711 | 18.418 | 269.5 | 54.3 | 0.2027 | 0.1711–0.2267 | 0.2912 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.466 | 1.221 | 2148.1 | 818.9 | 0.3960 | 0.3681–0.4075 | 0.5665 | 1.10 | within |
| P3 | 0.880 | 3.551 | 1136.4 | 281.6 | 0.2514 | 0.2422–0.2732 | 0.3836 | 1.10 | within |
| S2 | 1.360 | 1.374 | 735.3 | 727.6 | 0.9947 | 0.9483–1.0126 | 0.8584 | 1.10 | within |
| S3 | 2.729 | 4.005 | 366.5 | 249.7 | 0.6776 | 0.6352–0.6909 | 0.7006 | 1.10 | within |
| F2 | 2.296 | 7.354 | 435.6 | 136.0 | 0.3335 | 0.3158–0.3424 | 0.3645 | 1.10 | within |
| F3 | 2.763 | 14.404 | 361.9 | 69.4 | 0.1954 | 0.1868–0.2046 | 0.2297 | 1.10 | within |
| R3 | 4.525 | 19.686 | 221.0 | 50.8 | 0.2173 | 0.2086–0.2320 | 0.2260 | 1.10 | within |
| T2 | 3.210 | 11.879 | 311.5 | 84.2 | 0.2565 | 0.2412–0.2829 | 0.2891 | 1.25 | within |
| H2 | 4.774 | 9.286 | 209.5 | 107.7 | 0.5139 | 0.5063–0.5201 | 0.4944 | 1.25 | within |
| C3 | 3.759 | 19.081 | 266.0 | 52.4 | 0.1944 | 0.1930–0.1985 | 0.2072 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 5.640 | 17.434 | 177.3 | 57.4 | 0.3606 | 0.3376–0.3728 | 0.3545 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.586 | 17.758 | 151.8 | 56.3 | 0.3704 | 0.3664–0.3743 | 0.3903 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.738 | 2.046 | 1355.1 | 488.6 | 0.3603 | 0.3579–0.3672 | 0.3724 | 1.10 | within |
| P3 | 1.138 | 4.661 | 878.9 | 214.5 | 0.2442 | 0.2406–0.2473 | 0.2202 | 1.10 | within |
| S2 | 1.561 | 1.682 | 640.6 | 594.5 | 0.9251 | 0.9178–0.9358 | 0.9373 | 1.10 | within |
| S3 | 2.954 | 4.214 | 338.5 | 237.3 | 0.7033 | 0.6955–0.7084 | 0.7273 | 1.10 | within |
| F2 | 3.075 | 17.925 | 325.2 | 55.8 | 0.1710 | 0.1676–0.1735 | 0.1906 | 1.10 | within |
| F3 | 3.793 | 18.072 | 263.6 | 55.3 | 0.2088 | 0.2076–0.2097 | 0.1997 | 1.10 | within |
| R3 | 5.113 | 22.057 | 195.6 | 45.3 | 0.2305 | 0.2275–0.2349 | 0.2213 | 1.10 | within |
| T2 | 3.715 | 10.033 | 269.2 | 99.7 | 0.3675 | 0.3629–0.3704 | 0.4090 | 1.25 | within |
| H2 | 4.735 | 12.736 | 211.2 | 78.5 | 0.3701 | 0.3623–0.3746 | 0.3693 | 1.25 | within |
| C3 | 2.970 | 13.921 | 336.7 | 71.8 | 0.2197 | 0.2048–0.2306 | 0.2721 | 1.10 | within |

### Fast confirmation in reverse workload order

[Pairs](reverse/timings.csv) · [Report](reverse/timing-report.json) · [Manifest](reverse/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.493 | 1.262 | 2029.2 | 792.5 | 0.4153 | 0.3988–0.4514 | 0.4939 | 1.10 | within |
| P3 | 1.100 | 4.523 | 909.1 | 221.1 | 0.2414 | 0.2318–0.2563 | 0.3144 | 1.10 | within |
| S2 | 1.742 | 1.787 | 574.1 | 559.7 | 0.9527 | 0.8687–1.0380 | 0.8250 | 1.10 | within |
| S3 | 3.205 | 3.582 | 312.0 | 279.2 | 0.8938 | 0.8575–0.9801 | 0.9395 | 1.10 | within |
| F2 | 3.001 | 8.774 | 333.2 | 114.0 | 0.3270 | 0.3062–0.3519 | 0.3600 | 1.10 | within |
| F3 | 3.678 | 17.409 | 271.9 | 57.4 | 0.2096 | 0.2001–0.2233 | 0.1952 | 1.10 | within |
| R3 | 4.047 | 18.655 | 247.1 | 53.6 | 0.2239 | 0.2132–0.2373 | 0.2360 | 1.10 | within |
| T2 | 3.246 | 10.365 | 308.1 | 96.5 | 0.3172 | 0.2808–0.3286 | 0.3539 | 1.25 | within |
| H2 | 3.444 | 7.293 | 290.4 | 137.1 | 0.4954 | 0.4719–0.5024 | 0.5145 | 1.25 | within |
| C3 | 2.624 | 13.497 | 381.1 | 74.1 | 0.1945 | 0.1915–0.2005 | 0.2146 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | C3 +18.6% | C3 -19.8% | 23 | C3 3.70× |
| fast-b | F3 +5.0% | T2 -11.1% | 21 | P3 3.35× |
| b2-a | B2 +1.5% | B2 -2.6% | 3 | B2 1.40× |
| b2-b | B2 +0.9% | B2 -0.7% | 0 | B2 1.18× |
| strict | C3 +14.8% | H2 -8.2% | 11 | C3 2.04× |
| reverse | F2 +11.1% | T2 -16.0% | 36 | F2 2.24× |

C3 had the largest order effect in A, motivating the reverse run.
Its median time ratio was 0.195 when measured first and 0.203 and
0.194 when measured last. No session needed a below-floor restart.
The strict matched-AVX2 cases also met the timing thresholds in their
single run. They have no second strict session.

## Grain compared with the previous N6 build

[Raw times, process cycles and validation](paths.json) compare the earlier
library at `ea60738` with `9a43ccc`. Both use this revision's
[runner](../../candidate/src/main.agni), pinned Agni and fast automatic
selection. The mixed graphs G2 and G3 went from scalar to AVX2. All
other plans selected AVX2 on both builds. The single-position call
uses scalar evaluation in the new build. Graphs combine three-octave
fBm with transformed simplex, a weight, a clamp and a remap.
Position inputs follow deterministic modular sequences. Sparse grids
use steps 97, 83 and, in 3D, 71.

Each row contains 30 alternating pairs after calibration. Time is the
median ns per sample. Change uses the median paired new / old time
ratio, so negative percentages mean less time. The 95% bootstrap
interval applies to this ratio. The last two columns show median
Windows process cycles per sample including command handling. The
cycle deltas cannot isolate stalls or memory traffic. These are
single-session diagnostics with no adjustment for multiple comparisons.

| Workload | Shape | Old ns | New ns | Time change | 95% ratio interval | Old cycles | New cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| P2 positions 65537 | 65537 | 4.855 | 2.909 | -38.5% | 0.579–0.631 | 13.6 | 8.6 |
| P2 sparse | 512×512 | 1.557 | 1.520 | -2.3% | 0.963–0.996 | 4.6 | 4.5 |
| P3 positions 1 | 1 | 70.282 | 40.603 | -41.3% | 0.570–0.603 | 208.7 | 121.2 |
| P3 positions 257 | 257 | 9.079 | 5.458 | -40.1% | 0.588–0.609 | 26.7 | 16.3 |
| P3 positions 4096 | 4096 | 8.674 | 5.047 | -43.1% | 0.556–0.591 | 25.8 | 15.0 |
| P3 positions 65537 | 65537 | 8.558 | 5.194 | -39.2% | 0.585–0.617 | 25.2 | 15.5 |
| P3 sparse | 64×64×64 | 5.049 | 4.231 | -15.0% | 0.836–0.860 | 14.9 | 12.6 |
| S2 grid | 512×512 | 1.534 | 1.427 | -8.2% | 0.902–0.936 | 4.6 | 4.3 |
| S2 sparse | 512×512 | 1.807 | 1.815 | +0.2% | 0.982–1.020 | 5.4 | 5.4 |
| S2 positions 65537 | 65537 | 3.114 | 2.000 | -35.0% | 0.641–0.659 | 9.1 | 5.9 |
| S2 width 15 | 15×35 | 11.159 | 2.714 | -75.8% | 0.239–0.244 | 33.2 | 8.1 |
| S3 grid | 64×64×64 | 3.059 | 3.369 | +10.3% | 1.095–1.106 | 9.1 | 10.0 |
| S3 sparse | 64×64×64 | 4.652 | 3.627 | -21.9% | 0.774–0.785 | 13.8 | 10.8 |
| S3 positions 65537 | 65537 | 7.893 | 5.878 | -25.6% | 0.736–0.752 | 23.5 | 17.5 |
| S3 width 15 | 15×35×11 | 15.180 | 4.115 | -73.0% | 0.267–0.273 | 44.8 | 12.2 |
| F2 width 1 | 1×35 | 32.165 | 20.335 | -37.1% | 0.624–0.635 | 95.7 | 60.6 |
| F2 width 7 | 7×35 | 3.684 | 3.350 | -9.5% | 0.882–0.936 | 10.3 | 9.3 |
| F2 width 9 | 9×35 | 5.243 | 4.017 | -23.3% | 0.758–0.789 | 14.8 | 11.4 |
| F2 width 17 | 17×35 | 4.083 | 3.339 | -18.4% | 0.794–0.844 | 11.5 | 9.4 |
| F2 width 33 | 33×35 | 3.363 | 2.845 | -15.4% | 0.842–0.852 | 10.0 | 8.4 |
| F2 sparse | 512×512 | 5.557 | 5.322 | -4.1% | 0.951–0.987 | 16.4 | 15.8 |
| F3 sparse | 64×64×64 | 14.886 | 12.011 | -19.3% | 0.795–0.817 | 43.6 | 35.3 |
| F3 positions 65537 | 65537 | 22.491 | 14.917 | -33.7% | 0.651–0.672 | 64.1 | 42.9 |
| H2 grid | 17×17 | 4.056 | 3.357 | -17.0% | 0.816–0.838 | 11.9 | 9.8 |
| G2 grid | 512×512 | 87.602 | 8.669 | -90.1% | 0.097–0.100 | 258.8 | 25.8 |
| G2 positions 65537 | 65537 | 103.637 | 8.772 | -90.9% | 0.090–0.093 | 284.4 | 26.1 |
| G3 grid | 64×64×64 | 119.198 | 16.716 | -86.1% | 0.137–0.141 | 350.0 | 49.2 |
| G3 positions 65537 | 65537 | 166.411 | 17.878 | -89.2% | 0.105–0.111 | 475.9 | 52.2 |

### Simplex repeat

The initial S3 result prompted a [second session](simplex-repeat.json)
with identical executable hashes. S3 ran before S2. Both sessions
found lower times for six simplex paths. Neither establishes a clear
change for sparse S2. Dense S3 differed between sessions. Its first
interval excludes parity and its second spans parity. The difference
between these runs exceeds what the first interval alone suggests.
Both measurements are retained separately. Exploratory changes to
rank comparisons, corner evaluation order and tail handling showed
no consistent advantage on the dense 3D case. They were left out of
the measured build.

| Workload | Shape | Old ns | New ns | Time change | 95% ratio interval | Old cycles | New cycles |
|---|---:|---:|---:|---:|---:|---:|---:|
| S3 grid | 64×64×64 | 3.073 | 3.011 | -0.8% | 0.946–1.043 | 8.1 | 8.2 |
| S3 sparse | 64×64×64 | 4.273 | 4.037 | -6.8% | 0.860–0.968 | 11.7 | 10.4 |
| S3 positions 65537 | 65537 | 6.447 | 4.290 | -30.0% | 0.684–0.717 | 17.7 | 12.1 |
| S3 width 15 | 15×35×11 | 12.399 | 3.588 | -71.3% | 0.277–0.295 | 35.7 | 10.4 |
| S2 grid | 512×512 | 1.563 | 1.520 | -6.8% | 0.912–0.967 | 4.5 | 4.4 |
| S2 sparse | 512×512 | 2.261 | 2.147 | -6.0% | 0.882–1.004 | 6.0 | 5.7 |
| S2 positions 65537 | 65537 | 3.311 | 2.070 | -36.8% | 0.600–0.660 | 9.5 | 6.0 |
| S2 width 15 | 15×35 | 9.724 | 2.157 | -77.4% | 0.224–0.233 | 28.6 | 6.4 |

### Reused and rotating outputs

The [buffer diagnostic](memory.json) repeated the same 512×512 Perlin
fill with changing seeds 128 times per measurement. The two builds
alternated order over six rounds. The table gives the median ns per
sample and the median paired change. Within each process a fixed
1 MiB destination precedes rotation across 64 MiB of destinations.

| Working set | Previous ns | Current ns | Time change |
|---|---:|---:|---:|
| 1 MiB | 0.705 | 0.565 | -10.2% |
| 64 MiB | 0.712 | 0.662 | -14.1% |

This measures elapsed time for two access patterns. It includes no
hardware cache or bandwidth counters. The [CDB comparison](../../../docs/compiler.md#release-code-generation)
records static stack references and shows the cost of keeping gradients
and graph slots live. In particular, the AVX2 graph executor still
contains 49 YMM stores addressed through RSP. The [allocation trace](../../../probes/evidence.json)
found no allocator or Windows heap requests during 27,000 warm fills.

## Reproduction

Follow the [Windows build instructions](../../reference/README.md)
at the tested revision. Keep the candidate unchanged between runs.
From the repository root, run the commands below with a new output
directory and the same logical CPU on this machine.

```powershell
python bench/timing.py .work/vector/fast-a --cpu 6
python bench/timing.py .work/vector/b2-a --cpu 6 --cases B2
python bench/timing.py .work/vector/fast-b --cpu 6
python bench/timing.py .work/vector/b2-b --cpu 6 --cases B2
python bench/timing.py .work/vector/strict --cpu 6 --profile strict --backend avx2 --isa avx2
python bench/timing.py .work/vector/reverse --cpu 6 --cases C3 H2 T2 R3 F3 F2 S3 S2 P3 P2
python bench/order.py .work/vector/order.json .work/vector/fast-a .work/vector/fast-b .work/vector/b2-a .work/vector/b2-b .work/vector/strict .work/vector/reverse
```

The [diagnostic instructions](../../reference/README.md#grain-revisions-and-memory-diagnostics)
explain how to repeat the Grain comparisons. For the simplex repeat,
use a fresh path and append `--cases S3 S2` to the path comparison.
The driver initially marks results diagnostic. The archived manifests include the subsequent
eligibility review. Raw pairs and scores are unchanged.
