# AVX2 bulk sampling

## Reuse within one fill

[Direct field loops](../src/batches.agni) select the operation before
entering the sample loop. Gradient, Euclidean distance, checkerboard
and white noise use a strip of at most 32 eight-lane packets. A strip
holds the horizontal contribution once while the other axes vary.
For a periodic grid both horizontal coordinates contribute before the
two vertical ones. White noise still hashes each axis in order.
Checkerboard parity toggles the sign bit of −1. The reduction for
gradient and distance keeps axis order and canonicalizes output zero.

Widths below eight use the existing short path. A final packet can
overlap the preceding packet, including when fewer than eight samples
remain after a full strip. Every repeated sample uses a valid coordinate
and writes the same value. Repeated extrema do not change min or max.
[Position validation](../src/bulk.agni) completes before any write.
When an AVX2 comparison fails, scalar checking resumes at the start of
that packet to preserve the first failing point and axis.

[Value noise](../src/generator_vectors.agni) checks for matching lattice
codes across 3D and 4D packets. Adding any given corner offset to equal
codes yields equal hashes, even for a collision between different cells.
It hashes an entire cube together and applies the original quintic
weights in x, y, z, w order. Mixed packets retain per-lane hashing.

## Cellular distances and lookups

The [shared search template](../tools/search.py) generates AVX2 searches
for site metadata, one distance or two distances. It emits adjacent
sites in x order. Zero jitter bypasses displacement normalization. The
four- and sixteen-lane kernels retain runtime rank selection.

Each unscaled direction component is an odd integer in [−255, 255].
Halving it makes the squares and their partial sums exact multiples of
one quarter below 65,536. The square root of the sum is exactly half
the rounded original length. Multiplication by two recovers that length
before dividing the jitter radius. Doubling the rounded quotient and
multiplying by a half component gives the same exact product before the
last rounding. This ordering also handles subnormal jitter.

[Dense strips](../src/stream.agni) hold x fixed for eight queries and
walk down y. For each z slice and y cell they store 9 or 27 vectors of
site displacements, each with four coordinate slots. The largest table
is 3,456 bytes. A change of y cell, depth, or horizontal packet requires
a fresh table. It belongs to one call and uses that call's seed. The
search still computes local coordinates, distances, rank ties, any
exterior checks and lookup positions for every query. The usual lookup
source receives the winning site in world coordinates.

The strip requires at least eight columns, four rows and a y step
smaller than one quarter of the feature size. Zero jitter, Minkowski,
4D and general graphs stay on the original traversal. The 3D nearest
distance alone also uses on-demand site construction because a tight
first-distance bound can exclude whole rows.

[Cellular tests](../tests/search_review.agni) check pointwise output,
extrema, ties, subnormal jitter and colliding lattice codes.
[Streaming tests](../tests/streaming.agni) check guard values, strip
widths, error order and [field-controlled warps](warp-kernels.md#single-layer-field-controlled-warps).
