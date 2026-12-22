# Revision 1 implementation and verification

This report covers the adaptive traversal build before revision 2. See the [current verification](parity-review.md) and [field guide](fields.md).

**Both fast sessions passed all ten primary N6 cases on the tested host.** Dense 2D simplex p95 ratios were 0.504 and 0.813 against the 1.35 limit. The [previous build](../bench/results/gradients/README.md) missed that gate in one session. Both B2 runs met the stretch limits. The strict diagnostic passed all ten timing gates. These measurements do not establish a cause for the earlier timing spike. This is an equivalent-work comparison on synthetic uniform grids. See the [per-case tables, raw pairs and manifests](../bench/results/adaptive/README.md) and [implementation review](adaptive-review.md).

## Milestones

| Phase | Status | Evidence and next action |
| --- | --- | --- |
| N0 · Baseline | Passed | [Compiler, host and A1–A8 probes](compiler.md), [pinned reference](../bench/reference/README.md), [public consumer](../examples/basic). Repeat the probes before adding a target. |
| N1 · Scalar slice | Passed | [Oracle and fixtures](../tests/oracle/README.md), [negative overlapping tiles](../tests/tiles.agni), [failure sentinels](../tests/bounds.agni). Keep the frozen corpus when changing kernels. |
| N2 · First SIMD slice | Passed for correctness and measurement | [P2 checkpoint](../bench/results/n2-p2/timings.csv), [guard and instruction checks](compiler.md). Its 2.578× median time missed the speed goal. The N6 kernels use bounded integral conversions. |
| N3 · Core fields | Passed | [All 2D and 3D families](../src/kernel.agni), [width and partition checks](../tests/partitions.agni), [external volume demo](../examples/showcase/src/main.agni). Limit certification to tested targets. |
| N4 · Composition | Passed | [Shared domains and B2](../tests/plans.agni), [planner](../src/plan.agni), [allocation evidence](../probes/evidence.json). Measure larger schedules separately before expanding limits. |
| N5 · Stable artifacts | Passed on this pin | [Format and frozen tile](recipes.md), [malformed records](../tests/recipes.agni), [replay](verification.log), [concurrency](compiler.md). Preserve the revision and previous fixtures. |
| N6 · Qualification | Passed in both fast sessions on the tested host | [Equivalent-work audit](adaptive-review.md), [quality](../bench/results/adaptive/quality.json), [measurements](../bench/results/adaptive/README.md). Recheck on each additional target or compiler revision. The upstream x64 build has no scalar backend. |

The compiler branch was left unchanged. This revision used the Agni 0.9.0 Windows x64 release and matching standard library under `.work/pin`. The current compiler and release archive hashes are in [the ledger](compiler.md). The 285-file standard library digest is `eaae9d082a0b30642a40cc2c2a133e280e9e33881b262a7ac8fcfc2b370303d9`, computed by [verify.py](../tools/verify.py) from file hashes and relative paths. No development compiler build was substituted. No other platform is certified.

## Reproduction and results

The [README](../README.md) contains the complete minimal example and commands. A fresh clone of `0cf7e25` passed `python tools/verify.py --oracle` and `python probes/check.py`. The [verification log](verification.log) replaces the checkout prefix with a dot. The [allocation and code generation record](../probes/evidence.json) matched across checkouts. The seven Agni test programs ran in both dev and release, again with AVX2 and FMA masked. The unit-test collector reports zero inline tests because the suite uses standalone programs. All eight Agni packages passed the strict project policy, format check, lint including tests, and documentation checks with no reported diagnostics.

In the first phase the two lanes separated native implementation from comparator construction. N6 divided the kernel work between Perlin strips and simplex tables. The next iteration split general graphs from kernel and traversal changes. The row pass covered simplex ranking and AVX2 graph batching. Column caching followed for 3D volumes and sparse 2D grids. The gradient pass addressed 2D simplex position dispatch, lookup and 3D corner evaluation. The latest planar and volume lanes checked combined validation, table reuse and register pressure. A separate reviewer checked each lane. The native review used an independent NumPy oracle and the benchmark review checked upstream mappings, output hashes, disassembly, order, medians, intervals and tails.

| Check | Result on Agni 0.9.0, Windows x64 |
| --- | --- |
| Strict and fast against independent binary32 arithmetic | 8,316,672 comparisons, counting repeated inputs across APIs, profiles and builds. No changed words. Maximum, RMS and p95 absolute error zero. [Dev and release rerun](verification.log), 128 oracle rows each. Detailed [dev](../tests/oracle/dev.log) and [release](../tests/oracle/release.log) logs cover all four backends. |
| Strip and tile edges | [Bitwise scalar comparisons](../tests/coherence.agni) in both profiles, including odd boundaries, direct and packed simplex, normalized and raw sums, exact extrema and guards. The masked run also exercised portable4. |
| Supported backends | Perlin, simplex, fBm, ridged and B2 tested with forced scalar, portable4, AVX2 and automatic selection. General 2D/3D schedules used those same four selections. [Mixed graph tests](../tests/vector_graphs.agni) also checked partial groups and transformations for widths 0 through 97, including a sweep of heights 1 through 9 on narrow grids. Points always use scalar math. |
| Timed corpus | [Release replay](../bench/results/adaptive/replay.json) matched all 6,293,091 sample words per path on four paths via full-buffer hashes. This includes the separate B2 workload. |
| Tiles and persistence | 34,848 overlapping comparisons in 32 reordered tiles with no disagreements. Fresh scalar process matched 33,153 words, then rejected generator revision 2. |
| Density | 16 × 16 × 512 with four octaves. Reverse slabs matched the full field including overlapping faces. At threshold zero, 41,291 samples were nonnegative, 48 were rechecked near the boundary and no strict/fast classifications changed on this input. |
| Fused expression | One release demonstration evaluated 262,144 samples. Scalar 79.889 ms, fused 4.132 ms, materialized 5.162 ms. All outputs matched and the range was −1.6114043 to 1.8328668. These are single observations. Three materialized branch buffers used 3,145,728 bytes. The fused branch used no intermediate grids. |
| Allocations | The control registered an allocation and reallocation. Seventeen plans across 27 grid and 6 position calls × 1,000 warm calls plus 1,000 rejected short outputs produced zero observed allocator or Windows heap events. The measurement covers these cases only. |
| Concurrency | Scoped shared plans with independent buffers and seeds. [F2 partitions](../probes/workers.csv) with 1, 2, 4 and 32 workers matched serial output. |

The first outstanding numerical limitation is a **3D simplex rank-boundary jump** of about 0.006394 between two adjacent inputs. [Exact input and output words](numerics-v1.md) and [upstream observations](../bench/results/rank-edge-fast.txt) are recorded. This variant is unsuitable for uses that require mathematical continuity. Same-coordinate checks passed. No existing-world compatibility is asserted.

## N6 qualification

The [current build](../bench/results/adaptive/README.md) used automatic
AVX2 on a Core i9-13900K, Windows 11 build 26300, one worker and
affinity fixed to logical processor 6. The two fast sessions comprised
600 paired measurements.
B2 ran separately for 60 pairs.
The strict matched-AVX2 run is diagnostic. These results apply to the
specified calls on one machine. They do not predict application speed,
portable4 throughput or results on other machines.

The [Grain comparisons](../bench/results/adaptive/README.md#grain-comparisons)
use the [previous build](../bench/results/gradients/README.md) as the
baseline for sparse and dense simplex and arbitrary positions.
The [first fixed-core build](../bench/results/n6/README.md) and
[row build](../bench/results/n6-rows/README.md) document earlier
optimization work. Each report refers to its own executable.

## Original performance measurements

The original timed pair was frozen at `e62a195`, before persistence and final documentation. Replays check the later binary's outputs. Timing claims apply only to the frozen executables. The host was a Core i9-13900K on Windows 11 build 26300 with OS scheduling and uncontrolled clocks. Session A overlapped some development work. See [review of outliers](benchmark-review.md). Both selected AVX2. The fast reference enabled FMA. Grain used separate operations. The strict lane used AVX2 without FMA. The direct C++ graph was the primary denominator.

The complete [session tables](../bench/results/README.md) cover P2, P3, S2, S3, F2, F3, R3, T2, H2 and C3. Median paired ratios ranged from 1.787× to 3.168× in session A. Preparation including recipe construction took 48.8–70.2 μs in that session's ten one-off measurements. The [Grain](../bench/results/grain-diagnostics.csv) and [reference](../bench/results/reference-diagnostics.csv) diagnostics cover widths, positions, octaves and buffer rotation.

P2 regressed from an early 2.578× ratio to 3.168× in A. The code inspection found repeated conversion guards, stack traffic and a field-kind branch in each vector group. Hardware backend dispatch happens at the fill boundary. A [short separate experiment](../probes/dispatch.json) selected seven kernel shapes at the fill boundary using constant generic loops. The runner grew from 329,728 to 360,448 bytes. Trial-to-baseline median time ranged from 0.950 to 0.995 across the eleven cases. The experiment used short unscored runs, without the full warmup or confidence protocol. I kept the smaller implementation. Neither experiment established a cause for the regression. The [N6 implementation](compiler.md) subsequently changed the traversal and conversion strategy.

## Build costs

[Build measurements](build-costs.json) used [temporary library and consumer copies](../tools/build_costs.py) containing only the Agni sources, package metadata and the basic example. Each distinct feature size had a separate call site. Run `python tools/build_costs.py` to repeat. Times are individual wall-clock observations in ms. Debug compilation preceded the first release build. System caches were left intact and other verification activity could affect these times. Variations should not be interpreted as a scaling curve.

| Recipes | Cold check | Release | Warm no-op | Private edit | Signature and callers | Executable bytes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 467 | 1,585 | 591 | 1,841 | 906 | 275,456 |
| 10 | 522 | 1,172 | 471 | 1,033 | 1,030 | 284,160 |
| 100 | 530 | 1,763 | 476 | 1,970 | 1,973 | 392,192 |

## Scope and changed paths

- `agni.toml`, `agni.lock`, `agni-lint.toml`, `.gitignore` and `.gitattributes` define packaging, strict policy and file handling.
- `src/` holds the facade, recipe graph, planning, scalar definitions, CPU kernels, bulk loops, schedule, validation and codec.
- `examples/`, `fixtures/`, `tests/` and `probes/` hold independent applications, frozen data, conformance programs, compiler probes and their evidence.
- `bench/` contains the supplied kit, standalone adapters, measurement scripts, paired records and reports. Upstream source and compiled dependencies stay in private scratch.
- `tools/`, `docs/` and `README.md` provide setup, checks, cost measurements and documentation. Use `git ls-files` for the complete tracked path list.

All implementation and scratch files are confined to Grain. No game checkout, integration, shared compiler change, registry publication, license choice or version release was part of this work. Revision 2 later added more families, warps, 4D and periodic fills.
