# Recipe format and preparation

## Persist a field

```agni
let bytes = try terrain.encode2(.strict);
let saved = try grain::decode(bytes.as_slice());
let field = try saved.prepare2(.auto);
```

See the [working example](../examples/showcase/src/main.agni) for separate processes. The recipe owns its graph. A decoded recipe exposes `dimension()`, `numerical_profile()`, `prepare2`, `prepare3` and `encode()`. Choosing a different backend does not change the saved profile. A dimension mismatch is an error.

## Native revision 1

All records are packed sequences of **little-endian u32 words**. Floating-point words are exact IEEE binary32 bits. There is no padding, optional trailer, pointer, dispatch mode or cached machine state. The stable identities below cover the [numerical specification](numerics-v1.md). Change the relevant revision if observable behavior changes.

| Byte offset | Header meaning |
| ---: | --- |
| 0 | ASCII `GRAN`, integer `0x4e415247` |
| 4 | Schema 1, including operation tags and parameter layout |
| 8 | Generator 1, including spatial mixer, gradient choice, interpolation, simplex variants, signed seed bits, octave seed advance, normalization and transform order |
| 12 | Coordinate revision 1, input units, indexed x-fastest grids, axis order x/y[/z] and separate step and offset operations |
| 16 | Dimension 2 or 3 |
| 20 | Strict 0 or fast 1 |
| 24 | Node count 1–256 |
| 28 | Result node, equal to the count |

Each **44-byte node** starts at `32 + 44 * (id - 1)`. IDs start at one. Words 0, 1 and 2 are the operation tag and inputs A and B. Words 3–6 are the float parameters p, q, r and s. The final four words are signed i32 octave count, gain bits, lacunarity bits and a normalization flag (0 or 1). For non-fractal operations write exactly 1, 0.5, 2.0 and 1. Unused references and unused parameter words must be zero.

| Tag | Operation | Inputs | Parameters in order |
| ---: | --- | --- | --- |
| 1 | Perlin | Domain A | Feature size |
| 2 | Simplex | Domain A | Feature size |
| 3 | Perlin fBm | Domain A | Feature size and explicit octave settings |
| 4 | Ridged Perlin | Domain A | Feature size and explicit octave settings |
| 5 | Constant | None | Value |
| 6–9 | Add, multiply, min, max | Scalar A and B | None |
| 10 | Clamp | Scalar A | Low, high |
| 11 | Remap | Scalar A | Source low, source high, destination start, destination end |
| 12 | Coordinate transform | Domain A | Scale, x offset, y offset, z offset |

Domain zero is the original point. Other domain inputs must identify a prior transform. Scalar inputs must identify prior value nodes. Self-references, forward references, unused nodes and a domain result are rejected. Topological order makes cycles impossible. `invalid_graph` reports the offending node and reference. The decoder checks length, revisions and count before allocating the bounded node list. A valid record occupies 76 to 11,296 bytes. The caller handles file size limits before reading an entire untrusted file.

## Execution

The [builder](../src/recipe.agni) interns identical nodes during composition. Its equality key includes both input references, every float bit and the fractal settings. All nodes in one plan use the same dimension, seed context, profile and revision. Applying a transform prepends a domain to every affected leaf. A shifted copy cannot erroneously share the original evaluation.

The [planner](../src/plan.agni) enforces 256 nodes, depth 32 and 4,096 base evaluations per sample. Bounds propagate forward for values and backward for domains. Preparation can reject mathematically safe graphs when the conservative bounds cannot establish safety. The package uses Agni's standard collection allocation policy during construction, preparation and encoding. Heap exhaustion has no promised recoverable error path.

A single leaf or fractal and a two-dimensional fBm plus ridge-times-Perlin expression retain direct kernel parameters. The fused path computes the three branches for the same lane group and stores the combined result. Other shapes use a [bounded schedule](../src/schedule.agni) with slots recycled on the last read. Each instruction processes a group of points. Scalar batches contain up to four points. The [portable4](../src/schedule4.agni) and [AVX2](../src/schedule8.agni) schedules use four and eight lanes respectively. Short groups repeat the last valid input, and write only the requested results. No caller workspace is required.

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

The [tile recipe](../fixtures/replay/tile.grain) is strict 2D normalized fBm at feature size 46 with six layers. Its [binding](../fixtures/replay/tile.binding) stores three little-endian signed i32 words for seed 1337 and origins −128, −64. The showcase fixes counts 257, 129, steps 1, 1 and offsets 0.75, 0.5. The SHA-256 of all 33,153 little-endian output words is `12f1f582eb689d4b897b121e5ba768a2b48826de6bd296348f0585dd96b9a829`. The [verification script](../tools/verify.py) compares the recipe, binding, preview and output digest before starting the second process. [Negative tests](../tests/recipes.agni) cover every shorter record length, an appended byte, changed revisions, illegal tags, flags, references, dimensions, defaults and depth.
