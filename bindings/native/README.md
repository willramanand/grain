# Grain C interface

This optional shared library consumes the public Agni package through a
local path dependency. An opaque `GrainField` owns a prepared field.
Calls sample directly into caller storage. The interface consumes the
same [binary recipes](../../docs/recipes.md) as Grain Studio.

## Build and verify

From the repository root, use the [pinned compiler](../../docs/compiler.md)
and Python 3.10 or newer.

```powershell
python bindings/native/build.py
python bindings/tests/check.py
```

The independent tests require the [Studio sampler](../../tools/studio/README.md),
CMake 3.20 or newer and a C11 compiler. The build checks formatting, runs first-party lint and
checks the locked package offline. Agni's standalone driver then uses
[plan.toml](plan.toml) with `--release --lib shared --emit-header`.
Both package roots point to live sources in this checkout.

On Windows, `bindings/native/.agni` contains `grain.h`, `grain.lib` and
`grain.dll`. Include the generated header, link the import library and
put the DLL beside the application. The header includes compile-time
layout checks and references a symbol specific to its ABI. Recompile
clients when changing the header and library. The checked-in
[header](include/grain.h) is generated with Agni 0.10.0 on Windows x64.
The build compares it byte for byte against the new header. For intentional
changes, regenerate it with `--update-header` and review the diff.

Use `--agni PATH` for a different executable. For a non-Windows build,
use that host's generated header and library together. Only Windows x64
has been exercised as a shared-library host here.

## Use from C

This example fills a 32 × 16 rectangle of a 2D field. Pass an output
buffer for 512 floats.

```c
#include "grain.h"

int32_t sample_tile(const uint8_t *bytes, size_t size, float out[512]) {
    int32_t status;
    GrainField *field = grain_prepare(bytes, size, 0, &status);
    if (!field) return status;
    const GrainAxis grid[2] = {
        {-16, 32, 0.25f, 0.0f},
        { -8, 16, 0.25f, 0.0f}
    };
    GrainRange span;
    status = grain_grid(field, grid, 2, -1729, out, 512, &span);
    grain_destroy(field);
    return status;
}
```

For repeated calls, retain the handle and vary the seed or sampling
coordinates. Free the recipe bytes as soon as `grain_prepare` returns.
Destroy the handle exactly once, after all calls using it have completed
and before unloading the library. Passing null to `grain_destroy` is valid.

- `grain_abi_version()` returns 2. Version 1 had a
  `profile` member in `GrainInfo`, which never affected a sample. The recipe and numeric revisions are
  tracked separately. `grain_describe` reports the numeric revision,
  dimensions, resolved backend, lane count,
  base evaluations, live slots, scratch bytes, coordinate limit and
  output bound.
- `grain_prepare` accepts backend 0 for automatic selection, 1 for scalar,
  2 for portable4, 3 for AVX2 or 4 for AVX512F. It returns null on failure.
  An optional status pointer receives the result code on success or failure.
- `grain_grid` takes exactly one axis per dimension in x, y, z, w order.
  Each axis sets signed origin, sample count, positive step and offset.
  Output length must equal the product of counts. X varies fastest.
- `grain_positions` takes one `GrainSlice` per dimension. Every coordinate
  array must have the same length as the output. Coordinate arrays may
  share storage. One point can be sampled with length 1.
- `grain_tileable` uses a 4D field and a positive width, height and pair
  of steps. Output length must equal width times height. Each axis covers
  one complete period without a duplicated endpoint.
- Lengths count elements except for the recipe size, which counts bytes.
  Output samples are native floats. A nonempty successful fill optionally
  writes the extrema to `span`. An empty grid or position fill leaves
  `span` unchanged. A zero-length sample array may use a null pointer.
  Axis descriptors are still required.

## Foreign memory contract

Pass valid, aligned allocations for the declared lengths. Keep them alive
through each call. Every writable region must be disjoint from all inputs
and other writable regions. The library checks required null pointers,
descriptor counts, sample lengths and overlapping position input/output
buffers. A foreign pointer cannot reveal its actual allocation size,
lifetime or ownership. Do not use stale handles or pass invented addresses.
An Agni panic, including an internal infallible allocation failure, can
terminate the host process.

Successful calls return zero. Validation failures leave output samples
and extrema untouched. Codes 1 through 11 match Grain's error codes.

| Code | Meaning |
| --- | --- |
| 1 | Invalid node parameter |
| 2 | Unknown or unavailable backend |
| 3 | Invalid sampling axis |
| 4 | Coordinate outside the prepared domain |
| 5 | Size overflow, including sample bytes exceeding signed pointer range |
| 6 | Buffer length mismatch |
| 7 | Invalid graph |
| 8 | Graph resource limit |
| 9 | Invalid recipe encoding or size |
| 10 | Unsupported recipe revision |
| 11 | Dimension mismatch |
| 12 | Required null pointer or position array overlapping output |
| 13 | Allocation of the opaque handle failed |
