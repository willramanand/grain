# Agni 0.10 comparison

**Later finding:** the [Agni 0.10.1 comparison](../agni-0.10.1/README.md) names the cause of the slower portable4 warps and the fix in Grain. The text below is the record from Agni 0.10.0.

This compares Grain on Agni 0.10 with the last revision before the migration, on Agni 0.9.0. It separates three causes for a difference: the compiler, the Edition 2 API, and the corrected simplex support.

- **API migration:** no regression. One of 1,449 rows is above 5 percent in a consistent way, and that row is level with the baseline in the final build.
- **Simplex support and the last API cuts:** three regressions had a clean cause and are fixed. Nine AVX2 rows stay 5 to 7 percent slower.
- **Compiler:** 52 of 1,449 rows are consistently slower and 16 are faster. The worst are portable4 vector warps in 2D, up to 24 percent slower.

FastNoise2 is not part of this comparison.

## Builds

| Name | Grain | Agni | Role |
|---|---|---|---|
| v0 | `6b99a3f` | 0.9.0 | Baseline, before the migration |
| v0b | `6b99a3f` | 0.9.0 | A copy of v0, the A/A control |
| v1 | `2777c5b` | 0.10.0 | Same code in Agni 0.10 syntax |
| v2 | `2c154b0` | 0.10.0 | Edition 2 API |
| v3 | `1ad8051` | 0.10.0 | Corrected simplex support, last API cuts, and the fixes below |
| v3a | `663b437` | 0.10.0 | v3 without those fixes, graphs only |

`v1/v0` shows the compiler, `v2/v1` the API migration, `v3/v2` the support change and the last API cuts, `v3/v0` the total. The library sources of v0 and v1 differ only in syntax and formatting. Both compilers use LLVM 23.1.6. The 0.9.0 compiler is the exact binary that the older results in this folder's parent name. [manifest.json](manifest.json) has the full revisions and the hashes of compilers, executables and CSV files.

## Method

Intel Core i9-13900K, Windows 11 build 26300, one process at a time on logical CPU 6. The builds are interleaved, and their order rotates and reverses between passes. Each ratio is the median over passes of the ratio of medians within one pass. A ratio above 1 means slower.

| Samples | Content | Passes |
|---|---|---|
| `families-*.csv` | Every field family in 2D, 3D and 4D, as grid, positions and tileable, on scalar, portable4 and AVX2 | 6, one round each |
| `graphs-*.csv` | The 13 workload graphs, as grid and as 65,537 positions, automatic backend (AVX2) | 5, nine rounds each |
| `scalar-*.csv` | S2, S3, G2 and G3 on the scalar backend | 5, five rounds each |

A row counts as consistently slower when its ratio is above 1.05 and its lowest pass is above 1.02. It counts as consistently faster when its ratio is below 0.95 and its highest pass is below 0.98. The A/A control has no such row in the families. Its middle 90 percent lies within 0.978 to 1.026 on AVX2, 0.985 to 1.014 on portable4 and 0.983 to 1.017 on scalar. Single passes are much noisier than that, so do not read one family row alone. Rows of `constant` take about 0.03 ns per sample and say nothing about a kernel.

**This host has no AVX-512.** The AVX-512 paths are compiled and were read, but not executed or timed. AArch64 is compiled only.

## Graphs

AVX2, ns per sample, final build against the baseline.

| Graph | Layout | v0 | v3 | v1/v0 | v2/v1 | v3/v2 | v3/v0 |
|---|---|---:|---:|---:|---:|---:|---:|
| P2, Perlin 2D | grid | 0.425 | 0.403 | 0.990 | 0.981 | 0.984 | 0.948 |
| P2 | positions | 0.896 | 0.890 | 1.004 | 0.998 | 0.994 | 0.992 |
| P3, Perlin 3D | grid | 0.759 | 0.761 | 1.001 | 1.003 | 0.996 | 1.001 |
| P3 | positions | 2.540 | 2.585 | 1.018 | 0.988 | 1.021 | 1.013 |
| S2, simplex 2D | grid | 1.058 | 1.055 | 0.996 | 0.994 | 0.999 | 0.997 |
| S2 | positions | 1.474 | 1.459 | 0.995 | 1.007 | 0.989 | 0.990 |
| S3, simplex 3D | grid | 2.083 | 2.049 | 1.000 | 1.000 | 0.988 | 0.986 |
| S3 | positions | 2.991 | 2.967 | 0.997 | 1.005 | 0.994 | 1.002 |
| G2, Perlin fBm + simplex 2D | grid | 6.643 | 6.450 | 0.964 | 1.004 | 1.007 | 0.974 |
| G2 | positions | 6.638 | 6.450 | 0.975 | 1.004 | 1.006 | 0.975 |
| G3, Perlin fBm + simplex 3D | grid | 13.073 | 12.839 | 0.980 | 0.999 | 1.008 | 0.982 |
| G3 | positions | 12.982 | 12.907 | 0.987 | 0.999 | 0.991 | 0.982 |

The Perlin fBm, ridged, tile and product graphs (F2, F3, R3, C3, T2, H2, B2) stay within 1 percent of v0. All rows are in [graphs-report.csv](graphs-report.csv).

## Simplex families

`v3/v0` from [families-report.csv](families-report.csv). The layered rows use four octaves.

| Family | Dimension | AVX2 grid | AVX2 positions | portable4 grid | portable4 positions |
|---|---|---:|---:|---:|---:|
| simplex | 2D | 0.997 | 1.039 | 1.015 | 1.009 |
| simplex | 3D | 0.991 | 1.032 | 1.006 | 0.986 |
| simplex | 4D | 1.027 | 0.955 | 0.973 | 0.949 |
| fbm | 2D | 1.041 | 1.088 | 1.003 | 0.989 |
| fbm | 3D | 0.975 | 1.035 | 1.005 | 1.026 |
| fbm | 4D | 0.965 | 0.961 | 0.945 | 0.931 |
| ridged | 2D | 1.030 | 1.087 | 0.994 | 0.970 |
| ridged | 3D | 0.969 | 1.037 | 0.979 | 0.992 |
| ridged | 4D | 0.980 | 0.984 | 0.947 | 0.933 |

The 2D fBm and ridged positions come from the compiler (`v1/v0` is 1.084 and 1.072). Their `v3/v2` is 1.007 and 1.000.

Builds v0 to v2 also have a `continuous` family, which used the support that `simplex` has now. v3 has no such family, so those rows have no v3 value.

## Regressions that were fixed

| Cause | Row | Before (v3a) or v2 | v3 | Fix |
|---|---|---:|---:|---|
| Graphs that mix simplex with other operations had left the schedule and ran in the interpreter | G2 grid | 15.7 ns | 6.45 ns | `2dfc803` |
| | G3 grid | 23.8 ns | 12.84 ns | `2dfc803` |
| The gradient kernels were inlined into the AVX2 interpreter | Perlin warps, value graphs | 6 to 19 percent slower than v2 | See the next section | `ced63ed` |
| `max(0.0)` in the scalar simplex weight compiled to a branch, seen in the disassembly | S3 positions, scalar | 40.0 ns in v0 | 30.4 ns | `1ad8051` |

The last fix also makes scalar simplex faster than the baseline: S2 positions 0.81, S2 grid 0.93, G3 positions 0.89. See [scalar-report.csv](scalar-report.csv). None of the fixes changes a sample.

The 6 to 19 percent for `ced63ed` come from a diagnostic run that was not recorded. v3a was recorded for graphs only, so the CSV files here cannot confirm that row.

## Remaining rows

These rows are consistently slower in `v3/v2`. All are AVX2.

| Family | Dimension, layout | v3/v2 | v3/v0 |
|---|---|---:|---:|
| minkowski | 3D grid | 1.073 | 1.050 |
| perlin_independent | 4D positions | 1.063 | 1.045 |
| simplex_matrix_progressive | 2D grid | 1.062 | 0.978 |
| perlin_independent | 2D grid | 1.062 | 1.046 |
| simplex_matrix_progressive | 2D positions | 1.062 | 0.981 |
| perlin_independent | 4D grid | 1.059 | 1.053 |
| perlin_warp | 4D positions | 1.056 | 1.034 |
| minkowski | 4D tileable | 1.051 | 1.046 |
| simplex_warp | 2D positions | 1.050 | 1.061 |

They run in the AVX2 interpreter. The 4D `perlin_independent` rows and `perlin_warp` 4D positions warp a simplex field, so they also include the simplex support change. The Perlin warps now pay for a call that used to be inlined, which is the price of the second fix. In the same comparison 41 rows are consistently faster. We accept these nine.

**Open:** the cause of the `minkowski`, `simplex_matrix_progressive` and `simplex_warp` rows is not known. Changed code generation around the interpreter loop is a guess that no measurement has tested.

In `v2/v1`, `cell_lookup` 3D grid is at 1.056 with a lowest pass of 1.021. Its code did not change, and its `v3/v0` is 1.003.

## Compiler regressions

The largest consistent `v1/v0` rows for 2D portable4 and for AVX2. Several 2D grid and 4D portable4 warps are 1.10 to 1.14.

| Family | Dimension, layout | Backend | v1/v0 |
|---|---|---|---:|
| gradient_grid_warp | 2D positions | portable4 | 1.242 |
| simplex_outer_warp | 2D positions | portable4 | 1.242 |
| simplex_matrix_warp | 2D positions | portable4 | 1.231 |
| super_outer_warp | 2D positions | portable4 | 1.203 |
| super_matrix_warp | 2D positions | portable4 | 1.174 |
| super_outer_independent | 2D positions | AVX2 | 1.126 |
| gradient_grid_progressive | 4D positions | AVX2 | 1.126 |
| super_outer_progressive | 2D positions | AVX2 | 1.123 |
| simplex_matrix_independent | 3D positions | AVX2 | 1.122 |

The sources differ only in syntax and LLVM is the same version, so the difference comes from the code the two Agni compilers give to LLVM. Grain has no workaround for it. To reproduce, build `bench/families` at `6b99a3f` with Agni 0.9.0 and at `2777c5b` with Agni 0.10.0, run both with `5 fast`, and compare the `gradient_grid_warp` 2D positions portable4 row.

## Reproduce

Build `bench/families` and `bench/candidate` at each revision with `agni build --offline --release`. Then record passes and summarize them. The families executable of v0 to v2 takes a profile argument, which v3 no longer has.

```text
python bench/compare_builds.py run families families-0.csv --pass 0 --rounds 1 --cpu 6 --build v0=OLD-families.exe,fast --build v0b=COPY-families.exe,fast --build v3=NEW-families.exe
python bench/compare_builds.py run graphs graphs-0.csv --pass 0 --rounds 9 --cpu 6 --positions 65537 --build v0=OLD-candidate.exe --build v0b=COPY-candidate.exe --build v3=NEW-candidate.exe
python bench/compare_builds.py run graphs scalar-0.csv --pass 0 --rounds 5 --cpu 6 --positions 65537 --backend scalar --cases S2 S3 G2 G3 --build v0=OLD-candidate.exe --build v0b=COPY-candidate.exe --build v3=NEW-candidate.exe
python bench/compare_builds.py report families-report.csv families-[0-9].csv --pair v0 v0b --pair v0 v3
```

Give each pass its own number, because the number sets the build order. The `_same_output` columns say whether two builds gave identical samples. They differ from v2 to v3 only where 3D or 4D simplex takes part.
