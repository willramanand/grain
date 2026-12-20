# Independent benchmark review

The review covers the frozen Windows x64 release pair in [fast-a](../bench/results/fast-a/run-manifest.json). Later source changes need a new build and measurement to support new claims. The comparison is about evaluated work. Grain and FastNoise2 produce different fields at the same seed.

## Eligibility

I resolved FastNoise2 v1.1.1 and its checkout to `903c1f2d2f9d53ddce94cd223f32727d9ab3aeaa`. The FastSIMD checkout for each build matched the source's requested `16450dae9528727e500e7254f635a671f9c7ee2d`. ClangCL 22.1.3 generated Release projects with static linkage. Both feature lists have SSE2, SSE4.1, AVX2 and AVX512. Neither produces a scalar reference. The fast AVX2 project sets the fast floating-point model and `-mfma`. The strict AVX2 project sets `-mno-fma`. Grain uses separate operations in both profiles. The primary comparison therefore uses the same lane width with different contraction policies.

I checked the [Agni adapter](../bench/candidate/src/main.agni) against the [direct C++ adapter](../bench/reference/main.cpp), the [contract](../bench/Grain-Benchmark-Kit/contract.json), and the pinned Perlin, Simplex and Fractal implementations. Both adapters reduce min and max, use x-fastest unit grids and apply feature size once. The index plus offset representation evaluates to the identical binary32 coordinates throughout these small grids. Each seed starts a complete fill. Both sides use all requested octaves, an unnormalized sum, a unit first amplitude, zero weighting, gain 0.5, lacunarity 2 and seed increment 1. The primary R3 transform is 1 − 2 × absolute noise. B2 applies the signed mask without remapping it.

| Cases | Basis for equivalent work (W) | Differences |
| --- | --- | --- |
| P2, P3 | Four or eight corners, quintic, x/y[/z] interpolation | Lattice mixer, gradient assignment, final gain |
| S2, S3 | Three or four corners, matching skew and rank order, reflected 3D unskew, fourth-power attenuation with radius squared 0.5 or 0.6 | Mixer, gradient assignment, gain, rounding order |
| F2, T2, H2 | Six Perlin octaves at 256, matching tile sizes | Perlin differences and precomputed coefficients |
| F3, C3 | Four Perlin octaves at 128, matching axis order | Same differences |
| R3 | Five ridged Perlin octaves at 128 | Same differences |
| B2, separate | Six fBm plus five ridge plus one Perlin, A + B × C | Same differences |

The [quality screen](../bench/results/quality.json) found no flags in the eight distinct recipes over eight additional seeds. Standard deviation ratios were 0.9372–0.9993. Absolute mean shifts were at most 0.0316 reference standard deviations. The predeclared screen is limited to its stated moments, lags, planes, slopes and spectral bins. The 3D simplex rank transition documented by the oracle review also produces a jump in [upstream fast](../bench/results/rank-edge-fast.txt) and [upstream strict](../bench/results/rank-edge-strict.txt) at seed zero. Neither output establishes mathematical continuity.

## Final octave check

I evaluated each full field and an **untimed** variant ending one octave earlier. These auxiliary builds wrote validation grids only. No reduced variant entered the timing table. For B2 both fractals lose their final octave together. RMS means the square root of the mean squared difference over all samples from the three timing seeds.

| Case | Grain RMS | Reference RMS | Grain changed / total | Reference changed / total |
| --- | ---: | ---: | ---: | ---: |
| F2 | 0.00951271 | 0.01021192 | 786432 / 786432 | 786432 / 786432 |
| F3 | 0.03220566 | 0.03327896 | 786428 / 786432 | 786431 / 786432 |
| R3 | 0.04074957 | 0.04071189 | 393216 / 393216 | 393216 / 393216 |
| T2 | 0.00998832 | 0.01048686 | 768 / 768 | 768 / 768 |
| H2 | 0.00977876 | 0.01060001 | 867 / 867 | 867 / 867 |
| C3 | 0.03199118 | 0.03278276 | 393213 / 393216 | 393216 / 393216 |
| B2 | 0.01564343 | 0.01539677 | 786431 / 786432 | 786432 / 786432 |

To repeat on Windows, start from the measured source revision, run the standard fast reference and candidate builds, then run this in Python from the root under the x64 Visual Studio Developer PowerShell. The script needs NumPy, the private Agni pin and ClangCL. It keeps the reduced experiment under a fresh directory.

```python
from pathlib import Path
import re
import subprocess as sp
import tempfile

import numpy as np

root = Path.cwd()
stage = Path(tempfile.mkdtemp(dir=root / ".work"))
short = stage / "short"
(short / "src").mkdir(parents=True)
candidate = root / "bench/candidate"
for name in ("agni.toml", "agni-lint.toml"):
    source = (candidate / name).read_text()
    (short / name).write_text(source.replace("../..", "../../.."))
src = (candidate / "src/main.agni").read_text()
(short / "src/main.agni").write_text(
    re.sub(r"octaves: ([456])", lambda m: "octaves: " + str(int(m[1]) - 1), src)
)
src = (root / "bench/reference/main.cpp").read_text()
(stage / "short.cpp").write_text(
    src.replace("SetOctaveCount(count)", "SetOctaveCount(count - 1)")
)
sp.run([root / ".work/pin/bin/agni.exe", "build", "--release"], cwd=short, check=True)

ref = root / ".work/ref-fast"
clang = next(Path("C:/Program Files/Microsoft Visual Studio").glob(
    "*/*/VC/Tools/Llvm/x64/bin/clang-cl.exe"))
sp.run([
    clang, "/std:c++17", "/O2", "/EHsc", "/MD", "/DNDEBUG",
    "/DFASTNOISE_STATIC_LIB", "/DFASTSIMD_STATIC_LIB", "/DFASTSIMD_IS_RELAXED=1",
    "/I" + str(root / ".work/ref-src/include"),
    "/I" + str(ref / "_deps/fastsimd-src/include"),
    "/I" + str(ref / "fn2/src/fastsimd/FastSIMD_FastNoise/include"),
    "short.cpp", ref / "fn2/src/Release/FastNoise.lib"
], cwd=stage, check=True)

def read(exe, case):
    sp.run([exe, case], cwd=stage, check=True, input="0\n", text=True, stdout=sp.PIPE)
    return np.concatenate([np.fromfile(stage / f"{s}.bin", dtype="<f4")
                           for s in (0, 1337, -1729)])

binary = ".agni/build/release/candidate.exe"
for case in "F2 F3 R3 T2 H2 C3 B2".split():
    for full, reduced in [(candidate / binary, short / binary),
                          (ref / "Release/reference.exe", stage / "short.exe")]:
        delta = read(full, case).astype("d") - read(reduced, case)
        print(case, np.sqrt(np.mean(delta * delta)), np.count_nonzero(delta), delta.size)
```

## Optimized batch inspection

I used `dumpbin /disasm:nobytes` on the two measured executables. In the candidate with SHA-256 beginning `cc26ca08`, the 2D loop at RVA 0x1A560 and the 3D loop at 0x1BAF0 each contain three direct bulk calls, followed by a decrement and back edge. They pass 0, 0x539 and 0xFFFFF93F and read the range payload after every successful call. The fast reference with digest beginning `77e9f017` selects the 2D or 3D bulk virtual method per fill in the loop starting at RVA 0x4F82. Three seed-specific call sites per dimension precede the next cycle. The C ABI calibration uses a separate loop. These observations support retention of the calls on these binaries.
## Independent replay

I re-ran both frozen executables in a private directory for every case and seed. All full-buffer SHA-256 values matched the fast session manifests. I also constructed the x-fastest coordinate arrays directly from the JSON contract, without using either adapter's grid code. The [independent oracle](../tests/oracle/reference.py) agreed bit for bit with the Grain candidate on 5,506,659 primary values plus 786,432 B2 values. The following Python check reproduces that comparison using the measured revision and the oracle in this checkout.

```python
from pathlib import Path
import json
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, "tests/oracle")
import reference as oracle

spec = json.loads(Path("bench/Grain-Benchmark-Kit/contract.json").read_text())
exe = Path("bench/candidate/.agni/build/release/candidate.exe").resolve()
for case in spec["cases"] + [spec["fused_stretch"]]:
    key = case["id"]
    shape = case["shape"][::-1]
    axes = np.indices(shape, dtype="f")[::-1].reshape(len(shape), -1)
    origin = spec["origins_by_dimension"][str(len(shape))]
    axes += np.array(origin, "f")[:, None]
    with tempfile.TemporaryDirectory(dir=".work") as folder:
        subprocess.run([exe, key, "fast", "auto"], cwd=folder, check=True,
                       input="1\n0\n", text=True)
        for seed in spec["seeds"]:
            if key == "B2":
                a = oracle.evaluate("rawF2", axes, seed, 256)
                b = oracle.evaluate("rawR2", axes, seed, 64)
                c = oracle.evaluate("P2", axes, seed, 128)
                expected = a + b * c
            else:
                recipe = {"T2": "F2", "H2": "F2", "C3": "F3"}.get(key, key)
                prefix = "raw" if case["octaves"] > 1 else ""
                expected = oracle.evaluate(prefix + recipe, axes, seed, case["feature_size"])
            actual = np.fromfile(Path(folder) / f"{seed}.bin", dtype="<f4")
            np.testing.assert_array_equal(actual.view("u4"), expected.view("u4"))
```

## Collection and arithmetic

Both [session A](../bench/results/fast-a/timings.csv) and [session B](../bench/results/fast-b/timings.csv) contain 300 chronological pairs. I checked seed order in the executables, one-second warmups in the calibration logs, equal alignment modulo 64, fixed cycle counts per case, and alternating GF/FG order. The shortest batch was 33.1 ms in A and 46.5 ms in B. I independently recomputed the paired medians, both time-per-sample medians, p95 ratios and bootstrap endpoints. For each row set I reset Python's `random.Random(712367)`, drew 30 paired ratios with replacement for each of 10,000 medians and selected sorted entries 249 and 9749 (zero-based). Results matched the reported numbers. All six supplied scorer tests passed.

**All ten primary cases missed in both sessions.** Every lower confidence endpoint exceeded its limit and every p95 ratio exceeded 1.35. The B2 medians were 2.775× and 2.757×, also above its separate 1.00× goal. The two unscored ABI checks (P2, T2) used C and C++ on the same prepared FastNoise2 graph.

The machine ran with OS scheduling and uncontrolled clock frequency. Development work, including a local compilation, overlapped the beginning of A. In A the largest within-case batch reached 3.1× its own runner's median on S2. The P2 median ratio for GF was 5.7% above FG and its last ten pairs were 6.4% above its first ten. In B, H2 had a batch 3.2× its runner's median. The T2 ratio for the last ten pairs fell 5.4% from the first ten. These differences warrant a quieter host before interpreting small changes. They do not change the observed target misses. Both sessions retain the outliers.
