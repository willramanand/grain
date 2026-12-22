# Simplex and AVX2 graph performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**The AVX2 graph improvements were the most consistent.** Both graph
workloads took less time for grids and positions in both sessions.
All ten [width tests](#short-graph-rows) also improved. The short-row
change addressed a slowdown observed in the [first pass](../hot-loops/README.md).

**Simplex gains were smaller.** Dense 3D took 3.1% and 1.5% less time.
Sparse 2D took 0.9% and 5.9% less time. For each, one of the two
95% intervals spans parity. The [first pass](../hot-loops/README.md)
used the same simplex source and a different graph schedule. Its
additional results are separate. No fixed speedup is established.

A separate 65,537-position 3D simplex fill took 2.5% longer in B
and was near parity in A. That case shares the rank calculation but
does not use the dense grid traversal. The 15-wide 3D simplex grid
improved in both sessions.

**All ten FastNoise2 cases met the contract in both fast sessions.**
The closest upper time ratio was 1.018 for 2D simplex against the
1.10 limit. The largest p95 ratio was 1.153 after rounding up, below
1.35. Both independent B2 stretch runs also passed.

| Workload | Time change A | Time change B |
|---|---:|---:|
| Dense 3D simplex, 64³ | -3.1% | -1.5% |
| Sparse 2D simplex, 512² | -0.9% | -5.9% |
| 2D graph, 512² | -18.7% | -24.6% |
| 2D graph, 65,537 positions | -21.5% | -21.2% |
| 3D graph, 64³ | -12.8% | -12.6% |
| 3D graph, 65,537 positions | -11.8% | -19.2% |

Results use paired elapsed times against [the previous Grain build](../vector/README.md).
Negative values mean less time. Sessions A and B reverse the order
of the workload families. The FastNoise2 comparisons use a different
denominator and cover the specified uniform grids.

[Loop analysis](#loop-analysis) · [Full Grain results](#grain-comparisons) · [FastNoise2 results](#per-case-measurements) · [Reproduction](#reproduction)

## Short rows

The first optimization reduced dispatch within rows, but a row of
eight points only contains one vector. A follow-up batches adjacent
short rows. Both versions were measured against the same old binary.
These are separate sessions, so they cannot quantify a direct speedup
from the first version to the second.

| Eight-wide graph | [First pass](../hot-loops/groups.json) | [Final pass](groups.json) |
|---|---:|---:|
| 2D, 35 rows | +5.3% | -23.0% |
| 3D, 35 rows × 11 planes | +2.4% | -17.0% |

## Measurement scope

The two revisions used Agni 0.9.0 on an Intel Core i9-13900K running
Windows 11 build 26300. The driver and both children used logical CPU 6.
Clock frequency was unlocked, the computer was shared and no thermal
telemetry was available. The timing intervals measure variability
within each session. Workload order, processor load and clock speed
can affect comparisons between sessions.

The [independent review](../../../docs/row-review.md) covers
eligibility, retained work and the short-row checks. The
[verification log](../../../docs/verification.log) reports dev,
release and masked runs. The [replay](replay.json) matched all
6,293,091 sample words on each of four Grain paths. The [quality
screen](quality.json) reported no flags. Equal Grain words apply to
these test inputs. Grain and FastNoise2 produce different fields.

## Loop analysis

### Dense 3D simplex

The 64³ grid with feature size 64 fits the existing packed table. Its
opposite skewed cells differ by two on each axis. The table therefore
already removes repeated corner hashing. The remaining work includes
ranking three coordinates, fetching four gradients, computing four
attenuation weights and dot products, and maintaining the output range.

The [3D loop](../../../src/simplex.agni) now establishes one exact row
view and computes full groups and tail length once per tile. Each lane
subtracts its lattice floor before ranking. On the [documented arithmetic
contract](../../../docs/numerics-v1.md) these differences lie in [0, 1],
including positive zero on cancellation. Their signed binary32 words
sort in numerical order. Comparing words preserves the original x, y, z
tie priority. The change keeps the original skew, floor, attenuation and
accumulation order. The existing 3D simplex discontinuity remains.

### Sparse 2D simplex

The sparse 512² case steps by 97 and 83 at feature size 64. A 64-wide
tile cannot fit four vertices per axis. The old loop repeatedly checked
tile endpoints, restarted its row traversal and chose between lookup
and hashing inside each complete group. If an axis has at least eight
positions and its scaled step is at least one, Grain now streams full
rows directly. The threshold chooses a traversal. The direct kernel
works even if the final short tile would fit the table. Both paths use
global coordinates, and padding repeats the final valid index.

The sparse loop still performs eight packed integer multiplies and six
gradient permutations per eight outputs. The branch and tile changes
remove overhead around that arithmetic. The table below shows why the
arithmetic still limits further gains.

| Full group in candidate | Instructions | Modeled micro-ops | Model throughput in cycles | YMM stack reads | YMM stack stores |
|---|---:|---:|---:|---:|---:|
| [S3 dense before](../hot-loops/s3-before.json) | 243 | 275 | 45.83 | 15 | 8 |
| [S3 dense after](s3-after.json) | 229 | 263 | 43.83 | 14 | 7 |
| [S2 sparse before](../hot-loops/s2-before.json) | 151 | 164 | 32.50 | 6 | 1 |
| [S2 sparse after](s2-after.json) | 146 | 159 | 32.50 | 6 | 1 |

[Loop inspection](../../../probes/loop_cost.py) follows one reviewed
interior branch path in each x64 release executable until the next
iteration. It excludes tile setup, row transitions and tails. It counts
YMM references through RSP and passes the linearized instructions to
LLVM MCA 23.1.1 with its Raptor Lake model. The model estimates resource
demand. It does not measure retired instructions, branch prediction,
cache effects or elapsed cycles. The improvement in dense S3 code
generation is small relative to the work that remains.

### AVX2 graph execution

The previous [executor](https://github.com/willramanand/grain/blob/72f7ca0/src/schedule8.agni)
read a node and a three-vector operand for every instruction, even for
simple operators that only use x. It dispatched once per eight points.
The compiler emitted three copies of the Perlin-family call sites.
The [current executor](../../../src/schedule8.agni) borrows the node,
loads only needed components and uses a single octave helper. On plans
with at most eight live slots it dispatches each instruction once for
up to four groups. Each group reads its inputs before writing its
destination, including when last-use allocation reuses an input slot.

The [first pass](../hot-loops/README.md#short-graph-rows) kept groups
inside each row. That left an eight-wide row paying the new overhead
without sharing any dispatch. The [final implementation](../../../src/schedule8.agni)
packs up to four such rows from the same plane. It computes the x
coordinates once, assigns each vector a distinct y, reuses z in a
plane and restarts at the next plane. For widths below eight the last
valid x repeats in the unused lanes. No vector store crosses a row.
At height 35 the narrow path visits the schedule nine times per plane
instead of 35. Taller and shorter planes use the same rule.

The 512² and 64³ graph grids each go from 32,768 to 8,192 executor
calls per fill. With 65,537 positions, 8,192 full groups and one
partial group now take 2,049 calls. All original point evaluations
remain. Plans with more than eight live slots still use one group at
a time. The measured G2 and G3 recipes exercise the small tier.

The [probe disassembly](../../../docs/compiler.md#release-code-generation)
shows fewer YMM stack references in the executor plus its shared helper.
The four-group executor and helper together contain 39 YMM reads and
33 stores through RSP, down from 58 and 49 in the earlier executor.
The grid caller grew to include both traversal strategies. Its static
counts include mutually exclusive paths. The small-plan array increases
from 864 to 3,456 bytes. The larger tier stays at 24,672 bytes. The control
triggered the allocation hooks, and the [qualification trace](qualification-probe.json)
recorded no such events in 27,000 warm or 1,000 rejected calls.
An [expanded probe](../../../probes/evidence.json) at `1505488`
added sparse hashing and both full and padded short-row calls. Its
trace recorded no monitored events in 30,000 warm or 1,000 rejected
calls. These are separate traces. This probe-only revision leaves the
library and benchmark executable sources unchanged.
Measurements combine dispatch, storage and kernel changes and do not
isolate their individual effects.

## Grain comparisons

Both revisions used the same [candidate](../../candidate/src/main.agni)
and fast automatic AVX2 backend. The G2 and G3 timing recipes combine
three-octave fBm, transformed simplex, a weight, clamping and remapping.
They differ from the high-liveness graphs in the correctness oracle.
Position inputs use deterministic modular sequences. Width tests use
35 rows and, for 3D, 11 planes.

Each row compares [the previous build](../vector/README.md) at `72f7ca0`
with `c0cc9a4`. Both sides warm for at least a second before 30 paired
measurements with alternating order. Each batch cycles seeds 0, 1337
and −1729. The driver requires aligned buffers, equal full-field
receipts, matching extrema and verified CPU affinity. All times and
cycle counts are per output sample. Time change uses the median paired
after / before time ratio. Negative percentages indicate less time.
The 95% bootstrap interval applies to that ratio. Windows process cycles
include command handling outside the fill timer. The intervals describe
each row separately, without a multiple-comparison correction.

### [First session](paths-a.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| S3 grid | 3.199 | 3.101 | -3.1% | 0.956–0.985 | 9.47 | 9.17 |
| S3 sparse | 3.781 | 3.701 | -0.9% | 0.976–1.007 | 11.22 | 11.01 |
| S3 positions 65537 | 5.810 | 5.810 | -0.4% | 0.982–1.005 | 17.18 | 17.26 |
| S3 width 15 | 4.295 | 4.032 | -6.2% | 0.924–0.944 | 12.75 | 11.90 |
| S2 grid | 1.683 | 1.669 | +0.9% | 0.995–1.030 | 4.99 | 4.99 |
| S2 sparse | 2.192 | 2.207 | -0.9% | 0.979–1.009 | 6.50 | 6.44 |
| S2 positions 65537 | 2.891 | 2.887 | +0.4% | 0.965–1.024 | 8.48 | 8.53 |
| S2 width 15 | 2.809 | 2.755 | -1.5% | 0.960–1.001 | 8.28 | 8.07 |
| G2 grid | 12.963 | 10.281 | -18.7% | 0.782–0.829 | 37.31 | 29.27 |
| G2 positions 65537 | 13.110 | 10.282 | -21.5% | 0.766–0.803 | 38.41 | 30.38 |
| G3 grid | 21.313 | 18.787 | -12.8% | 0.860–0.887 | 63.18 | 55.41 |
| G3 positions 65537 | 21.457 | 18.718 | -11.8% | 0.872–0.892 | 63.93 | 55.71 |

### [Second session with families reversed](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G3 grid | 21.508 | 18.677 | -12.6% | 0.868–0.885 | 64.16 | 55.26 |
| G3 positions 65537 | 22.647 | 18.470 | -19.2% | 0.801–0.822 | 67.64 | 55.06 |
| G2 grid | 12.666 | 9.618 | -24.6% | 0.740–0.780 | 34.94 | 26.96 |
| G2 positions 65537 | 12.618 | 10.000 | -21.2% | 0.778–0.803 | 37.47 | 29.65 |
| S2 grid | 1.766 | 1.705 | -3.1% | 0.955–0.986 | 5.26 | 5.09 |
| S2 sparse | 2.276 | 2.128 | -5.9% | 0.915–0.953 | 6.77 | 6.35 |
| S2 positions 65537 | 2.863 | 2.850 | -0.2% | 0.989–1.008 | 8.50 | 8.52 |
| S2 width 15 | 2.763 | 2.776 | +0.2% | 0.974–1.017 | 8.24 | 8.25 |
| S3 grid | 3.139 | 3.070 | -1.5% | 0.963–1.005 | 9.16 | 9.10 |
| S3 sparse | 3.817 | 3.767 | -1.4% | 0.973–1.007 | 11.42 | 11.26 |
| S3 positions 65537 | 5.793 | 5.950 | +2.5% | 1.013–1.035 | 17.28 | 17.78 |
| S3 width 15 | 4.151 | 4.000 | -3.4% | 0.934–0.980 | 12.20 | 11.55 |

### [Short graph rows](groups.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G2 width 8 | 13.365 | 10.258 | -23.0% | 0.762–0.774 | 39.66 | 30.62 |
| G2 width 1 | 106.599 | 82.465 | -23.6% | 0.704–0.777 | 313.12 | 238.21 |
| G2 width 17 | 18.501 | 15.003 | -18.7% | 0.798–0.830 | 55.08 | 44.62 |
| G2 width 32 | 13.146 | 10.399 | -20.7% | 0.777–0.806 | 38.18 | 30.31 |
| G2 width 33 | 15.935 | 13.211 | -16.9% | 0.823–0.844 | 46.78 | 39.20 |
| G3 width 8 | 22.145 | 18.594 | -17.0% | 0.770–0.854 | 61.80 | 52.47 |
| G3 width 1 | 169.899 | 145.594 | -14.4% | 0.834–0.864 | 497.11 | 426.72 |
| G3 width 17 | 29.706 | 26.583 | -10.9% | 0.880–0.914 | 88.81 | 77.81 |
| G3 width 32 | 21.579 | 18.866 | -12.3% | 0.852–0.893 | 63.73 | 56.02 |
| G3 width 33 | 25.688 | 23.363 | -9.1% | 0.891–0.923 | 76.26 | 69.52 |

## Per-case measurements

These sessions compare against the [direct FastNoise2 v1.1.1 C++
runner](../../reference/README.md), [pinned FastSIMD and ClangCL](../reference-build.json).
The fast reference permits FMA. Grain and the strict reference retain
separate products and sums. The [contract](../../Grain-Benchmark-Kit/contract.json)
uses P for Perlin, S for simplex and F for Perlin fBm. The 2D and 3D
fields use 512² and 64³ grids respectively. T2 and H2 are 16² and 17²
fBm tiles, C3 is 16×16×512 fBm and R3 is 32×32×128 ridged Perlin.
B2 combines fBm and ridged Perlin with a signed mask. Each raw
manifest was reviewed before classification as W, equivalent work.

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. Only the two fast automatic primary runs count toward the ten-case qualification.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.763 | 1.526 | 1311.2 | 655.1 | 0.5008 | 0.4913–0.5045 | 0.4938 | 1.10 | within |
| P3 | 1.143 | 5.254 | 874.8 | 190.3 | 0.2122 | 0.2033–0.2191 | 0.2583 | 1.10 | within |
| S2 | 1.676 | 1.751 | 596.8 | 571.1 | 0.9559 | 0.9249–0.9932 | 1.0934 | 1.10 | within |
| S3 | 3.058 | 3.716 | 327.0 | 269.1 | 0.8305 | 0.8151–0.8628 | 0.8399 | 1.10 | within |
| F2 | 3.161 | 9.202 | 316.4 | 108.7 | 0.3446 | 0.3377–0.3490 | 0.3470 | 1.10 | within |
| F3 | 3.803 | 17.694 | 262.9 | 56.5 | 0.2163 | 0.2120–0.2191 | 0.2218 | 1.10 | within |
| R3 | 5.220 | 22.445 | 191.6 | 44.6 | 0.2291 | 0.2249–0.2369 | 0.2242 | 1.10 | within |
| T2 | 3.771 | 9.029 | 265.2 | 110.8 | 0.4177 | 0.4080–0.4290 | 0.3865 | 1.25 | within |
| H2 | 4.960 | 9.733 | 201.6 | 102.7 | 0.5144 | 0.4957–0.5199 | 0.5635 | 1.25 | within |
| C3 | 3.699 | 18.065 | 270.4 | 55.4 | 0.2080 | 0.2047–0.2160 | 0.2301 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.718 | 1.457 | 1392.2 | 686.5 | 0.4904 | 0.4188–0.5088 | 0.5071 | 1.10 | within |
| P3 | 1.030 | 4.333 | 971.0 | 230.8 | 0.2466 | 0.2381–0.2611 | 0.3937 | 1.10 | within |
| S2 | 1.310 | 1.307 | 763.6 | 765.3 | 0.9981 | 0.9798–1.0179 | 1.1524 | 1.10 | within |
| S3 | 2.911 | 3.350 | 343.5 | 298.5 | 0.8487 | 0.8332–0.8760 | 0.8585 | 1.10 | within |
| F2 | 2.313 | 6.740 | 432.4 | 148.4 | 0.3450 | 0.3372–0.3532 | 0.3569 | 1.10 | within |
| F3 | 3.272 | 16.242 | 305.6 | 61.6 | 0.2065 | 0.2001–0.2131 | 0.2238 | 1.10 | within |
| R3 | 3.680 | 16.923 | 271.7 | 59.1 | 0.2207 | 0.2154–0.2287 | 0.2307 | 1.10 | within |
| T2 | 2.937 | 10.242 | 340.5 | 97.6 | 0.2905 | 0.2798–0.3154 | 0.3136 | 1.25 | within |
| H2 | 3.608 | 7.398 | 277.2 | 135.2 | 0.5011 | 0.4888–0.5095 | 0.5185 | 1.25 | within |
| C3 | 3.109 | 15.691 | 321.6 | 63.7 | 0.2020 | 0.1909–0.2173 | 0.2439 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.667 | 18.093 | 150.0 | 55.3 | 0.3661 | 0.3588–0.3742 | 0.3695 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 5.425 | 14.920 | 184.3 | 67.0 | 0.3680 | 0.3502–0.3771 | 0.3582 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.573 | 1.355 | 1745.4 | 738.1 | 0.3763 | 0.3634–0.4079 | 0.4430 | 1.10 | within |
| P3 | 0.837 | 3.153 | 1194.3 | 317.2 | 0.2602 | 0.2523–0.2665 | 0.2642 | 1.10 | within |
| S2 | 1.488 | 1.723 | 672.0 | 580.5 | 0.8801 | 0.8729–0.8893 | 0.7067 | 1.10 | within |
| S3 | 2.468 | 2.894 | 405.2 | 345.5 | 0.8389 | 0.8260–0.8593 | 0.7293 | 1.10 | within |
| F2 | 2.105 | 7.587 | 475.0 | 131.8 | 0.2914 | 0.2851–0.2975 | 0.2992 | 1.10 | within |
| F3 | 3.343 | 12.891 | 299.1 | 77.6 | 0.2210 | 0.2185–0.2258 | 0.2255 | 1.10 | within |
| R3 | 4.432 | 16.830 | 225.6 | 59.4 | 0.2524 | 0.2390–0.2629 | 0.2825 | 1.10 | within |
| T2 | 3.019 | 12.689 | 331.3 | 78.8 | 0.2361 | 0.2249–0.2466 | 0.2656 | 1.25 | within |
| H2 | 3.947 | 9.044 | 253.3 | 110.6 | 0.4331 | 0.4202–0.4489 | 0.4115 | 1.25 | within |
| C3 | 2.702 | 11.874 | 370.1 | 84.2 | 0.2236 | 0.2163–0.2336 | 0.1922 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | C3 +3.9% | H2 +4.8% | 5 | S3 1.71× |
| fast-b | F3 +3.6% | P2 +11.0% | 24 | C3 2.41× |
| b2-a | B2 -0.1% | B2 -5.2% | 0 | B2 1.17× |
| b2-b | B2 -4.5% | B2 -5.7% | 3 | B2 3.42× |
| strict | F2 -2.4% | S3 -10.8% | 28 | F2 2.61× |

## Reproduction

Use the [pinned Windows build steps](../../reference/README.md) at
`c0cc9a4`. Both revisions use the same Agni candidate source.
The `--modes` filter selects additional diagnostic shapes. The CPU
number below applies to the measured host.

```powershell
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
git clone --no-local . .work/hot-base
git -C .work/hot-base switch --detach 72f7ca0
& $agni build --locked --offline --release --manifest-path .work/hot-base/bench/candidate
& $agni build --locked --offline --release --manifest-path bench/candidate
$r = '.work/row-repeat'
New-Item -ItemType Directory $r
python bench/compare_paths.py .work/hot-base $r/groups.json --cpu 6 --cases G2 G3 --modes 'width 8' 'width 1' 'width 17' 'width 32' 'width 33'
python bench/compare_paths.py .work/hot-base $r/paths-a.json --cpu 6 --cases S3 S2 G2 G3
python bench/timing.py $r/fast-a --cpu 6
python bench/timing.py $r/b2-a --cpu 6 --cases B2
python bench/compare_paths.py .work/hot-base $r/paths-b.json --cpu 6 --cases G3 G2 S2 S3
python bench/timing.py $r/fast-b --cpu 6
python bench/timing.py $r/b2-b --cpu 6 --cases B2
python bench/timing.py $r/strict --cpu 6 --profile strict --backend avx2 --isa avx2
python bench/order.py $r/order.json $r/fast-a $r/fast-b $r/b2-a $r/b2-b $r/strict
```

For loop analysis use `python probes/loop_cost.py BINARY START TAKEN...`
with the virtual addresses from the corresponding JSON record. Each
taken address identifies a conditional branch instruction, including
the jump back to the loop header. Unconditional jumps follow their
targets. If the executable digest differs, inspect the disassembly
again to identify the appropriate branch path before running the model.
