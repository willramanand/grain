# Simplex sampling results

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**Each target took less time in both sessions.** All six paired
95% intervals for elapsed time were below parity. Each median also
improved when pairs were separated by which build ran first.

| Workload | A time change | A ratio, 95% interval | B time change | B ratio, 95% interval |
|---|---:|---:|---:|---:|
| 3D simplex, 65,537 positions | -19.2% | 0.767–0.845 | -23.1% | 0.752–0.778 |
| Dense 3D simplex, 64³ | -8.8% | 0.894–0.928 | -9.1% | 0.897–0.917 |
| Sparse 2D simplex, 512² | -11.7% | 0.861–0.896 | -13.3% | 0.861–0.875 |

| Workload | A new first | A old first | B new first | B old first |
|---|---:|---:|---:|---:|
| 3D simplex, 65,537 positions | -22.6% | -17.3% | -23.1% | -23.0% |
| Dense 3D simplex, 64³ | -7.7% | -8.9% | -9.1% | -8.8% |
| Sparse 2D simplex, 512² | -13.0% | -11.6% | -13.5% | -12.8% |

The second table partitions the same 30 pairs into two groups of 15.
Both tables use the [previously pushed build](../row-batches/README.md)
at `cef3da3` as baseline. The new build is
[`bb0bdb3`](https://github.com/willramanand/grain/tree/bb0bdb3). The
[intermediate build](../sampling/README.md) has its own measurements.

[Grain comparisons](#grain-comparisons) · [FastNoise2 results](#per-case-measurements) · [Review](../../../docs/sampling-review.md) · [Reproduction](#reproduction)

## Investigation

The earlier 3D position result was near parity in one session and
2.5% slower in the other. [Two repeats of those exact binaries](../sampling/README.md#investigating-the-positions-regression)
had median increases of 1.2% and 0.1%, both with intervals spanning
parity. The earlier signed rank change is a possible contributor.
The timings do not establish a single cause for that small difference.

The final build also took 25.4% less time than [the build before that change](positions-legacy.json)
at `72f7ca0` for 65,537 3D positions, with a 95% ratio interval of
0.744–0.756. This is a direct comparison against the older executable.

The [first sparse implementation](../sampling/strips.json) took
2.4% longer than `cef3da3` on a 15×35 grid. It went through the rows
once for the full vector, then again for the last seven values.
The [revised loop](../../../src/simplex.agni) shares the row traversal
and y broadcast when a row contains one full group and a partial group.
The revised loop took 12.1% less time than `cef3da3`, with a 95% ratio
interval of 0.869–0.888. Both comparisons used 30 pairs. All seven
sparse widths in the final sweep improved. Each width was tested
separately on 35 rows.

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
| [Sparse S2 after](s2-after.json) | 134 | 145 | 32.00 | 5 | 2 |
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

The [correctness review](../../../docs/sampling-review.md) covers
validation, local storage, retained benchmark work and test coverage.
The 3D rank-boundary discontinuity described in the
[numerics contract](../../../docs/numerics-v1.md) remains.

A separate check on 65,537 **2D positions** took 0.6% more time
in A and 1.5% more in B. Only the B interval excluded parity.
This is a possible small regression. These fills still use the
general eight-lane position loop and do not use the new grid strips.
The measurements do not establish the cause.

### [First session](paths-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 grid | 3.056 | 2.787 | -8.8% | 0.894–0.928 | 9.07 | 8.30 |
| S3 sparse | 3.724 | 3.403 | -6.8% | 0.916–0.950 | 10.91 | 9.67 |
| S3 positions 65537 | 4.324 | 3.437 | -19.2% | 0.767–0.845 | 11.79 | 9.99 |
| S3 width 15 | 3.072 | 2.840 | -8.1% | 0.915–0.924 | 9.09 | 8.43 |
| S2 grid | 1.712 | 1.491 | -13.7% | 0.846–0.871 | 5.05 | 4.40 |
| S2 sparse | 2.041 | 1.790 | -11.7% | 0.861–0.896 | 6.01 | 5.32 |
| S2 positions 65537 | 2.866 | 2.882 | +0.6% | 0.997–1.018 | 8.57 | 8.59 |
| S2 width 15 | 2.738 | 2.398 | -11.9% | 0.864–0.890 | 8.17 | 7.14 |

### [Second session with families reversed](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 grid | 1.751 | 1.498 | -14.2% | 0.847–0.867 | 5.23 | 4.46 |
| S2 sparse | 2.126 | 1.850 | -13.3% | 0.861–0.875 | 6.27 | 5.52 |
| S2 positions 65537 | 2.850 | 2.892 | +1.5% | 1.008–1.032 | 8.52 | 8.63 |
| S2 width 15 | 2.768 | 2.466 | -11.9% | 0.875–0.895 | 8.26 | 7.37 |
| S3 grid | 3.119 | 2.828 | -9.1% | 0.897–0.917 | 9.26 | 8.42 |
| S3 sparse | 3.809 | 3.471 | -8.6% | 0.895–0.927 | 11.07 | 10.17 |
| S3 positions 65537 | 5.821 | 4.468 | -23.1% | 0.752–0.778 | 17.38 | 13.19 |
| S3 width 15 | 4.142 | 3.824 | -7.1% | 0.914–0.938 | 12.21 | 11.34 |

### [Other 3D position counts](positions.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 positions 1 | 38.660 | 39.417 | +1.6% | 0.999–1.026 | 113.66 | 114.15 |
| S3 positions 8 | 11.748 | 10.404 | -12.1% | 0.876–0.892 | 35.04 | 30.84 |
| S3 positions 257 | 6.128 | 4.436 | -27.3% | 0.716–0.738 | 18.16 | 13.24 |
| S3 positions 4096 | 5.678 | 4.170 | -26.6% | 0.721–0.740 | 16.97 | 12.33 |

### [Sparse 2D width sweep](strips.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S2 sparse width 8 | 2.724 | 2.646 | -3.2% | 0.956–0.984 | 8.13 | 7.91 |
| S2 sparse width 15 | 2.838 | 2.464 | -12.1% | 0.869–0.888 | 8.44 | 7.36 |
| S2 sparse width 16 | 2.415 | 2.388 | -1.2% | 0.979–0.997 | 7.20 | 7.07 |
| S2 sparse width 255 | 2.105 | 1.893 | -10.6% | 0.884–0.909 | 6.26 | 5.63 |
| S2 sparse width 256 | 2.149 | 1.841 | -14.7% | 0.845–0.865 | 6.39 | 5.46 |
| S2 sparse width 257 | 2.165 | 1.906 | -12.5% | 0.863–0.880 | 6.43 | 5.68 |
| S2 sparse width 519 | 2.053 | 1.845 | -10.2% | 0.890–0.907 | 6.09 | 5.43 |

## FastNoise2 comparison

Both automatic sessions met all ten primary limits. B2 passed both
separate stretch runs. The comparison covers equivalent work on
uniform grids. Grain and FastNoise2 generate different fields.
The sparse and position measurements above compare two Grain builds.

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. Only the two fast automatic primary runs count toward the ten-case qualification.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.756 | 1.492 | 1323.6 | 670.4 | 0.5068 | 0.5012–0.5112 | 0.5214 | 1.10 | within |
| P3 | 1.108 | 4.194 | 902.5 | 238.4 | 0.2559 | 0.2484–0.2620 | 0.2832 | 1.10 | within |
| S2 | 1.144 | 1.296 | 874.1 | 771.7 | 0.8838 | 0.8566–0.8944 | 0.9247 | 1.10 | within |
| S3 | 2.141 | 2.776 | 467.0 | 360.2 | 0.7705 | 0.7477–0.7739 | 0.7299 | 1.10 | within |
| F2 | 3.054 | 12.367 | 327.5 | 80.9 | 0.2466 | 0.2390–0.2505 | 0.2400 | 1.10 | within |
| F3 | 3.032 | 14.503 | 329.9 | 69.0 | 0.2002 | 0.1912–0.2086 | 0.1931 | 1.10 | within |
| R3 | 5.119 | 22.206 | 195.3 | 45.0 | 0.2287 | 0.2270–0.2315 | 0.2408 | 1.10 | within |
| T2 | 3.785 | 9.090 | 264.2 | 110.0 | 0.4151 | 0.4076–0.4227 | 0.3448 | 1.25 | within |
| H2 | 4.855 | 9.598 | 206.0 | 104.2 | 0.5075 | 0.4985–0.5165 | 0.5105 | 1.25 | within |
| C3 | 3.785 | 18.125 | 264.2 | 55.2 | 0.2085 | 0.2039–0.2137 | 0.1919 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.752 | 1.503 | 1329.0 | 665.3 | 0.4986 | 0.4911–0.5075 | 0.4785 | 1.10 | within |
| P3 | 1.179 | 4.497 | 848.0 | 222.4 | 0.2608 | 0.2562–0.2643 | 0.2313 | 1.10 | within |
| S2 | 1.472 | 2.155 | 679.3 | 464.1 | 0.6854 | 0.6652–0.6951 | 0.6403 | 1.10 | within |
| S3 | 2.758 | 3.658 | 362.6 | 273.4 | 0.7515 | 0.7345–0.7777 | 0.7562 | 1.10 | within |
| F2 | 3.206 | 9.239 | 311.9 | 108.2 | 0.3464 | 0.3415–0.3491 | 0.3689 | 1.10 | within |
| F3 | 3.911 | 18.085 | 255.7 | 55.3 | 0.2150 | 0.2118–0.2180 | 0.1938 | 1.10 | within |
| R3 | 5.275 | 22.715 | 189.6 | 44.0 | 0.2314 | 0.2266–0.2368 | 0.2381 | 1.10 | within |
| T2 | 3.898 | 11.351 | 256.5 | 88.1 | 0.3408 | 0.3389–0.3444 | 0.3329 | 1.25 | within |
| H2 | 4.914 | 9.739 | 203.5 | 102.7 | 0.5059 | 0.5003–0.5121 | 0.5336 | 1.25 | within |
| C3 | 3.905 | 18.243 | 256.1 | 54.8 | 0.2128 | 0.2109–0.2164 | 0.2129 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.706 | 18.292 | 149.1 | 54.7 | 0.3670 | 0.3575–0.3748 | 0.3766 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.741 | 18.480 | 148.4 | 54.1 | 0.3636 | 0.3604–0.3732 | 0.3680 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.739 | 1.580 | 1354.0 | 632.9 | 0.4417 | 0.4140–0.4747 | 0.4664 | 1.10 | within |
| P3 | 1.187 | 4.361 | 842.2 | 229.3 | 0.2710 | 0.2679–0.2767 | 0.2445 | 1.10 | within |
| S2 | 1.637 | 1.888 | 611.0 | 529.8 | 0.8687 | 0.8189–0.9115 | 1.0850 | 1.10 | within |
| S3 | 2.456 | 3.997 | 407.2 | 250.2 | 0.6629 | 0.5736–0.7079 | 0.7859 | 1.10 | within |
| F2 | 3.156 | 12.223 | 316.9 | 81.8 | 0.2548 | 0.2450–0.2575 | 0.2611 | 1.10 | within |
| F3 | 3.846 | 17.360 | 260.0 | 57.6 | 0.2210 | 0.2129–0.2309 | 0.2440 | 1.10 | within |
| R3 | 3.698 | 14.494 | 270.4 | 69.0 | 0.2498 | 0.2462–0.2586 | 0.2056 | 1.10 | within |
| T2 | 4.571 | 12.350 | 218.8 | 81.0 | 0.3562 | 0.3419–0.3766 | 0.2127 | 1.25 | within |
| H2 | 4.917 | 15.099 | 203.4 | 66.2 | 0.3240 | 0.3208–0.3277 | 0.3411 | 1.25 | within |
| C3 | 3.919 | 18.001 | 255.2 | 55.6 | 0.2156 | 0.2111–0.2231 | 0.2495 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | F3 +5.4% | F2 +27.6% | 13 | F3 1.90× |
| fast-b | S3 +3.3% | R3 -4.0% | 8 | S3 1.49× |
| b2-a | B2 -2.3% | B2 -2.4% | 1 | B2 1.12× |
| b2-b | B2 -2.5% | B2 -1.3% | 0 | B2 1.09× |
| strict | S3 +11.9% | S3 +33.1% | 38 | R3 9.33× |

The host was shared. Retained outliers, drift and changes in clock
speed limit comparisons between sessions. Use the paired ratios
within each workload. These observations apply to the measured host.

## Reproduction

Use the [pinned build instructions](../../reference/README.md) and
the current checkout for the driver. The library and benchmark source
must match `bb0bdb3`. Use the same runner across all three revisions.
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
$r = '.work/strips-repeat'
New-Item -ItemType Directory $r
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
