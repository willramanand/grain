# N6 first optimization pass

> **Historical.** Measured with Agni 0.9.0 before the simplex support change. Rows named `simplex` here time the old wide-support generator, which was deleted. Where a `continuous` row exists, it times the generator that is now called `simplex`. The `strict` and `fast` profiles no longer exist either. See the [Agni 0.10 comparison](../agni-0.10/README.md) for the current code.

**Nine of ten primary cases met the timing rules twice. H2 remained uncertain.** In the second fast session, the 17×17 tile's 95% interval reached 1.2549 against a limit of 1.25. Both B2 sessions passed the separate stretch rule. These records stay separate from the [next build](../n6-rows/README.md).

The candidate implements planar and volume gradient reuse and packed simplex tables. The measured source at `babdf3a` is identical to `b1569e6` for the library and benchmark application. Both programs ran on logical CPU 6 of the i9-13900K under Windows 11 build 26300, High performance, one worker, AVX2. Grain used Agni 0.9.0 Release. The reference used the [direct FastNoise2 v1.1.1 graph](../../reference/README.md) built with ClangCL. The [independent audit](../../../docs/n6-review.md#strip-and-table-build) supports equivalent work. [Quality](quality.json), [replay](replay.json), [allocation evidence](https://github.com/willramanand/grain/blob/2d3e9f1e7a87f950e0301483571b55aa202cc88d/probes/evidence.json) and [verification](https://github.com/willramanand/grain/blob/2d3e9f1e7a87f950e0301483571b55aa202cc88d/docs/verification.log) cover this build.

A separate [short before/after comparison](before-after.json) used both Grain executables on CPU 6 with the same inputs and output checks. Against `c43ecf8`, median paired time ratios across the eleven workloads ranged from 0.168 to 0.424. These 12-pair diagnostics have a shorter warmup and no timing qualification role.

The [order analysis](order.json) retains all pairs. It flags 18 ratios in A and 13 in B beyond ±25% of the case median. In A, T2's Grain-first ratio was 16.5% higher than its reference-first ratio. In B, F2's last ten ratios had an 11.7% higher median than its first ten. Frequency, sibling activity and system activity were uncontrolled. No batches needed recalibration. We revisited the scalar y-coordinate setup and repeated the full suite with a new executable.


## Per-case measurements

Times are median nanoseconds per output sample. Throughput is millions of samples per second. Each ratio is the median of 30 paired Grain / FastNoise2 times. Lower is faster. The [supplied scorer](../../Grain-Benchmark-Kit/score.py) uses 10,000 bootstrap draws per primary case. The upper endpoint must meet the case limit and the separate nearest-rank p95 ratio must be at most 1.35. B2 uses the same arithmetic in a [separate summary](../../timing.py). The single strict run is diagnostic. Only the two fast automatic primary runs count toward the ten-case qualification.

### Fast A

[Pairs](fast-a/timings.csv) · [Report](fast-a/timing-report.json) · [Manifest](fast-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 1.284 | 1.395 | 778.8 | 716.6 | 0.9140 | 0.8930–0.9352 | 0.8995 | 1.10 | within |
| P3 | 1.582 | 4.517 | 631.9 | 221.4 | 0.3529 | 0.3461–0.3582 | 0.3404 | 1.10 | within |
| S2 | 1.682 | 1.779 | 594.6 | 562.0 | 0.9399 | 0.9219–0.9794 | 0.9580 | 1.10 | within |
| S3 | 3.021 | 3.647 | 331.0 | 274.2 | 0.8358 | 0.7964–0.8551 | 0.7266 | 1.10 | within |
| F2 | 6.595 | 8.909 | 151.6 | 112.2 | 0.7571 | 0.7419–0.8073 | 0.8226 | 1.10 | within |
| F3 | 5.451 | 17.819 | 183.5 | 56.1 | 0.3067 | 0.2984–0.3236 | 0.3342 | 1.10 | within |
| R3 | 7.328 | 23.095 | 136.5 | 43.3 | 0.3159 | 0.3075–0.3281 | 0.3277 | 1.10 | within |
| T2 | 7.391 | 9.935 | 135.3 | 100.7 | 0.7666 | 0.7163–0.8072 | 0.6333 | 1.25 | within |
| H2 | 10.136 | 9.347 | 98.7 | 107.0 | 1.0884 | 1.0547–1.0963 | 1.1578 | 1.25 | within |
| C3 | 5.370 | 21.195 | 186.2 | 47.2 | 0.2534 | 0.2438–0.2653 | 0.2561 | 1.10 | within |

### Fast B

[Pairs](fast-b/timings.csv) · [Report](fast-b/timing-report.json) · [Manifest](fast-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 1.300 | 1.394 | 769.4 | 717.2 | 0.9254 | 0.9009–0.9416 | 0.9855 | 1.10 | within |
| P3 | 1.550 | 4.377 | 645.2 | 228.5 | 0.3574 | 0.3487–0.3677 | 0.3953 | 1.10 | within |
| S2 | 1.673 | 1.746 | 597.6 | 572.8 | 0.9818 | 0.9596–1.0079 | 1.0716 | 1.10 | within |
| S3 | 2.971 | 3.623 | 336.5 | 276.0 | 0.8312 | 0.8168–0.8496 | 0.8318 | 1.10 | within |
| F2 | 6.465 | 8.635 | 154.7 | 115.8 | 0.7796 | 0.7383–0.8042 | 0.8031 | 1.10 | within |
| F3 | 4.820 | 15.303 | 207.5 | 65.3 | 0.3184 | 0.3123–0.3278 | 0.3206 | 1.10 | within |
| R3 | 6.756 | 21.054 | 148.0 | 47.5 | 0.3183 | 0.3097–0.3280 | 0.3225 | 1.10 | within |
| T2 | 6.224 | 7.081 | 160.7 | 141.2 | 0.8635 | 0.8430–0.8873 | 0.7604 | 1.25 | within |
| H2 | 8.618 | 6.881 | 116.0 | 145.3 | 1.2091 | 1.1860–1.2549 | 1.2862 | 1.25 | uncertain |
| C3 | 4.840 | 14.842 | 206.6 | 67.4 | 0.3186 | 0.3019–0.3271 | 0.3045 | 1.10 | within |

### B2 A

[Pairs](b2-a/timings.csv) · [Report](b2-a/timing-report.json) · [Manifest](b2-a/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 13.573 | 17.775 | 73.7 | 56.3 | 0.7720 | 0.7526–0.7795 | 0.7431 | 1.00 | within |

### B2 B

[Pairs](b2-b/timings.csv) · [Report](b2-b/timing-report.json) · [Manifest](b2-b/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | 12.419 | 15.211 | 80.5 | 65.7 | 0.8060 | 0.7961–0.8298 | 0.7772 | 1.00 | within |

### Strict, forced AVX2

[Pairs](strict/timings.csv) · [Report](strict/timing-report.json) · [Manifest](strict/run-manifest.json)

| Case | Grain ns | FN2 ns | Grain M/s | FN2 M/s | Ratio | 95% interval | p95 ratio | Limit | Decision |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | 1.219 | 1.375 | 820.4 | 727.2 | 0.8463 | 0.8153–0.8767 | 0.7868 | 1.10 | within |
| P3 | 1.401 | 3.515 | 713.9 | 284.5 | 0.4007 | 0.3900–0.4093 | 0.3842 | 1.10 | within |
| S2 | 1.446 | 1.448 | 691.5 | 690.5 | 0.9955 | 0.9644–1.0130 | 1.0632 | 1.10 | within |
| S3 | 2.726 | 3.352 | 366.9 | 298.3 | 0.8460 | 0.7964–0.8632 | 0.8314 | 1.10 | within |
| F2 | 6.353 | 9.562 | 157.4 | 104.6 | 0.6669 | 0.6505–0.7042 | 0.6894 | 1.10 | within |
| F3 | 4.955 | 13.632 | 201.8 | 73.4 | 0.3577 | 0.3489–0.3748 | 0.3445 | 1.10 | within |
| R3 | 6.298 | 16.723 | 158.8 | 59.8 | 0.3731 | 0.3567–0.3889 | 0.3287 | 1.10 | within |
| T2 | 6.175 | 17.122 | 161.9 | 58.4 | 0.3694 | 0.3603–0.3742 | 0.3996 | 1.25 | within |
| H2 | 8.953 | 11.637 | 111.7 | 85.9 | 0.7728 | 0.7545–0.8005 | 0.9221 | 1.25 | within |
| C3 | 4.969 | 15.590 | 201.2 | 64.1 | 0.3154 | 0.3021–0.3238 | 0.3078 | 1.10 | within |
