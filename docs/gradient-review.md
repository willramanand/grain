# Simplex gradient and corner review

Two builder–reviewer pairs covered 2D position dispatch and gradient
reuse, and 3D corner evaluation and register pressure. The measured
[revision](https://github.com/willramanand/grain/tree/a16a544) uses the
same numerical revision, scalar implementation, portable4 implementation,
graph schedule and Agni 0.9.0 compiler as
[the baseline](https://github.com/willramanand/grain/tree/3c7178e).

## 2D arbitrary positions

[Dispatch](../src/bulk.agni) checks all lengths and coordinates before
the first output store. Empty, single-point and scheduled calls retain
their previous handling. AVX2 now dispatches both simplex dimensions
separately. Both simplex grids already bypassed the generic eight-lane
evaluator, so its 2D simplex branch became unreachable. The new
[2D loop](../src/simplex.agni) loads only x and y. It processes full
groups of eight in input order and samples up to seven trailing
points with the scalar kernel.

### Bounds and addressing

1. For fewer than 256 complete groups, hash the three corners directly.
   At or above 2,048 points, take x and y minima and maxima over the
   complete groups only. The scalar tail never indexes a packed table.
   The size threshold is a performance choice. The table capacity is
   fixed by its representation.
2. Multiply the opposite corners of the bounding rectangle by the
   prepared positive scale, then apply the same skew and floor as
   scalar simplex. Every operation here is monotone in the inputs.
   The resulting cells bound all full groups even when the extrema
   occur at different points. Correlation can make the rectangle
   conservative and cause direct hashing.
3. Include both endpoint cells and the higher neighbor on each axis.
   An extent is the high floor minus the low floor plus two. These
   differences fit signed 32-bit arithmetic under the
   [input limits](numerics-v1.md). Both extents are at least two.
   Reject either extent above 32 before multiplying. If the area
   exceeds 64 vertices, use the direct evaluator.
4. Number the vertices in row-major order. For width `w` and cell
   `(i,j)`, the index is `(i − low_x) + w × (j − low_y)`. Performing
   this subtraction in wrapping arithmetic gives the same index
   even across zero. The three corners use offsets zero, either one
   or `w`, and `1 + w`. Including the higher neighbor bounds every
   lookup by 63.
5. Construct the same wrapping lattice keys, with the same seed and
   primes. Mix eight keys at a time with the existing `cpu::mix8`.
   The 2D gradient needs only the low three bits. Four bits per
   entry place vertex `n` in word `n mod 8` at bit `4 × floor(n/8)`.
   An AVX2 permutation and variable right shift select it. The two
   gradient permutations read only the low three bits. The 3D lookup
   uses the same helper and reads four bits. Higher bits are ignored.
   There is no change to displacement, attenuation, dot product or
   accumulation order.

### 3D ties and live values

[The 3D evaluator](../src/simplex.agni) prepares the second vertex's
displacements before evaluating the base contribution. This shortens
the lifetime of temporary values in the emitted loop. Contributions
are still evaluated and summed in the original order.

If y wins the largest-coordinate test, its step is first. Otherwise
x comes first when `u >= w` and z comes first when `u < w`. The last
step uses the opposite choice between x and z whenever y does not
come last. This preserves x, y, z tie priority and works with both
table offsets and direct hash increments. The discontinuity
that 3D simplex then had at rank boundaries was unaffected. A later
change of support [removed it](numerics-v1.md#continuity).

## Checks

- [Position tests](../tests/vector_graphs.agni) compare output words,
  bounds and guards against scalar evaluations at lengths 2,047,
  2,048 and 2,055. Unit and 7.3 feature sizes cover 8×8 rectangles
  in both signs, 5×12 and 12×5 rectangles, and a 5×13 fallback.
  They move an extreme point from the scalar tail to the last full
  group. Smaller cases cover adjacent rank words and error priority.
- [Coherence tests](../tests/coherence.agni) exercise the three
  adjacent rank-boundary pairs through both 3D table lookup and
  direct hashing. The [clean verification log](verification.log)
  covers both profiles and masked CPU features. The independent
  oracle reported zero changed words across 8,316,672 comparisons,
  including repeated inputs across backends, profiles and builds.
- The [allocation control](../probes/evidence.json) fired. Cold calls,
  33,000 warm fills and 1,000 rejected requests had no observed
  allocator or Windows heap events. The 2D table uses a 256-byte
  temporary key array within the existing 1,024-byte maximum for
  local arrays. Caller workspace remains zero.

## Benchmark integrity

The [work mapping](benchmark-review.md) remains **W, equivalent work**.
Grain and FastNoise2 produce different fields. Only uniform grids
count toward FastNoise2 qualification. All positions and sparse
diagnostics compare Grain builds. The [release replay](../bench/results/gradients/replay.json)
matched all 11 [previous workloads](../bench/results/strips/replay.json)
with 6,293,091 samples per path. The [quality record](../bench/results/gradients/quality.json)
changed only in candidate digest.

LLVM objdump showed four batch loops at image-relative addresses
`0x25ca0`, `0x2e090`, `0x2f7f0` and `0x30860`. Each retained three calls
with seeds 0, 1337 and −1729, a decrement and a back edge. The inspected
release executable contained no scalar or packed single-precision
fused multiply-add instruction. The [report](../bench/results/gradients/README.md)
separates code generation measurements from elapsed times.
