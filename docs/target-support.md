# CPU dispatch and target verification

Use `Backend.is_available()` before explicitly selecting an optional
backend. Preparing an unavailable backend returns
`Error.unsupported_backend`. Automatic selection is unchanged.

| Setting | Bulk execution |
| --- | --- |
| `.scalar` | One point at a time |
| `.portable4` | Four lanes, available on every target in the pin |
| `.avx2` | Eight lanes, x86-64 with AVX2 |
| `.avx512` | Sixteen lanes, x86-64 with AVX512F, explicit only |
| `.auto` | AVX2 when available, otherwise portable4 |

The field description records the selected backend and lane count.
Point sampling uses the scalar contract. The simple cellular searches,
SuperSimplex and vector displacements use packed kernels. Ranked searches,
some metric fallbacks and other uncommon instructions still evaluate
individual lanes. The AVX2 sine and variable-power distance filters
[fall back to scalar](rounding.md) for uncertain rounding decisions.
Four, eight or sixteen lanes do not imply a particular speedup.

**The AVX512F paths have never been executed.** No machine used for this
project supports them. They are compiled, their instructions are read
from the object file, and their arithmetic is tested
[on a baseline processor](#testing-sixteen-lanes-on-the-baseline-processor)
with the target feature removed. `.auto` never selects them.

The x86 modules, imports, calls and feature checks use Agni's
`@target::arch("x86_64")` conditions. Runtime feature tests are still
necessary on x86-64. AVX512F uses a separate code path and keeps the
wide vectors behind references, because by-value calls with the feature
enabled cannot be run on a test host.

## Reproduce the checks

Use the [project compiler pin](compiler.md) and LLVM's `llvm-objdump`.
Run from the repository root on the pinned Windows host.

```powershell
python tools/targets.py --portable16 --output .work/target-evidence.json
```

Use `--objdump PATH` to select an LLVM installation. The script checks
the compiler digest and all six profiles reported by the pinned compiler.
For each profile it checks and lints the package with tests, checks
the consumer, then compiles that same consumer with `--release --emit-obj`.
The source plan supplies the two real package roots because Agni's object
output flag belongs to the standalone build command. The script verifies
the object formats and inspects the named 2D Perlin functions for packed
floating-point multiplication. It also checks ARM64 objects for references
to the x86 Perlin kernel or the wide module.

The [vector warp and position results](vector-positions-targets.json),
[sampling architecture results](sampling-architecture-targets.json),
[bulk throughput results](bulk-throughput-targets.json),
[portable4 and grid results](portable-grid-targets.json),
[warp results](warps-targets.json), [earlier packet results](streaming-targets.json)
and [original results](target-evidence.json) cover Agni 0.9.0 compilation
and object inspection with LLVM 23.1.1. Cross-target objects are neither
linked nor run. Instruction
samples establish code generation for those functions only.
The source digest uses LF line endings, matching the Git checkout policy.

## Testing sixteen lanes on the baseline processor

The host used for these checks reported no AVX512F support. The optional
`--portable16` check makes a temporary source copy, removes only the
AVX512F target-feature attributes and selects the sixteen-lane branch in
that copy. The arithmetic bodies, lane counts, test cases and benchmark
comparisons remain unchanged. The compiler can lower these portable
vectors to multiple narrower operations.

This check runs release tests, including unaligned output slices with
lengths 0 through 49, guard values and bitwise comparisons against scalar
samples. It also runs the [family harness](../bench/families/README.md)
for one round, checking grids and positions in 2D, 3D and 4D and
tileable output in 4D. The temporary results and all timings are discarded.
The report retains the comparison counts. Native AVX512F correctness
and performance still require execution on supporting hardware.
