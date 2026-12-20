# Independent review of the hot loops

This report covers the [first optimization pass](https://github.com/willramanand/grain/tree/4db33b6b89003ca3783180e5c78bf408b897af88). The [subsequent pass](../bench/results/row-batches/README.md) addresses the eight-wide row regression. Use the earlier checkout for the original source, verification logs and probes.

## FastNoise2 comparison eligibility

I reviewed revision `b7069d2` against the [benchmark contract](../bench/Grain-Benchmark-Kit/contract.json), [Grain runner](../bench/candidate/src/main.agni), [direct C++ runner](../bench/reference/main.cpp) and [earlier mapping](benchmark-review.md#eligibility). The ten primary cases and separate B2 support **W, equivalent work**. This classification covers the fast automatic comparison and the separate strict matched-AVX2 diagnostic. It makes no timing determination. This review covers eligibility and the first Grain-only diagnostic session. I did not run new benchmarks or rebuild the executables for this audit.

Both adapters retain the specified grid shapes, unit steps, fractional origins, seed order, buffer reuse and extrema. P2/P3 and S2/S3 keep the Perlin and simplex corner counts. F2, T2 and H2 use six raw octaves, F3 and C3 four, and R3 five ridged octaves. B2 combines six fBm octaves with a five-octave ridged field multiplied by a signed Perlin mask under the same seed. The mixers, gradients and gains differ across libraries. FastNoise2 fast mode permits FMA. Its strict AVX2 build disables contraction. Grain keeps separate operations. The [known 3D simplex discontinuity](numerics-v1.md) remains.

The new [simplex paths](../src/simplex.agni) preserve the revision's contributions. Sparse 2D can skip table setup and hash the same three corners directly. The unit-step S2 contract grid at scale 1/64 does not select this sparse traversal. For 3D, subtracting each floor yields a fraction in [0, 1], with positive zero upon exact cancellation under the specified rounding mode. The signed integer order of those binary32 words matches their numerical order. The strict and inclusive comparisons retain x, y, z tie priority. Neither G2 nor G3 enters the FastNoise2 score.

## Validation and retained work

I matched the pinned compiler, source digests, current executable (SHA-256 prefix `a3e66c811993`) and both reference binaries against the [replay](../bench/results/hot-loops/replay.json) and [quality](../bench/results/hot-loops/quality.json) records. All 11 replay case entries agree with the [previous build](../bench/results/vector/replay.json), covering 6,293,091 samples per tested path. The quality JSON differs from its [predecessor](../bench/results/vector/quality.json) only in candidate hash. No screening flags or within-library timing-corpus bit differences were reported. I verified those records and hashes without independently regenerating the fields.

Using LLVM objdump on the release candidate, I checked four timed loops at image-relative addresses `0x22b00`, `0x2a880`, `0x2c170` and `0x2d1e0`. Each retains three calls to its respective target with seeds 0, 1337 and −1729 and a decrement followed by a back edge. I found no packed single-precision fused multiply-add in the candidate. Both reference binaries match the ones covered by the [prior inspection](vector-review.md#validation-and-retained-work).

## Grain against the previous revision

I checked all 360 paired records in [paths A](../bench/results/hot-loops/paths-a.json). The earlier binary (`1ace485da510`) matches [the previous vector session](../bench/results/vector/paths.json). Both builds used the same adapter. Their library hashes matched the local checkouts. All 12 workload shapes and three-seed receipts, including ranges and full-buffer hashes, agreed with the previous session. Both sides reported AVX2, 64-byte alignment, one second or more of warmup and affinity mask `0x40` before and after each case. The shortest retained batch was 46.6987 ms. No restart was recorded.

I recomputed per-sample time and process-cycle medians, paired ratios and nearest-rank 95% bootstrap intervals. For each case I reset Python's random seed to 712367 and resampled 30 complete pairs with replacement 10,000 times. All recorded values matched. The [driver](../bench/compare_paths.py) alternates the first runner by pair index. Its arrays store new then old durations regardless of execution order. The largest even-versus-odd median shift was +4.15% for G2 grid. The largest last-ten versus first-ten shift was +5.87% for G2 positions.

Seven intervals fell below parity and five included it. Sparse S2 took 0.8986× the earlier time (0.8734–0.9376). Dense S3 was inconclusive at 0.9804× (0.9586–1.0240). G2 grid and positions measured 0.7941× and 0.7971×, and G3 measured 0.8666× and 0.8660×. The graph workloads mix three-octave fBm with transformed simplex, weighting, clamping and remapping. The independent numerical oracle uses the same short names for different graphs. These intervals describe one session on a shared host with unlocked frequency, without multiple-comparison adjustment. The process-cycle samples also include command handling. None of these measurements isolates the timing contribution of individual changes.

## AVX2 graph execution

I checked the [current CDB report](../probes/evidence.json) and [previous report](https://github.com/willramanand/grain/blob/72f7ca01f7842d8f622e0d7908b840d319bcc8b8/probes/evidence.json) against their source hashes. Both allocation controls registered events. The cold, warm and rejected phases recorded none at the monitored hooks. I used LLVM objdump on the current release probe to match both executor-to-helper call targets and recount their instructions and RSP-relative YMM memory operands.

| Procedure | Probe RVA | Static instructions | YMM reads | YMM stores |
|---|---:|---:|---:|---:|
| Previous executor | Earlier probe | 910 | 58 | 49 |
| Four-group executor | 0x1e4f0 | 1,029 | 27 | 15 |
| Four-group octave helper | 0x1f950 | 209 | 12 | 18 |
| One-group executor | 0x24f80 | 795 | 25 | 14 |
| One-group octave helper | 0x25f40 | 201 | 12 | 18 |

The [schedule](../src/schedule8.agni) dispatches each step once for up to four eight-lane groups on plans with at most eight live slots. Its 3,456 bytes of local arrays replace 864 bytes. Larger plans retain one group and 24,672 bytes. For a full 32-point block on small plans the step dispatch count falls from four to one. Operands are read before a recycled slot is overwritten in each group. Complete groups and the final partial group never share output lanes.

The earlier executor contained three call sites each for the 2D and 3D Perlin kernels. Each new octave helper contains one per dimension. The previous code duplicated call sites. The octave counts per sample are unchanged. Including its helper, the four-group version has 39 reads and 33 stores under this counting rule and **more** static instructions than the old executor. The larger-plan pair has 37 reads and 32 stores. Static totals include mutually exclusive paths, stack arguments and locals. They omit other addressing modes and do not measure dynamic spill traffic, cache misses or time spent waiting for memory.
