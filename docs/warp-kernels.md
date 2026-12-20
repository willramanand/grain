# Vector warps and SuperSimplex

Grain evaluates the components of a displacement together. Progressive
layers read the displaced point. Independent layers read the original
point at each frequency. The [packet implementation](../src/support.agni)
comes from [one width template](../tools/support.py). The [scalar
implementation](../src/generators.agni) remains the numerical reference.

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

For different base codes the AVX2 kernel evaluates each direction per
sample. It exposes four independent XY calculations to the compiler.
The code keeps the square root and division for normalization. Only
validated finite coordinates reach the hardware floor operations.
Portable4 and the sixteen-lane implementation retain their vector floor.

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

## Sampling the displaced field

[Simplex packets](../src/packets.agni) compute each corner from the
same lattice origin and the per-axis ranks. In a prefix of length K,
exactly the axes with rank less than K have advanced once. Each such
axis subtracts one from its local coordinate and adds its prime to
the corner code. Separate prefixes preserve the order of corner
contributions and remove the dependency on the previous corner's
updated coordinates.

[Grid regression tests](../tests/streaming.agni) cover matching and
mixed codes, layer modes and tails. [Support regression tests](../tests/support_review.agni)
exercise tied ranks, both signs of subset steps, the lifted-root cutoff,
the actual support boundary, component outputs and guard values.
See the [measurement report](../bench/results/warps/README.md) for
observed costs and limitations.
