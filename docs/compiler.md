# Agni compiler and capability ledger

See [revision 2 target support](target-support.md) for the six object targets, ARM64 dispatch and forced AVX-512. Measurements and limitations below describe the original implementation.

## Pin and reproduction

Tested on Windows 11 Pro 10.0.26300, Intel Core i9-13900K, 32 logical
processors. The pin is [Agni 0.10.1 for Windows x64](https://github.com/willramanand/agni/releases/tag/v0.10.1)
with LLVM 23.1.6 and the same archive's standard library. The compiler
reports host `windows-x64`. The arithmetic probe emitted target triple
`x86_64-pc-windows-msvc` with `agni build probes/simd/arithmetic.agni
--release --emit-llvm`. The executable and library were extracted
together in `.work/pin`. No compiler development build enters this matrix.

| Artifact | SHA-256 |
|---|---|
| agni-0.10.1-windows-x64.zip | `b4f0366b4625ecc0eb91834e60a2c6a1a89fa1a1420eaf056a27540e19ee9dbc` |
| bin/agni.exe | `ec9a0a208694d01216542aa61e6db4695c744f293816f1e4bd5da5eb3f83dbf8` |
| share/agni/stdlib, 285 files, digest from [verify.py](../tools/verify.py) | `390e36c6d1283044c046a49a4901fee48db29b2cac97306f24c615dc1e3ba97f` |

The sources moved from 0.9.0 to 0.10.0 and then to 0.10.1 without an
intended change in output. The tests, oracles, replay fixtures and
rejection probes pass on 0.10.1. The allocation probe again observed no
allocations in cold, warm and rejected fills. The standard library is the
same in 0.10.0 and 0.10.1. The recorded instruction counts, build costs
and allocation sizes below were measured with 0.9.0. For timings see the
[0.10.1 comparison](../bench/results/agni-0.10.1/README.md).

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
static instruction counts, recorded byte requests and SHA-256 digests
of the library and consumer sources with LF line endings.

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

AVX2 functions can take and return 32-byte vectors by value. Agni passes
wide vectors indirectly, so a baseline function and an AVX2 function agree
on the call. The [regression check](../probes/simd/wide_abi.agni) calls a
baseline and an AVX2 function by value, neither of them inlined. The probe
driver runs it in both modes.

Agni 0.10.0 and older rejected the AVX2 signature (E0901) and crashed with
0xc0000005 in the baseline call. Grain therefore passed every wide vector
by reference. The small eight-lane helpers that LLVM inlines anyway now take
and return values: lattice index, hash, corner gradients and the planes of
the lattice cell. This is simpler and has the same speed.

The larger AVX2 kernels, such as `block8`, `perlin3x8`, `fractal2x8` and
`value8`, still read and write through references. By value they gave the
same samples, but made 50 of 1,365 benchmark rows slower, 44 of them on
AVX2, by up to 16 percent. The exception was checkerboard on 2D positions
at +89 percent, where LLVM stopped inlining a helper of three
instructions. An indirect argument is a copy to the stack, and the copy
stays wherever the call does. References also remain in these places:

* Functions that write several results, a strip or an accumulator.
* The generated [packet](../tools/packets.py), [cell](../tools/search.py)
  and [support](../tools/support.py) kernels. One template serves 4, 8 and
  16 lanes, and arrays of vectors are passed by reference in any case.
* The AVX-512 kernels. No test host can run them with the feature enabled,
  so a new calling convention there would go out untested.

### Enum equality

The default body of `ops::Eq` in the standard library tests both values
against every variant in turn, up to the one that matches. For the 65
operations of a Grain graph that is a function of about 650 instructions.
LLVM reduces it to one integer comparison when it inlines the call and one
side is a constant. When it does not, the comparison runs in full.

The [standalone reproducer](../probes/enum_equality.agni) compares two
values of an enum with 64 variants and no fields, in a function that is
not inlined. Best of 40 rounds on an i9-13900K, median of three runs:

| Comparison | ns per call |
|---|---:|
| `a == b`, both the first variant | 0.73 |
| `a == b`, both the last variant | 34.9 |
| The two variant tags, both the last variant | 0.64 |

The expected cost of `a == b` is the cost of the tag comparison. To run it:

```powershell
& $agni run --release probes/enum_equality.agni
```

This was the cause of the slower portable4 warps after the move from
0.9.0 to 0.10.0. The body of `ops::Eq` is the same in both. The 0.9.0
build of the benchmark inlined the comparison into the packet loop, and
the 0.10.0 build called it once per packet. That is a choice of the
inliner for one program, not a slower comparison: a program built for one
warp alone is slow with both compilers. Grain's `Op` now compares tags
itself, so the result no longer depends on inlining.

### Release code generation

The [original ledger](https://github.com/willramanand/grain/blob/c43ecf827be8ff64fd7e2d703a25c098f2fa4c06/docs/compiler.md)
and [original profile](https://github.com/willramanand/grain/blob/c43ecf827be8ff64fd7e2d703a25c098f2fa4c06/probes/evidence.json)
record the initial implementation. Its plane and volume loops called the
generic evaluator per eight outputs. The revised dispatcher chooses the
grid strategy after validation. The four-lane and scalar paths remain
available. AVX2 handles shallow non-simplex volumes with the earlier loop.

CDB reads each selected procedure's address and byte length from the
release PDB. The [driver](../probes/check.py) uses line records to distinguish
the modules that each define a function named `grid`. It checks that it
has disassembled the entire procedure. Static counts include cold
branches and depend on this compiler and build. The [current evidence](../probes/evidence.json) includes reads and stores
of YMM registers addressed through RSP. These counts include arguments
and locals, omit other addressing modes and cannot identify dynamic
spill traffic. The [previous consumer](https://github.com/willramanand/grain/blob/83746bc/probes/evidence.json)
and the current consumer both exercise six kinds of position fills. Both builds include a full grid traversal. The probe appends
a relative address to duplicate symbols. Ranges cover the emitted
specializations of an AVX2 procedure.

| Procedure | Earlier instructions | Current instructions | Earlier YMM stores | Current YMM stores | Current YMM reads |
|---|---:|---:|---:|---:|---:|
| bulk::fill | 701 | 701 | 0 | 0 | 0 |
| plane::grid | 678 | 678 | 20 | 20 | 20 |
| plane::octave | 324 | 324 | 28 | 28 | 4 |
| volume::grid | 1028 | 1028 | 55 | 55 | 53 |
| simplex::grid | 3388 | 3595 | 78 | 80 | 81 |
| simplex::columns | 153 | 153 | 0 | 0 | 0 |
| simplex::positions2 | 1373 | 1101 | 19 | 20 | 17 |
| simplex::positions3 | 1124 | 1124 | 12 | 12 | 12 |
| bulk::positions8 | 351 | 351 | 6 | 6 | 6 |
| bulk::evaluate8 | 112 | 112 | 11 | 11 | 5 |
| bulk::grid8 | 395 | 395 | 8 | 8 | 8 |
| bulk::valid_prefix | 83 | 86 | 0 | 0 | 0 |
| cpu::block4 | 408 | 408 | 0 | 0 | 0 |
| cpu::block8 | 132 | 132 | 0 | 0 | 0 |
| cpu::perlin3x8 | 301 | 301 | 16 | 16 | 16 |
| schedule::execute | 1542 | 1542 | 0 | 0 | 0 |
| schedule4::execute | 314 | 314 | 0 | 0 | 0 |
| schedule8::execute | 921–1027 | 921–1027 | 18–32 | 18–32 | 34–61 |
| schedule8::run_octaves | 201–209 | 201–209 | 18 | 18 | 12 |
| schedule8::grid | 458–802 | 458–802 | 34–40 | 34–40 | 8–32 |
| schedule8::positions | 507–535 | 507–535 | 5–32 | 5–32 | 3–4 |

The 2D simplex position evaluator now receives bounds computed
during validation. The setup work moved out of `simplex::positions2`.
A missing standalone
symbol in the table indicates that the probe found no separate body.
The [loop analysis](../bench/results/adaptive/README.md#loop-analysis)
follows individual paths through the timed binary. These whole-procedure
counts include setup, error branches and partial groups.

No AVX-family mnemonic appeared in the inspected fill, perlin2, block4 or
fractal2x4 bodies, and no fused multiply-add appeared in the inspected
procedures. This is a sample of the image. Static instruction counts alone
do not measure execution time.

The AVX2 path uses the pin's `_mm256_cvttps_epi32` after mathematical
floor. Each converted lane is finite, already integral and below 2²⁴ in
magnitude by [the coordinate bounds](numerics-v1.md). Signed truncation
therefore agrees with the scalar conversion. This removes the former
per-lane float conversion guards from block8. The two planar gradient
components are selected from eight packed entries by the low three
mixer bits.

* **2D Perlin and fractals.** For one octave of an eight-column strip,
  x displacement, x fade and the x contribution to the lattice key stay
  fixed. The kernel prepares the y lattice keys, fractional displacements
  and fades eight rows at a time. Since Y_PRIME is odd, its product
  modulo 2³² is unique for each distinct 32-bit lattice index. While the
  key stays unchanged, all four corners retain their x products and
  signed y coefficients. Every row evaluates all four dot products and
  blends. The fused path combines the three completed strips without
  allocating full branch grids.
* **3D Perlin and fractals.** At depths of eight or more the analogous
  loop runs along z. Two faces hold the eight corner gradients until the
  z floor changes. The dot products can use their constant x/y part and
  signed z coefficient. The kernel prepares z keys, displacements and
  quintic fades in groups of eight per octave. It preserves the order
  of the y and z coordinates.
* **Simplex.** Grid fills prepare eight integral x indices at a time.
  Every valid index is exactly representable in binary32. Reapplying
  step, offset and scale preserves the scalar order of operations.
  Lanes choose corners independently, including the scalar tie priority.
  For 2D grids, an axis with at least eight positions and a scaled step
  of at least one selects direct hashing with up to 256 cached x
  coordinates shared across all rows. A single vector suffices for a
  row of up to eight. Rows of 9–15 samples process one full group
  and the remaining lanes in the same pass. Other grids reuse up to 64 x coordinates across
  the rows and depths of each tile. The [tiling policy](adaptive-review.md)
  selects 16, 32 or 64 samples per axis. Positive steps, scale and
  skew make the skewed coordinates monotone. If the opposite endpoint
  floors differ by at most two per axis, four vertices per axis suffice
  including the upper neighbor. Otherwise the loop hashes corners
  directly. The packed 2D path uses three byte shuffles (vpshufb)
  to select gradient indices. The packed 3D path selects four-bit
  gradient codes by permutation and variable right shift. The 2D
  AVX2 comparison subtracts the binary32 words of the two fractions.
  Their values lie in [0, 1], with positive zero on cancellation, so
  word order is monotone and the difference fits in a signed 32-bit
  lane. Its sign chooses y first, leaving ties to x. The 3D path
  compares the three signed words directly with priority x, y, z.
  Under the documented arithmetic, subtracting negative zero from
  itself yields positive zero. Positive subnormals and a rounded
  fraction of exactly one retain their order. The 3D row view bounds
  full groups and a possible partial store to the current tile.
* **Tails.** The two strip paths duplicate the last valid index in
  otherwise unused lanes. This leaves extrema unchanged. Partial stores
  write only valid elements. AVX2 simplex and shallow volumes use the
  same rule. A nonfused planar strip with one column left and at least
  eight rows can process that column down the y axis. Every path uses
  the original layer count and seed order.
* **Arbitrary positions.** AVX2 checks complete groups against the
  coordinate bound before any output writes. If a group fails, scalar
  checks resume at its first point to preserve error precedence.
  A one-point request uses the scalar evaluator after validation.
  Both AVX2 simplex loops finish up to seven trailing points with the
  scalar kernel. The 3D loop hashes each vertex directly. For 2D fills
  of at least 2,048 positions, validation also bounds the complete groups.
  A rectangle of up to 64 lattice vertices including upper neighbors
  fits in eight 32-bit lanes. The fill mixes the keys once, then uses
  a permutation and variable right shift to look up each gradient.
  Shorter inputs and larger rectangles use direct hashes.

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
estimate. The experiment stays separate from the shipped AVX2 conversion.
The bias method needs the tighter 2²³ bound, including skew and rounding.

## Allocation observations

The [CDB command file](../probes/allocations.cdb) observes the process
launched from this consumer. Phase markers separate a known allocation,
recipe construction, preparation, first calls, warm calls and error
paths. The runtime hooks are observed at function entry. Windows heap
events are an independent check and can report nested or duplicated
requests including debugger effects. Do not add the two series.

* The control requested 16,384 bytes and reallocated to 32,772 bytes.
* Recipe creation requested 12,096 bytes over 35 runtime allocations.
  Seventeen preparations requested 19,552 bytes in total, including
  1,040 bytes per B2 plan. No preparation reallocation was observed.
  These are cumulative request sizes. Peak and retained memory are unmeasured.
* The probe reused preallocated arrays of 289, 816 and 2,049 floats. It made
  1,000 warm fills per plan and grid using changing seeds. The 17×17
  cases were Perlin, simplex, six-octave fBm, B2 and clamped B2. The
  volume cases were Perlin, simplex, four-octave fBm and five-octave
  ridged. Both raw and normalized sums ran for fBm, ridged and B2.
  Each specialized volume plan ran at both 16×3×17 and 17×3×2 to cover depth
  stripes and the shallow fallback. Simplex also ran with x step 16
  at 17×17 and 17×3×2 to exercise direct corner hashing alongside the
  unit-step packed tables. Strict clamped plans covered automatic,
  portable4 and scalar selection. A larger strict 3D graph used the
  second scratch tier. Each round also filled 289 positions for the
  automatic clamped graph, the larger graph, 3D Perlin and 3D simplex.
  Two 2,049-point 2D simplex fills exercised compact and scattered
  inputs, each with a scalar remainder.
  Three more calls exercised sparse simplex hashing at
  steps 97 and 83, an 8×9 clamped graph and a 7×9×3 clamped graph.
  The two narrow cases cover full and padded lanes across two full
  four-row batches and a trailing row.
* No runtime allocation, reallocation or observed Windows heap request
  occurred during the 33,000 warm fills or 1,000 rejected B2 short-output
  requests. The 288-float error buffer retained every sentinel. These
  measurements cover the stated calls and configuration only.
* No caller scratch was required. Local AVX2 data arrays occupy
  1,408 bytes in a planar strip, 3,456 bytes in a fused strip and
  2,816 bytes in a depth stripe. Both planar totals include 384 bytes
  for the current octave's row data. Simplex column arrays use at most
  1,024 bytes in 2D and 256 bytes in 3D. The 2D position loop uses
  256 bytes for lattice keys when packing gradients. The scalar and portable4 schedules use
  432 bytes for up to eight live slots or 12,336 for larger plans.
  AVX2 uses 3,456 bytes in the small tier and 24,672 in the large tier. These sizes exclude gradient registers, spills,
  stack frames and caller data.

## Concurrent execution

Three scoped workers reused one prepared plan for 32 rounds each, with
two matching seed streams and one different stream. Each round shuffled
17 rows using a deterministic permutation, included an empty partition
and compared every output bit with the point method. This ran for both
six-octave fBm and the automatically dispatched clamped schedule.

The separate [partition diagnostic](../probes/workers/src/main.agni)
uses one prepared raw F2 field, seed 1337, a 512×512 region and the
contract origin. The caller prepares independent slab buffers, launches
workers in descending row order and joins before comparison. Release
runs with 1, 2, 4 and 32 workers each matched all 262,144 serial outputs.
The [original observations](../probes/workers.csv) predate the strip
optimizations. The driver reruns the equality checks on the current
build. Each elapsed interval includes thread setup and joining. These
single observations do not establish a scaling curve. To rerun from
the root

```powershell
Push-Location probes/workers
& $agni run --release
Pop-Location
```
