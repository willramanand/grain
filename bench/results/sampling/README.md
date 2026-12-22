# Simplex position and grid performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

This intermediate build identified a slowdown on sparse rows of 15
samples. See the [final build and measurements](../strips/README.md)
for the follow-up. The [archived checkout](https://github.com/willramanand/grain/tree/fd8cc2a)
contains the exact code, review and allocation evidence for this pass.

**All three target workloads used less time in both sessions.** Each
95% interval for the paired elapsed-time ratio was below 1.0. The
baseline is [Grain at `cef3da3`](../row-batches/README.md). The new
library is [`933e265`](https://github.com/willramanand/grain/tree/933e265).
The measurements use the same Agni 0.9.0 release compiler, benchmark
source and inputs.

| Workload | A time change | A ratio, 95% interval | B time change | B ratio, 95% interval |
|---|---:|---:|---:|---:|
| 3D simplex, 65,537 positions | −15.3% | 0.832–0.850 | −17.3% | 0.816–0.864 |
| Dense 3D simplex, 64³ | −10.0% | 0.889–0.920 | −10.9% | 0.845–0.909 |
| Sparse 2D simplex, 512² | −13.2% | 0.861–0.876 | −14.5% | 0.834–0.876 |

Each target also improved when split by which executable ran first.
Each cell below gives the median time reduction over 15 pairs.
Looking at the first, middle and last ten pairs separately, every
target also had a lower median time in all three parts of each session.
These are subdivisions of the same measurements.

| Workload | A new first | A old first | B new first | B old first |
|---|---:|---:|---:|---:|
| 3D positions | 15.3% | 15.3% | 16.6% | 18.0% |
| Dense 3D | 10.0% | 10.0% | 9.6% | 11.3% |
| Sparse 2D | 12.7% | 13.3% | 15.4% | 14.0% |

In both fast sessions all ten primary FastNoise2 cases met the
confidence and p95 limits. Both separate B2 stretch runs also passed.
These comparisons use uniform grids. FastNoise2 produces different
fields, so the comparison is for equivalent work.

[Grain comparisons](#grain-comparisons) · [FastNoise2 results](#per-case-measurements) · [Review](../../../docs/sampling-review.md) · [Reproduction](#reproduction)

## Investigating the positions regression

The [previous comparison](../row-batches/README.md) found 3D position
fills 2.5% slower in one session and near parity in the other. Before
changing Grain, I compared those same two release executables again,
using `72f7ca0` as the denominator and `cef3da3` as the numerator.

| Repeat | 3D positions | 95% ratio interval | Dense 3D | 95% ratio interval |
|---|---:|---:|---:|---:|
| [Positions first](positions-check-a.json) | +1.2% | 0.983–1.034 | −6.1% | 0.898–0.955 |
| [Grid first](positions-check-b.json) | +0.1% | 0.989–1.005 | −4.6% | 0.934–0.985 |

The repeats do not establish a stable regression. The earlier rank
change replaced floating-point comparisons with signed comparisons of
the fraction words. The previous grid traversal changes did not run on
position arrays. Neither the rank change nor any particular instruction
can be identified as the sole cause of that 2.5% observation.

In a separate [direct comparison with `72f7ca0`](positions-legacy.json),
the new 3D position fill used 16.7% less time for 65,537 points
(95% ratio interval 0.821–0.844).

## Loop analysis

**3D positions.** The [previous probe](https://github.com/willramanand/grain/blob/cef3da3/probes/evidence.json)
showed a call from `positions8` into `evaluate8`, then `block3` and
`evaluate3`. This kept per-group kernel selection and the choice of
packed or direct hashing in code that always needed direct hashes.
[Dispatch](../../../src/bulk.agni) now selects 3D simplex once after
validation. The [new full group](positions-after.json) has no calls.
It still has three floor operations and eleven packed integer
multiplications for lattice keys and four hashes. The input preflight
and scalar tail remain outside this loop. The signed rank calculation
is unchanged.

**Grids.** The old traversal multiplied x indices by step, added the
offset and multiplied by feature scale inside each row. The new
[columns helper](../../../src/simplex.agni) prepares these vectors once
per tile. On the 64³ grid this reduces full-group x preparations from
32,768 to eight. The packed 3D table still needs four permutations and
four variable shifts per group, plus rank selection, attenuation and
dot products. The new row loop has the same instruction count with
two fewer vector additions and two fewer multiplies. It reads the
prepared columns and still has stack traffic.

The sparse 512² grid uses steps 97 and 83. It reuses two 256-column
strips, reducing full-group x preparations from 32,768 to 64. The
direct hash path still computes three corner gradients per point.
Each group includes eight packed integer multiplies and six gradient
permutations. The new traversal trades bounded local storage for reuse.
See [scratch sizes](../../../docs/recipes.md) and [allocation evidence](../../../probes/evidence.json).

| Full group | Instructions | Model µops | Model cycles | YMM stack reads | YMM stack stores |
|---|---:|---:|---:|---:|---:|
| [Dense S3 before](../row-batches/s3-after.json) | 229 | 263 | 43.83 | 14 | 7 |
| [Dense S3 after](s3-after.json) | 229 | 261 | 43.50 | 13 | 8 |
| [Sparse S2 before](../row-batches/s2-after.json) | 146 | 159 | 32.50 | 6 | 1 |
| [Sparse S2 after](s2-after.json) | 138 | 148 | 32.00 | 5 | 3 |
| [3D positions after](positions-after.json) | 279 | 335 | 55.83 | 16 | 10 |

[Loop inspection](../../../probes/loop_cost.py) follows one full-group
path in each release executable. LLVM 23.1.1 models block throughput
for Raptor Lake. Stack counts cover YMM references through RSP,
including local arrays. They do not isolate spills. The previous
position loop called other procedures, so there is no comparable
single-block model for it. The paired runs measure elapsed time.

## Grain comparisons

The driver and both programs ran on logical CPU 6 of an Intel Core
i9-13900K under Windows 11 build 26300. The shared host had unlocked
clocks and no thermal telemetry. Each workload warmed both programs
for at least one second each. Each batch cycled seeds 0, 1337 and
−1729. The runner checked alignment, full-field hashes, extrema and
affinity. All 30 pairs alternate which program runs first. Session B
reverses the dimension order.

Times and process cycles are medians per output sample. The percentage
uses the median of paired after / before time ratios, so it can differ
from the ratio of the medians. Process cycles include command handling.
Intervals use 10,000 bootstrap draws per row without a correction for
multiple comparisons.

There was substantial variability outside the target rows. In B, dense
2D took more than 10 ns per sample on both builds and its interval
included parity. 2D positions took 7.9% less time in A and 2.0% more
in B. The B interval includes parity. Neither workload has a reliable
gain established by these sessions.

### [First session](paths-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 grid | 2.429 | 2.185 | -10.0% | 0.889–0.920 | 7.18 | 6.39 |
| S3 sparse | 2.936 | 2.657 | -8.9% | 0.903–0.917 | 8.68 | 7.88 |
| S3 positions 65537 | 3.705 | 3.116 | -15.3% | 0.832–0.850 | 10.98 | 9.22 |
| S3 width 15 | 3.112 | 2.861 | -8.3% | 0.905–0.925 | 9.11 | 8.40 |
| S2 grid | 1.208 | 1.085 | -11.1% | 0.885–0.899 | 3.59 | 3.19 |
| S2 sparse | 1.868 | 1.503 | -13.2% | 0.861–0.876 | 4.70 | 4.09 |
| S2 positions 65537 | 2.683 | 2.596 | -7.9% | 0.865–0.982 | 6.88 | 6.15 |
| S2 width 15 | 2.154 | 1.823 | -14.2% | 0.818–0.890 | 5.88 | 5.06 |

### [Second session with families reversed](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 grid | 12.618 | 10.484 | -20.8% | 0.664–1.025 | 4.73 | 4.10 |
| S2 sparse | 1.803 | 1.481 | -14.5% | 0.834–0.876 | 5.00 | 4.28 |
| S2 positions 65537 | 2.460 | 2.377 | +2.0% | 0.976–1.093 | 6.92 | 5.90 |
| S2 width 15 | 2.405 | 2.065 | -13.5% | 0.833–0.882 | 6.11 | 5.35 |
| S3 grid | 2.766 | 2.438 | -10.9% | 0.845–0.909 | 7.36 | 6.59 |
| S3 sparse | 3.886 | 3.308 | -8.9% | 0.835–0.926 | 10.23 | 9.48 |
| S3 positions 65537 | 3.957 | 3.260 | -17.3% | 0.816–0.864 | 11.55 | 9.46 |
| S3 width 15 | 3.255 | 2.994 | -8.0% | 0.902–0.952 | 9.44 | 8.66 |

### [Other 3D position counts](positions.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 positions 1 | 23.113 | 23.099 | +0.1% | 0.985–1.015 | 68.02 | 67.63 |
| S3 positions 8 | 8.059 | 7.237 | -10.8% | 0.837–0.960 | 22.86 | 20.87 |
| S3 positions 257 | 3.643 | 3.124 | -15.1% | 0.844–0.855 | 10.72 | 9.23 |
| S3 positions 4096 | 3.774 | 3.130 | -14.5% | 0.838–0.869 | 10.84 | 9.20 |

### [Sparse 2D width sweep](strips.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 sparse width 8 | 2.065 | 1.967 | -3.0% | 0.956–0.976 | 6.08 | 5.86 |
| S2 sparse width 15 | 2.194 | 2.225 | +2.4% | 1.012–1.042 | 6.31 | 6.36 |
| S2 sparse width 16 | 1.843 | 1.721 | -7.4% | 0.923–0.935 | 5.39 | 5.00 |
| S2 sparse width 255 | 1.561 | 1.342 | -13.9% | 0.857–0.862 | 4.64 | 4.00 |
| S2 sparse width 256 | 1.629 | 1.392 | -14.2% | 0.849–0.868 | 4.77 | 4.11 |
| S2 sparse width 257 | 1.664 | 1.387 | -16.4% | 0.829–0.841 | 4.97 | 4.14 |
| S2 sparse width 519 | 1.703 | 1.466 | -12.5% | 0.852–0.885 | 4.77 | 4.17 |

The sparse width sweep uses 35 rows. At width 15, this revision runs a
second traversal for the seven-point remainder. The 2.4% increase in
time is the exception in the sweep. At width eight, one vector covers
the whole row. At 16, two full vectors share the y broadcast.

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. Only the two fast automatic primary runs count toward the ten-case qualification.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.498 | 1.226 | 2007.0 | 815.9 | 0.4362 | 0.3970–0.5008 | 0.5450 | 1.10 | within |
| P3 | 1.151 | 5.240 | 868.8 | 190.8 | 0.2339 | 0.1970–0.2595 | 0.2713 | 1.10 | within |
| S2 | 1.466 | 1.720 | 681.9 | 581.4 | 0.8757 | 0.8133–0.9288 | 1.0369 | 1.10 | within |
| S3 | 2.779 | 4.319 | 359.9 | 231.6 | 0.6412 | 0.5611–0.6682 | 0.5446 | 1.10 | within |
| F2 | 2.124 | 6.677 | 470.8 | 149.8 | 0.3364 | 0.3072–0.3412 | 0.3235 | 1.10 | within |
| F3 | 2.625 | 13.028 | 380.9 | 76.8 | 0.2023 | 0.1981–0.2097 | 0.5068 | 1.10 | within |
| R3 | 3.637 | 16.409 | 274.9 | 60.9 | 0.2200 | 0.2157–0.2278 | 0.3517 | 1.10 | within |
| T2 | 2.673 | 6.556 | 374.1 | 152.5 | 0.4196 | 0.4061–0.4226 | 0.4616 | 1.25 | within |
| H2 | 3.242 | 6.563 | 308.5 | 152.4 | 0.4991 | 0.4876–0.5064 | 0.5037 | 1.25 | within |
| C3 | 2.725 | 15.121 | 367.0 | 66.1 | 0.1926 | 0.1846–0.2030 | 0.2110 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.441 | 1.072 | 2267.4 | 932.7 | 0.4091 | 0.3953–0.4254 | 0.3694 | 1.10 | within |
| P3 | 0.808 | 4.122 | 1237.0 | 242.6 | 0.1945 | 0.1928–0.1968 | 0.1786 | 1.10 | within |
| S2 | 1.079 | 1.245 | 926.5 | 803.0 | 0.8753 | 0.8556–0.8799 | 0.8503 | 1.10 | within |
| S3 | 2.138 | 2.777 | 467.7 | 360.1 | 0.7720 | 0.7661–0.7840 | 0.7628 | 1.10 | within |
| F2 | 2.033 | 6.097 | 492.0 | 164.0 | 0.3339 | 0.3285–0.3402 | 0.3328 | 1.10 | within |
| F3 | 2.492 | 12.781 | 401.3 | 78.2 | 0.1954 | 0.1924–0.2017 | 0.2246 | 1.10 | within |
| R3 | 3.598 | 16.378 | 278.0 | 61.1 | 0.2167 | 0.2110–0.2262 | 0.2390 | 1.10 | within |
| T2 | 2.552 | 6.126 | 391.9 | 163.2 | 0.4152 | 0.4098–0.4284 | 0.4758 | 1.25 | within |
| H2 | 3.181 | 9.433 | 314.4 | 106.0 | 0.3383 | 0.3353–0.3453 | 0.3836 | 1.25 | within |
| C3 | 2.620 | 14.876 | 381.7 | 67.2 | 0.1917 | 0.1839–0.2043 | 0.1737 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.574 | 25.710 | 152.1 | 38.9 | 0.2499 | 0.2384–0.2579 | 0.2605 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 5.745 | 24.545 | 174.1 | 40.7 | 0.2191 | 0.1997–0.2432 | 0.1698 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.462 | 1.767 | 2166.0 | 566.0 | 0.2685 | 0.2606–0.2827 | 0.2668 | 1.10 | within |
| P3 | 0.831 | 3.007 | 1203.6 | 332.5 | 0.2752 | 0.2675–0.2941 | 0.2034 | 1.10 | within |
| S2 | 1.139 | 1.404 | 877.7 | 712.3 | 0.8262 | 0.8107–0.8376 | 0.8350 | 1.10 | within |
| S3 | 2.259 | 3.494 | 442.7 | 286.2 | 0.6557 | 0.6314–0.6874 | 0.7160 | 1.10 | within |
| F2 | 2.210 | 7.356 | 452.4 | 135.9 | 0.2911 | 0.2811–0.3010 | 0.7401 | 1.10 | within |
| F3 | 2.497 | 11.375 | 400.4 | 87.9 | 0.2236 | 0.2200–0.2269 | 0.2464 | 1.10 | within |
| R3 | 3.395 | 13.814 | 294.6 | 72.4 | 0.2462 | 0.2425–0.2477 | 0.2426 | 1.10 | within |
| T2 | 2.591 | 7.241 | 386.0 | 138.1 | 0.3591 | 0.3508–0.3649 | 0.3583 | 1.25 | within |
| H2 | 3.162 | 7.154 | 316.3 | 139.8 | 0.4350 | 0.4312–0.4432 | 0.4286 | 1.25 | within |
| C3 | 2.593 | 12.181 | 385.6 | 82.1 | 0.2202 | 0.2122–0.2309 | 0.3026 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | P3 +9.2% | P2 +31.4% | 58 | F3 5.19× |
| fast-b | S2 -2.8% | C3 -10.5% | 18 | S2 2.01× |
| b2-a | B2 -0.6% | B2 +14.3% | 0 | B2 1.13× |
| b2-b | B2 -0.3% | B2 +3.5% | 12 | B2 2.69× |
| strict | F2 +6.3% | F2 +9.3% | 26 | P2 4.66× |

Host load varied during these sessions. The largest single observation
in fast A exceeded five times the median for its case. Read the
confidence and tail checks alongside the ratios. The broad differences
in time across sessions are a reason to avoid extrapolating absolute
throughput.

## Reproduction

Use the [pinned build instructions](../../reference/README.md) and
the current checkout for the driver. The library and benchmark source
must match `933e265`. Use the same runner across all three revisions.
The driver accepts `sparse width N` to combine the two existing runner
options. This selects a sparse grid with N columns and 35 rows.
FastNoise2 uses the standard contract shapes.

```powershell
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
git clone --no-local . .work/sample-base
git -C .work/sample-base switch --detach cef3da3
& $agni build --locked --offline --release --manifest-path .work/sample-base/bench/candidate
git clone --no-local . .work/hot-base
git -C .work/hot-base switch --detach 72f7ca0
& $agni build --locked --offline --release --manifest-path .work/hot-base/bench/candidate
& $agni build --locked --offline --release --manifest-path bench/candidate
$r = '.work/sampling-repeat'
New-Item -ItemType Directory $r
Push-Location .work/sample-base
New-Item -ItemType Directory .work/pin -Force
Copy-Item ../pin/bin .work/pin/bin -Recurse
python bench/compare_paths.py ../hot-base ../sampling-repeat/positions-check-a.json --cpu 6 --cases S3 --modes 'positions 65537' grid
python bench/compare_paths.py ../hot-base ../sampling-repeat/positions-check-b.json --cpu 6 --cases S3 --modes grid 'positions 65537'
Pop-Location
python bench/compare_paths.py .work/sample-base $r/paths-a.json --cpu 6 --cases S3 S2
python bench/timing.py $r/fast-a --cpu 6
python bench/timing.py $r/b2-a --cpu 6 --cases B2
python bench/compare_paths.py .work/sample-base $r/paths-b.json --cpu 6 --cases S2 S3
python bench/timing.py $r/fast-b --cpu 6
python bench/timing.py $r/b2-b --cpu 6 --cases B2
python bench/timing.py $r/strict --cpu 6 --profile strict --backend avx2 --isa avx2
python bench/compare_paths.py .work/sample-base $r/positions.json --cpu 6 --cases S3 --modes 'positions 1' 'positions 8' 'positions 257' 'positions 4096'
python bench/compare_paths.py .work/sample-base $r/strips.json --cpu 6 --cases S2 --modes 'sparse width 8' 'sparse width 15' 'sparse width 16' 'sparse width 255' 'sparse width 256' 'sparse width 257' 'sparse width 519'
python bench/compare_paths.py .work/hot-base $r/positions-legacy.json --cpu 6 --cases S3 --modes 'positions 65537'
python bench/order.py $r/order.json $r/fast-a $r/fast-b $r/b2-a $r/b2-b $r/strict
```

For loop analysis use `python probes/loop_cost.py BINARY START TAKEN...`
with the virtual addresses from the corresponding JSON record. Each
taken address identifies a conditional branch instruction, including
the jump back to the loop header. Unconditional jumps follow their
targets. If the executable digest differs, inspect the disassembly
again to identify the appropriate branch path before running the model.
