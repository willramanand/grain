# Comparing Grain and FastNoise2

[Current results](../results/adaptive/README.md) · [Gradient packing](../results/gradients/README.md) · [Simplex positions and strips](../results/strips/README.md) · [Initial column caching](../results/sampling/README.md) · [Row batches](../results/row-batches/README.md) · [First simplex and graph pass](../results/hot-loops/README.md) · [Vector results](../results/vector/README.md) · [N6 sessions](../results/n6-rows/README.md) · [Original sessions](../results/README.md) ·
[Independent comparison audit](../../docs/benchmark-review.md) ·
[Workload definitions](../Grain-Benchmark-Kit/contract.json)

This is a separate benchmark. The library and Agni examples have no
dependency on FastNoise2. The measurement scripts use the supplied offline
kit for primary timing arithmetic only. The reference sources, compiler
and build artifacts live under ignored `.work/` directories.

## Reproduce on Windows x64

Use PowerShell 7, Git, Visual Studio with ClangCL and the Windows SDK,
CMake, Python 3.10+ with NumPy, and the pinned Agni binary and standard
library under `.work/pin`. The measured versions are in
[the build record](../results/reference-build.json) and
[session A](../results/fast-a/run-manifest.json). The measured CPU
supports AVX2 and FMA. The quality tool deliberately tests SSE2 and
AVX2, so it requires both. The Agni app is built separately.

Run from the repository root in a fresh work directory. Use the
candidate sources at the revision in the desired session's manifest to
repeat its workloads. The latest Grain runner also accepts explicit
position, width and sparse diagnostics. It aligns the exact output slice
to 64 bytes and leaves preceding and trailing padding outside the slice.

```powershell
pwsh -File tools/pin.ps1
pwsh -File bench/reference/build.ps1
pwsh -File bench/reference/build.ps1 -Strict
$agni = (Resolve-Path .work/pin/bin/agni.exe).Path
foreach ($package in @("candidate","diagnostics")) {
    Push-Location bench/$package
    & $agni fetch
    & $agni fmt --check
    & $agni lint --test --deny-warnings
    & $agni build --release
    Pop-Location
}
Push-Location bench/Grain-Benchmark-Kit
python -m unittest -v
Pop-Location
python bench/quality.py .work/quality.json
python bench/timing.py .work/session-a
python bench/timing.py .work/b2-a --cases B2
python bench/timing.py .work/session-b
python bench/timing.py .work/b2-b --cases B2
python bench/timing.py .work/strict --profile strict --backend avx2 --isa avx2
python bench/timing.py .work/abi --abi --cases P2 T2
python bench/Grain-Benchmark-Kit/score.py .work/session-a/timings.csv
```

The commands above use OS scheduling. To repeat the N6 policy append `--cpu 6` to each timing command on the same host. The Windows driver sets its own affinity before spawning either runner. It checks the inherited mask before calibration and after each case. The [N6 report](../results/n6-rows/README.md) records which core this selected. Verify the CPU topology separately when using another host.

Each output directory must be new. The scorer exits 1 for missing or
missed targets. B2 and ABI use separate diagnostic summaries. No B2 row
belongs in a primary timing file. Review each manifest against actual
quality, source and allocation evidence before assigning eligibility.
Automatic output defaults to D pending review. For the original runs,
a copy of the release candidate and a snapshot of its source hashes
were frozen before further development. To reuse a binary across runs,
pass `--candidate PATH --frozen PRIOR_RUN/run-manifest.json`. The runner
requires a matching executable digest.

The CMake wrapper uses the upstream build unmodified. It verifies the
v1.1.1 checkout, commit `903c1f2d2f9d53ddce94cd223f32727d9ab3aeaa`,
FastSIMD `16450dae9528727e500e7254f635a671f9c7ee2d`, and cache
switches. Both builds generate SSE2, SSE4.1, AVX2 and AVX512 code.
The pinned upstream x64 dispatch excludes scalar. Run
`.work/ref-fast/Release/reference.exe P2 scalar` to reproduce the
unsupported feature diagnostic. All generated dependencies stay in
private build storage. No upstream code ships in Grain.

## Protocol and mapping

The driver gives each long-lived runner its own private working directory.
The first argument is the case ID. Before timing, each side dumps three
little-endian f32 fields with names derived from seeds 0, 1337 and
−1729. The driver checks lengths, finiteness, seed variation, full SHA-256
digests, statistics and last-seed extrema. The runners independently
check every validation range. The reference also verifies literal points
and compares C/C++ samples on the same graph. Standard output starts with
`READY backend setup_ns first_fill_ns address_mod_64`. The driver offsets
reference storage to match Grain. Each positive stdin line requests that
many three-seed cycles. Replies contain elapsed nanoseconds and the last
range. Negative counts invoke upstream C on the reference only. Zero
exits. Input, output, logging and checksumming are outside the timer.
The arithmetic barrier consumes the destination and extrema of every
fill. ABI raw column G denotes C, F denotes C++. Cold times include
graph setup separately from the first call, excluding process launch.

Every grid has unit steps and origins (−321.25, 67.5, −23.75) truncated
to dimensionality. Grain uses integer index plus offset, e.g. −322 +
0.75. The last X of a 512-wide tile is 189.75 and the next row starts
at (−321.25, 68.5). These are exactly representable. The reference
uses world-space starts, `SetScale` once per leaf and zero seed offsets.
The C++ and Agni grids reduce a full f32 min/max in x-fastest order.
Both implementations accumulate unnormalized fractals for these tests.
Grain explicitly opts out of its default normalization. See the
[per-case audit](../../docs/benchmark-review.md) for variant, octaves,
weights, disassembly and the independent final-octave check.

In the comparator, `Utils.inl` XORs the seed with prime-scaled cells
(X F797C5C7, Y 6C060C89, Z 465FD04F), multiplies by B7E0A5F5 and
XORs with its 15-bit right shift. The 2D gradients use signed swaps
of (1+√2, 1) and the 3D gradients use a 16-way selection of signed
axis pairs. The nominal symmetric bounds mapped onto [−1,1] are
1.726796627, 1.036342382, 0.026120808 and 0.030586399 for P2, P3,
S2 and S3 respectively. Simplex uses 0.5 and 0.6 for squared support
radii and a reflected 3D unskew of −0.5. Grain has its own mixer and
gains. The comparison does not imply matching samples or worlds.

## Predeclared comparison screen

Reference and candidate use 256² (2D) and 64³ (3D), origin
(−2017.25, 1067.5, −1023.75) as applicable, step 8, unchanged feature sizes,
and seeds 17, 101, 404, 997, 4099, −37, −733 and −8191. This extends coverage
to new cells. The coarser spacing can alias high octaves, so inspect the
unit-step timed seeds and check actual per-octave contributions separately.
T2/H2 reuse F2's recipe, C3 reuses F3's.

Screen across seeds with population moments. Flag |Δmean| > 0.1 σ_ref,
σ ratio outside [0.9, 1.1], any directional lag-1 or lag-4 correlation
difference > 0.10, or a difference > 0.10 in any fraction of centered
power below 1/32, between 1/32 and 1/8, between 1/8 and 1/4, or above
1/4 cycles per sample. Use all axes, plus ±xy diagonals for orientation.
Record maximum and p99.9 of absolute first differences. Flag duplicate
planes, exact periods through half the side, non-finite data, and slope
maxima above 2× reference. Passing a statistical screen alone cannot earn W.

## Additional diagnostics

```powershell
.work/ref-fast/Release/ref_diagnostics.exe
bench/diagnostics/.agni/build/release/diagnostics.exe
python bench/replay.py
```

[Grain](../results/grain-diagnostics.csv) and
[reference](../results/reference-diagnostics.csv) diagnostics are
**single unpaired observations**. They ran separately from the frozen
sessions during development. No ratio, scaling or repeatability claim
follows from them. SHA-256 of the diagnostic binaries was
`5fefe9674636d65dae6cda765aa5835996a84d1e31f1428d5e3e19f9863a98c1`
for Agni and
`d977885cf9d4f30956dcad0e265fdde767a76e550adcef9e2d37d7685cb1bd6a`
for C++. Fields use automatic dispatch.
Width sweeps use Perlin at scale 64 with 11 rows and 5 planes.
Position sweeps use three deterministic component arrays. Single
sample probes cover exact and negative cells and a large endpoint.
Octave probes vary raw fBm layers at scale 256 on 16×16 grids, with
a separate first fill. Buffer rotation contrasts one 1 MiB destination
with a 64 MiB working set exceeding the 36 MiB L3 reported by Windows.
The synthetic Grain pipeline uses normalized height fBm × 96, a
normalized density threshold of 0.125 and counts qualifying voxels
in a 16×16×512 volume. Worker checks are external row partitions of
raw F2, seed 1337, with thread launch and join. See the separate
[Grain worker results](../../probes/workers.csv). Both compare to their
own full serial field before reporting success.

The replay command checks every timed case and B2 over all timing
seeds against the aggregate field SHA-256s in sessions fast-a and b2-a.
Each of four requested paths must match all 33 receipts. It writes
`.work/replay.json`. Compare that with the recorded
[follow-up validation](../results/replay.json). Source digests cover
working files byte for byte, so line-ending changes can alter hashes.
An output match alone does not transfer timing measurements to a new
binary. Use a new results directory for each build.

## Grain revisions and memory diagnostics

For [the vector comparison](../results/vector/README.md), build the
current candidate and diagnostics first as described above. Compile the
older library against the same runner, using a separate checkout.
Use a fresh output name for each diagnostic. Both scripts pin the driver
before launching the child processes. Select a valid CPU for the host.

```powershell
git clone --no-local . .work/vector-base
git -C .work/vector-base switch --detach ea60738
Copy-Item bench/candidate/src/main.agni .work/vector-base/bench/candidate/src/main.agni
foreach ($package in @("candidate", "diagnostics")) {
    & $agni build --locked --offline --release --manifest-path .work/vector-base/bench/$package
}
python bench/compare_paths.py .work/vector-base .work/paths.json --cpu 6
python bench/compare_buffers.py .work/vector-base .work/buffers.json --cpu 6
```

[Path timing](../compare_paths.py) runs one fast automatic comparison
per shape and operation. The script rejects mismatched runner sources,
unaligned destinations and unequal full-buffer receipts. It records
Windows cycle deltas around each timed batch as well as internal elapsed
time. The [buffer test](../compare_buffers.py) retains the two
`buffers2` rows from each complete diagnostic run. Six rounds alternate
which build starts first. The one-buffer loop always precedes rotation
inside a process. Those timings include a barrier and omit setup.
Neither comparison contributes to the FastNoise2 score.

To reproduce the [focused simplex and graph runs](../results/hot-loops/README.md#reproduction)
use the previous vector build at `72f7ca0` as the baseline. The optional
`--modes` argument overrides the default modes for every selected case.
Choose `grid`, `sparse`, `"positions N"` or `"width N"`. Each count must
be between 1 and 1,048,576 inclusive. Omit the filter to use the
original workload selection.

## Compare several Grain builds

[compare_builds.py](../compare_builds.py) times any number of Grain executables in one interleaved session, without FastNoise2. Name one build twice to get an A/A control. `run` writes one pass of raw samples, and `report` reads every pass and prints one ratio per build pair. The [Agni 0.10 comparison](../results/agni-0.10/README.md) shows the commands.
