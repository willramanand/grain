# Simplex gradients and corner evaluation

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**The standard 65,537-point 2D simplex fill took 18.6% and
22.3% less time** than the [previous build](../strips/README.md)
in two sessions. It took 22.2% less time than the build preceding
the reported regression. These are comparisons between Grain builds.
FastNoise2 qualification covers uniform grids only.

| 2D positions | Paired time change | 95% ratio interval | New build first | Previous build first |
|---|---:|---:|---:|---:|
| A | −18.6% | 0.786–0.837 | −20.0% | −16.7% |
| B | −22.3% | 0.768–0.783 | −22.0% | −22.4% |

Each order column uses 15 of the 30 pairs. In a separate size sweep,
the 8 to 2,047 point cases took 12.0–16.5% less time with direct
hashes. The 2,048 point case took 23.1% less time with packed
gradients. The single-point interval included parity. When both
coordinate axes were stretched 128×, the 65,537-point interval
also included parity. Dense 3D and sparse 2D grids showed no
repeatable change.

[Investigation](#investigating-the-2d-positions-regression) · [Loop analysis](#loop-analysis) · [Grain comparisons](#grain-comparisons) · [FastNoise2](#per-case-measurements) · [Reproduction](#reproduction)

## FastNoise2 qualification

**Three of four fast sessions met all ten timing gates.** The
initial pair of sessions gave mixed results. A met nine and B met
ten. Two full confirmations scheduled after the miss, C and D,
met all ten on the same binaries. All four sessions are retained.
The dense 2D p95 ratios in B, C and D were 0.723, 1.088 and 0.797.
Session B had substantial drift and 83 flagged pairs across the ten
cases. The [stability table](#timing-stability) shows the variation.

In [fast A](fast-a/timings.csv), dense 2D simplex had a paired
median ratio of 0.868 and a 95% interval of 0.859–0.886. Its
p95 times were 2.804 and 1.970 ns per sample respectively, giving
a ratio of 1.424 against the 1.35 limit. At pair indices 19 and
20 Grain took 121.285 and 167.716 ms per batch. FastNoise2 took
85.200 and 85.533 ms. Both slowed down on the same pairs. The
measurements do not establish why. The separate Grain comparisons
for this dense loop include parity in both sessions.

Both B2 stretch runs met the 1.00 interval and 1.35 tail limits.
The single strict AVX2 diagnostic met all ten timing gates.
The [mapping](../../../docs/benchmark-review.md) is class W,
equivalent work with different fields. See the [quality checks](quality.json),
[bitwise replay](replay.json) and [verification log](../../../docs/verification.log).

## Investigating the 2D positions regression

The [previous report](../strips/README.md) measured 0.6% and 1.5%
more time for 65,537 positions. Only the second interval excluded
parity. Two [rechecks](s2-recheck-a.json) of [those builds](s2-recheck-b.json)
gave −0.8% and +0.3%, with both intervals spanning parity.
From the first skew addition through the output store, 124 instructions
matched in opcode and operands after normalizing RIP-relative offsets
(`cef3da3` at `0x140015dc6–0x140016037` and `3c7178e` at
`0x1400177c6–0x140017a37`). This comparison covers part of each loop.
The cause of the earlier small slowdown remains unresolved.

Both builds did repeat work. Each group of eight went through the
general field evaluator and mixed three lattice keys per point even
when other points used those same vertices. The new AVX2 loop
dispatches once per validated fill, loads only x and y and checks
whether all complete groups fit one packed table at 2,048 points
or more. The [implementation review](../../../docs/gradient-review.md)
covers validation, address bounds, ranking and scalar tails.

For the standard position input at feature size 64, the bounding
cells span −2 through 6 in x and −2 through 2 in y. Their upper
neighbors bring the rectangle to 10 × 6 vertices. For each seed,
the first 65,536 points need 64 hash lanes (including four unused
slots) in place of 196,608 direct corner hashes. The last point
takes the scalar path in both builds. This count describes the
algorithm. Setup, permutations, shifts and corner evaluation still
cost time. The measurements combine the dispatch and lookup changes.

## Loop analysis

[Loop model](../../../probes/loop_cost.py) results for the selected
AVX2 paths use LLVM 23.1.1 and its Raptor Lake model. The last two
columns count static RSP-relative YMM operands. These include stack
accesses for purposes other than spills. Modeled block throughput is
in cycles per iteration and excludes setup and calls outside the path.

| Loop | Instructions | Model µops | Model cycles | Stack reads | Stack stores |
|---|---:|---:|---:|---:|---:|
| [2D positions, direct](direct.json) | 153 | 164 | 33.00 | 3 | 1 |
| [2D positions, compact](compact.json) | 134 | 141 | 24.50 | 6 | 0 |
| [2D dense before](dense2-before.json) | 119 | 121 | 20.17 | 5 | 1 |
| [2D dense after](dense2-after.json) | 119 | 121 | 20.17 | 5 | 1 |
| [2D sparse before](../strips/s2-after.json) | 134 | 145 | 32.00 | 5 | 2 |
| [2D sparse after](sparse2.json) | 134 | 145 | 32.00 | 5 | 2 |
| [3D dense before](../strips/s3-after.json) | 229 | 261 | 43.50 | 13 | 8 |
| [3D dense after](s3.json) | 225 | 251 | 41.83 | 9 | 4 |
| [3D positions before](../strips/positions-after.json) | 279 | 335 | 55.83 | 16 | 10 |
| [3D positions after](positions3.json) | 279 | 331 | 55.17 | 12 | 9 |

Both 2D position rows come from the new binary. The packed path
reduces vector integer multiplies from eight to one while increasing
permutations from six to nine and adding three variable right shifts.
Large, scattered inputs pay for the bounds pass and still hash three
corners. Small inputs skip the bounds pass. The dense and sparse 2D
grid loops retain their earlier instruction counts and throughput
estimates.

In 3D, preparing offsets earlier and reusing the x–z comparison
reduced stack references from 21 to 13 on the dense path and from
26 to 21 on positions. Four contributions still need rank-dependent
offsets, attenuation and gradient selection. Positions still mix
four keys. Both dense 3D time intervals and both 3D position intervals
include parity. The smaller static counts have yet to translate into
a repeatable elapsed-time gain here.

### General graph check

The [consumer disassembly](../../../docs/compiler.md#release-code-generation)
showed more stack references in `schedule8::execute` even though
the graph schedule source was unchanged. This procedure can call
either simplex block. The probe consumer also changed, so the
whole-procedure counts alone cannot establish a slowdown. Two
additional comparisons use the same candidate runner for both builds.
G2 and G3 combine a three-octave field with transformed simplex
detail and apply a clamp and remap. Each ran on a grid and an array
of positions. Seven of eight intervals included parity. G3 positions
took 3.2% less time in A and 0.1% more in B. These tests found
no repeatable graph slowdown or gain.

## Grain comparisons

Sessions A and B, graph tests, position counts and wide inputs compare `3c7178e` with
`a16a544`. The earlier-build comparison uses `cef3da3` as the
baseline for `a16a544`. The two baseline rechecks compare `cef3da3`
with `3c7178e`. The [wide-input patch](spread.patch) multiplies
both runners' x and y position arrays by 128 to exercise the direct
path beyond table capacity. All other measurements use the unmodified
runner.

Each case ran on Windows 11, Core i9-13900K, logical CPU 6, one
worker, Agni 0.9.0 release, automatic AVX2. Each runner checked
full-buffer results for seeds 0, 1337 and −1729 before timing and
warmed for at least one second. Buffers were 64-byte aligned.
The [driver](../../compare_paths.py) alternated execution order
across 30 pairs. Times and process cycles are separate medians per
sample. Process cycles include command handling outside the timed
region. Time changes use the median of paired after / before ratios,
which can differ from the ratio of medians. Negative means less time.
The 95% intervals use 10,000 bootstrap draws per case without a
multiple-comparison adjustment. The shared host had unlocked clocks
and no thermal telemetry. Compare within sessions.

### [Session A](paths-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 grid | 2.444 | 2.614 | -1.4% | 0.963–1.110 | 6.45 | 6.47 |
| S3 sparse | 2.871 | 2.807 | -0.5% | 0.961–1.024 | 8.03 | 7.95 |
| S3 positions 65537 | 3.422 | 3.430 | -1.3% | 0.960–1.036 | 9.79 | 9.58 |
| S3 width 15 | 2.887 | 2.952 | +0.8% | 0.996–1.029 | 8.48 | 8.48 |
| S2 grid | 1.133 | 1.133 | +0.1% | 0.976–1.021 | 3.24 | 3.26 |
| S2 sparse | 1.574 | 1.570 | +0.3% | 0.952–1.054 | 4.16 | 4.15 |
| S2 positions 65537 | 1.900 | 1.535 | -18.6% | 0.786–0.837 | 5.54 | 4.49 |
| S2 width 15 | 2.133 | 2.141 | -2.1% | 0.941–1.023 | 5.24 | 5.20 |

### [Session B with dimensions reversed](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 grid | 1.517 | 1.492 | -1.8% | 0.935–1.006 | 4.01 | 4.22 |
| S2 sparse | 1.826 | 1.860 | +1.8% | 0.994–1.039 | 5.40 | 5.44 |
| S2 positions 65537 | 2.940 | 2.289 | -22.3% | 0.768–0.783 | 8.49 | 6.59 |
| S2 width 15 | 1.849 | 1.926 | +0.9% | 0.996–1.034 | 5.20 | 5.19 |
| S3 grid | 2.402 | 2.542 | -0.2% | 0.987–1.008 | 6.67 | 6.72 |
| S3 sparse | 3.502 | 3.455 | -1.1% | 0.979–0.996 | 10.44 | 10.16 |
| S3 positions 65537 | 4.457 | 4.430 | +0.3% | 0.982–1.014 | 13.28 | 13.22 |
| S3 width 15 | 3.749 | 3.765 | -0.6% | 0.985–1.016 | 10.99 | 11.06 |

### [Position counts and table threshold](sizes.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 1 | 20.643 | 20.401 | -2.1% | 0.956–1.001 | 57.96 | 58.03 |
| S2 positions 8 | 9.803 | 8.583 | -12.0% | 0.833–0.907 | 28.25 | 24.52 |
| S2 positions 257 | 2.736 | 2.335 | -12.4% | 0.809–0.938 | 6.50 | 5.84 |
| S2 positions 2047 | 2.921 | 2.428 | -16.5% | 0.806–0.879 | 8.05 | 6.71 |
| S2 positions 2048 | 2.887 | 2.259 | -23.1% | 0.730–0.817 | 7.91 | 5.80 |
| S2 positions 2055 | 2.385 | 1.976 | -15.2% | 0.758–0.922 | 5.85 | 4.90 |
| S2 positions 4096 | 3.359 | 2.740 | -13.1% | 0.763–0.997 | 8.01 | 5.97 |

### [Wide 2D inputs with 128× coordinate scale](spread.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 2048 | 3.205 | 2.811 | -7.2% | 0.873–0.999 | 7.21 | 6.62 |
| S2 positions 4096 | 2.891 | 2.552 | -9.2% | 0.848–0.951 | 7.85 | 7.04 |
| S2 positions 65537 | 2.572 | 2.409 | -2.8% | 0.864–1.044 | 6.49 | 6.34 |

### [General graphs A](graphs-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G2 grid | 6.543 | 6.598 | 0.0% | 0.995–1.011 | 19.39 | 19.37 |
| G2 positions 65537 | 7.072 | 6.840 | -1.3% | 0.942–1.003 | 20.05 | 20.12 |
| G3 grid | 13.406 | 13.348 | +0.9% | 0.992–1.029 | 38.64 | 38.98 |
| G3 positions 65537 | 13.990 | 13.413 | -3.2% | 0.954–0.987 | 40.74 | 39.41 |

### [General graphs B with dimensions reversed](graphs-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G3 grid | 13.271 | 13.208 | -1.2% | 0.979–1.008 | 38.63 | 38.72 |
| G3 positions 65537 | 13.291 | 13.377 | +0.1% | 0.997–1.007 | 39.18 | 39.44 |
| G2 grid | 6.671 | 6.627 | -1.1% | 0.982–1.010 | 19.20 | 19.08 |
| G2 positions 65537 | 6.665 | 6.781 | +1.1% | 0.998–1.023 | 19.67 | 19.65 |

### [Comparison against the earlier build](legacy.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 65537 | 2.717 | 2.106 | -22.2% | 0.719–0.832 | 5.66 | 4.59 |

### [Baseline recheck A](s2-recheck-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 65537 | 2.832 | 2.751 | -0.8% | 0.911–1.097 | 6.27 | 6.46 |

### [Baseline recheck B](s2-recheck-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 65537 | 1.933 | 1.933 | +0.3% | 0.988–1.017 | 5.32 | 5.33 |

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the ratio of the separate nearest-rank p95 times must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. A and B are the original fast automatic runs. C and D are two additional full sessions scheduled after the S2 p95 miss in A. They use the same executable, case order, CPU affinity and thresholds. All results are retained.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.429 | 1.049 | 2332.6 | 953.6 | 0.4148 | 0.4039–0.4208 | 0.6633 | 1.10 | within |
| P3 | 0.825 | 3.390 | 1211.5 | 295.0 | 0.2451 | 0.2396–0.2498 | 0.3844 | 1.10 | within |
| S2 | 1.134 | 1.288 | 882.2 | 776.6 | 0.8684 | 0.8593–0.8858 | 1.4235 | 1.10 | tail-over |
| S3 | 2.292 | 2.978 | 436.3 | 335.8 | 0.7707 | 0.7569–0.7872 | 0.8613 | 1.10 | within |
| F2 | 2.298 | 6.873 | 435.2 | 145.5 | 0.3412 | 0.3339–0.3557 | 0.3236 | 1.10 | within |
| F3 | 2.832 | 15.318 | 353.1 | 65.3 | 0.1972 | 0.1903–0.2079 | 0.2135 | 1.10 | within |
| R3 | 3.629 | 16.906 | 275.5 | 59.1 | 0.2168 | 0.2117–0.2263 | 0.3276 | 1.10 | within |
| T2 | 2.636 | 6.317 | 379.4 | 158.3 | 0.4294 | 0.4163–0.4399 | 0.4423 | 1.25 | within |
| H2 | 3.431 | 6.882 | 291.5 | 145.3 | 0.5023 | 0.4829–0.5134 | 0.5258 | 1.25 | within |
| C3 | 2.487 | 12.898 | 402.1 | 77.5 | 0.1940 | 0.1883–0.1990 | 0.2090 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.425 | 1.050 | 2355.0 | 951.9 | 0.4047 | 0.4006–0.4095 | 0.3292 | 1.10 | within |
| P3 | 1.015 | 4.535 | 985.0 | 220.5 | 0.2147 | 0.2114–0.2309 | 0.3361 | 1.10 | within |
| S2 | 1.415 | 1.735 | 706.5 | 576.2 | 0.8153 | 0.7907–0.8328 | 0.7225 | 1.10 | within |
| S3 | 2.872 | 3.896 | 348.2 | 256.7 | 0.7433 | 0.6812–0.7843 | 0.8017 | 1.10 | within |
| F2 | 3.097 | 8.976 | 322.9 | 111.4 | 0.3533 | 0.3427–0.3744 | 0.4756 | 1.10 | within |
| F3 | 3.998 | 20.486 | 250.1 | 48.8 | 0.2121 | 0.1991–0.2232 | 0.2228 | 1.10 | within |
| R3 | 5.180 | 26.015 | 193.1 | 38.4 | 0.2253 | 0.1933–0.2320 | 0.3181 | 1.10 | within |
| T2 | 4.050 | 18.263 | 246.9 | 54.8 | 0.2388 | 0.2298–0.2436 | 0.3570 | 1.25 | within |
| H2 | 3.632 | 7.414 | 275.3 | 134.9 | 0.4982 | 0.4805–0.5110 | 0.2916 | 1.25 | within |
| C3 | 3.926 | 21.329 | 254.7 | 46.9 | 0.2028 | 0.1752–0.2194 | 0.2649 | 1.10 | within |

### Confirmation C

[Pairs](fast-c/timings.csv) · [Report](fast-c/timing-report.json) · [Manifest](fast-c/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.727 | 2.220 | 1374.8 | 450.4 | 0.3130 | 0.2583–0.3657 | 0.2406 | 1.10 | within |
| P3 | 0.904 | 3.918 | 1106.7 | 255.2 | 0.2419 | 0.2266–0.2506 | 0.2502 | 1.10 | within |
| S2 | 1.410 | 1.491 | 709.4 | 670.8 | 0.9342 | 0.8555–1.0542 | 1.0878 | 1.10 | within |
| S3 | 2.510 | 3.617 | 398.5 | 276.5 | 0.7286 | 0.6794–0.7685 | 0.4666 | 1.10 | within |
| F2 | 2.316 | 6.757 | 431.8 | 148.0 | 0.3351 | 0.3224–0.3702 | 0.4109 | 1.10 | within |
| F3 | 2.570 | 12.602 | 389.0 | 79.4 | 0.1998 | 0.1979–0.2031 | 0.1902 | 1.10 | within |
| R3 | 3.617 | 16.617 | 276.5 | 60.2 | 0.2204 | 0.2163–0.2256 | 0.2232 | 1.10 | within |
| T2 | 3.071 | 15.421 | 325.6 | 64.8 | 0.1896 | 0.1817–0.2030 | 0.1809 | 1.25 | within |
| H2 | 3.618 | 6.992 | 276.4 | 143.0 | 0.5100 | 0.5068–0.5303 | 0.5241 | 1.25 | within |
| C3 | 2.557 | 13.682 | 391.0 | 73.1 | 0.1925 | 0.1867–0.1953 | 0.1906 | 1.10 | within |

### Confirmation D

[Pairs](fast-d/timings.csv) · [Report](fast-d/timing-report.json) · [Manifest](fast-d/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.420 | 1.038 | 2383.2 | 963.4 | 0.4083 | 0.4026–0.4121 | 0.7543 | 1.10 | within |
| P3 | 0.810 | 3.250 | 1234.3 | 307.7 | 0.2423 | 0.2395–0.2509 | 0.2262 | 1.10 | within |
| S2 | 1.100 | 1.247 | 908.9 | 801.7 | 0.8796 | 0.8743–0.8883 | 0.7973 | 1.10 | within |
| S3 | 2.189 | 2.991 | 456.9 | 334.3 | 0.7474 | 0.7298–0.7586 | 0.7471 | 1.10 | within |
| F2 | 2.049 | 6.088 | 488.1 | 164.3 | 0.3385 | 0.3361–0.3426 | 0.3192 | 1.10 | within |
| F3 | 2.525 | 14.030 | 396.0 | 71.3 | 0.1809 | 0.1771–0.1821 | 0.1955 | 1.10 | within |
| R3 | 3.478 | 16.988 | 287.5 | 58.9 | 0.2064 | 0.2040–0.2080 | 0.2066 | 1.10 | within |
| T2 | 2.527 | 6.009 | 395.7 | 166.4 | 0.4213 | 0.4149–0.4242 | 0.3927 | 1.25 | within |
| H2 | 3.097 | 6.173 | 322.9 | 162.0 | 0.4987 | 0.4965–0.5027 | 0.5103 | 1.25 | within |
| C3 | 2.462 | 12.676 | 406.1 | 78.9 | 0.1947 | 0.1912–0.1974 | 0.1912 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 5.737 | 16.699 | 174.3 | 59.9 | 0.3536 | 0.3146–0.3905 | 0.3736 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.641 | 23.282 | 150.6 | 43.0 | 0.2884 | 0.2522–0.3311 | 0.3700 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.763 | 1.596 | 1310.3 | 626.7 | 0.4805 | 0.4649–0.4899 | 0.3836 | 1.10 | within |
| P3 | 1.199 | 5.657 | 834.1 | 176.8 | 0.2501 | 0.2386–0.2552 | 0.2268 | 1.10 | within |
| S2 | 1.513 | 1.813 | 660.7 | 551.5 | 0.8248 | 0.8027–0.8373 | 0.7148 | 1.10 | within |
| S3 | 2.838 | 4.213 | 352.4 | 237.4 | 0.6727 | 0.6664–0.7018 | 1.0690 | 1.10 | within |
| F2 | 3.166 | 10.524 | 315.9 | 95.0 | 0.3025 | 0.2944–0.3067 | 0.2940 | 1.10 | within |
| F3 | 3.796 | 15.970 | 263.5 | 62.6 | 0.2314 | 0.2184–0.2402 | 0.4076 | 1.10 | within |
| R3 | 3.704 | 15.625 | 270.0 | 64.0 | 0.2372 | 0.2346–0.2423 | 0.2389 | 1.10 | within |
| T2 | 4.079 | 15.207 | 245.1 | 65.8 | 0.2674 | 0.2616–0.2731 | 0.2771 | 1.25 | within |
| H2 | 4.901 | 11.175 | 204.1 | 89.5 | 0.4434 | 0.4273–0.4518 | 0.4053 | 1.25 | within |
| C3 | 2.826 | 12.776 | 353.8 | 78.3 | 0.2212 | 0.2180–0.2246 | 0.1830 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | T2 +4.2% | F2 -8.6% | 24 | S2 3.42× |
| fast-b | C3 +14.2% | C3 +42.5% | 83 | R3 5.84× |
| fast-c | T2 -7.5% | P2 -12.2% | 56 | S3 4.15× |
| fast-d | S3 +2.2% | S3 -11.1% | 6 | P2 3.39× |
| b2-a | B2 -3.6% | B2 -4.5% | 13 | B2 1.84× |
| b2-b | B2 -9.8% | B2 +33.5% | 15 | B2 2.64× |
| strict | F2 -3.4% | P3 +7.3% | 66 | P2 6.30× |

## Reproduction

Use the [pinned compiler and FastNoise2 build](../../reference/README.md)
with the library and runner from `a16a544`. All paths below are relative
to that checkout. Use fresh output directories. On other hosts check
processor topology before selecting a core.

```powershell
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
$r = '.work/gradient-repeat'
New-Item -ItemType Directory $r
git clone --no-local . .work/sample-base
git -C .work/sample-base switch --detach cef3da3
git clone --no-local . .work/grad-base
git -C .work/grad-base switch --detach 3c7178e
New-Item -ItemType Directory -Force .work/grad-base/.work/pin/bin
Copy-Item $agni .work/grad-base/.work/pin/bin
& $agni build --locked --offline --release --manifest-path .work/sample-base/bench/candidate
& $agni build --locked --offline --release --manifest-path .work/grad-base/bench/candidate
& $agni build --locked --offline --release --manifest-path bench/candidate
python .work/grad-base/bench/compare_paths.py .work/sample-base $r/s2-recheck-a.json --cpu 6 --cases S2 --modes 'positions 65537'
python .work/grad-base/bench/compare_paths.py .work/sample-base $r/s2-recheck-b.json --cpu 6 --cases S2 --modes 'positions 65537'
python bench/compare_paths.py .work/grad-base $r/paths-a.json --cpu 6 --cases S3 S2
python bench/timing.py $r/fast-a --cpu 6
python bench/timing.py $r/b2-a --cpu 6 --cases B2
python bench/compare_paths.py .work/grad-base $r/paths-b.json --cpu 6 --cases S2 S3
python bench/timing.py $r/fast-b --cpu 6
python bench/timing.py $r/b2-b --cpu 6 --cases B2
python bench/timing.py $r/strict --cpu 6 --profile strict --backend avx2 --isa avx2
python bench/compare_paths.py .work/grad-base $r/sizes.json --cpu 6 --cases S2 --modes 'positions 1' 'positions 8' 'positions 257' 'positions 2047' 'positions 2048' 'positions 2055' 'positions 4096'
```

Apply the diagnostic patch only to the two separate wide-input clones.
Keep the contract executables unchanged.

```powershell
$patch = (Resolve-Path bench/results/gradients/spread.patch).Path
git clone --no-local . .work/wide-grad-base
git -C .work/wide-grad-base switch --detach 3c7178e
git clone --no-local . .work/wide-grad-new
git -C .work/wide-grad-new switch --detach a16a544
foreach ($clone in @('.work/wide-grad-base', '.work/wide-grad-new')) {
    git -C $clone apply $patch
    & $agni build --locked --offline --release --manifest-path "$clone/bench/candidate"
}
New-Item -ItemType Directory -Force .work/wide-grad-new/.work/pin/bin
Copy-Item $agni .work/wide-grad-new/.work/pin/bin
python .work/wide-grad-new/bench/compare_paths.py .work/wide-grad-base $r/spread.json --cpu 6 --cases S2 --modes 'positions 2048' 'positions 4096' 'positions 65537'
python bench/compare_paths.py .work/sample-base $r/legacy.json --cpu 6 --cases S2 --modes 'positions 65537'
python bench/timing.py $r/fast-c --cpu 6
python bench/timing.py $r/fast-d --cpu 6
python bench/compare_paths.py .work/grad-base $r/graphs-a.json --cpu 6 --cases G2 G3
python bench/compare_paths.py .work/grad-base $r/graphs-b.json --cpu 6 --cases G3 G2
python bench/order.py $r/order.json $r/fast-a $r/fast-b $r/fast-c $r/fast-d $r/b2-a $r/b2-b $r/strict
```

To reproduce a loop record, run `python probes/loop_cost.py BINARY START TAKEN...`
with the corresponding executable, start address and taken branch addresses
from its JSON file. Check the executable digest first. Locate the loop
again by disassembly if it differs.
