# Simplex and AVX2 graph performance

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

This report covers the [first optimization pass](https://github.com/willramanand/grain/tree/4db33b6b89003ca3783180e5c78bf408b897af88). The [subsequent pass](../row-batches/README.md) addresses the eight-wide row regression. Use the earlier checkout for the original source, verification logs and probes.

**Sparse 2D simplex and both mixed graphs took less time in both
sessions against the previous Grain build.** The 95% paired
intervals for those measurements were below 1. Dense 3D simplex
showed smaller changes. Its first interval included parity.

| Workload | Change in elapsed time A | Change in elapsed time B |
|---|---:|---:|
| Dense 3D simplex, 64³ | −2.0% | −5.5% |
| Sparse 2D simplex, 512² | −10.1% | −6.9% |
| 2D graph, 512² | −20.6% | −22.2% |
| 2D graph, 65,537 positions | −20.3% | −19.4% |
| 3D graph, 64³ | −13.3% | −14.1% |
| 3D graph, 65,537 positions | −13.4% | −19.9% |

**All ten primary cases passed both FastNoise2 sessions.** The closest
upper ratio was 1.007 for S2 against 1.10. This permits parity. Both B2
stretch runs also met their separate 1.00 limit. The score covers dense
uniform grids. Sparse cases and general mixed graphs have no FastNoise2
score in this contract.

[Code and bottlenecks](#loop-analysis) · [Grain results](#grain-comparisons) · [FastNoise2 results](#per-case-measurements) · [Reproduction](#reproduction)

## Interpretation

The [three extra dense S3 runs](#additional-dense-s3-sessions) took
3.8%, 1.6% and 1.6% less time. Across all five sessions, three
intervals excluded parity and two included it. These results suggest
a small improvement on this CPU. A fixed gain is not established.

The [short-row test](#short-graph-rows) found a regression. An
eight-wide row fills only one group. With no opportunity to share
dispatch in that row, the 2D graph took 5.3% longer and the 3D graph
2.4% longer. The 17-, 32- and 33-wide tests improved. The larger
workspace and helper overhead still apply to short rows.

The 15-wide 2D simplex result was close to parity in A and took 2.0%
longer in B. That shape uses the existing tiled loop. Its single
slowdown merits monitoring. The two 15-wide 3D cases both improved.
Keep these results separate from the fully sparse and dense cases.

The two revisions used Agni 0.9.0 on an Intel Core i9-13900K running
Windows 11 build 26300. The driver and both children used logical CPU 6.
Clock frequency was unlocked, the computer was shared and no thermal
telemetry was available. The timing intervals measure variability
within each session. Workload order, processor load and clock speed
can affect comparisons between sessions.

The [independent review](../../../docs/hot-loop-review.md) covers
eligibility and the first 360 paired Grain observations. The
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
| [S3 dense before](s3-before.json) | 243 | 275 | 45.83 | 15 | 8 |
| [S3 dense after](s3-after.json) | 229 | 263 | 43.83 | 14 | 7 |
| [S2 sparse before](s2-before.json) | 151 | 164 | 32.50 | 6 | 1 |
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

The 512² and 64³ graph grids each go from 32,768 to 8,192 executor
calls per fill. With 65,537 positions, 8,192 full groups and one
partial group now take 2,049 calls. All original point evaluations
remain. Plans with more than eight live slots still use one group at
a time. The measured G2 and G3 recipes exercise the small tier.

The [probe disassembly](../../../docs/compiler.md#release-code-generation)
shows fewer YMM stack references in the executor plus its shared helper.
Some of that cost moves to callers. The small-plan array increases from
864 to 3,456 bytes. The larger tier stays at 24,672 bytes. The control
triggered the allocation hooks, and the [trace](../../../probes/evidence.json)
recorded no such events in 27,000 warm or 1,000 rejected calls.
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
with `b7069d2`. Both sides warm for at least a second before 30 paired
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
| S3 grid | 2.587 | 2.553 | -2.0% | 0.959–1.024 | 7.17 | 7.11 |
| S3 sparse | 3.099 | 2.934 | -3.5% | 0.945–0.985 | 8.82 | 8.62 |
| S3 positions 65537 | 4.004 | 3.892 | -2.7% | 0.934–1.018 | 11.06 | 10.89 |
| S3 width 15 | 3.450 | 3.204 | -4.9% | 0.919–0.980 | 9.58 | 9.24 |
| S2 grid | 1.299 | 1.293 | -0.4% | 0.976–1.022 | 3.68 | 3.65 |
| S2 sparse | 1.832 | 1.708 | -10.1% | 0.873–0.938 | 5.00 | 4.68 |
| S2 positions 65537 | 1.876 | 1.848 | -0.8% | 0.979–1.004 | 5.39 | 5.30 |
| S2 width 15 | 1.962 | 1.953 | -0.2% | 0.988–1.006 | 5.68 | 5.66 |
| G2 grid | 8.792 | 7.057 | -20.6% | 0.771–0.825 | 24.95 | 19.59 |
| G2 positions 65537 | 9.341 | 7.204 | -20.3% | 0.779–0.809 | 24.86 | 19.55 |
| G3 grid | 16.355 | 14.309 | -13.3% | 0.844–0.923 | 44.85 | 38.38 |
| G3 positions 65537 | 16.133 | 13.754 | -13.4% | 0.845–0.888 | 45.14 | 39.11 |

### [Second session with families reversed](paths-b.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G3 grid | 15.352 | 13.267 | -14.1% | 0.849–0.865 | 44.21 | 37.74 |
| G3 positions 65537 | 18.216 | 14.499 | -19.9% | 0.779–0.814 | 48.69 | 39.11 |
| G2 grid | 8.515 | 6.712 | -22.2% | 0.763–0.792 | 24.17 | 19.12 |
| G2 positions 65537 | 8.471 | 6.774 | -19.4% | 0.784–0.809 | 23.95 | 19.16 |
| S2 grid | 1.335 | 1.288 | -2.9% | 0.951–0.996 | 3.70 | 3.61 |
| S2 sparse | 1.766 | 1.653 | -6.9% | 0.912–0.947 | 4.93 | 4.62 |
| S2 positions 65537 | 1.946 | 1.955 | -0.4% | 0.967–1.029 | 5.42 | 5.40 |
| S2 width 15 | 2.592 | 2.642 | +2.0% | 1.002–1.084 | 7.60 | 7.59 |
| S3 grid | 3.119 | 2.919 | -5.5% | 0.926–0.971 | 9.21 | 8.62 |
| S3 sparse | 3.729 | 3.564 | -3.9% | 0.953–0.965 | 11.05 | 10.63 |
| S3 positions 65537 | 6.209 | 5.653 | -8.0% | 0.899–0.925 | 18.25 | 16.83 |
| S3 width 15 | 4.119 | 3.880 | -5.2% | 0.937–0.954 | 12.09 | 11.50 |

### [Short graph rows](groups.json)

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| G2 width 8 | 13.227 | 13.989 | +5.3% | 1.027–1.082 | 39.13 | 41.22 |
| G2 width 17 | 18.268 | 14.725 | -18.7% | 0.790–0.821 | 54.06 | 44.03 |
| G2 width 32 | 13.045 | 10.164 | -21.1% | 0.774–0.800 | 38.68 | 30.27 |
| G2 width 33 | 15.596 | 13.138 | -16.2% | 0.814–0.850 | 46.30 | 39.27 |
| G3 width 8 | 21.674 | 22.366 | +2.4% | 1.005–1.031 | 63.64 | 65.93 |
| G3 width 17 | 30.741 | 27.329 | -10.5% | 0.880–0.905 | 90.83 | 80.77 |
| G3 width 32 | 21.375 | 19.051 | -11.9% | 0.869–0.909 | 63.32 | 56.53 |
| G3 width 33 | 26.042 | 23.136 | -10.2% | 0.882–0.915 | 77.52 | 68.80 |

### Additional dense S3 sessions

| Case | Before ns | After ns | Time change | 95% ratio interval | Before cycles | After cycles |
|---|---:|---:|---:|---:|---:|---:|
| [S3 repeat 1](dense-1.json) | 3.258 | 3.140 | -3.8% | 0.950–0.981 | 9.72 | 9.38 |
| [S3 repeat 2](dense-2.json) | 2.525 | 2.510 | -1.6% | 0.969–0.998 | 7.53 | 7.42 |
| [S3 repeat 3](dense-3.json) | 3.161 | 3.094 | -1.6% | 0.970–1.008 | 9.27 | 9.00 |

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
| P2 | 0.424 | 1.025 | 2356.2 | 975.8 | 0.4153 | 0.4042–0.4268 | 0.4327 | 1.10 | within |
| P3 | 0.807 | 3.419 | 1239.1 | 292.5 | 0.2386 | 0.2349–0.2461 | 0.2599 | 1.10 | within |
| S2 | 1.239 | 1.239 | 807.2 | 806.8 | 0.9877 | 0.9758–1.0075 | 0.9772 | 1.10 | within |
| S3 | 2.575 | 3.091 | 388.4 | 323.5 | 0.8540 | 0.8241–0.8718 | 0.8546 | 1.10 | within |
| F2 | 2.116 | 6.319 | 472.6 | 158.3 | 0.3356 | 0.3265–0.3491 | 0.3175 | 1.10 | within |
| F3 | 2.609 | 13.567 | 383.3 | 73.7 | 0.1961 | 0.1891–0.1980 | 0.1994 | 1.10 | within |
| R3 | 3.888 | 18.254 | 257.2 | 54.8 | 0.2133 | 0.2078–0.2229 | 0.2265 | 1.10 | within |
| T2 | 2.828 | 6.797 | 353.6 | 147.1 | 0.4259 | 0.4050–0.4357 | 0.4114 | 1.25 | within |
| H2 | 3.138 | 6.373 | 318.7 | 156.9 | 0.4951 | 0.4901–0.5008 | 0.4981 | 1.25 | within |
| C3 | 2.575 | 12.992 | 388.4 | 77.0 | 0.1974 | 0.1933–0.2033 | 0.2131 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.739 | 1.440 | 1352.8 | 694.4 | 0.5143 | 0.4982–0.5183 | 0.4830 | 1.10 | within |
| P3 | 1.161 | 4.451 | 861.7 | 224.7 | 0.2636 | 0.2602–0.2666 | 0.2672 | 1.10 | within |
| S2 | 1.691 | 1.775 | 591.3 | 563.3 | 0.9418 | 0.9277–0.9680 | 0.8607 | 1.10 | within |
| S3 | 3.004 | 4.112 | 332.9 | 243.2 | 0.7298 | 0.7179–0.7415 | 0.7110 | 1.10 | within |
| F2 | 1.997 | 5.908 | 500.9 | 169.3 | 0.3428 | 0.3344–0.3453 | 0.3425 | 1.10 | within |
| F3 | 3.727 | 20.111 | 268.3 | 49.7 | 0.1892 | 0.1831–0.1921 | 0.1639 | 1.10 | within |
| R3 | 3.618 | 17.415 | 276.4 | 57.4 | 0.2094 | 0.2081–0.2134 | 0.2173 | 1.10 | within |
| T2 | 3.771 | 9.130 | 265.2 | 109.5 | 0.4147 | 0.4093–0.4209 | 0.4097 | 1.25 | within |
| H2 | 4.845 | 9.751 | 206.4 | 102.5 | 0.5065 | 0.4951–0.5131 | 0.4925 | 1.25 | within |
| C3 | 3.863 | 18.245 | 258.9 | 54.8 | 0.2105 | 0.2088–0.2149 | 0.2170 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 4.331 | 12.056 | 230.9 | 82.9 | 0.3636 | 0.3559–0.3668 | 0.3755 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.872 | 18.214 | 145.5 | 54.9 | 0.3783 | 0.3737–0.3841 | 0.3812 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.753 | 1.566 | 1327.2 | 638.5 | 0.4791 | 0.4747–0.4900 | 0.4957 | 1.10 | within |
| P3 | 1.142 | 4.479 | 875.6 | 223.3 | 0.2589 | 0.2536–0.2611 | 0.2524 | 1.10 | within |
| S2 | 1.699 | 1.761 | 588.4 | 568.0 | 0.9671 | 0.9528–0.9757 | 0.9708 | 1.10 | within |
| S3 | 2.966 | 4.608 | 337.1 | 217.0 | 0.6482 | 0.6339–0.6659 | 0.6842 | 1.10 | within |
| F2 | 3.175 | 10.368 | 315.0 | 96.5 | 0.3065 | 0.2994–0.3100 | 0.3707 | 1.10 | within |
| F3 | 3.967 | 18.383 | 252.1 | 54.4 | 0.2105 | 0.2055–0.2167 | 0.1858 | 1.10 | within |
| R3 | 5.282 | 21.591 | 189.3 | 46.3 | 0.2431 | 0.2382–0.2480 | 0.3117 | 1.10 | within |
| T2 | 3.853 | 10.563 | 259.5 | 94.7 | 0.3654 | 0.3564–0.3719 | 0.3598 | 1.25 | within |
| H2 | 4.970 | 11.219 | 201.2 | 89.1 | 0.4450 | 0.4385–0.4503 | 0.4495 | 1.25 | within |
| C3 | 3.915 | 19.558 | 255.4 | 51.1 | 0.1995 | 0.1950–0.2030 | 0.2501 | 1.10 | within |

## Timing stability

[Order analysis](order.json) recomputes each score from the CSV. The table
shows the largest absolute shift within each session, with its sign.
Order compares the median paired ratio when Grain ran first with the
median when the reference ran first. Drift compares the last ten pairs
with the first ten. Flags count ratios more than 25% from their case
median. All complete pairs stayed in the score.

| Session | Order shift | Drift | Flags | Largest individual time / median |
|---|---:|---:|---:|---:|
| fast-a | T2 -3.2% | S3 -3.4% | 15 | P3 4.70× |
| fast-b | P2 +4.0% | C3 +4.8% | 5 | F3 1.80× |
| b2-a | B2 +0.7% | B2 -5.3% | 0 | B2 1.20× |
| b2-b | B2 +1.1% | B2 +0.3% | 0 | B2 1.06× |
| strict | C3 -2.7% | F3 -8.6% | 11 | F2 1.93× |

## Reproduction

Use the [pinned Windows build steps](../../reference/README.md) at
`b7069d2` with the current Python tooling. The two revisions use
identical Agni candidate source. The extra `--modes` filter in the
report revision only selects additional diagnostic shapes. The CPU
number below applies to the measured host.

```powershell
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
git clone --no-local . .work/hot-base
git -C .work/hot-base switch --detach 72f7ca0
& $agni build --locked --offline --release --manifest-path .work/hot-base/bench/candidate
& $agni build --locked --offline --release --manifest-path bench/candidate
$r = '.work/hot-repeat'
New-Item -ItemType Directory $r
python bench/compare_paths.py .work/hot-base $r/paths-a.json --cpu 6 --cases S3 S2 G2 G3
python bench/timing.py $r/fast-a --cpu 6
python bench/timing.py $r/b2-a --cpu 6 --cases B2
python bench/compare_paths.py .work/hot-base $r/paths-b.json --cpu 6 --cases G3 G2 S2 S3
python bench/timing.py $r/fast-b --cpu 6
python bench/timing.py $r/b2-b --cpu 6 --cases B2
python bench/timing.py $r/strict --cpu 6 --profile strict --backend avx2 --isa avx2
foreach ($run in 1..3) {
    python bench/compare_paths.py .work/hot-base $r/dense-$run.json --cpu 6 --cases S3 --modes grid
}
python bench/compare_paths.py .work/hot-base $r/groups.json --cpu 6 --cases G2 G3 --modes 'width 8' 'width 17' 'width 32' 'width 33'
python bench/order.py $r/order.json $r/fast-a $r/fast-b $r/b2-a $r/b2-b $r/strict
```

For loop analysis use `python probes/loop_cost.py BINARY START TAKEN...`
with the virtual addresses from the corresponding JSON record. Each
taken address identifies a conditional branch instruction, including
the jump back to the loop header. Unconditional jumps follow their
targets. If the executable digest differs, inspect the disassembly
again to identify the appropriate branch path before running the model.
