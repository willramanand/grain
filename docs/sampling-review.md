# Simplex sampling review

## Scope and comparison

The 3D lane reviewed arbitrary positions and volume traversal. The 2D lane reviewed sparse strips and tile boundaries. Each had a builder and a separate reviewer. [Revision bb0bdb3](https://github.com/willramanand/grain/tree/bb0bdb3) changes the AVX2 traversal and the description of its local storage. The scalar kernels, portable4 implementation, schedule, compiler, benchmark runner source and FastNoise2 reference are unchanged from [the baseline](https://github.com/willramanand/grain/tree/cef3da3).

The [workload mapping](benchmark-review.md) remains **W, equivalent work**. The two libraries use different noise functions. The FastNoise2 contract compares uniform grids, with a separate B2 stretch comparison. Sparse grids, partial rows and position fills in [the Grain comparisons](../bench/results/strips/README.md#grain-comparisons) use the older Grain binary as denominator. None of those extra shapes count toward the FastNoise2 score.

I checked the [replay](../bench/results/strips/replay.json) against the release executable and all source digests. All 11 workload receipts match the [previous release replay](../bench/results/row-batches/replay.json), including 6,293,091 output samples per path. The [quality data](../bench/results/strips/quality.json) changed only in candidate digest. The timing corpus had zero within-library bit differences in the tested comparisons. The [3D rank-boundary discontinuity](numerics-v1.md) still applies.

I inspected the release candidate with LLVM objdump. The four batch loops at image-relative addresses `0x24500`, `0x2c880`, `0x2e170` and `0x2f1e0` each retain three calls with seeds 0, 1337 and −1729, a decrement and a back edge. I found no scalar or packed single-precision fused multiply-add in the disassembly.

## Position validation and arithmetic

[Position dispatch](../src/bulk.agni) checks lengths first, handles an empty output and preflights coordinates before writing. The first invalid group is rechecked in point and axis order. The one-point scalar path and graph dispatch remain ahead of the AVX2 specialization. The general eight-lane evaluator has two callers. Grids already dispatch simplex separately and the new position dispatcher handles 3D simplex, so the previous 3D simplex branch there was unreachable.

Each full group loads x, y and z in input order, multiplies each by the prepared scale and calls the same direct eight-lane evaluator. Remaining points use the same scalar kernel and scale. Samples are finite with zero canonicalized to positive zero. Combining vector minima and maxima with the remaining scalar results gives the same extrema, including for fewer than eight inputs.

## Column reuse

A scaled coordinate depends on its axis, integer index and prepared scale. A tile now computes the x vectors once for every row and depth that consumes them. Sparse 2D fills use strips of up to 256 columns. Each new group advances the unscaled integer indices by eight. The allowed index range and the seven possible padding indices are exactly representable in binary32. The multiplication by step, addition of offset and multiplication by scale retain their order. Advancing an already scaled coordinate could accumulate rounding error.

For a tile of width at most 64, a nonzero remainder implies at most seven complete groups. The last partial vector therefore fits in the eight-entry array. Repeating the final valid index cannot change the extrema. A sparse row of at most eight samples uses one vector directly. Sparse widths 9–15 share one y broadcast between the full group and the remaining lanes. On that path the full group starts at column zero and the remainder starts at eight. Wider sparse rows use disjoint full-group slices, followed by a partial store if needed. The offset and length of every slice are bounded by the validated output length.

The [scratch table](recipes.md) counts at most 1,024 bytes of local arrays for 2D simplex and 256 bytes for 3D. The allocation control fired. The [probe](https://github.com/willramanand/grain/blob/3c7178e/probes/evidence.json) observed zero allocation or reallocation events during 31,000 warm fills and 1,000 rejected requests. This covers the sampled paths on this host. Stack frames and spills are separate.

The [first pass](../bench/results/sampling/README.md) processed a sparse 15-wide grid in two passes. It took 2.4% longer than the baseline on 35 rows. The 2D reviewer checked the revised loop and the tests for every width from 1 through 17, with both sparse dispatch conditions. The final build has its own complete set of measurements.

## Coverage

- [Grid tests](../tests/coherence.agni) check every tail length at the last tile slot, widths 255–271 and 511–527, non-dyadic steps and offsets, sparse selection through y alone, and axis limits. They compare output words, exact ranges and guards.
- [Position tests](../tests/vector_graphs.agni) cover lengths 0–97 for standalone simplex, both signs of a three-way tie, pairwise ties and invalid inputs.
- [Verification](verification.log) includes the seven standalone programs in development and release, also with AVX2 and FMA masked. The [independent oracle](../tests/oracle/README.md) reported zero changed sample words across 8,316,672 comparisons, counting repeated inputs across profiles, backends and builds.
