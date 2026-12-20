# Simplex validation and tile selection

Two builder and reviewer pairs investigated planar and volume kernels
against [the previous build](https://github.com/willramanand/grain/tree/83746bc).
The [measured code](https://github.com/willramanand/grain/tree/0cf7e25)
keeps the revision 1 field, hash, rank comparisons, corner functions,
summation order, serialized recipes and caller workspace unchanged.

## Position arrays

[Bulk dispatch](../src/bulk.agni) checks all lengths before indexing.
Empty and single-point calls retain their original behavior. In a 3D
AVX2 group the x, y and z validity masks now share one reduction.
If any component fails, validation resumes at the start of that group
in point order, checking x before y before z. This recovers the first
offending axis.

For at least 2,048 planar simplex positions, [scan2](../src/simplex.agni)
computes the bounds while validating each complete vector. Ordered
absolute-value checks reject NaNs, infinities and coordinates beyond
the prepared limit before updating extrema. Invalid input returns
no rectangle. Scalar checks resume at the failed group's first point
and the output remains untouched. A scalar tail is validated separately.
The table never serves that tail.

Previously large fills made a validation pass, a bounds pass and an
evaluation pass over both coordinate arrays. Validation now supplies
the rectangle to the existing [packed gradient lookup](gradient-review.md).
This saves one full read of both input arrays even when the region is
too large and the evaluator hashes all three corners directly. A compact
region can still use one 64-entry table. Short fills skip the bounds work.

[The tests](../tests/vector_graphs.agni) check invalid data at the first
vector, the last vector, the vector-to-tail boundary and within the tail.
They cover both signs of out-of-domain values, negative infinity, NaN,
same-point axis precedence and earlier y versus later x. They check all
output sentinels and preserve the previous exact scalar checks for
2,047, 2,048 and 2,055 points.

## Grid tiles

Direct sparse 2D strips retain the existing dispatch. In the other
[AVX2 grid loops](../src/simplex.agni), the largest step among axes
with multiple samples is multiplied by the prepared scale. A singleton's
step is immaterial. The selected side is a traversal choice only.

| Largest scaled step | Side |
|---|---:|
| Up to 1/64 | 64 |
| Above 1/64 through 1/32 | 32 |
| Above 1/32 through 1/16 | 16 |
| Above 1/16 | 64 |

The two middle ranges previously traversed 64 samples per axis.
At a two-unit step with feature size 64, those tiles cover 1.96875
units per axis before skew. The 3D skew stretches the diagonal span
to 3.9375. Four vertices per axis cannot cover that range including
upper neighbors for a full tile. A 32-wide tile spans 0.96875 per
axis and 1.9375 on the skewed diagonal. At a four-unit step the
16-wide choice spans 0.9375 and 1.875 respectively. In both dimensions
smaller tiles can replace per-corner mixing with table lookups.

These estimates guide tile size only. The exact floored endpoints
still control every lookup. Positive spacing, positive scale and
monotone skew bound all intermediate points. Each axis must span at
most two cells beyond the lower cell. Adding one for the upper neighbor
then fits indices 0 through 3. If any check fails, the evaluator uses
the full mixer. A tile without a complete x vector skips table setup
because the tail always uses direct hashing.

Sides are multiples of eight and at most 64. The column cache still
holds every group including a possible padded one. Tile starts and ends
use the original global indices. Padding repeats the last valid input,
preserving extrema. Stores use the full grid row and plane strides.
[Coherence tests](../tests/coherence.agni) exercise 35 × 34 × 33 grids,
mixed-sign origins, offsets and unequal tails at steps 2, 2.5, 4 and
4.125. A step of 5 along one axis retains coverage of direct hashing
followed by a cached partial tile.

## Verification and scope

The [verification log](verification.log) covers a clean build, both
profiles, masked AVX2 and FMA, the independent oracle and frozen replay.
[Allocation evidence](../probes/evidence.json) matched in both checkouts.
A positive control registered allocator activity. The probe saw no heap
events for the tested cold calls, 33,000 warm fills and 1,000 rejected
requests. Local array limits and caller scratch requirements are unchanged.

The [quality results](../bench/results/adaptive/quality.json) match the
previous run apart from the executable digest. [Release replay](../bench/results/adaptive/replay.json)
matched all eleven workloads. The [benchmark review](benchmark-review.md)
still classifies the FastNoise2 comparison as equivalent work with
different fields. Qualification uses the supplied uniform grids only.
The [measurements](../bench/results/adaptive/README.md) distinguish
changes in elapsed time from static loop counts.

The [documented 3D rank-boundary jump](numerics-v1.md) remains part
of revision 1. Changing support or including additional corners would
change existing samples. These optimizations preserve those words.
