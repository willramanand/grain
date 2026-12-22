# Grain native numerical lineage 1

The executable definition is [kernel.agni](../src/kernel.agni). The independent
[fixture generator](../tests/oracle/reference.py) and [frozen values](../fixtures/native-v1.csv)
track this revision. The version covers every choice below. Changing any observable
result requires a new numerical revision. A seed and rendering request accompany a
recipe separately.

## Arithmetic and coordinates

Every float in the following equations is IEEE binary32. Round after each
operation to nearest with ties to even. Use left associativity for runs of sums,
differences and products, preserve subnormals, and do not contract multiply-adds.
Canonicalize scalar node output zeros to +0 by adding +0. Coordinate transforms
preserve the normal IEEE sign rules. Grain does not change the floating-point
environment. Flushing subnormals or changing rounding modes is outside the tested
contract. There is one arithmetic. Every backend must give the same bits, and the
tests compare them without a tolerance.

For each active axis, add local index to the signed integer origin first.
Compute `q = f32(global) * step + offset`. The integer conversion is exact in
the permitted inclusive range −1,048,576 through +1,048,576. Reconstruct every
sample from its global index, including vector lanes. The grid layout is
`x + nx * (y + ny * z)`. Points and independent position arrays supply q directly.

The step must be finite and positive, and the offset finite. For two or more
samples, require step ≥ 1e−30 and maximum absolute endpoint ≤ step × 2²².
The product before offset is bounded by step × 2²⁰. Its rounding error is at
most about 1/16 step, and the following addition contributes at most about 1/4
step. Their combined error stays below half a step, preventing adjacent
input coordinates from rounding together. This does not promise distinct
output values, especially after transformations. Empty axes still validate
their origin, step, offset and first coordinate.

A transform maps each coordinate to `q * scale + axis_offset` before sampling
its child. The plan propagates conservative limits in reverse through the
transforms and exposes the common symmetric input limit. Start from 2²⁴ and
restrict each leaf to 2²² divided by its largest octave scale. Transform
offsets consume part of this allowance. For nonzero scales, further reduce
remaining room by multiplying by 0.999999 before dividing by absolute scale.
Lattice inputs near 2²² may round by a few ulps. Even with 3D skew doubling
the extent and adding a corner, indices remain below 2²⁴ in magnitude, well
inside signed 32-bit range. Refuse out-of-domain inputs before writing.

## Spatial mixer and gradients

Interpret the signed 32-bit seed and each signed lattice index as its unsigned
two's-complement bits. Only the following additions and multiplications and
the octave seed advance wrap modulo 2³². Right shifts are logical. Set Z to
zero in 2D. For each corner independently, use

```text
code = seed + X * 0x9e3779b1 + Y * 0x85ebca77 + Z * 0xc2b2ae3d
h = (code xor (code >> 16)) * 0x7feb352d
h = (h    xor (h    >> 15)) * 0x846ca68b
h =  h    xor (h    >> 16)
```

Incrementing a coordinate by one adds its multiplier to the unmixed code.
The finalizer uses the lowbias32 integer mix. A 32-bit spatial code admits
collisions. Never use a code as a unique location identifier.

* In 2D start with the ordered pair of binary32 values `0x3f6c835e` and
  `0x3ec3ef15` (cosine and sine of π/8). Swap the pair if bit 2 is set.
  Negate the first component for bit 0 and the second for bit 1.
  The dot product at displacement (x,y) is `x * gx + y * gy`.
* In 3D select (x,y) for h < 0x55555555, (x,z) for the next interval up to
  but excluding 0xaaaaaaaa, and (y,z) otherwise. Negate the first selected
  displacement for bit 0 and the second for bit 1, then add them. These are
  12 face-diagonal gradients of length √2.

## Perlin

Floor each scaled coordinate using mathematical floor. Subtract the floor
to obtain t along each axis. Evaluate each of the 4 or 8 gradients against
the displacement t minus its corner's zero-or-one offset. For each axis,
interpolate lower a and upper b as `a + fade(t) * (b - a)` using
`fade(t) = t * t * t * (t * (t * 6 - 15) + 10)`. Finish x before y, then z.
Multiply the result by `0x3fb504f3` (√2) in 2D or `0x3f770a3d` (0.965) in 3D.

## Simplex

Use the classic triangular lattice in 2D and the reflected tetrahedral
variant in 3D. This matches the dimensional skew families of the pinned
comparator. Gradient selection and arithmetic order can differ.

In 4D use F = 0.309017, G = 0.138197, R = 0.5 and gain 62 with the same
steps and one more corner.

| Parameter | 2D | 3D |
|---|---|---|
| Skew factor F | 0x3ebb67af | 0x3eaaaaab |
| Unskew or reflection factor G | 0x3e58658c | 0x3f000000 |
| Squared radius R | 0x3f000000 | 0x3f000000 |
| Gain | 100 | 76 |

Add the same skew `sum(coordinates) * F` to each coordinate. Floor the
skewed coordinates to find the base lattice index. Subtract those floors
to obtain the fractional vector d. Rank d from largest to smallest, using
x before y before z on ties. Start the indicator c at all zeroes. For each
successive corner, set the next ranked axis to one. End at all ones.

For each corner use its gradient at base + c. Let `r = d - c` and
`p = r - sum(r) * G` componentwise. Compute t by subtracting the squared
components of p from R in x,y,z order and taking the maximum with zero.
With `s = t * t`, contribute `s * s * dot(gradient,p)`. Sum in corner order,
then multiply by gain.

### Continuity

The selected simplex changes where two skewed fractions are equal or where
one of them reaches an integer. In unskewed space, the corner that is
exchanged there lies exactly √½ from the shared face in 3D and 4D. A squared
radius of ½ therefore gives it zero weight on that face, as well as zero
first, second and third derivatives. `Noise::simplex` uses that radius and
has no jumps beyond rounding. The vector bases `.simplex_matrix` and
`.simplex_outer` use the same radius and share the property.

**Removed support.** An earlier 3D and 4D simplex, and both simplex vector
bases, used a squared radius of 0.6. That leaves a weight of up to 0.1⁴ on
the face, so the sample jumped wherever the selected simplex changed. The
largest measured jumps are in the table below. Those generators were
deleted. Their [recipe numbers are retired](recipes.md#retired-numbers), so
no surviving recipe changed its samples and this revision still applies.

**Bound on a step.** The [boundary test](../tests/boundaries.agni) bisects
to pairs of adjacent floats on opposite sides of a change. It covers 24,576
crossings in 3D and 4D with four feature sizes and three seeds, using point
sampling and every available bulk backend. Each pair must differ by less
than 2⁻¹¹ ≈ 0.00049:

* One corner of the default kernel has slope at most
  `gain * |g| * max((R - s)³ * (R + 7s))` over squared distance s. The
  maximum is at s = 1/14, which gives 8.5 in both dimensions. Five corners
  give at most 43 per lattice unit.
* The test keeps scaled coordinates within ±4. Rounding the scaled
  coordinate, the skew and the unskewed displacement moves a corner by less
  than 4 · 10⁻⁶ lattice units, and the float step itself is at most
  2.4 · 10⁻⁷. Two samples then differ by at most
  43 · (8 · 10⁻⁶ + 2.4 · 10⁻⁷) plus 10⁻⁵ for evaluating the polynomial,
  or 0.00037.

The vector bases stay within the same bound, because a component of a unit
direction or of a reflected displacement is no steeper than the scalar
corner, and their gains are no larger.

The table gives the largest step over 12,288 crossings per dimension, and
in brackets the number of pairs that exceed the bound.

| Field | Radius² 0.6, 3D | Radius² 0.6, 4D | Now, 3D | Now, 4D |
|---|---|---|---|---|
| Simplex | 0.00622 (1,773) | 0.00460 (427) | 0.0000042 (0) | 0.0000038 (0) |
| Simplex matrix, x | 0.00386 (1,480) | 0.00227 (210) | 0.0000032 (0) | 0.0000022 (0) |
| Simplex outer, x | 0.00342 (787) | 0.00167 (56) | 0.0000024 (0) | 0.0000018 (0) |

### Amplitude

Old and new support were sampled at the same 8,388,608 uniform positions
within ±1024 lattice units, over four seeds. Vector rows describe the first
component. The 2D scalar field did not change.

| Field | Minimum, maximum before | SD before | Minimum, maximum now | SD now |
|---|---|---|---|---|
| Simplex 2D | −0.9996, 0.9996 | 0.5433 | −0.9996, 0.9996 | 0.5433 |
| Simplex 3D | −0.9787, 0.9785 | 0.4252 | −0.9884, 0.9884 | 0.3877 |
| Simplex 4D | −0.9169, 0.9150 | 0.2753 | −0.9866, 0.9859 | 0.2504 |
| Simplex matrix 3D | −0.792, 0.789 | 0.3008 | −0.704, 0.704 | 0.2743 |
| Simplex matrix 4D | −0.554, 0.558 | 0.1590 | −0.570, 0.570 | 0.1446 |
| Simplex outer 3D | −0.675, 0.683 | 0.1736 | −0.696, 0.696 | 0.1583 |
| Simplex outer 4D | −0.512, 0.510 | 0.0795 | −0.551, 0.560 | 0.0724 |

The gains 76 and 62 keep the scalar field within the nominal [−1,1] range.
The narrower support lowers its standard deviation by about 9%, so
mid-range contrast is a little lower. These are measurements, not limits.

## Octaves and composition

Validate 1–16 octaves, gain in [0,1], lacunarity in [1,4], and finite
positive feature size. Start scale at `1 / feature_size` and amplitude at
one. Precompute each following scale by multiplying the previous by
lacunarity, and each following amplitude by multiplying the previous by
gain. Reject nonfinite or nonpositive scales. The divisor is the left-to-right
sum of amplitudes starting from zero, or one for explicit raw output.

For each layer i in ascending order, multiply each input by its precomputed
scale once. Evaluate Perlin with signed seed advanced by i modulo 2³².
For ridged replace n by `1 - 2 * abs(n)`. Starting from zero add
`n * amplitude[i]` at every layer. Divide by the divisor once. B2 uses
the same input and seed for all three branches and returns
`continents + ridges * mask` with the original signed mask.

Constants, addition, multiplication, minimum and maximum are ordinary
binary32 operations. Clamp uses `min(max(n,lo),hi)` with lo ≤ hi. Remap
uses `(n - lo) / (hi - lo) * (end - start) + start`. Reject equal endpoints
of the source interval. No implicit clamping applies.

## Bounds used by preparation

No universal [−1,1] guarantee applies. The implementation deliberately
reserves a loose absolute bound of 256 for a leaf, including raw octaves.

* Perlin corner dots have magnitude ≤ 2. The exact fade is monotone on
  [0,1]. Binary32 rounding perturbs its value by less than 0.0001
  (all intermediate magnitudes ≤ 15 and fewer than ten operations).
  Even three interpolations with this error and the final gain keep
  the result below 4 in magnitude. A ridge is below 9, and 16 amplitudes
  of at most one therefore keep the raw sum below 145.
* A contributing simplex corner has displacement length at most √R, with
  R = 0.5, or √0.501 after a margin for rounding. Gradients have length
  √2 in 3D and √3 in 4D, so Cauchy–Schwarz bounds the dot by
  √0.501 · √3 < 1.23. A 4D sample has five corners, and the gains are 100,
  76 and 62 in 2D, 3D and 4D. Five weights of 0.501⁴ with a gain of 100
  therefore bound every dimension, and the result stays below
  5 · 0.501⁴ · 100 · 1.23 < 39.
* The schedule propagates absolute bounds by addition, multiplication or
  maximum of magnitudes as appropriate. For a remap, bound the numerator
  by `abs(n)_bound + abs(lo)` and divide by `abs(hi - lo)`, then multiply
  by `abs(end - start)` and add `abs(start)`. Reject nonfinite bounds or
  values above 1e35. This may reject expressions that would cancel for
  particular inputs.
