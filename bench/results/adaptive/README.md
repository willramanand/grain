# Simplex grid and position results

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**Both fast sessions passed all ten primary FastNoise2 timing gates.**
The two separate B2 runs met the stretch limits. The single strict
AVX2 diagnostic also passed all ten timing limits. Each comparison uses
equivalent work with different noise fields. The [review](../../../docs/adaptive-review.md)
covers correctness and the [quality run](quality.json) and [replay](replay.json)
cover all eleven workloads.

## Results against the previous Grain build

| Workload | A time change | B time change | Both 95% intervals below parity |
|---|---:|---:|---|
| 2D simplex, 65,537 positions | −7.1% | −5.3% | Yes |
| 2D simplex, two-unit grid | −19.2% | −16.9% | Yes |
| 3D simplex, two-unit grid | −15.7% | −14.3% | Yes |
| 2D simplex, four-unit grid | −9.9% | −4.2% | No |
| 3D simplex, four-unit grid | −9.1% | −9.9% | Yes |
| 2D simplex, unit grid | +0.1% | +0.3% | No |
| 3D simplex, unit grid | −0.1% | +0.8% | No |
| 2D simplex, sparse grid | +0.7% | −0.4% | No |
| 3D simplex, sparse grid | +0.8% | +0.1% | No |

The unit-spaced and sparse grid intervals all included parity.
The two- and four-unit grids are supplementary sampling regimes.
The two-unit cases now use 32-wide tiles and the four-unit cases
use 16-wide tiles. The [previous implementation](../gradients/README.md)
used a 64-wide tile at both spacings and often exceeded the table
capacity. The original benchmarks and the official score remain
separate from these experiments.

In one separate scattered-input run, 2D positions took 6.8%, 7.4%
and 7.4% less time at 2,048, 4,096 and 65,537 points. All three
intervals excluded parity. The wider inputs cannot use the packed
table. They still benefit from combining validation with bounds collection.

The G3 graph grid took 0.3% more time in A and 7.1% more in B.
Only B's interval excluded parity. That result prompted two additional
grid checks in opposite case orders, C and D. The changes
in G3 were -0.4% in C and -1.8% in D. G2 changed by
-3.0% and +1.1% respectively. Neither graph showed a consistent
change across all four sessions.
The [current probe](../../../probes/evidence.json) and
[previous probe](https://github.com/willramanand/grain/blob/83746bc/probes/evidence.json)
record identical instruction statistics for both specializations of
the AVX2 graph executor, octave loop, grid and position procedures.
The schedule source did not change. This does not rule out changes
in timing from code placement, scheduling or clock variation.

## Interpreting the p95 result

The [earlier run](../gradients/fast-a/timing-report.json) missed the
1.35 dense 2D simplex tail limit. This build's ratios of p95 times
were 0.504 and 0.813. Grain's medians were 1.113 and 1.136 ns per
sample. FastNoise2's were 2.583 and 1.280 ns. The reference took
substantially longer in the first session. The unit-grid comparisons
between Grain builds do not establish a speedup or explain the
earlier tail spike. Qualification applies to these two sessions on
this machine.

[Grain pairs](#grain-comparisons) · [FastNoise2 tables](#per-case-measurements) · [Variation](#timing-stability) · [Code generation](#loop-analysis) · [Reproduction](#reproduction)

## Grain comparisons

The [driver](../../compare_paths.py) ran [83746bc](https://github.com/willramanand/grain/tree/83746bc)
and [0cf7e25](https://github.com/willramanand/grain/tree/0cf7e25) in
alternating order. The host was a Core i9-13900K running Windows 11.
Each release build used Agni 0.9.0 with one worker on logical CPU 6
and selected AVX2. The output buffers were 64-byte aligned. Each
preflight compared full-buffer hashes and ranges for seeds 0, 1337
and −1729. Both runners warmed for at least a second per case.

Negative changes mean less time. Time changes use the median of 30
paired after / before ratios. The standalone nanoseconds and process
cycles are separate medians per sample. Process cycles include command
handling outside the timed region. The 95% intervals use 10,000 bootstrap
draws per case without adjustment for multiple comparisons. One is parity.
Clock frequencies were unlocked on a shared host without thermal telemetry.

The original dense grids sample at unit spacing. Sparse inputs use
steps 97, 83 and, in 3D, 71. G2 and G3 combine three-octave fBm with
transformed simplex detail, clamp and remap. The 15-wide cases have 35
rows and, in 3D, 11 planes. B reverses the order of the four case IDs.

Three separate diagnostics use identical input changes in both runners.
The [step 2](step2.patch) and [step 4](step4.patch) patches change only
the spacing in the sparse driver mode. The [wide input](wide.patch)
patch multiplies both position axes by 128 to force direct hashing.
The raw grid records therefore retain the driver's sparse label.
These diagnostics do not enter FastNoise2 scores.

### [Original inputs A](paths-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 grid | 1.134 | 1.121 | +0.1% | 0.977–1.006 | 3.37 | 3.35 |
| S2 sparse | 1.432 | 1.448 | +0.7% | 0.985–1.019 | 4.25 | 4.31 |
| S2 positions 65537 | 1.560 | 1.456 | -7.1% | 0.925–0.938 | 4.57 | 4.25 |
| S2 width 15 | 1.771 | 1.738 | -1.3% | 0.975–1.003 | 5.20 | 5.16 |
| S3 grid | 2.189 | 2.193 | -0.1% | 0.992–1.004 | 6.53 | 6.56 |
| S3 sparse | 2.808 | 2.820 | +0.8% | 0.997–1.013 | 8.11 | 8.15 |
| S3 positions 65537 | 3.140 | 3.140 | 0.0% | 0.994–1.008 | 9.38 | 9.37 |
| S3 width 15 | 3.102 | 3.083 | +0.2% | 0.997–1.019 | 9.28 | 9.17 |
| G2 grid | 7.048 | 7.085 | +2.3% | 0.993–1.046 | 21.00 | 20.86 |
| G2 positions 65537 | 7.070 | 6.998 | +0.6% | 0.990–1.012 | 20.89 | 20.89 |
| G3 grid | 13.522 | 13.691 | +0.3% | 0.988–1.022 | 40.14 | 40.86 |
| G3 positions 65537 | 14.281 | 13.987 | -2.1% | 0.954–1.002 | 42.39 | 41.70 |

### [Original inputs B in reverse workload order](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G3 grid | 17.915 | 19.167 | +7.1% | 1.033–1.106 | 53.56 | 57.11 |
| G3 positions 65537 | 18.119 | 17.972 | -0.3% | 0.976–1.014 | 53.76 | 53.25 |
| G2 grid | 9.685 | 9.850 | +1.4% | 1.000–1.025 | 28.82 | 29.43 |
| G2 positions 65537 | 9.943 | 10.020 | -0.4% | 0.983–1.010 | 29.72 | 29.80 |
| S3 grid | 2.730 | 2.768 | +0.8% | 0.985–1.023 | 8.14 | 8.27 |
| S3 sparse | 3.286 | 3.327 | +0.1% | 0.986–1.026 | 9.82 | 9.90 |
| S3 positions 65537 | 4.265 | 4.296 | +0.4% | 0.976–1.041 | 12.53 | 12.67 |
| S3 width 15 | 3.540 | 3.502 | -0.3% | 0.991–1.018 | 10.42 | 10.35 |
| S2 grid | 1.358 | 1.377 | +0.3% | 0.952–1.034 | 3.82 | 3.93 |
| S2 sparse | 1.779 | 1.723 | -0.4% | 0.961–1.021 | 5.04 | 4.85 |
| S2 positions 65537 | 2.024 | 1.912 | -5.3% | 0.905–0.966 | 6.03 | 5.67 |
| S2 width 15 | 2.477 | 2.362 | -4.5% | 0.947–0.962 | 7.38 | 7.05 |

### [Two-unit grids A](step2-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 step 2 | 1.515 | 1.251 | -19.2% | 0.799–0.830 | 4.51 | 3.60 |
| S3 step 2 | 2.840 | 2.397 | -15.7% | 0.833–0.866 | 8.49 | 7.14 |

### [Two-unit grids B](step2-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 step 2 | 3.323 | 2.815 | -14.3% | 0.842–0.865 | 9.66 | 8.37 |
| S2 step 2 | 1.870 | 1.537 | -16.9% | 0.820–0.844 | 5.58 | 4.58 |

### [Four-unit grids A](step4-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 step 4 | 1.498 | 1.368 | -9.9% | 0.891–0.943 | 4.47 | 4.00 |
| S3 step 4 | 2.712 | 2.468 | -9.1% | 0.904–0.912 | 8.12 | 7.36 |

### [Four-unit grids B](step4-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 step 4 | 3.172 | 2.873 | -9.9% | 0.892–0.911 | 9.36 | 8.56 |
| S2 step 4 | 2.026 | 1.890 | -4.2% | 0.879–1.066 | 5.55 | 5.22 |

### [Scattered 2D positions](wide.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 positions 2048 | 2.368 | 2.200 | -6.8% | 0.921–0.953 | 7.04 | 6.55 |
| S2 positions 4096 | 2.508 | 2.310 | -7.4% | 0.912–0.940 | 7.44 | 6.87 |
| S2 positions 65537 | 2.526 | 2.344 | -7.4% | 0.916–0.943 | 7.55 | 7.01 |

### [Graph grid recheck C](graphs-c.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G2 grid | 9.965 | 9.670 | -3.0% | 0.954–0.980 | 29.80 | 28.75 |
| G3 grid | 18.395 | 18.493 | -0.4% | 0.987–1.003 | 54.88 | 54.81 |

### [Graph grid recheck D](graphs-d.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G3 grid | 18.141 | 17.849 | -1.8% | 0.961–0.999 | 54.13 | 53.01 |
| G2 grid | 9.954 | 10.053 | +1.1% | 1.002–1.031 | 29.57 | 29.59 |

## Loop analysis

The [LLVM model](../../../probes/loop_cost.py) follows one complete
iteration of each selected AVX2 path. LLVM 23.1.1 modeled Raptor Lake.
Each pair of entries is before → after. Stack accesses count static
RSP-relative YMM reads and stores. They cannot identify how often a
path executes or how much time is spent spilling registers.

| Path | Instructions | Model µops | Model cycles | Stack accesses |
|---|---:|---:|---:|---:|
| [Dense 2D](dense2.json) · [before](../gradients/dense2-after.json) | 119 → 119 | 121 → 121 | 20.17 → 20.17 | 6 → 6 |
| [Sparse 2D](sparse2.json) · [before](../gradients/sparse2.json) | 134 → 134 | 145 → 145 | 32 → 32 | 7 → 7 |
| [Dense 3D](s3.json) · [before](../gradients/s3.json) | 225 → 227 | 251 → 254 | 41.83 → 42.33 | 13 → 15 |
| [Direct 3D grid](sparse3.json) · [before](sparse3-before.json) | 267 → 266 | 307 → 310 | 53 → 53 | 20 → 21 |
| [Compact 2D positions](compact.json) · [before](../gradients/compact.json) | 134 → 138 | 141 → 146 | 24.5 → 24.5 | 6 → 8 |
| [Direct 2D positions](direct.json) · [before](../gradients/direct.json) | 153 → 153 | 164 → 166 | 33 → 33 | 4 → 4 |
| [3D positions](positions3.json) · [before](../gradients/positions3.json) | 279 → 279 | 331 → 331 | 55.17 → 55.17 | 21 → 21 |

The position improvement comes from eliminating a complete bounds
scan outside these loops. On intermediate grids smaller tiles let
more groups use the packed path. Widely spaced coordinates still
require direct hashing. The 3D loop still evaluates four corners.
Several static counts rose, including dense 3D stack references.

In exploratory trials a lookup for the second 3D gradient sign saved
time in the dense case but added 6–10% to sparse 3D time in repeated
trials. Separating the sparse traversal did not remove the slowdown.
Moving both simplex kernels into a separate graph instruction handler
also cost time on 2D graphs. These unscored trials informed the
implementation choice. The measured build retains the original sign
calculation and graph schedule.

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the ratio of the separate nearest-rank p95 times must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. A and B are the two fast automatic runs. Both use the same executable, case order, CPU affinity and thresholds. All results are retained.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.457 | 1.147 | 2187.6 | 872.2 | 0.4323 | 0.4171–0.4640 | 0.5039 | 1.10 | within |
| P3 | 0.831 | 3.723 | 1204.0 | 268.6 | 0.2317 | 0.2241–0.2350 | 0.2564 | 1.10 | within |
| S2 | 1.113 | 2.583 | 898.6 | 387.1 | 0.4332 | 0.4262–0.4414 | 0.5041 | 1.10 | within |
| S3 | 2.269 | 3.134 | 440.8 | 319.1 | 0.7197 | 0.7086–0.7392 | 0.6316 | 1.10 | within |
| F2 | 2.018 | 6.026 | 495.5 | 165.9 | 0.3352 | 0.3315–0.3393 | 0.2853 | 1.10 | within |
| F3 | 2.580 | 13.026 | 387.6 | 76.8 | 0.1989 | 0.1971–0.2022 | 0.1787 | 1.10 | within |
| R3 | 3.529 | 16.105 | 283.4 | 62.1 | 0.2199 | 0.2179–0.2214 | 0.2296 | 1.10 | within |
| T2 | 2.608 | 6.376 | 383.5 | 156.8 | 0.4078 | 0.4044–0.4107 | 0.4093 | 1.25 | within |
| H2 | 3.289 | 6.707 | 304.0 | 149.1 | 0.4895 | 0.4849–0.4942 | 0.5123 | 1.25 | within |
| C3 | 2.533 | 12.895 | 394.8 | 77.6 | 0.1952 | 0.1940–0.1981 | 0.2048 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.572 | 1.117 | 1747.2 | 895.6 | 0.4652 | 0.4170–0.5089 | 0.5202 | 1.10 | within |
| P3 | 0.832 | 3.369 | 1202.6 | 296.8 | 0.2479 | 0.2422–0.2574 | 0.2669 | 1.10 | within |
| S2 | 1.136 | 1.280 | 880.6 | 781.3 | 0.8742 | 0.8478–0.8846 | 0.8132 | 1.10 | within |
| S3 | 2.266 | 2.964 | 441.2 | 337.4 | 0.7708 | 0.7593–0.7814 | 0.7413 | 1.10 | within |
| F2 | 2.197 | 6.370 | 455.1 | 157.0 | 0.3473 | 0.3344–0.3606 | 0.3713 | 1.10 | within |
| F3 | 2.632 | 13.959 | 379.9 | 71.6 | 0.1930 | 0.1867–0.1963 | 0.2127 | 1.10 | within |
| R3 | 3.931 | 17.485 | 254.4 | 57.2 | 0.2335 | 0.2279–0.2364 | 0.2353 | 1.10 | within |
| T2 | 3.433 | 11.456 | 291.3 | 87.3 | 0.2978 | 0.2795–0.3078 | 0.3205 | 1.25 | within |
| H2 | 4.324 | 9.290 | 231.2 | 107.6 | 0.5022 | 0.4946–0.5145 | 0.5410 | 1.25 | within |
| C3 | 3.682 | 17.182 | 271.6 | 58.2 | 0.2105 | 0.2024–0.2180 | 0.2226 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 4.525 | 12.398 | 221.0 | 80.7 | 0.3658 | 0.3592–0.3704 | 0.3621 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.349 | 18.828 | 157.5 | 53.1 | 0.3333 | 0.3275–0.3422 | 0.3052 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.627 | 1.429 | 1595.0 | 699.8 | 0.4058 | 0.3608–0.4898 | 0.3586 | 1.10 | within |
| P3 | 0.913 | 3.608 | 1095.7 | 277.2 | 0.2616 | 0.2566–0.2681 | 0.1991 | 1.10 | within |
| S2 | 1.336 | 1.556 | 748.4 | 642.6 | 0.8242 | 0.8152–0.8494 | 0.8510 | 1.10 | within |
| S3 | 2.342 | 3.235 | 427.0 | 309.2 | 0.7200 | 0.6983–0.7360 | 0.6206 | 1.10 | within |
| F2 | 2.872 | 9.457 | 348.1 | 105.7 | 0.2995 | 0.2947–0.3024 | 0.3006 | 1.10 | within |
| F3 | 3.805 | 16.819 | 262.8 | 59.5 | 0.2290 | 0.2243–0.2321 | 0.2337 | 1.10 | within |
| R3 | 4.926 | 20.742 | 203.0 | 48.2 | 0.2393 | 0.2333–0.2466 | 0.2441 | 1.10 | within |
| T2 | 3.840 | 10.577 | 260.4 | 94.5 | 0.3663 | 0.3611–0.3707 | 0.3825 | 1.25 | within |
| H2 | 4.894 | 10.978 | 204.3 | 91.1 | 0.4479 | 0.4445–0.4519 | 0.4477 | 1.25 | within |
| C3 | 3.653 | 16.579 | 273.7 | 60.3 | 0.2258 | 0.2175–0.2294 | 0.2261 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | P2 -2.7% | P2 +8.0% | 10 | S3 1.92× |
| fast-b | F3 +2.6% | P2 +14.0% | 4 | S2 1.40× |
| b2-a | B2 -0.2% | B2 -1.5% | 0 | B2 1.50× |
| b2-b | B2 -2.4% | B2 +5.9% | 1 | B2 1.73× |
| strict | P2 +18.3% | P2 -33.5% | 17 | P2 3.00× |

## Reproduction

Use the [pinned setup](../../reference/README.md) in the checkout
containing this report. The library and candidate sources in that
checkout match `0cf7e25`.
The diagnostic clones below keep the contract binaries untouched.
Use a fresh output directory and verify core topology on another host.

```powershell
$patches = (Resolve-Path bench/results/adaptive).Path
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
$r = '.work/adaptive-repeat'
New-Item -ItemType Directory $r
git clone --no-local . .work/finish-base
git -C .work/finish-base switch --detach 83746bc
& $agni build --locked --offline --release --manifest-path .work/finish-base/bench/candidate
& $agni build --locked --offline --release --manifest-path bench/candidate
foreach ($tag in 'step2','step4','wide') {
    foreach ($stage in 'old','new') {
        $dir = ".work/finish-$tag-$stage"
        git clone --no-local . $dir
        $rev = if ($stage -eq 'old') { '83746bc' } else { '0cf7e25' }
        git -C $dir switch --detach $rev
        git -C $dir apply "$patches/$tag.patch"
        & $agni build --locked --offline --release --manifest-path "$dir/bench/candidate"
        New-Item -ItemType Directory -Force "$dir/.work/pin/bin"
        Copy-Item $agni "$dir/.work/pin/bin"
    }
}
python bench/timing.py $r/fast-a --cpu 6
python bench/compare_paths.py .work/finish-base $r/paths-a.json --cpu 6 --cases S2 S3 G2 G3
python bench/timing.py $r/b2-a --cpu 6 --cases B2
python .work/finish-step2-new/bench/compare_paths.py .work/finish-step2-old $r/step2-a.json --cpu 6 --cases S2 S3 --modes sparse
python .work/finish-step4-new/bench/compare_paths.py .work/finish-step4-old $r/step4-a.json --cpu 6 --cases S2 S3 --modes sparse
python bench/timing.py $r/fast-b --cpu 6
python bench/compare_paths.py .work/finish-base $r/paths-b.json --cpu 6 --cases G3 G2 S3 S2
python bench/timing.py $r/b2-b --cpu 6 --cases B2
python .work/finish-step4-new/bench/compare_paths.py .work/finish-step4-old $r/step4-b.json --cpu 6 --cases S3 S2 --modes sparse
python .work/finish-step2-new/bench/compare_paths.py .work/finish-step2-old $r/step2-b.json --cpu 6 --cases S3 S2 --modes sparse
python .work/finish-wide-new/bench/compare_paths.py .work/finish-wide-old $r/wide.json --cpu 6 --cases S2 --modes 'positions 2048' 'positions 4096' 'positions 65537'
python bench/timing.py $r/strict --cpu 6 --profile strict --backend avx2 --isa avx2
python bench/compare_paths.py .work/finish-base $r/graphs-c.json --cpu 6 --cases G2 G3 --modes grid
python bench/compare_paths.py .work/finish-base $r/graphs-d.json --cpu 6 --cases G3 G2 --modes grid
python bench/order.py $r/order.json $r/fast-a $r/fast-b $r/b2-a $r/b2-b $r/strict
```

For each loop run `python probes/loop_cost.py BINARY START TAKEN...`
using the addresses in its JSON record and the corresponding executable.
Check its digest before reusing addresses. Locate the loop by disassembly
again if the executable differs.
