# Independent conformance tests

Run from the package root with the pinned Agni executable, Python and NumPy 2.x.
The full matrix below requires AVX2. Omit all four backend options on other
machines for scalar and automatic dispatch only.

```powershell
$a = '.work/pin/bin/agni.exe'
& $a fmt --check tests/oracle/src
& $a lint --manifest-path tests/oracle --test --deny-warnings
& $a build --manifest-path tests/oracle
& $a build --manifest-path tests/oracle --release
foreach ($profile in 'dev','release') {
    python tests/oracle/check.py "tests/oracle/.agni/build/$profile/grain-oracle.exe" --backend scalar --backend portable4 --backend avx2 --backend auto
}
```

The Agni package reads little-endian binary32 coordinates supplied by the
test driver. It prepares fields using only Grain's public API. The driver
checks each returned word against a separate NumPy implementation using
explicit gradient tables, x-fastest corner enumeration and stable simplex
rank sorting. No Agni functions, upstream samples or timing results enter
the expected values. The runner checks reported dimensions, profile,
forced backend, AVX2 requirements, workspace, extrema and guards around
offset output slices. Points and grids run on the original plan. The
position fill uses a second plan prepared from the decoded recipe after
a byte-for-byte encode, decode and re-encode check.
The coordinate formula for the fixed grids uses exact dyadic step and
offset fractions.

Each row in [dev.log](dev.log) and [release.log](release.log) covers
seven signed seeds, including both i32 extremes. Each seed has 1,547
points including 32 anchors and 1,515 PCG64 draws per axis, the same
1,547 positions in bulk, and 1,547 grid samples (17 × 91 or 17 × 13 × 7).
This gives 10,605 random points and 32,487 total comparisons per row.
The P, S, F and R families mean Perlin, simplex, Perlin fBm and ridged
Perlin. F2 uses six octaves, F3 four, and both ridged variants five.
Gain is 0.5 and lacunarity 2. The raw prefix skips amplitude normalization.
B2 evaluates six-octave fBm plus five-octave ridged Perlin times signed
Perlin. For size S, these branches have feature sizes S, S/4 and S/2
respectively. The runner checks the fused plan kind and 12 evaluations.

G2 and G3 exercise both scratch capacities of the general schedule.
They combine an original Perlin field and seven or eight shifted copies.
Each shifted copy scales inputs by −0.75 and adds (i + 0.375, −1, 0.125)
for i starting at zero, ignoring z in 2D. Add each shifted sample to the
running sum, clamp to [−0.75, 0.5], then map [−1, 1] to [0, 3.5]. The
expression retains 8 or 9 live slots, requiring 432 or 12,336 local bytes
on scalar and portable4, or 3,456 or 24,672 on AVX2. Both schedules run
on every tested backend. The timing driver's G2 and G3 use different
mixed recipes and have separate validation receipts.

Strict and both schedule profiles require identical binary32 words.
Fast allows 0.00002 + 0.00002 × |expected| for leaves and fractals and
0.0001 + 0.00005 × |expected| for B2. Error statistics use absolute differences.
The changed_bits_samples column counts samples with differing words.

## Fixture review

The [native v1 CSV](../../fixtures/native-v1.csv) stores 800 exact input and
result words, plus seed and feature size. It includes integer corners,
negative fractions, near-integer neighbors, signed zero, rank ties and
seed wraparound. Z is ignored in 2D. At integer Perlin vertices all
unselected weights vanish and the selected offset is zero, so the output
is positive zero. At (0.5, 0) for P2 seed 0 and unit scale, both active
gradients have the same x component. Their opposing half-length dot
products cancel at the quintic midpoint. At the origin normalized ridges
return 1, and the five-octave unnormalized sum is 1.9375.

Run `python tests/oracle/check.py` to check the frozen fixture file alone.
To review a new numerical revision, use `--emit` with a new file path.
The command refuses to overwrite a file. Never update the expected values
just because a comparison failed.

The S3 rows were written again once (46 of 50 changed), when the 3D simplex with squared support
0.6 was removed. `Noise::simplex` then took over the S3 name with squared
support 0.5 and gain 76. The other 750 rows, including S2, are the original
ones. The replacements come from [the reference](reference.py) alone.

## Limits

The Windows x64 run used Agni 0.9.0, Python 3.13.14 and NumPy 2.5.0.
Across the two builds, 256 rows covered 8,316,672 sample comparisons
with zero differing words. The same inputs appear in multiple rows.
Results cover these inputs and builds only. Matching words across backends
do not establish continuity. The [boundary test](../boundaries.agni) checks
adjacent inputs across changes of the selected simplex.
