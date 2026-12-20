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
contract. Strict is the default. The initial fast implementation uses the same
operations. Cross-machine fast bit identity is untested. Against strict, the
leaf/fractal acceptance limit is absolute error at most
`0.00002 + 0.00002 * abs(strict)`, and B2 uses `0.0001 + 0.00005 * abs(strict)`.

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

| Parameter | 2D | 3D |
|---|---|---|
| Skew factor F | 0x3ebb67af | 0x3eaaaaab |
| Unskew or reflection factor G | 0x3e58658c | 0x3f000000 |
| Squared radius R | 0x3f000000 | 0x3f19999a |
| Gain | 100 | 32 |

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

**Continuity limit.** In 3D the 0.6 radius-squared permits small jumps
where the selected tetrahedron changes. For seed 0, size 1 and coordinates
given as hexadecimal float bits, changing only x from `be2cacad` to
`be2cacae` with y = `be2cacad`, z = `bf2babac` changed the release scalar
sample from `3b2f3340` to `3c1490c0`. That difference of about 0.006394 is
between adjacent inputs. Same-coordinate tile checks test a different
property. Applications requiring continuous derivatives should avoid this
variant.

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
* A contributing simplex corner has displacement length at most
  √R up to rounding. Cauchy–Schwarz bounds its dot by 1.1 with a rounding
  margin. Even using 0.601⁴ for all four weights and 100 for both gains
  gives an absolute result below 58.
* The schedule propagates absolute bounds by addition, multiplication or
  maximum of magnitudes as appropriate. For a remap, bound the numerator
  by `abs(n)_bound + abs(lo)` and divide by `abs(hi - lo)`, then multiply
  by `abs(end - start)` and add `abs(start)`. Reject nonfinite bounds or
  values above 1e35. This may reject expressions that would cancel for
  particular inputs.
