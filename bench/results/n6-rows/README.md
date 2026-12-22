# N6 performance qualification

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

This report covers [the earlier N6 checkout](https://github.com/willramanand/grain/tree/ea60738b01ed3fb2627b71e57893dc710de695aa). Use that revision for the associated source, verification logs and allocation evidence.

**All ten primary workloads met the timing and tail limits in both fast sessions on the tested host.** All ten also passed a third run with the case order reversed. The closest upper confidence bound in A and B was 1.0067× for S2 against its 1.10× limit. This interval includes equality, so the comparison does not establish a speed advantage on every workload.

H2, the 17×17 tile that prevented [the first build](../n6/README.md) from qualifying, had upper bounds of 0.611× and 0.436× against 1.25×. The separate fused B2 stretch had upper bounds of 0.394× and 0.271× against 1.00×. These comparisons cover the specified uniform grids and only the stated execution policy.

## What changed

[Perlin strips](../../../src/plane.agni) hold x coordinates fixed while each octave advances across rows. Four gradient pairs stay valid until the y lattice cell changes. Row preparation computes the cell keys, displacements and quintic weights eight rows at a time. The [first optimization pass](../n6/README.md) did this scalar work in the inner loop and missed the H2 interval limit in session B. The vectorized setup adds 384 bytes of local arrays. [Depth stripes](../../../src/volume.agni) reuse two faces of gradients while the z cell is unchanged. Interpolation and octave accumulation retain their original order.

[Simplex](../../../src/simplex.agni) bounds the skewed cells of each tile with its endpoints. When the required vertices fit, the kernel packs their gradients into one 256-bit vector. Wider spans use direct hashing. The tables are local to the current seed and coordinates. No output field or previously prepared gradient map is reused across fills.

In a separate [12-pair check](before-after.json) against the first optimized executable, the revised H2 path had a median paired time ratio of 0.551×. The P2, F2, T2 and B2 ratios were 0.558, 0.482, 0.559 and 0.469. The remaining ratios ranged from 0.994 to 1.013. This diagnostic has a short warmup. It uses two Grain builds and contributes no observations to the contract score.

## Scope and evidence

- The pinned Agni 0.9.0 Windows x64 Release build used revision `ae193d01697a3e2f0307ed1d46944918527509c1`. The [direct reference](../../reference/README.md) used FastNoise2 v1.1.1 and FastSIMD at the [recorded pins](../reference-build.json). ClangCL 22.1.3 compiled the comparator. Both selected AVX2. The fast reference permits fused multiply-add. Grain retained separate operations.
- Both timing processes inherited mask `0x40` for logical CPU 6 on the same Core i9-13900K running Windows 11 build 26300, High performance. The driver verified each mask before and after each case. Each runner used one worker, matching buffer address modulo 64 and a prebuilt plan. Every measured cycle filled all three seeds with range reduction. Preparation, first invocation, calibration and validation appear separately in the manifests.
- The [workload audit](../../../docs/n6-review.md#row-build) supports W, equivalent work. Grain uses different lattice mixing, gradients and gains. The [eight-seed screen](quality.json) and [full-field replay](replay.json) cover different regions. The latter checked 6,293,091 sample words per path across eleven workloads and three timing seeds. All recorded Grain paths matched Grain strict scalar on this corpus. See the [3D simplex rank-boundary limitation](../../../docs/numerics-v1.md).
- [Clean verification](../../../docs/verification.log) includes the public examples, scalar and vector oracle and masked dispatch. The [allocation control](../../../probes/evidence.json) registered allocations and reallocations. The separate instrumented consumer showed no monitored events over 21,000 prepared fills and 1,000 rejected calls. [Compiler notes](../../../docs/compiler.md) list the cases and storage costs.

## Variation and repeatability

The [per-batch analysis](order.json) reports ns per sample, overhead, throughput, first and last ten medians, order effects and outliers. The [analysis script](../../order.py) flags ratios outside ±25% of each case median. Sessions A and B had 11 and 8 such pairs. All were retained. No run needed sub-floor recalibration. Clocks and thermal conditions were uncontrolled. Pinning both runners cannot exclude other work on the same physical core.

P2's first to last ten median ratios fell from 0.546 to 0.488 in A and from 0.548 to 0.450 in B. S2 rose from 0.802 to 0.886 and from 0.972 to 1.034. To check whether starting near the beginning of the session affected the decision, we reran all ten cases from C3 back to P2, retaining the same per-case pair order. In that run P2 was 0.536 then 0.534, and S2 was 0.952 then 0.915. All ten cleared the gates again. There were 22 flagged pairs in this repeat, including large P3 spikes on both sides. Across the three fast runs the highest median for either pair order alone was 1.0042×. These checks support the pass decisions. The precise size of the timing differences remains sensitive to system activity.

The strict diagnostic had a 31% first-to-last increase in the P2 ratio and was run once. It provides no separate repeated qualification. The B2 medians also varied across sessions. Its full records appear below.

## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. The fast A and B sessions form the primary pair. The reverse session independently checks their decisions.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.749 | 1.404 | 1335.1 | 712.2 | 0.5206 | 0.4927–0.5459 | 0.6337 | 1.10 | within |
| P3 | 1.570 | 5.309 | 637.0 | 188.3 | 0.3002 | 0.2901–0.3080 | 0.2874 | 1.10 | within |
| S2 | 1.715 | 2.176 | 583.2 | 459.6 | 0.8062 | 0.7865–0.8276 | 0.7755 | 1.10 | within |
| S3 | 3.029 | 3.659 | 330.1 | 273.3 | 0.8266 | 0.8131–0.8395 | 0.7922 | 1.10 | within |
| F2 | 3.309 | 8.819 | 302.2 | 113.4 | 0.3741 | 0.3693–0.3773 | 0.3838 | 1.10 | within |
| F3 | 5.470 | 17.769 | 182.8 | 56.3 | 0.3145 | 0.3065–0.3185 | 0.3994 | 1.10 | within |
| R3 | 7.272 | 21.587 | 137.5 | 46.3 | 0.3384 | 0.3341–0.3424 | 0.3519 | 1.10 | within |
| T2 | 4.184 | 9.010 | 239.0 | 111.0 | 0.4629 | 0.4490–0.4674 | 0.4812 | 1.25 | within |
| H2 | 5.649 | 9.657 | 177.0 | 103.6 | 0.5980 | 0.5755–0.6106 | 0.6209 | 1.25 | within |
| C3 | 5.375 | 17.673 | 186.0 | 56.6 | 0.3046 | 0.3019–0.3116 | 0.2793 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.661 | 1.306 | 1513.6 | 765.6 | 0.5097 | 0.4584–0.5371 | 0.5139 | 1.10 | within |
| P3 | 1.339 | 3.732 | 746.6 | 268.0 | 0.3622 | 0.3508–0.3740 | 0.3515 | 1.10 | within |
| S2 | 1.598 | 1.636 | 625.9 | 611.1 | 0.9757 | 0.9616–1.0067 | 0.9332 | 1.10 | within |
| S3 | 2.862 | 3.307 | 349.4 | 302.4 | 0.8617 | 0.8370–0.8930 | 0.9040 | 1.10 | within |
| F2 | 2.807 | 7.968 | 356.3 | 125.5 | 0.3631 | 0.3530–0.3805 | 0.3676 | 1.10 | within |
| F3 | 5.448 | 20.849 | 183.6 | 48.0 | 0.2628 | 0.2566–0.2691 | 0.2787 | 1.10 | within |
| R3 | 7.339 | 20.644 | 136.3 | 48.4 | 0.3574 | 0.3371–0.3650 | 0.3592 | 1.10 | within |
| T2 | 3.776 | 8.149 | 264.8 | 122.7 | 0.4611 | 0.4478–0.4704 | 0.4720 | 1.25 | within |
| H2 | 5.620 | 13.074 | 177.9 | 76.5 | 0.4274 | 0.4085–0.4356 | 0.5012 | 1.25 | within |
| C3 | 5.075 | 16.148 | 197.1 | 61.9 | 0.3135 | 0.3048–0.3247 | 0.3018 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.517 | 17.158 | 153.4 | 58.3 | 0.3819 | 0.3706–0.3939 | 0.3929 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 6.116 | 22.935 | 163.5 | 43.6 | 0.2625 | 0.2513–0.2709 | 0.2818 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.601 | 1.387 | 1662.5 | 721.0 | 0.4350 | 0.4037–0.4842 | 0.5697 | 1.10 | within |
| P3 | 1.432 | 4.350 | 698.1 | 229.9 | 0.3270 | 0.3194–0.3368 | 0.3189 | 1.10 | within |
| S2 | 1.660 | 1.669 | 602.3 | 599.1 | 0.9847 | 0.9743–1.0179 | 0.9408 | 1.10 | within |
| S3 | 2.720 | 3.413 | 367.6 | 293.0 | 0.8036 | 0.7696–0.8262 | 0.7419 | 1.10 | within |
| F2 | 2.752 | 11.560 | 363.4 | 86.5 | 0.2305 | 0.2237–0.2479 | 0.2589 | 1.10 | within |
| F3 | 5.285 | 16.423 | 189.2 | 60.9 | 0.3198 | 0.3120–0.3253 | 0.3168 | 1.10 | within |
| R3 | 6.191 | 16.337 | 161.5 | 61.2 | 0.3695 | 0.3645–0.3828 | 0.3412 | 1.10 | within |
| T2 | 3.521 | 15.703 | 284.0 | 63.7 | 0.2231 | 0.2168–0.2315 | 0.2566 | 1.25 | within |
| H2 | 4.891 | 9.699 | 204.4 | 103.1 | 0.5174 | 0.4989–0.5365 | 0.5062 | 1.25 | within |
| C3 | 5.054 | 15.643 | 197.9 | 63.9 | 0.3214 | 0.3148–0.3306 | 0.3086 | 1.10 | within |

### Fast confirmation in reverse workload order

[Pairs](reverse/timings.csv) · [Report](reverse/timing-report.json) · [Manifest](reverse/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 0.775 | 1.469 | 1290.0 | 680.8 | 0.5311 | 0.5118–0.5439 | 0.4473 | 1.10 | within |
| P3 | 1.651 | 4.636 | 605.6 | 215.7 | 0.3546 | 0.3323–0.3688 | 0.3896 | 1.10 | within |
| S2 | 1.783 | 1.926 | 560.9 | 519.1 | 0.9264 | 0.9099–0.9444 | 0.6886 | 1.10 | within |
| S3 | 2.999 | 4.025 | 333.4 | 248.5 | 0.7464 | 0.7319–0.7618 | 0.3806 | 1.10 | within |
| F2 | 3.335 | 8.330 | 299.9 | 120.0 | 0.3987 | 0.3923–0.4088 | 0.4118 | 1.10 | within |
| F3 | 5.237 | 19.960 | 190.9 | 50.1 | 0.2624 | 0.2536–0.2664 | 0.2626 | 1.10 | within |
| R3 | 6.733 | 19.467 | 148.5 | 51.4 | 0.3420 | 0.3345–0.3519 | 0.3550 | 1.10 | within |
| T2 | 3.512 | 7.638 | 284.7 | 130.9 | 0.4569 | 0.4414–0.4677 | 0.4667 | 1.25 | within |
| H2 | 4.869 | 8.177 | 205.4 | 122.3 | 0.5970 | 0.5623–0.6251 | 0.5751 | 1.25 | within |
| C3 | 4.956 | 16.081 | 201.8 | 62.2 | 0.3082 | 0.3055–0.3133 | 0.3067 | 1.10 | within |

## Reproduction

Follow the [Windows setup and build steps](../../reference/README.md) from the repository root with the source revision above. Keep the candidate binary unchanged between sessions. Use a fresh destination for each run and adjust processor selection to the topology when testing a different machine. Use these commands in PowerShell 7.

```powershell
python tools/verify.py --oracle
python probes/check.py
python bench/replay.py
python bench/quality.py .work/quality.json
python bench/timing.py .work/fast-a --cpu 6
python bench/timing.py .work/b2-a --cases B2 --cpu 6
python bench/timing.py .work/fast-b --cpu 6
python bench/timing.py .work/b2-b --cases B2 --cpu 6
python bench/timing.py .work/strict --profile strict --backend avx2 --isa avx2 --cpu 6
python bench/timing.py .work/reverse --cpu 6 --cases C3 H2 T2 R3 F3 F2 S3 S2 P3 P2
python bench/order.py .work/order.json .work/fast-a .work/fast-b .work/b2-a .work/b2-b .work/strict .work/reverse
```

The timing driver marks raw sessions diagnostic pending human review of workload and evidence. The archived manifests include the subsequent W classification, links and session cross-references. To repeat the short Grain-only experiment, build `babdf3a` separately, then run `python bench/compare_grids.py PATH_TO_PRIOR_CANDIDATE.exe .work/compare.json --cpu 6` with the newer build in the default location.
