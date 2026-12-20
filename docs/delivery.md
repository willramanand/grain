# Grain implementation and verification

**Functional and measured on Windows x64. Performance qualification failed.** The two primary sessions contain 600 paired batches. Every one of the ten cases exceeded both its confidence-interval limit and its 1.35 tail limit in both sessions. The separate B2 target also failed. [Full tables, intervals, raw pairs and manifests](../bench/results/README.md) record the misses.

## Milestones

| Phase | Status | Evidence and next action |
| --- | --- | --- |
| N0 · Baseline | Passed | [Compiler, host and A1–A8 probes](compiler.md), [pinned reference](../bench/reference/README.md), [public consumer](../examples/basic). Repeat the probes before adding a target. |
| N1 · Scalar slice | Passed | [Oracle and fixtures](../tests/oracle/README.md), [negative overlapping tiles](../tests/tiles.agni), [failure sentinels](../tests/bounds.agni). Keep the frozen corpus when changing kernels. |
| N2 · First SIMD slice | Passed for correctness and measurement | [P2 checkpoint](../bench/results/n2-p2/timings.csv), [guard and instruction checks](compiler.md). Its 2.578× median time missed the speed goal. Profile the retained conversion checks. |
| N3 · Core fields | Passed | [All 2D and 3D families](../src/kernel.agni), [width and partition checks](../tests/partitions.agni), [external volume demo](../examples/showcase/src/main.agni). Limit certification to tested targets. |
| N4 · Composition | Passed | [Shared domains and B2](../tests/plans.agni), [planner](../src/plan.agni), [allocation evidence](../probes/evidence.json). Measure larger schedules separately before expanding limits. |
| N5 · Stable artifacts | Passed on this pin | [Format and frozen tile](recipes.md), [malformed records](../tests/recipes.agni), [replay](verification.log), [concurrency](compiler.md). Preserve the revision and previous fixtures. |
| N6 · Qualification | Partial | [Equivalent-work audit](benchmark-review.md), [quality](../bench/results/quality.json), [measurements](../bench/results/README.md). Timing collection is complete. All ten cases missed. A scalar FastNoise2 comparison is unavailable. Repeat controlled profiling on an idle machine before selecting changes. |

The compiler branch was left unchanged. This package uses the Agni 0.9.0 Windows x64 release and matching standard library under `.work/pin`. The compiler and release archive hashes are in [the ledger](compiler.md). The 285-file standard library digest is `eaae9d082a0b30642a40cc2c2a133e280e9e33881b262a7ac8fcfc2b370303d9`, computed by [verify.py](../tools/verify.py) from file hashes and relative paths. No development compiler build was substituted. No other platform is certified.

## Reproduction and results

The [README](../README.md) contains the complete minimal example and commands. I used a fresh local clone of `e5a64eb` for `python tools/verify.py --oracle` and `python probes/check.py`. The [verification log](verification.log) replaces only the checkout prefix with a dot. The independently rerun probe JSON matched [the recorded evidence](../probes/evidence.json). The five Agni test programs ran in both dev and release, again with AVX2 and FMA masked. The unit-test collector reports zero inline tests because the suite uses standalone programs. All eight Agni packages passed the strict project policy, format check, lint including tests, and documentation checks with no reported diagnostics.

The two work lanes separated native implementation from comparator construction. A separate reviewer checked each lane. The native review used an independent NumPy oracle and the benchmark review checked upstream mappings, output hashes, disassembly, order, medians, intervals and tails.

| Check | Result on Agni 0.9.0, Windows x64 |
| --- | --- |
| Strict and fast against independent binary32 arithmetic | 7,796,880 comparisons, counting repeated inputs across APIs, profiles and builds. No changed words. Maximum, RMS and p95 absolute error zero. [Dev](../tests/oracle/dev.log) and [release](../tests/oracle/release.log) |
| Supported backends | Perlin, simplex, fBm, ridged and B2 tested with forced scalar, portable4, AVX2 and automatic selection. General 2D/3D schedules tested with scalar and automatic selection. Points always use scalar math. |
| Timed corpus | [Final release replay](../bench/results/final-replay.json) matched all 6,293,091 sample words per path on four paths via full-buffer hashes. This includes the separate B2 workload. |
| Tiles and persistence | 34,848 overlapping comparisons in 32 reordered tiles with no disagreements. Fresh scalar process matched 33,153 words, then rejected generator revision 2. |
| Density | 16 × 16 × 512 with four octaves. Reverse slabs matched the full field including overlapping faces. At threshold zero, 41,291 samples were nonnegative, 48 were rechecked near the boundary and no strict/fast classifications changed on this input. |
| Fused expression | One release demonstration evaluated 262,144 samples. Scalar 78.787 ms, fused 32.349 ms, materialized 34.171 ms. All outputs matched and the range was −1.6114043 to 1.8328668. These are single observations. Three materialized branch buffers used 3,145,728 bytes. The fused branch used no intermediate grids. |
| Allocations | The control registered an allocation and reallocation. Nine prepared plans × 1,000 warm grids plus 1,000 rejected short outputs produced zero observed allocator or Windows heap events. The measurement covers these cases only. |
| Concurrency | Scoped shared plans with independent buffers and seeds. [F2 partitions](../probes/workers.csv) with 1, 2, 4 and 32 workers matched serial output. |

The first outstanding numerical limitation is a **3D simplex rank-boundary jump** of about 0.006394 between two adjacent inputs. [Exact input and output words](numerics-v1.md) and [upstream observations](../bench/results/rank-edge-fast.txt) are recorded. This variant is unsuitable for uses that require mathematical continuity. Same-coordinate checks passed. No existing-world compatibility is asserted.

## Performance and build costs

The timed pair was frozen at `e62a195`, before persistence and final documentation. Replays check the later binary's outputs. Timing claims apply only to the frozen executables. The host was a Core i9-13900K on Windows 11 build 26300 with OS scheduling and uncontrolled clocks. Session A overlapped some development work. See [review of outliers](benchmark-review.md). Both selected AVX2. The fast reference enabled FMA. Grain used separate operations. The strict lane used AVX2 without FMA. The direct C++ graph was the primary denominator.

The complete [session tables](../bench/results/README.md) cover P2, P3, S2, S3, F2, F3, R3, T2, H2 and C3. Median paired ratios ranged from 1.787× to 3.168× in session A. Preparation including recipe construction took 48.8–70.2 μs in that session's ten one-off measurements. The [Grain](../bench/results/grain-diagnostics.csv) and [reference](../bench/results/reference-diagnostics.csv) diagnostics cover widths, positions, octaves and buffer rotation.

P2 regressed from an early 2.578× ratio to 3.168× in A. The code inspection found repeated conversion guards, stack traffic and a field-kind branch in each vector group. Hardware backend dispatch happens at the fill boundary. A [short separate experiment](../probes/dispatch.json) selected seven kernel shapes at the fill boundary using constant generic loops. The runner grew from 329,728 to 360,448 bytes. Trial-to-baseline median time ranged from 0.950 to 0.995 across the eleven cases. The experiment used short unscored runs, without the full warmup or confidence protocol. I kept the smaller implementation. The [conversion experiment](compiler.md) also remains separate. Neither experiment establishes a cause for the regression.

[Build measurements](build-costs.json) used [temporary library and consumer copies](../tools/build_costs.py) containing only the Agni sources, package metadata and the basic example. Each distinct feature size had a separate call site. Run `python tools/build_costs.py` to repeat. Times are individual wall-clock observations in ms. Debug compilation preceded the first release build. System caches were left intact and a verification job ran concurrently. Variations should not be interpreted as a scaling curve.

| Recipes | Cold check | Release | Warm no-op | Private edit | Signature and callers | Executable bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1066 | 2030 | 587 | 2847 | 1600 | 221,696 |
| 10 | 685 | 1637 | 520 | 4212 | 1930 | 229,888 |
| 100 | 578 | 2850 | 669 | 2473 | 10082 | 339,456 |

## Scope and changed paths

- `agni.toml`, `agni.lock`, `agni-lint.toml`, `.gitignore` and `.gitattributes` define packaging, strict policy and file handling.
- `src/` holds the facade, recipe graph, planning, scalar definitions, CPU kernels, bulk loops, schedule, validation and codec.
- `examples/`, `fixtures/`, `tests/` and `probes/` hold independent applications, frozen data, conformance programs, compiler probes and their evidence.
- `bench/` contains the supplied kit, standalone adapters, measurement scripts, paired records and reports. Upstream source and compiled dependencies stay in private scratch.
- `tools/`, `docs/` and `README.md` provide setup, checks, cost measurements and documentation. Use `git ls-files` for the complete tracked path list.

All implementation and scratch files are confined to Grain. No game checkout, integration, shared compiler change, registry publication, license choice or version release was part of this work. Larger world coordinates, additional noise families, warps, derivatives, 4D, GPU and external job adapters remain future assignments.
