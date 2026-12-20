# Rounding in the AVX2 stream

Grain's scalar contract uses Agni's correctly rounded binary32 sine and
power. The AVX2 [interval filters](../src/rounded.agni) use binary64
arithmetic to enclose a real result. A lane can use an endpoint only
when both endpoints convert to the same binary32 value. Otherwise the
lane calls the scalar operation. The test works because rounding is
monotone. Neither acceptance test uses the graph's error tolerance.
The same checks apply in both profiles. The range reduction uses AVX
floor and the endpoint conversions use AVX binary64-to-binary32
conversion on finite values with magnitude below 2³⁴. Exponent assembly
converts integral values in [873,1055] to signed 32-bit lanes.

## Sine

For a finite binary32 input with absolute value at most 256, reduce by
an integer multiple of π. Compute n by rounding x/π to a nearby integer,
using floor after adding one half. The rounded reciprocal, product and
addition perturb this quotient by less than 4 × 10⁻¹⁴. Thus |n| ≤ 82
and the reduced argument has magnitude below 1.571. The identity
sin(x) = (−1)ⁿ sin(x − nπ) holds for either choice at a tie.

The error in the binary64 π constant is below 2.23 × 10⁻¹⁶. Including
multiplication by n and subtraction, the resulting absolute error in the
argument is below 10⁻¹³. The derivative of sine has magnitude at most
one. For the odd Taylor polynomial through degree 21, the omitted tail
has magnitude at most 1.571²³ / 23! < 1.3 × 10⁻¹⁸. Adjacent coefficients
are evaluated in pairs. With unit roundoff u = 2⁻⁵³, write
γₖ = ku / (1 − ku). Each monomial has fewer than 64 rounding factors,
including the factorial literals, divisions, repeated powers and sums.
The absolute error bound for polynomial evaluation is therefore
γ₆₄ sinh(1.571) < 1.7 × 10⁻¹⁴. An absolute radius of 10⁻¹² also covers
rounding the endpoint additions. Larger arguments always use scalar
sine. Near zero the interval crosses many binary32 values, forcing the
scalar operation, including for signed zero.

## Minkowski distance

Keep the scalar order of subtraction, absolute value, normalization,
power, addition, root and final scaling. Saturate the exponent to [1,16].
For a nonzero vector the first largest coordinate contributes exactly
one after normalization. Evaluate only the other powers and insert the
one at its original axis. Select the ordered absolute sum directly for
exponent one. An all-zero vector uses a safe divisor and final scale zero.

The power inputs are nonnegative binary32 values at most four. The
exponents, including the rounded reciprocal used for the root, are in
[1/16,16]. Zero and subnormal bases use the scalar operation. For a
normal base x, split x = 2ᵉm by extracting the exponent and shifting
the significand into [1/√2, √2] with an exact factor of two. For the
binary32 significands the threshold in binary64 lies strictly between
the adjacent representable values. The numerator and denominator of
z = (m − 1)/(m + 1) are exact in binary64, with |z| < 0.171573.

Use log₂(m) = 2 atanh(z)/ln(2) through z¹⁵. The omitted contribution
to the base-two exponent, after multiplication by the power, is at most
32 |z|¹⁷ / (17 ln(2) (1 − |z|²)) < 2.8 × 10⁻¹³. Counting division,
coefficients, products and additions as above gives less than
γ₆₄ (126 + 0.51) × 16 < 1.5 × 10⁻¹¹ absolute error in the computed
base-two exponent s. This absolute estimate also covers cancellation
near a base of one.

Take k = floor(s + 0.5). Accept only −150 ≤ k ≤ 32. Reconstruct the
binary64 factor 2ᵏ exactly and evaluate exp((s − k) ln(2)) through
degree 12. The reduced argument has magnitude below 0.35. Its reduction
adds less than 10⁻¹³ absolute error. The exponential series has relative
truncation error below exp(0.7) × 0.35¹³ / 13! < 4 × 10⁻¹⁶. Relative
evaluation error is below γ₆₄ exp(0.7). Propagating the error in s
through the exponential gives total relative error below 2 × 10⁻¹¹.
The endpoint factors 1 ± 10⁻¹⁰ therefore leave room for their own
rounding and the final binary64 multiplications. Values around binary32
underflow are compared after conversion, with the same fallback as
normal values.

[Streaming tests](../tests/streaming.agni) exercise interval boundaries,
small and large arguments, subnormal inputs, tied maxima, zero distance,
changing exponents, grids and periodic seams against scalar evaluation.

Run `python -B probes/rounding/check.py` on AVX2 to repeat the differential
sweep with the pinned compiler. The driver copies the relevant modules to
a temporary package, makes the power helper visible within that package
and runs the same input sequence in debug and release. Per build the
[sweep](../probes/rounding/main.agni) compares 25,165,832 sine lanes,
25,165,824 powers and 8,388,608 norms bit for bit. The input sequence
covers all binary32 values on [1,2) and (−256,−128] for sine, all bases
in [0.5,1) at exponent 16, boundary values and deterministic random
bit patterns. This is a differential test over a subset of the domain.
