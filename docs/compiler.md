# Agni compiler and capability ledger

## Pin and reproduction

Tested on Windows 11 Pro 10.0.26300, Intel Core i9-13900K, 32 logical
processors. The pin is [Agni 0.9.0 for Windows x64](https://github.com/willramanand/agni/releases/tag/v0.9.0)
with LLVM 23.1.6 and the same archive's standard library. The compiler
reports host `windows-x64`. The arithmetic probe emitted target triple
`x86_64-pc-windows-msvc` with `agni build probes/simd/arithmetic.agni
--release --emit-llvm`. The executable and library were extracted
together in `.work/pin`. No compiler development build enters this matrix.

| Artifact | SHA-256 |
|---|---|
| agni-0.9.0-windows-x64.zip | `81189ef8e2364b15f08eba804be849e7af46ffc6f69b9a37dd9d13bcce0ad275` |
| bin/agni.exe | `507008178c85890405792ffbbd33fbfe53887d56d6b09e9d92b02e0fc8c29e63` |

From the Grain root in PowerShell, with the pin extracted, run

```powershell
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
& $agni --version
& $agni capabilities --format json
& $agni check --format json
& $agni fmt --check src tests examples probes
& $agni lint --test --deny-warnings
& $agni test
& $agni test --release
python probes/check.py --agni $agni
```

The [probe driver](../probes/check.py) uses Python's standard library.
Windows SDK Debugging Tools for Windows x64 provides CDB. Pass
`--cdb PATH` to select another installation. Use `--skip-debugger` to run
only functional checks without allocation or code-generation evidence.
The debug and release runs use the default dev and release compilation
profiles, with release optimization level 2 and `--debug=full` for the
instrumented consumer's symbols. No global CPU override or FMA requirement
is used. The [checked-in measurement](../probes/evidence.json) includes
static instruction counts and the recorded byte requests.

## A1–A8 checks

| Probe | Observed result on this pin |
|---|---|
| A1 · Binary32 | [Arithmetic probe](../probes/simd/arithmetic.agni) checked negative zero, a subnormal times two, negative floor, finite predicates, rounded √2 and separate product-minus-one versus explicit fused evaluation. The chosen operands produced +0 separately and `0xa8800000` fused in dev and release. |
| A2 · Integers | Signed extremes, wrap at both seed and product boundaries, logical right shift and conversion at the largest representable binary32 below 2³¹ passed. Conversion of 2³¹ to signed i32 was refused. |
| A3 · Views | Nine values at offset one, unaligned load/store, both guards preserved and scalar tail passed. The shared and exclusive overlap example was rejected with E0202. |
| A4 · SIMD | Fixed four- and eight-lane floors, conversions, wrapping products, masks and selects agreed with scalar. The generic-lane declaration in the negative suite produces E0102. |
| A5 · Dispatch | A guarded AVX2 function ran on this host. FMA was gated separately. Repeated the release probe and public consumer under `AGNI_CPU_FEATURES=-fma` and `-avx2,-fma`. With AVX2 masked, automatic selection chose portable4 and an explicit AVX2 request failed. The unguarded example produces E0851. |
| A6 · Ownership | [Scoped threads](../probes/consumer/src/main.agni) shared each of two plans, with separate output arrays and stack scratch. The conflicting capture example was rejected with E0202. See partition results below. |
| A7 · Specialization | The consumer image contains separate scalar, four-lane and guarded eight-lane code. Static method and instruction counts below expose remaining dispatch and conversion costs. |
| A8 · Measurement | The consumer used `std::time::Instant` for a nonzero elapsed interval and `std::hint::black_box` for observable seeds and results. `@runtime::allocate` produces E0801 on this pin. CDB observed runtime allocation, reallocation and Windows heap calls independently. |

The [negative inputs](../probes/simd) are text fixtures. The driver copies
each one to a private standalone source and runs `agni check` expecting
the recorded diagnostic. These are separate from package sources.

### Wide-vector calling convention

The pin rejects functions explicitly annotated for AVX2 that take or
return a 32-byte vector by value (E0901). Baseline functions do accept
these parameters. A baseline helper called from a feature-enabled function
can then use an incompatible convention. In the first experimental P2
loop the caller passed two addresses in RCX and RDX, while the callee
loaded additional input through R8 and R9. The [minimal isolated reproducer](../probes/simd/wide-abi.agni.txt)
adds 1 and 2, expecting eight 3s and exit 0. On this AVX2 host it exited
with 0xc0000005 in both modes before returning valid output.
The reproducer is deliberately excluded from the automated tests.
To reproduce this compiler failure in an isolated build, expect a process
crash on the affected compiler.

```powershell
Copy-Item probes/simd/wide-abi.agni.txt .work/wide_abi.agni
& $agni run .work/wide_abi.agni
& $agni run --release .work/wide_abi.agni
```

The shipped AVX2 functions use references for vector parameters and
results throughout. A small isolated loop using this convention passed
1,032 AVX2 versus scalar comparisons in both modes. The independent
oracle exercises the same kernels through public entry points.

### Release code generation

CDB resolves public and private symbols from the probe's PDB. The driver
uses each symbol through the next named function as a static extent and
excludes alignment traps. Counts include cold branches and may include
padding. They are specific to this build. YMM stack stores include saved
intermediates and call arguments. These stores indicate register pressure. They include more than spills.

| Symbol | Static instructions | YMM stores to stack | Finding |
|---|---:|---:|---|
| fill | 636 | 0 | One feature detection call site, outside the sample loops |
| grid8 | 419 | 12 | Calls evaluate8 per full block and sample for tails |
| evaluate8 | 131 | 11 | Branches on dimension and kind per group. The B2 branch makes two fractal calls and one mask call before combining lanes |
| perlin2 | 229 | 0 | Scalar leaf with checked conversion paths |
| block4 | 408 | 0 | 20 pmuludq, 22 mulps |
| block8 | 319 | 5 | 10 vpmulld, 22 vmulps, 2 vcvttps2dq and 2 vroundps |
| fractal2x4 | 84 | 0 | Loop calls block4 once per octave |
| fractal2x8 | 84 | 8 | Loop calls block8 once per octave |

No AVX-family mnemonic appeared in the inspected fill, perlin2, block4
or fractal2x4 bodies. The guarded path uses packed operations but keeps
scalar lane checks. In block8 alone, 16 each of jp, ja and jae accompany
the two eight-lane conversions. Two panic call sites remain. No indirect
graph calls appeared in the inspected P2 or six-octave path. Different
octave counts use the same loop. Future profiling should isolate the
cost of per-group branching and argument spills before adding variants.

### Candidate-only conversion experiment

[conversion.agni](../probes/simd/conversion.agni) tests a possible
integer conversion for prevalidated integral values with magnitude
at most 2²³. At 2²³ binary32 spacing becomes one. Adding 2²³ to the
absolute integer therefore maps it exactly to the consecutive bit
patterns from 0x4b000000 through 0x4b800000. Subtracting the initial
pattern recovers the magnitude. Apply the original sign modulo 2³².

Every integer from −8,388,608 through +8,388,608 plus negative zero
agreed with checked conversion in dev and release. Twelve alternating
release trials of 16,777,216 conversions had median elapsed times of
16.807 ms checked and 10.642 ms with the bias
([raw trials](../probes/simd/conversion.csv)). This isolated loop
includes input generation and barriers. It gives no field-level speed
estimate. Production continues to use checked casts because the proof
has a precondition that needs separate enforcement through skew,
domain and rounding bounds.

## Allocation observations

The [CDB command file](../probes/allocations.cdb) observes the process
launched from this consumer. Phase markers separate a known allocation,
recipe construction, preparation, first calls, warm calls and error
paths. The runtime hooks are observed at function entry. Windows heap
events are an independent check and can report nested or duplicated
requests including debugger effects. Do not add the two series.

* The control requested 16,384 bytes and reallocated to 32,772 bytes.
* Recipe creation requested 2,408 bytes over ten runtime allocations.
  Nine preparations requested 8,112 bytes in total, including the B2
  plan's 1,040-byte request. No preparation reallocation was observed.
  These are cumulative request sizes. Peak and retained memory are unmeasured.
* The probe reused preallocated arrays of 289 and 102 floats. It made
  1,000 warm fills per plan using changing seeds. The 17×17 cases were
  Perlin, simplex, six-octave fBm, B2 and clamped B2. The 17×3×2 cases
  were Perlin, simplex, four-octave fBm and five-octave ridged. All used
  fast automatic selection except the strict scalar clamped schedule.
* No runtime allocation, reallocation or observed Windows heap request
  occurred during the 9,000 warm fills or 1,000 rejected B2 short-output
  requests. The 288-float error buffer retained every sentinel. These
  measurements cover the stated calls and configuration only.
* No caller scratch was required. The scalar schedule uses a local array
  of 432 bytes for up to eight live slots or 12,336 bytes for a larger
  plan. This excludes stack frames, spills and caller data.

## Concurrent execution

Three scoped workers reused one prepared plan for 32 rounds each, with
two matching seed streams and one different stream. Each round shuffled
17 rows using a deterministic permutation, included an empty partition
and compared every output bit with the point method. This ran for both
six-octave fBm and the scalar clamped schedule.

The separate [partition diagnostic](../probes/workers/src/main.agni)
uses one prepared raw F2 field, seed 1337, a 512×512 region and the
contract origin. The caller prepares independent slab buffers, launches
workers in descending row order and joins before comparison. Release
runs with 1, 2, 4 and 32 workers each matched all 262,144 serial outputs
([observations](../probes/workers.csv)). Each elapsed interval includes
thread setup and joining. These single observations do not establish a
scaling curve. To rerun from the root

```powershell
Push-Location probes/workers
& $agni run --release
Pop-Location
```
