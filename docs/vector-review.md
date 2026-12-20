# Independent review of vector schedules and sampling

This report describes the [previous vector build](https://github.com/willramanand/grain/tree/72f7ca01f7842d8f622e0d7908b840d319bcc8b8). Use that checkout for its source, compiler probes and verification logs.

## Comparison scope

I checked the [candidate](../bench/candidate/src/main.agni) at `9a43ccc` against the [contract](../bench/Grain-Benchmark-Kit/contract.json), [reference](../bench/reference/main.cpp) and [original workload audit](benchmark-review.md#eligibility). Both sides use the x-fastest unit grids, fractional origins, three seed order and extrema reduction. Each runner prepares once and reuses a buffer. Grain reserves 15 extra floats to select a 64-byte aligned start. The timed and validated slices both exclude that padding. The [driver](../bench/timing.py) checks the reference output address modulo 64 against Grain's.

The ten primary cases and separate B2 support **W, equivalent work**. P2 and P3 keep four and eight Perlin corners. S2 and S3 keep three and four simplex contributions. The 2D rank test compares the ordered binary32 words of fractions in [0, 1] and gives ties to x. Repeated lanes in a partial group duplicate a valid coordinate, and only active lanes write. A single remaining column in a non-fused 2D Perlin strip can run down eight rows at once. Depth stripes reuse gradients until the z lattice key changes. Each strategy preserves the interpolation order.

F2, T2 and H2 retain six raw octaves. F3 and C3 retain four. R3 keeps five octaves of one minus twice the absolute value. B2 combines six fBm octaves, five ridged octaves and a signed Perlin mask under the same root seed. The lattice mixers, gradients and output gains differ between libraries. The [3D simplex rank-boundary limitation](numerics-v1.md) remains. Strict forced AVX2 is a separate diagnostic. The upstream x64 build lacks a scalar backend.

## Validation and retained work

I matched the [replay record](../bench/results/vector/replay.json) against the local compiler, every recorded source file and release binary `1ace485d` (SHA-256 prefix). The replay covers 6,293,091 samples per path, including B2. The [quality report](../bench/results/vector/quality.json) reproduces the original, [strip](../bench/results/n6/quality.json) and [row](../bench/results/n6-rows/quality.json) builds' eight-seed statistics and timing-corpus checks exactly. No recipe raised a flag. Grain fast auto, strict portable4 and strict AVX2 had zero differing words against Grain strict scalar on this corpus. Both reference binaries matched the earlier hashes. The local reference and FastSIMD commits matched the recorded pins. These are checks of the files and recorded validation, separate from the [earlier independent numerical replay](n6-review.md#frozen-build-and-comparison-checks).

I inspected the optimized Windows binaries with `dumpbin /disasm:nobytes`. Each candidate cycle retains three calls with seed arguments 0, 1337 and −1729 followed by a decrement and back edge. Addresses below are relative to the image base.

| Loop | Current entry | Current call target | Previous library with current runner, entry |
| --- | ---: | ---: | ---: |
| 2D grid | 0x29AE0 | 0x16B20 | 0x25AE0 |
| 3D grid | 0x2AB50 | 0x13880 | 0x26B50 |
| 2D positions | 0x28380 | 0x28810 | 0x24380 |
| 3D positions | 0x23540 | 0x239F0 | 0x21DA0 |

I found no packed single-precision fused multiply-add in the new candidate. Scalar double-precision fused instructions occur elsewhere in the image. The fast reference permits contraction and is byte-identical to the [previously inspected build](benchmark-review.md#optimized-batch-inspection). The strict reference also retains three direct C++ virtual bulk calls per dimension.

## Additional Grain comparisons

[Path diagnostics](../bench/compare_paths.py) compare two Grain libraries. I matched the earlier library's source hashes to the [N6 row build](../bench/results/n6-rows/replay.json) and verified that both checkouts used the expanded adapter with identical bytes. The earlier executable `c9e16ac1` is therefore a rebuild of `ea60738` with the current adapter. Neither this comparison nor changes between historical sessions establish a FastNoise2 speed ratio for the additional paths.

- G2 and G3 combine normalized three-octave fBm, transformed simplex scaled by 0.375, clamping and remapping. They exercise slot reuse and coordinate transforms. The [oracle](../tests/oracle/src/main.agni) uses the same short names for different graphs with many live Perlin operands. [Graph tests](../tests/vector_graphs.agni) independently compare lane outputs to scalar points, including nested transforms, scratch tiers, signed zero, extrema and rejected inputs.
- Sparse steps are 97, 83 and 71 along the applicable axes. Width sweeps use 35 rows and 11 planes for volumes. Position arrays use deterministic modular coordinate sequences generated outside timing. Validation remains inside every fill. Failed vector comparisons resume scalar validation from the first unverified point in axis order. A single position uses scalar arithmetic even if the plan reports AVX2.
- The driver requires matching full-field receipts and aligned outputs before timing. It keeps the two ordered durations for every pair. Even pairs run the newer build first. Windows process-cycle deltas include command handling outside the internal timers. They cannot isolate cache misses, memory bandwidth or the cost of a stack access. Static instruction counts alone cannot attribute changes in elapsed time to register pressure.

## Timing and allocation checks for `9a43ccc`

I checked the [28 Grain comparisons](../bench/results/vector/paths.json) and [fast A](../bench/results/vector/fast-a/timings.csv), [fast B](../bench/results/vector/fast-b/timings.csv), [B2 A](../bench/results/vector/b2-a/timings.csv) and [B2 B](../bench/results/vector/b2-b/timings.csv) using the raw durations. All 1,500 pairs had valid warmups, matching 64-byte alignment and verified processor masks of `0x40`. Each workload used a fixed count of three-seed cycles. No batch needed recalibration. I reproduced the medians and 95% intervals independently using 10,000 draws of 30 paired ratios with replacement, resetting the random seed to 712367 for each case.

**All ten W cases cleared both fast sessions. B2 separately cleared its stretch limit twice.** The 660 pairs against FastNoise2 have consecutive indices and alternate GF and FG. I checked every seed receipt against the [N6 row sessions](../bench/results/n6-rows/README.md) and reproduced the p95 ratios. The shortest batch was 31.61 ms. S2 had the highest upper endpoint in B at 1.0126×, compatible with parity. Its p95 ratio in A was 0.8769×, the largest of the primary cases. The B2 upper endpoints were 0.3728× and 0.3743×.

C3 in A had an 18.6% higher Grain-first median ratio than reference-first, and its last ten median fell 19.8% from its first ten. The corresponding differences in B were +0.7% and +2.4%. These runs support the timing thresholds on this Windows x64 host and affinity policy. Clock variation and other activity on the physical core make the precise speed differences uncertain.

The 840 Grain-only pairs record durations as newer and earlier, in collection order. The alternating invocation order follows the driver and ordinal position. The JSON contains no independent timestamps proving execution order. All before and after output receipts matched. The shortest batch was 33.08 ms. I reproduced the time and process-cycle medians. In this one diagnostic session 26 intervals lay below parity, sparse S2 crossed parity and **dense S3 regressed**. Its paired median rose to 1.103× the earlier Grain time, with a 95% interval of 1.095–1.106×. Both order and first-to-last differences were under 0.3% for that case. This comparison has a different denominator from the W sessions.

The [allocation records](../probes/evidence.json) match the library and consumer source hashes. The control registered all four monitored event types including runtime requests of 16,384 and 32,772 bytes. The [instrumented consumer](../probes/consumer/src/main.agni) exercised 24 grid and three position calls per round. No recorded allocation, reallocation or Windows heap event occurred in the first round, 27,000 warm calls or 1,000 rejected calls. This separate probe covers those calls and hooks only.
