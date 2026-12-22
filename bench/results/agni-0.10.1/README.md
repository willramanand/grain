# Agni 0.10.1 comparison

This compares Grain on Agni 0.10.1 with the last revision on Agni 0.10.0, and with the baseline on Agni 0.9.0 from the [previous comparison](../agni-0.10/README.md). It answers three questions.

- **Did Agni 0.10.1 change the speed?** No. From the same source it produces the same executable, byte for byte.
- **Do the 52 rows that Agni 0.10.0 made slower recover?** Not through the compiler. A change in Grain brings back most of them: 6 of the 52 are still consistently slower than on 0.9.0, by at most 9 percent. Three of those 6 also compute [different samples](#what-the-v0-columns-include) than the baseline.
- **Are the nine slower AVX2 rows still there?** No. All nine are within 4 percent of the baseline, and none is consistently slower.

The final build gives the same samples as the build before it in every row. Against it, 597 of 1,365 rows are consistently faster and 2 are slower. The gain comes from [one comparison](#cause-of-the-slower-warps) that the interpreters made for every packet.

FastNoise2 is not part of this comparison.

## Builds

| Name | Grain | Agni | Role |
|---|---|---|---|
| v0 | `6b99a3f` | 0.9.0 | Baseline, before the move to 0.10 |
| old | `9f7d916` | 0.10.0 | Last revision on 0.10.0 |
| new | `9f7d916` | 0.10.1 | The same source, the A/A control |
| final | `0894ed0` | 0.10.1 | Small helpers by value, operations compared by tag |

The `new` executables have the same SHA-256 as the `old` ones. The same is true for `2777c5b`, the revision on which the 52 rows were found. Its executables from 0.10.1 match the recorded 0.10.0 hashes. All compilers use LLVM 23.1.6. [manifest.json](manifest.json) has the revisions and the hashes of compilers, executables and CSV files.

A later commit removes unused zero vectors from the cell search and the stream kernels, which changes the executables slightly. A check against final with six family passes and three graph passes gave the same samples in every row, and no row was consistently faster or slower. The files of that check are not kept.

### What the v0 columns include

**`old/v0` and `final/v0` do not show the compiler alone.** Between v0 and old, Grain also got the Edition 2 API, the corrected simplex support, and fixes for the regressions these caused. The [previous comparison](../agni-0.10/README.md#builds) separates the causes. Its `v1/v0` is the compiler, `v2/v1` the API, and `v3/v2` the support change and the last API cuts.

The support change gives different samples wherever 3D or 4D simplex takes part, including as the field of a warp. That is 185 of the 448 family rows on each backend, and the 3D rows of the graphs S3 and G3. For them the ratio compares different work. The column `final/v0_same_output` in the reports says `no` for these rows. The tables of single rows below mark them or say that there are none. `new/old` and `final/new` have the same samples in every row.

## Method

The method is that of the [previous comparison](../agni-0.10/README.md#method): Intel Core i9-13900K, Windows 11 build 26300, logical CPU 6, interleaved builds whose order rotates and reverses, six passes for the families and five for the graphs. A ratio is the median over passes. A row is consistently slower when its ratio is above 1.05 and its lowest pass is above 1.02, and consistently faster when its ratio is below 0.95 and its highest pass is below 0.98.

`new/old` times identical bytes, so it shows the noise. No row in it is consistently faster or slower. Its middle 90 percent lies within 0.982 to 1.038 on AVX2, 0.990 to 1.020 on portable4 and 0.987 to 1.017 on scalar. The largest single ratio is 1.124.

Code placement adds a second kind of noise that this control cannot show. During this work, builds that differed in a few AVX2 helpers moved unrelated scalar rows by up to 14 percent, always in the same direction for one executable. Do not read a single row of a few percent as a property of the source.

**This host has no AVX-512.** The AVX-512 paths are compiled, but not executed or timed. AArch64 is compiled only.

## Families

Rows without `constant`, which takes about 0.03 ns per sample. The counts are consistent rows, the range is the middle 90 percent.

| Backend | Rows | final/new slower | faster | range | final/v0 slower | faster | range |
|---|---:|---:|---:|---|---:|---:|---|
| AVX2 | 448 | 2 | 74 | 0.862 to 1.020 | 8 | 95 | 0.853 to 1.034 |
| portable4 | 448 | 0 | 93 | 0.742 to 1.014 | 4 | 101 | 0.740 to 1.023 |
| scalar | 448 | 0 | 430 | 0.081 to 0.752 | 0 | 430 | 0.078 to 0.748 |

The scalar interpreter compared operations for every sample. Four examples in ns per sample:

| Row | v0 | new | final | Same samples as v0 |
|---|---:|---:|---:|---|
| simplex_independent, 3D grid, scalar | 6285 | 6041 | 452 | no |
| weighted_ridged, 3D grid, scalar | 3669 | 3506 | 268 | no |
| checkerboard, 4D grid, scalar | 412 | 401 | 30.6 | yes |
| gradient_grid_warp, 2D positions, portable4 | 17.4 | 21.4 | 17.4 | yes |

## Graphs

The 13 workload graphs run in compiled schedules and make no such comparison. They are level: every AVX2 row of `final/new` is between 0.969 and 1.022, and every scalar row between 0.982 and 1.005. See [graphs-report.csv](graphs-report.csv) and [scalar-report.csv](scalar-report.csv).

## The 52 rows

In this session 28 of the 52 rows are consistently slower in `old/v0`, and 6 in `final/v0`. The 52 were found in `v1/v0`, which compares the same work. The two ratios here do not for 28 of the 52 rows, whose samples changed with the simplex support. Of these 28, 11 are consistently slower in `old/v0` and 3 in `final/v0`. In the final build 29 are within 2 percent of the baseline or faster. The five worst rows of the previous comparison, all 2D positions on portable4 and with the same samples as v0:

| Family | old/v0 | final/new | final/v0 |
|---|---:|---:|---:|
| simplex_outer_warp | 1.235 | 0.817 | 1.014 |
| gradient_grid_warp | 1.242 | 0.809 | 0.999 |
| simplex_matrix_warp | 1.215 | 0.844 | 1.029 |
| super_outer_warp | 1.195 | 0.870 | 1.042 |
| super_matrix_warp | 1.135 | 0.879 | 0.991 |

## The nine AVX2 rows

These were consistently slower after the simplex support change. `v3/v2` is the ratio in the previous comparison. The last column says whether the samples are those of v0.

| Family | Dimension, layout | v3/v2 | old/v0 | final/v0 | Same samples as v0 |
|---|---|---:|---:|---:|---|
| minkowski | 3D grid | 1.073 | 1.025 | 1.037 | yes |
| perlin_independent | 4D positions | 1.063 | 1.027 | 0.992 | no |
| simplex_matrix_progressive | 2D grid | 1.062 | 0.963 | 0.945 | yes |
| perlin_independent | 2D grid | 1.062 | 1.045 | 1.034 | yes |
| simplex_matrix_progressive | 2D positions | 1.062 | 0.965 | 0.940 | yes |
| perlin_independent | 4D grid | 1.059 | 1.026 | 1.003 | no |
| perlin_warp | 4D positions | 1.056 | 1.051 | 1.008 | no |
| minkowski | 4D tileable | 1.051 | 1.030 | 1.001 | yes |
| simplex_warp | 2D positions | 1.050 | 0.990 | 0.957 | yes |

## Remaining slower rows

Every row that is consistently slower in `final/v0`:

| Family | Dimension, layout | Backend | old/v0 | final/v0 | Among the 52 | Same samples as v0 |
|---|---|---|---:|---:|---|---|
| gradient_grid_progressive | 3D grid | AVX2 | 1.092 | 1.087 | yes | no |
| super_outer_independent | 2D grid | AVX2 | 1.084 | 1.084 | no | yes |
| distance | 3D positions | AVX2 | 1.007 | 1.072 | no | yes |
| dynamic_progressive | 3D grid | portable4 | 1.046 | 1.060 | yes | no |
| fbm | 2D positions | AVX2 | 1.088 | 1.058 | yes | yes |
| super_simplex | 2D positions | AVX2 | 1.011 | 1.057 | no | yes |
| simplex_matrix_progressive | 3D positions | AVX2 | 1.069 | 1.055 | no | no |
| super_outer_independent | 2D positions | portable4 | 1.110 | 1.055 | no | yes |
| simplex_matrix_independent | 3D grid | AVX2 | 1.065 | 1.055 | yes | no |
| gradient | 3D positions | AVX2 | 0.982 | 1.054 | no | yes |
| gradient_grid_progressive | 2D grid | portable4 | 1.088 | 1.053 | yes | yes |
| super_outer_progressive | 2D positions | portable4 | 1.087 | 1.052 | yes | yes |

`gradient` and `distance` on 3D positions, at about 0.3 ns per sample, are also the two rows that are slower in `final/new`.

**Open:** four of the twelve compute different samples than v0, so their ratio includes the simplex support change: `dynamic_progressive`, `gradient_grid_progressive` and `simplex_matrix_independent` on the 3D grid, and `simplex_matrix_progressive` on 3D positions. How much of it the support explains was not measured. The cause of the other eight is not known. None of the twelve was disassembled, and code placement alone can move a row this far.

## Cause of the slower warps

The loop of the portable4 warps compares the operation of a node with a constant for every packet. `==` on an enum calls the default body of `ops::Eq`, which tests every variant in turn. In the 0.9.0 build of the benchmark LLVM had inlined that call and reduced it to one integer comparison. In the 0.10.0 build it stayed a call of about 650 instructions.

The comparison itself did not get slower between the compilers, and a program built for this one warp runs at about 21.5 ns per sample with both. Whether LLVM inlines the call depends on the rest of the program. [The compiler notes](../../../docs/compiler.md#enum-equality) have the numbers, and [the reproducer](../../../probes/enum_equality.agni) shows the cost without Grain: 34.9 ns for the last of 64 variants, against 0.64 ns for comparing the tags.

Grain now compares the tags of its operations. That removes the dependence on the inliner, and the scalar interpreter gains most, because it makes several such comparisons for every single sample.

## Vectors by value

Agni 0.10.1 allows AVX2 functions to take and return wide vectors by value. The first version of this change converted every eight-lane kernel. The samples were identical, but 50 of 1,365 rows became consistently slower, 44 of them on AVX2, and 3 became faster. The worst was `checkerboard` on 2D positions at 1.89, followed by the Perlin warps at up to 1.16. See [by-value-report.csv](by-value-report.csv), built from `by-value-*.csv`. Those files come from an earlier session with six builds, of which only these two are kept here.

Grain keeps references in the larger kernels and uses values only in the small helpers.

## Reproduce

Build `bench/families` and `bench/candidate` at each revision with `agni build --offline --release`. The families executable of v0 takes a profile argument.

```text
python bench/compare_builds.py run families families-0.csv --pass 0 --rounds 1 --cpu 6 --build v0=V0-families.exe,fast --build old=OLD-families.exe --build new=NEW-families.exe --build final=FINAL-families.exe
python bench/compare_builds.py run graphs graphs-0.csv --pass 0 --rounds 9 --cpu 6 --positions 65537 --build v0=V0-candidate.exe --build old=OLD-candidate.exe --build new=NEW-candidate.exe --build final=FINAL-candidate.exe
python bench/compare_builds.py run graphs scalar-0.csv --pass 0 --rounds 5 --cpu 6 --positions 65537 --backend scalar --cases S2 S3 G2 G3 --build v0=V0-candidate.exe --build old=OLD-candidate.exe --build new=NEW-candidate.exe --build final=FINAL-candidate.exe
python bench/compare_builds.py report families-report.csv families-[0-9].csv --pair old new --pair v0 old --pair new final --pair v0 final
```
