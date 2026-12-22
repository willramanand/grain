# Independent checks for the extended generators

Run both commands from the repository root with the pinned Agni compiler
and NumPy installed.

```powershell
python -B tests/parity_oracle/check.py
python -B tests/parity_oracle/check.py --release
```

[The driver](check.py) copies the unchanged [generator](../../src/generators.agni)
and [kernel](../../src/kernel.agni) modules into a temporary executable
package with [a private test entry point](probe.agni). It uses Agni's
offline build, first-party lint and format checks. The probe receives coordinates
already scaled to lattice units. Checks here cover the scalar and
vector-valued displacement kernels. Public
API, domain validation, persistence and backend tests run separately.

The corpus includes seeds 0, 1337, −1729 and both signed 32-bit endpoints.
It covers signed zero, adjacent binary32 inputs at integer and half-integer
boundaries, random points and the lattice limits ±2²². Each build checks 605
2D, 655 3D and 785 4D point/seed combinations. The cellular tests run every
combination with jitter 0, 0.375 and 1 for each of five metrics. That gives
30,675 basic cellular searches per build. The ranked cases use all four
indices, three size and grid jitter pairs and eight metric settings,
adding 196,320 ranked queries per build. A separate check requires an absolute
difference below 0.000001 for the continuous generator on the two adjacent
3D inputs in the [revision 1 rank-boundary example](../../docs/numerics-v1.md).
It measures one pair. It cannot establish continuity over all inputs.

## Reference arithmetic

* White and checkerboard values must match exactly. The sine reference uses
  binary64 trigonometry with an absolute tolerance of 0.0000005. Value and 4D
  Perlin use direct Cartesian products of corner weights in binary64 with an
  absolute tolerance of 0.00001. This avoids sharing the production order of
  pairwise interpolations. The tests also reject nonfinite outputs and negative
  zero from scalar generators.
* Simplex references reproduce the binary32 projection onto the skewed lattice
  to retain the same output cell at large coordinates. They compute geometric
  distances and sums in binary64 with an absolute tolerance of 0.000004.
  Classic 4D simplex accepts exactly the prefix sets of the stable descending
  axis order. Continuous simplex and SuperSimplex sum **all** vertices inside
  their support, independently of production ranking and pruning.
* For cellular fields the driver constructs all sites within three rings on
  every axis. It compares first and second distances, winning cell value and
  each coordinate of the winning site exactly. Distances use binary32
  arithmetic relative to the containing cell. A large absolute site coordinate
  can lose a fraction of the displacement when rounded. All five metrics use
  the same enlarged candidate set and select ties in x-fastest cell order.
* For ranked cells the reference sorts every candidate stably. It widens
  the search to six rings if an outer site could still beat the fourth
  result. The power settings for Minkowski distance are 1, 1.5 and 16.
  Distance comparisons use the direct binary64 norm with an absolute
  tolerance of 0.000003. Hash and site comparisons reproduce binary32
  ranking to preserve ties in the presence of rounding.
* For vector warps the reference forms complete signed Householder matrices
  and unit-vector outer products, then multiplies by each displacement.
  Classic simplex uses the ranked prefix, while SuperSimplex includes all
  contributing vertices. Each component must agree within 0.000005 and
  each unused component must be zero. The grid reference evaluates tensor
  products of cubic Hermite weights and uses a tolerance of 0.000001.

## Geometry checked by the corpus

For a skewed displacement vector `d` in dimension `n`, squared length after
unskewing equals `sum(d²) − sum(d)² / (n + 1)`. This also holds in the
reflected 3D orientation. The inverse metric has diagonal entries 2, so a
point within squared radius 0.8 must differ by less than 1.265 along each
skewed axis. Offsets −1 through 2 from each floor therefore cover every
contributing site. The reference enumerates this full box.

In 4D the corpus includes 20 ordered pairs of opposite steps in the
five-coordinate representation. For example, the projected residual
`(0.397, −0.397, 0, 0)` has nearest site zero, yet the vertex
`(1, −1, 0, 0)` lies within squared radius 0.8. Enumerating only same-sign
subset steps from the nearest site would miss this contribution.

For a cellular query relative to its cell center, let `a` be its largest
absolute component and `D` its Euclidean length. Then `a ≤ 0.5` and
`D² ≤ 4a²`. The center and a unit step toward the query on a largest axis
give two candidates at distance at most `sqrt(D² + 1 − 2a)` before jitter.
Any site outside one ring starts at least `sqrt(D² + 4 − 4a)` away. The
gap is at least `sqrt(3) − 1`, larger than the maximum combined jitter
of 0.7. Maximum-axis distance has a corresponding gap of at least one.
For Manhattan distance a site outside two rings starts at least two units
farther than either of the same two candidates. Combined Manhattan jitter
is at most 1.4 by Cauchy–Schwarz. Both Manhattan and squared Euclidean costs
therefore exclude those sites for the hybrid sum as well.

For the first four sites, consider both combinations of staying put or
taking a unit step on each of the two axes with largest absolute residual.
Before jitter, these four centers have Manhattan distance at most 2 and
squared distance at most 2. Jitter can add at most 0.7 to the Manhattan
distance and 0.35 to Euclidean distance. A size multiplier up to 2 gives
a Manhattan or Minkowski cost of at most 5.4, a squared cost below 6.23,
a hybrid cost below 12 and maximum-axis cost at most 2.7. Each candidate
outside six rings has an absolute component of at least 6.15, enough to
exclude it from the four selected sites in every metric.
