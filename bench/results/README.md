# Original Grain measurements

The current numbers are in the [Agni 0.10.1 comparison](agni-0.10.1/README.md). The [Agni 0.10 comparison](agni-0.10/README.md) covers the step before it. Everything else in this folder is **historical**: it was measured with Agni 0.9.0 before the simplex support change and before the `strict` and `fast` profiles were removed.

The follow-up [N6 comparison](n6-rows/README.md) uses the optimized kernels and fixed processor affinity. The data below is the original OS-scheduled comparison.

**Every primary case missed its timing target in both fast sessions.**
The results cover revision `e62a195bf9a43c278e2b30b3c8aed8ca757fcb6e`,
Agni 0.9.0 Windows x64 Release and the direct ClangCL 22.1.3 Release
FastNoise2 v1.1.1 graph. Both selected AVX2 on an i9-13900K, Windows
11 build 26300. FastNoise2 permits FMA in fast mode. Grain evaluates
separate operations. Strict compares forced AVX2 without FMA. These
runs measure the pinned binaries. No result is a guarantee for another
revision, target or machine.

[Independent review](../../docs/benchmark-review.md) ·
[Build settings](reference-build.json) · [Quality](quality.json) ·
[Reproduction](../reference/README.md) ·
[Order effects and throughput](order-and-throughput.json)

W denotes equivalent work with different sample values. Quality checks
compare eight additional seeds, moments, lag and directional correlations,
spectral bands, first differences and repeated planes. The 3D simplex rank
edge had a small discontinuity on both implementations when these results
were recorded. Grain has since [narrowed the support](../../docs/numerics-v1.md#continuity),
so its simplex rows describe the deleted generator. See [fast](rank-edge-fast.txt)
and [strict](rank-edge-strict.txt) reference samples. All comparisons against
Grain strict scalar on the timed shapes and three seeds had zero bit
differences for Grain strict portable4, strict AVX2 and fast auto. The
maximum, RMS and p99 absolute errors on that corpus are therefore zero.
Strict reference SSE2 and AVX2 also matched each other on this corpus.

Times are medians in ns per output sample. The paired median ratio
uses 30 Grain/FastNoise2 batch pairs, with a 10,000-resample percentile
interval. The p95 ratio divides the individual nearest-rank batch p95s.
Thresholds are 1.10, 1.25 for T2/H2 and 1.00 for the separate B2 stretch.
The tail ceiling is 1.35. Each primary interval lies above its limit.
No missing qualification evidence could turn these timings into a pass.

Windows scheduled all processes freely on this hybrid CPU under High
performance. Clocks and thermals were uncontrolled. Builds and tests
continued on this development host, including a short octave check during
session A. Investigate noise on an idle fixed-core host before attributing
small changes to code. The order analysis keeps all observations, marking
pairs outside ±25% of the paired median for inspection. It also reports
first/last ten medians, throughput (million samples/s) and paired overhead.
Each manifest retains warmup probes, calibration and first-call costs,
including any sub-floor attempts discarded as required by the contract.

## Additional evidence

- The [follow-up replay](replay.json) checked the subsequent release
  build `ada01ea8` with recipe support. All 6,293,091 samples per path
  matched the original full-field SHA-256 receipts for the three timing
  seeds and eleven cases on fast auto and strict scalar, portable4 and
  AVX2. The eight-seed quality screen reproduced the earlier statistics
  exactly. The paired times remain those of the original binary.
- [Allocation probes](https://github.com/willramanand/grain/blob/c43ecf827be8ff64fd7e2d703a25c098f2fa4c06/probes/evidence.json) recorded allocations
  during control and preparation, and none at the instrumented entry
  points during cold, warm or rejected calls. This is a separate probe.
- [Supplementary diagnostics](../reference/README.md#additional-diagnostics)
  cover narrow widths, positions, points, octave counts, cache rotation,
  worker partitions and a synthetic classification pass.
- [N2 checkpoint](n2-p2/timings.csv) measured the earlier AVX2 Perlin
  slice. Its 2.578 median ratio and 2.247 tail ratio missed the target.
  Only the binary digest and library commit were captured for that version.
  Its adapter lacked the later per-seed range checks. Treat the slower
  general prepared P2 result below as a regression to investigate under
  identical host conditions.
- [C bulk calibration](abi/timing-report.json) measures upstream C over
  direct C++ on the same object and buffer. In the [raw CSV](abi/abi.csv)
  the G column means C, F means C++. This is a separate diagnostic.
- The standard upstream build offers SSE2 as its lowest x64 implementation.
  A forced scalar request exited 2, so a scalar-to-scalar ratio is unavailable.
- See the loop inspection in the [review](../../docs/benchmark-review.md).
  Priorities are floor and integer conversion lowering, the cost of the
  spatial mixer, register spills and scalar tails on odd rows. The measured
  ratios alone cannot isolate any one cause.

### Fast session A

[Raw pairs](fast-a/timings.csv) · [Manifest](fast-a/run-manifest.json) · [Arithmetic](fast-a/timing-report.json)

| Case | Class | Grain ns/sample | FN2 ns/sample | Ratio | 95% interval | p95 ratio | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | W | 11.619 | 3.605 | 3.168 | 3.082–3.358 | 3.672 | Miss |
| P3 | W | 18.537 | 10.175 | 1.826 | 1.792–1.858 | 1.772 | Miss |
| S2 | W | 15.402 | 5.202 | 2.966 | 2.781–3.390 | 2.485 | Miss |
| S3 | W | 18.397 | 9.171 | 1.922 | 1.806–2.166 | 2.139 | Miss |
| F2 | W | 62.043 | 21.890 | 2.848 | 2.814–2.868 | 2.801 | Miss |
| F3 | W | 73.339 | 40.923 | 1.787 | 1.763–1.814 | 1.812 | Miss |
| R3 | W | 91.514 | 51.079 | 1.806 | 1.786–1.814 | 1.919 | Miss |
| T2 | W | 62.653 | 21.561 | 2.878 | 2.835–2.913 | 2.660 | Miss |
| H2 | W | 70.813 | 23.125 | 2.951 | 2.886–2.999 | 2.724 | Miss |
| C3 | W | 72.878 | 40.705 | 1.794 | 1.783–1.804 | 1.788 | Miss |

### Fast session B

[Raw pairs](fast-b/timings.csv) · [Manifest](fast-b/run-manifest.json) · [Arithmetic](fast-b/timing-report.json)

| Case | Class | Grain ns/sample | FN2 ns/sample | Ratio | 95% interval | p95 ratio | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | W | 10.364 | 3.282 | 3.162 | 3.133–3.171 | 3.111 | Miss |
| P3 | W | 17.871 | 9.720 | 1.845 | 1.828–1.857 | 1.875 | Miss |
| S2 | W | 10.682 | 3.651 | 2.918 | 2.899–2.948 | 2.931 | Miss |
| S3 | W | 15.366 | 7.878 | 1.965 | 1.952–1.972 | 1.911 | Miss |
| F2 | W | 60.481 | 21.304 | 2.834 | 2.824–2.854 | 2.850 | Miss |
| F3 | W | 71.628 | 40.049 | 1.793 | 1.784–1.812 | 1.773 | Miss |
| R3 | W | 90.651 | 50.288 | 1.807 | 1.792–1.817 | 1.805 | Miss |
| T2 | W | 69.031 | 23.993 | 2.887 | 2.710–2.925 | 3.529 | Miss |
| H2 | W | 68.962 | 23.306 | 2.910 | 2.838–2.973 | 3.441 | Miss |
| C3 | W | 75.810 | 43.102 | 1.800 | 1.777–1.820 | 1.778 | Miss |

### B2 stretch A

[Raw pairs](b2-a/timings.csv) · [Manifest](b2-a/run-manifest.json) · [Arithmetic](b2-a/timing-report.json)

| Case | Class | Grain ns/sample | FN2 ns/sample | Ratio | 95% interval | p95 ratio | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | W | 124.119 | 44.097 | 2.775 | 2.735–2.813 | 2.931 | Miss |

### B2 stretch B

[Raw pairs](b2-b/timings.csv) · [Manifest](b2-b/run-manifest.json) · [Arithmetic](b2-b/timing-report.json)

| Case | Class | Grain ns/sample | FN2 ns/sample | Ratio | 95% interval | p95 ratio | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| B2 | W | 121.519 | 44.163 | 2.757 | 2.739–2.776 | 2.748 | Miss |

### Strict, forced AVX2

[Raw pairs](strict-matched/timings.csv) · [Manifest](strict-matched/run-manifest.json) · [Arithmetic](strict-matched/timing-report.json)

| Case | Class | Grain ns/sample | FN2 ns/sample | Ratio | 95% interval | p95 ratio | Result |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| P2 | W | 10.698 | 3.682 | 2.884 | 2.841–2.925 | 2.831 | Miss |
| P3 | W | 18.532 | 10.039 | 1.848 | 1.822–1.892 | 1.462 | Miss |
| S2 | W | 10.964 | 3.961 | 2.762 | 2.742–2.784 | 2.482 | Miss |
| S3 | W | 16.218 | 7.739 | 2.047 | 1.986–2.125 | 1.647 | Miss |
| F2 | W | 76.364 | 29.783 | 2.605 | 2.546–2.796 | 2.494 | Miss |
| F3 | W | 76.276 | 42.229 | 1.793 | 1.752–1.826 | 1.667 | Miss |
| R3 | W | 93.796 | 52.434 | 1.796 | 1.769–1.817 | 2.132 | Miss |
| T2 | W | 67.860 | 25.327 | 2.573 | 2.529–2.660 | 2.482 | Miss |
| H2 | W | 73.993 | 28.532 | 2.648 | 2.525–2.729 | 2.649 | Miss |
| C3 | W | 113.244 | 56.183 | 1.784 | 1.670–1.853 | 1.573 | Miss |
