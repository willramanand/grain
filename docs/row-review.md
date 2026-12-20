# Independent review of AVX2 row batching

## Eligibility and release checks

Revision `c0cc9a4` supports **W, equivalent work** for the ten primary FastNoise2 comparisons and separate B2 stretch. The matched strict AVX2 run remains a diagnostic. The [previous review](hot-loop-review.md#fastnoise2-comparison-eligibility) covers the work mapping, contraction policies, different output fields and 3D simplex limitation. I compared the code with `b7069d2`. Only the AVX2 graph schedule changed in the library. The candidate, direct C++ reference and timed batch protocol were unchanged. This review covers eligibility, stored verification records and the Grain width comparison. It does not score new FastNoise2 sessions.

I verified the [replay](../bench/results/row-batches/replay.json) against local source, compiler and executable hashes. All 11 case entries agree with the [previous replay](../bench/results/hot-loops/replay.json), covering 6,293,091 samples per path. The [quality record](../bench/results/row-batches/quality.json) differs from its predecessor only in candidate hash. Both reference hashes matched the local binaries. No screening flags or within-library timing-corpus bit differences were recorded. I checked stored results without generating new fields.

LLVM objdump on candidate `4fdb9fcc742b` (SHA-256 prefix) showed four timed loops at image-relative addresses `0x22b00`, `0x2ae80`, `0x2c770` and `0x2d7e0`. Each retains three calls with seeds 0, 1337 and −1729, a decrement and a back edge. I found no packed single-precision fused multiply-add in the candidate.

## Grouping and memory

In [the small AVX2 schedule](../src/schedule8.agni), rows of one to eight samples use one vector each. Four rows can now share one graph traversal. The 35-row test needs nine traversals per plane instead of 35. Each plane restarts at row zero. Padded lanes repeat the last valid x, only active lanes write, and partial batches evaluate only their active rows. Longer rows still group across x. The large schedule still processes one vector at a time.

[Graph tests](../tests/vector_graphs.agni) compare scalar words, extrema and guards across heights 1–9 and widths 0–9, including nine-plane volumes. I ran the seven programs in an isolated checkout in dev and release both natively and with AVX2 and FMA masked during code review. All passed. I verified the [probe source hashes and hook data](../bench/results/row-batches/qualification-probe.json). All four control hooks registered events, and none did during cold, warm or rejected calls. That trace exercises a 17-wide small graph. A [subsequent probe](compiler.md#allocation-observations) covers the short-row branch directly.

## Ten width comparisons

I recomputed all 300 pairs in [the width diagnostic](../bench/results/row-batches/groups.json) at widths 1, 8, 17, 32 and 33 for G2 and G3. The old and new binaries used identical runner sources and matched on all three seed receipts and extrema. The eight shapes shared with the [earlier diagnostic](../bench/results/hot-loops/groups.json) also matched that session's outputs. All runners reported AVX2, aligned destinations, CPU mask `0x40` before and after each case and at least one second of warmup. The shortest batch was 35.4176 ms. No restart was recorded.

I matched every reported per-sample time and process-cycle median, paired time ratio and 95% interval, using 10,000 paired bootstrap draws with seed 712367 per case. All ten intervals fell below parity against **`72f7ca0`**. At width eight, G2 took 0.7705× the baseline time (0.7618–0.7741) and G3 took 0.8297× (0.7698–0.8543). The two revisions `b7069d2` and `c0cc9a4` were measured separately against that common baseline. Those runs cannot isolate the speedup from row batching alone.

The largest even-versus-odd median ratio shift was +2.34% for G2 width 33. The largest last-ten versus first-ten shift was +7.21% for G3 width one. These intervals describe a single session on a shared host with unlocked clocks, without a multiple-comparison adjustment. Process cycles include command handling.
