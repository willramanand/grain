# Recipe format and preparation

## Persist a field

```agni
let bytes = try terrain.encode2();
let saved = try grain::Recipe::decode(bytes.as_slice());
let field = try saved.prepare2(.auto);
```

See the [working example](../examples/showcase/src/main.agni) for separate processes. The recipe owns its graph. A decoded recipe exposes `dimensions()`, `prepare2`, `prepare3`, `prepare4` and `encode()`. The backend is chosen at preparation and is not saved. A dimension mismatch is an error.

## Native revision 1

All records are packed sequences of **little-endian u32 words**. Floating-point words are exact IEEE binary32 bits. There is no padding, optional trailer, pointer, dispatch mode or cached machine state. The stable identities below cover the [numerical specification](numerics-v1.md). Change the relevant revision if observable behavior changes.

| Byte offset | Header meaning |
| ---: | --- |
| 0 | ASCII `GRAN`, integer `0x4e415247` |
| 4 | Schema 1, including operation tags and parameter layout |
| 8 | Generator 1, including spatial mixer, gradient choice, interpolation, simplex variants, signed seed bits, octave seed advance, normalization and transform order |
| 12 | Coordinate revision 1, input units, indexed x-fastest grids, axis order x/y[/z] and separate step and offset operations |
| 16 | Dimension 2 or 3 |
| 20 | Reserved. Written as 0. A decoder accepts 0 or 1 and rejects anything else. |
| 24 | Node count 1–256 |
| 28 | Result node, equal to the count |

Each **44-byte node** starts at `32 + 44 * (id - 1)`. IDs start at one. Words 0, 1 and 2 are the operation tag and inputs A and B. Words 3–6 are the float parameters p, q, r and s. The final four words are signed i32 octave count, gain bits, lacunarity bits and a normalization flag (0 or 1). For non-fractal operations write exactly 1, 0.5, 2.0 and 1. Unused references and unused parameter words must be zero.

| Tag | Operation | Inputs | Parameters in order |
| ---: | --- | --- | --- |
| 1 | Perlin | Domain A | Feature size |
| 2 | Retired | | [Rejected](#retired-numbers) |
| 3 | Perlin fBm | Domain A | Feature size and explicit octave settings |
| 4 | Ridged Perlin | Domain A | Feature size and explicit octave settings |
| 5 | Constant | None | Value |
| 6–9 | Add, multiply, min, max | Scalar A and B | None |
| 10 | Clamp | Scalar A | Low, high |
| 11 | Remap | Scalar A | Source low, source high, destination start, destination end |
| 12 | Coordinate transform | Domain A | Scale, x offset, y offset, z offset |

Domain zero is the original point. Other domain inputs must identify a prior transform. Scalar inputs must identify prior value nodes. Self-references, forward references, unused nodes and a domain result are rejected. Topological order makes cycles impossible. `invalid_graph` reports the offending node and reference. The decoder checks length, revisions and count before allocating the bounded node list. A valid record occupies 76 to 11,296 bytes. The caller handles file size limits before reading an entire untrusted file.

`Noise::simplex` writes tag 17 of [revision 2](#native-revision-2), so a 2D or 3D graph that uses it is a revision 2 file.

### Retired numbers

Operation tag 2 and vector bases 1 and 2 named simplex generators with a squared support of 0.6. Their samples [jumped between adjacent inputs](numerics-v1.md#continuity) in 3D and 4D, so they were deleted. The numbers will never be assigned again.

| Number | Decoding it returns | Replacement |
| --- | --- | --- |
| Operation tag 2 | `invalid_encoding` at the byte offset of the tag | Tag 17 |
| Vector basis 1 | `invalid_parameter` with the node number | Basis 5 |
| Vector basis 2 | `invalid_parameter` with the node number | Basis 6 |

Tag 2 is rejected in 2D too, although tag 17 has the same 2D samples. Nothing is substituted silently, so rebuild such a graph with the constructor. Every remaining number keeps its samples, so the format and numerical revisions are unchanged.

## Dropped options

Some options left the API without a new number. Saved recipes that used them behave as follows. None of them changes its samples silently.

| Saved with | Now |
| --- | --- |
| Fast profile, word 20 equal to 1 | Decodes to the same samples. The profiles never differed in arithmetic. Encoding it again writes 0. |
| `ping_pong_by` | Decodes to the same samples. It was stored as a multiplication and a ping-pong, which both remain. |
| `displace3` in 2D, tag 44 | Fails with `invalid_parameter`, which names the node. Earlier releases ignored the z source. Rebuild it with two `offset_by` calls, or with `warp` and `Noise::from_components` when both offsets must read the original point. |
| `warp_by` and `warp_layers` with omitted axes | Decodes to the same samples. The record stores all four factors, so only new calls get the new default. |

## Native revision 2

The encoder selects revision 2 for any 4D graph or any graph containing at least one operation beyond tag 12. A 2D or 3D graph containing only original operations must use revision 1. Schema, generator and coordinate words at offsets 4, 8 and 12 all equal 2. A mixed header is invalid. Dimension at 16 is 2, 3 or 4. The reserved word, count and result have the same meanings as before.

A record is **56 bytes**. The first eleven words retain the revision 1 layout. Words 11 and 12 are references C and D. Word 13 holds an i32 in two's complement. The maximum file is 14,368 bytes, including the header. All references use one-based IDs, with zero for an absent operand or original domain. Unused float words are positive zero. Unused fractal settings are one octave, gain 0.5, lacunarity 2, normalized true. Missing integer controls default to zero. The [decoder](../src/codec.agni) and [graph validator](../src/program.agni) check the record and the expanded graph before returning a recipe.

| Tags in order | Operators | Inputs and controls |
| --- | --- | --- |
| 1–12 | Original operations | As above. Uniform scale also scales w, whose translation is zero. |
| 13–18 | Value, white, checkerboard, sine, simplex, SuperSimplex | A domain, p size |
| 19–21 | Cellular value, distance, lookup | A domain for 19–20 or lookup field for 21. p size, q jitter, integer metric plus eight times distance mode |
| 22–23 | Gradient, point distance | A domain, p–s weights or center, integer metric for 23 |
| 24–27 | Subtract, divide, modulus, power | A and B values |
| 28–29 | Smooth min, smooth max | A and B values, p radius |
| 30 | Blend | A and B endpoints, C weight |
| 31–32 | Absolute, signed square root | A value |
| 33–34 | Terrace, ping-pong | A value, p step or frequency, q smoothing for 33 |
| 35–36 | Axis scale, axis offset | A field, p–s axis coefficients |
| 37–38 | Rotate, seed offset | A field, integer plane and p radians for 37 or integer increment for 38 |
| 39–40 | Field fBm, field ridged | A field, optional B gain and C strength, p strength when C is absent, octave settings |
| 41–43 | Single, progressive, independent warps | A field, B displacement, p amplitude, octave settings for 42–43 |
| 44 | Displace | A field, B–D simultaneous x, y, z offsets. 3D and 4D only |
| 45–46 | Cache, affine domain | A field, p scale and q–s offsets for 46 |
| 47–50 | Add dimension, remove dimension, integer power, dynamic offset | A field, B coordinate for 47 or offset for 50, integer axis for 48 or 50, exponent for 49 |
| 51–53 | Ranked value, distance, lookup | A grid jitter, B size jitter, C exponent, D lookup field for 53, p size, integer ranked selector |
| 54 | Minkowski distance | A exponent, p–s center |
| 55 | Dynamic terrace | A field, B smoothing, p step |
| 56–57 | Dynamic smooth min, smooth max | A and B fields, C radius |
| 58–60 | Dynamic single, progressive, independent warps | A field, B displacement, C amplitude, p–s axis multipliers. D gain and octave settings for 59–60 |
| 61 | Improve plane | A field, integer 0 for XY or 1 for XZ |
| 62 | Vector basis | A domain, p size, integer basis |
| 63 | Fade curve | A field, integer 0 linear, 1 Hermite or 2 quintic |
| 64 | Normalize fade | A control, B and C endpoints. Equal endpoints give 0.5 |
| 65 | Component vector | A–D simultaneous x, y, z, w fields |
| 66 | Weighted warp | A must reference tag 59 or 60, B strength |

Axis numbers are x, y, z, w from zero. Rotation planes are XY, XZ, YZ, XW, YW and ZW from zero. Vector bases are gradient grid 0, SuperSimplex matrix 3, SuperSimplex outer product 4, simplex matrix 5 and simplex outer product 6. Numbers 1 and 2 are [retired](#retired-numbers). Metrics in order are Euclidean, squared Euclidean, Manhattan, hybrid, max-axis and Minkowski. Tags 19–21 and 23 have no exponent input, so Minkowski means exponent two there and equals Euclidean apart from rounding. The constructors no longer write it, but it still decodes. Distance modes in order are first operand, second operand, absolute difference, sum, product and ratio. Value and lookup use mode zero. The ranked selector is `metric + 8*mode + 64*firstRank + 256*secondRank`. Ranks are zero-based through three. For value and lookup, secondRank must be one. Ratios cannot select rank zero as denominator.

See the [field guide](fields.md) for operations, validation, the expanded schedule and its workspace. [Studio interoperability tests](../tools/studio/interop.test.mjs) construct records outside the library and check native preparation. Base64 in Studio encodes these same bytes. FastNoise2 node strings use their own format.

## Revision 1 execution

The [builder](../src/recipe.agni) interns identical nodes during composition. Its equality key includes both input references, every float bit and the fractal settings. All nodes in one plan use the same dimension, seed context and revision. Applying a transform prepends a domain to every affected leaf. A shifted copy cannot erroneously share the original evaluation.

The [planner](../src/plan.agni) enforces 256 nodes, depth 32 and 4,096 base evaluations per sample. Bounds propagate forward for values and backward for domains. Preparation can reject mathematically safe graphs when the conservative bounds cannot establish safety. The package uses Agni's standard collection allocation policy during construction, preparation and encoding. Heap exhaustion has no promised recoverable error path.

A single leaf or fractal and a two-dimensional fBm plus ridge-times-Perlin expression retain direct kernel parameters. The fused path computes the three branches for the same lane group and stores the combined result. Other shapes, including graphs that contain 2D or 3D simplex leaves, use a [bounded schedule](../src/schedule.agni) with slots recycled on the last read. Each instruction processes a group of points. Scalar batches contain up to four points. The [portable4](../src/schedule4.agni) and [AVX2](../src/schedule8.agni) schedules use four and eight lanes respectively. Short groups repeat the last valid input, and write only the requested results. No caller workspace is required.

`describe().scratch_bytes()` reports the maximum local array storage for a plan. Registers, other locals, spills, stack frames and caller buffers are separate.

| Plan | Bytes |
| --- | ---: |
| Scalar or portable4 schedule, up to eight live slots | 432 |
| Scalar or portable4 schedule, more than eight live slots | 12,336 |
| AVX2 schedule, up to eight live slots | 3,456 |
| AVX2 schedule, more than eight live slots | 24,672 |
| AVX2 2D Perlin or fractal | 1,408 |
| AVX2 2D fused | 3,456 |
| AVX2 3D Perlin or fractal | 2,816 |
| AVX2 2D simplex | 1,024 |
| AVX2 3D simplex | 256 |
| Other specializations | 0 |

AVX2 simplex grids reuse scaled x coordinates across rows and depths. A tile has a side of [16, 32 or 64 samples](adaptive-review.md) and holds up to eight groups of eight floats. Sparse 2D grids can use a wider strip of 32 groups. The maximum above covers either traversal. A 2D position fill can instead use a 256-byte array of lattice keys when at least 2,048 points occupy a small region. The field-wide maximum stays the same. A 3D simplex position fill needs no array.

The AVX2 grid paths retain at most 32 rows by eight lanes or 64 depths by eight lanes. Each 2D octave reserves space for 32 row keys, 32 displacements and 32 fade weights. A fused strip holds three branch sums and uses one set of row arrays at a time. The 3D path prepares 64 z keys, displacements and fade weights. A general schedule reserves one input slot plus 8 or 256 temporary slots. An AVX2 schedule with up to eight live slots processes up to four eight-lane groups per instruction. Each slot holds x, y and z for each group. Larger plans process a single eight-lane group to keep the maximum bounded. Positions can finish with a separate partial group. For small AVX2 plans, rows of one to eight points share a dispatch across up to four adjacent rows in a plane. Each vector stays within its own row. Wider grids batch horizontally. Shallower grids and position fills can use less storage than this plan-wide maximum.

## Frozen example

The [tile recipe](../fixtures/replay/tile.grain) is 2D normalized fBm at feature size 46 with six layers. Its [binding](../fixtures/replay/tile.binding) stores three little-endian signed i32 words for seed 1337 and origins −128, −64. The showcase fixes counts 257, 129, steps 1, 1 and offsets 0.75, 0.5. The SHA-256 of all 33,153 little-endian output words is `12f1f582eb689d4b897b121e5ba768a2b48826de6bd296348f0585dd96b9a829`. The [verification script](../tools/verify.py) compares the recipe, binding, preview and output digest before starting the second process. [Negative tests](../tests/recipes.agni) cover every shorter record length, an appended byte, changed revisions, illegal tags, flags, references, dimensions, defaults and depth.
