## Predeclared comparison screen

Reference and candidate use 256² (2D) and 64³ (3D), origin
(−2017.25, 1067.5, −1023.75) as applicable, step 8, unchanged feature sizes,
and seeds 17, 101, 404, 997, 4099, −37, −733 and −8191. This extends coverage
to new cells. The coarser spacing can alias high octaves, so inspect the
unit-step timed seeds and check actual per-octave contributions separately.
T2/H2 reuse F2's recipe, C3 reuses F3's.

Screen across seeds with population moments. Flag |Δmean| > 0.1 σ_ref,
σ ratio outside [0.9, 1.1], any directional lag-1 or lag-4 correlation
difference > 0.10, or a difference > 0.10 in any fraction of centered
power below 1/32, between 1/32 and 1/8, between 1/8 and 1/4, or above
1/4 cycles per sample. Use all axes, plus ±xy diagonals for orientation.
Record maximum and p99.9 of absolute first differences. Flag duplicate
planes, exact periods through half the side, non-finite data, and slope
maxima above 2× reference. Passing a statistical screen alone cannot earn W.
