# Vector warps and SuperSimplex

Grain evaluates the components of a displacement together. Progressive
layers read the displaced point. Independent layers read the original
point at each frequency. The [packet implementation](../src/support.agni)
comes from [one width template](../tools/support.py). The [scalar
implementation](../src/generators.agni) remains the numerical reference.

## Portable four-lane execution

Preparation already recognizes an untransformed vector displacement
applied to Perlin, simplex, continuous simplex, value or SuperSimplex.
For these plans, [portable4](../src/batches.agni) loads the active
coordinate arrays, evaluates the vector once per layer and samples
the source at the displaced point. The loop keeps four coordinate
registers plus local intermediates. It avoids walking the graph
instruction list for each packet. Other graphs retain the full schedule.

Frequency and feature scale are applied with separate roundings.
Displacement components see the same coordinates at the start of a
layer. Seeds advance by four per layer with wrapping arithmetic.
The final partial packet repeats its last valid point and writes
only the requested elements.

[Position checks](../src/bulk.agni) accept a four-point group only
when every active coordinate is within the prepared bound. A failed
comparison, including one involving NaN, restarts scalar checking at
that group's first point. This preserves point and axis error order.
All validation completes before writing to the caller's buffer.

## Reusing gradient directions

For a grid packet, let each lane's base code be the seed plus the
unsigned wrapping sum of lattice indices times axis primes. A corner
adds the same offset in every lane. If the base codes match, all
directions match at every corresponding corner, even in the event of a
code collision. The fractional coordinates can still differ.

For a matching 3D or 4D AVX2 packet, one eight-lane operation computes
directions for all corners of an XYZ cube. The second cube in 4D adds
the W prime. Each corner component is broadcast to the sample lanes.
The weight for each lane retains its original X, Y, Z, W multiplication
order. Components accumulate in increasing corner-mask order. This
takes two batches of direction calculations in 4D instead of sixteen.
The actual cost includes the comparison, broadcasts and interpolation.

When two lattice codes occur in a 3D or 4D AVX2 packet, the kernel
checks every lane against the first and last codes. If these cover
the packet, each half of the vector holds four XY corners from one
code. A lane selects corner j or j + 4 using its original code.
This takes four batches of direction calculations in 4D. A third
code or an interior outlier between equal endpoints takes the
general path.

When all four portable4 codes match, one packet holds the four XY
corners of each plane. Other portable4 packets and the remaining
AVX2 cases compute the directions independently for each point.
They expose the four XY calculations to the compiler while retaining
the original interpolation order.

### Normalization

The direction components before normalization are odd integers. Halving
them gives nonzero half-integers between −127.5 and 127.5. The squared
length is a multiple of 1/4 at most 65,025. Its squares and every partial
sum fit exactly in binary32. The kernel can therefore compute the XY
and ZW squared lengths independently and add them before taking the
square root. Halving the inputs halves the length and doubles its
reciprocal. These power-of-two scalings stay within the normal range
and commute with rounding. The implementation retains square root and
division for each distinct direction it evaluates.

## SuperSimplex neighbor selection

The nearest-site search compares the squared distances of the ranked
prefixes. Earlier axes win coordinate ties and a strict comparison keeps
the first equally close prefix. Let `c` be the local coordinates at
that site, `D` the dimension and `t = 1 / (D + 1)`. In exact arithmetic
the squared distance after unskewing is

    q = sum(c[i]²) − t × sum(c[i])²

The centered coordinates are `r[i] = c[i] − t × sum(c)`. For a subset
of H axes, let s be the sum of their centered coordinates. The nearer
signed step reduces the squared distance by twice the absolute value of
s and adds the squared length of the step. Subtracting the support radius
squared, D × t, gives

    q + (H − 1) × (D − H) × t − 2 × abs(s)

In 3D and 4D, subsets with H equal to 1 or D have no middle term.
The remaining subsets have middle term (D − 2) × t. This gives two
cutoffs per point. A conservative margin of 0.0004 in squared distance
keeps the near-boundary candidates for the original corner calculation.
The test on absolute projection therefore subtracts 0.0002 from the
halved cutoff. The original signed step and direct weight computation
determine the actual contribution.

### Rounding margin

The bound is local to the already selected prefix. Both paths start
with the same binary32 coordinates. Each component of c is at most one
in magnitude. Stepping a subset increases the bound to two. The following
estimates use round-to-nearest binary32 with unit roundoff below 6 × 10⁻⁸.
Absolute errors from subnormal results are below 10⁻⁴⁴ per operation.

* A four-term sum of c has absolute error below 0.000001. For the
  squared distance, the sum of rounded squares has error below 0.0000013.
  Squaring the sum, multiplying by t and subtracting introduces less
  than 0.000005 additional error, including representation of t.
* A centered coordinate has error below 0.0000006. Adding up to four
  gives projection error below 0.000005. The extra arithmetic in the
  cutoff uses only bounded quantities of magnitude below five.
* For the stepped corner, the sum of components has magnitude at most
  eight. The absolute error including the step is below 0.000004.
  The unskew coefficient has magnitude at most 0.5. Each resulting
  component has error below 0.000004 including multiplication,
  subtraction and coefficient rounding. In 3D the transform with
  coefficient 0.5 bounds each component by three. In 4D the coefficient
  near 0.1382 bounds it by 2.56. Four squares and ordered weight
  subtractions give less than 0.00015 total absolute error. This loose
  bound suffices even after adding the prefix, cutoff and projection
  errors.

### Per-lane order

Each surviving subset sets a bit at its scalar mask index. A second
bitset records signs. Selecting and clearing the lowest set bit visits
subsets in ascending order independently in each lane. The four constant
axis masks select the axes belonging to that subset. A finished lane
has radius zero and cannot contribute. A 2D point has only three
candidate subsets, so the direct traversal remains in use.

The 4D lifted-root test runs separately. If the maximum projection onto
a root is at most 0.73, the squared distance after that step is at least
(2 − 0.73)² / 2 = 0.80645. This exceeds 0.8 by more than the rounding
margin. The kernel still evaluates the selected root with the original
weight calculation if any lane could contribute.

## Single-layer field-controlled warps

[Plan preparation](../src/program.agni) can fuse a single vector warp
whose amplitude is a constant or an untransformed lattice source. It
recognizes a range conversion followed by a constant multiplier, either
of which can be absent. Other control graphs retain the interpreter.

The [AVX2 evaluator](../src/stream.agni) samples the control and vector
at the original point with the original seed. Range conversion keeps
the subtraction, division, multiplication and addition in order, even
for a reversed range. The multiplier applies before each axis coefficient.
Each vector component multiplies its own coefficient before the offset is
added to the corresponding coordinate. Only then does the final source
receive the new point.

## Sampling the displaced field

[Simplex packets](../src/packets.agni) compute each corner from the
same lattice origin and the per-axis ranks. In a prefix of length K,
exactly the axes with rank less than K have advanced once. Each such
axis subtracts one from its local coordinate and adds its prime to
the corner code. Separate prefixes preserve the order of corner
contributions and remove the dependency on the previous corner's
updated coordinates.

The [vector bases](../tools/support.py) now use the same independent
prefix construction. Each fractional coordinate lies in [0, 1] with
positive zero for exact cancellation. Its binary32 word is therefore
nonnegative and ordered. The difference of two such words fits in
a signed 32-bit integer. Its sign promotes the later axis only when
strictly larger, preserving the earlier axis on ties. The 4D gradient
omits the axis encoded by the two most significant hash bits. OR, the
high bit itself and AND distinguish the three thresholds 1, 2 and 3.
The low three bits still supply the component signs.

[Grid regression tests](../tests/streaming.agni) cover matching and
mixed codes, layer modes and tails. [Support regression tests](../tests/support_review.agni)
exercise tied ranks, both signs of subset steps, the lifted-root cutoff,
the actual support boundary, component outputs and guard values.
See the [portable4 and gradient-grid results](../bench/results/portable-grid/README.md)
and [earlier SuperSimplex results](../bench/results/warps/README.md)
for observed costs and limitations.
