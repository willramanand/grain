# Grain family benchmarks

Use this suite to measure prepared Grain fields and verify bulk output across backends. It exercises 69 recipes in two, three and four dimensions on x-fastest grids and separate position arrays. Each recipe also runs on a 2D periodic tile embedded in four dimensions. It supplies no FastNoise2 timings or performance thresholds.

Run from the repository root with Python 3.10 or newer and Agni 0.10.0. Supply the compiler path with `--agni` if needed.

```sh
python bench/families/run.py --output .work/families-strict.json
python bench/families/run.py --rounds 9 --profile fast --output .work/families-fast.json
```

The runner checks the locked package offline, checks formatting and first-party lint, builds in release mode, and writes a JSON report after validation. The default is seven rounds of the strict profile. A round count divisible by the number of available backends balances their execution order.

## Workloads

| Family | Recipe |
| --- | --- |
| Generators | Perlin, simplex, continuous simplex, SuperSimplex, value, white, sine, checkerboard, constant, linear gradient, Euclidean and dynamic Minkowski point distance |
| Cellular | Value, lookup into value noise, first, second, difference, sum, product and ratio. The basic cases exercise five distance metrics. Ranked variants use all four ranks with dynamic grid jitter, size jitter and Minkowski power. |
| Fractals | Four-octave Perlin and simplex fBm and ridged fields, with weighted and dynamically controlled variants for simplex |
| Warps | Simplex displaced by five scalar sources and five vector bases. An additional set uses dynamic amplitude and gain with fixed per-axis coefficients. Each set has single, progressive and independent cases. |

[The Agni harness](src/main.agni) defines each recipe and the exact coordinates. Every grid contains 1,056 samples in a 33 × 32 plane, 33 × 8 × 4 volume or 33 × 4 × 4 × 2 field. Each periodic tile has 33 × 32 samples and includes the cost of the torus embedding. Each positions call contains 1,051 points generated from independent modular sequences per axis. Positions have a partial final packet. A 33-wide tile has one partial packet per row. Expanded grids can fill packets across row boundaries.

## Checks and timing

Before each validation fill, the harness initializes every sample to NaN so an unwritten value fails validation. Before timing, the harness evaluates seeds 0, 1337 and −1729. It forces scalar, portable four-lane and, where available, AVX2 and AVX-512 backends. It checks backend selection, compares each bulk sample bit for bit to scalar bulk output, rejects nonfinite values, and verifies the returned extrema. A 32-bit digest records validation output for each backend. The full comparisons run independently of the digest. Backend parity alone cannot establish the mathematical correctness of a generator.

Each case starts with three calls and doubles its batch until calibration reaches one millisecond or 3,072 calls. Every batch cycles through all three seeds equally. Reported times include the public bulk call, input checks, writes, extrema reduction and compiler barriers on the result and buffer. They exclude field preparation, allocation, coordinate generation, validation comparisons, calibration and printing. The first backend rotates between rounds.

The JSON contains raw batch timings, call counts, backend order, validation digests and minimum, median and maximum nanoseconds per sample. Divide a raw batch's `ns` by `samples × calls` to obtain its per-sample time. The runner records CPU, platform, compiler version, compiler and executable hashes, and hashes of package inputs. If source files change during the run it refuses to publish the report.

A backend label describes the selected execution path. Some operations inside a vector packet execute one lane at a time. Short batches with reused buffers measure warm workloads on the recorded host. They do not establish cold-start costs, peak system throughput or a speedup on other machines.
