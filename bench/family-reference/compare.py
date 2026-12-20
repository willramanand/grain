"""Run fresh matched-ISA family diagnostics, alternating entire suites."""

import argparse
import csv
import hashlib
import importlib.util
import io
import itertools
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
GRAIN = BENCH / "families"
WORK = BENCH.parent / ".work"
FAST = WORK / "ref-fast"
SOURCE = WORK / "ref-src"
SIMD = FAST / "_deps/fastsimd-src"
LIBRARY = FAST / "fn2/src/Release/FastNoise.lib"
PIN = "903c1f2d2f9d53ddce94cd223f32727d9ab3aeaa"
SIMD_PIN = "16450dae9528727e500e7254f635a671f9c7ee2d"

def load_driver(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Reuse the original runner's strict validation and input manifest.
families = load_driver("grain_families", GRAIN / "run.py")

EXCLUDED = {
    "continuous": "No compact-support simplex counterpart",
    "weighted_fbm": "No built-in per-sample amplitude normalization",
    "weighted_ridged": "No built-in per-sample amplitude normalization",
    "dynamic_fbm": "No built-in per-sample amplitude normalization",
    "dynamic_ridged": "No built-in per-sample amplitude normalization",
    "dynamic_progressive": "No built-in dynamic layered amplitude normalization",
    "dynamic_independent": "No built-in dynamic layered amplitude normalization",
}
for source in ("value", "perlin", "simplex", "continuous", "super_simplex"):
    for mode in ("warp", "progressive", "independent"):
        EXCLUDED[f"{source}_{mode}"] = "Scalar displacement sampled separately per axis"
for name in families.FAMILIES:
    if name.startswith("ranked_"):
        EXCLUDED[name] = "Minkowski exponent sampled at different coordinates per candidate"
EXCLUDED["ranked_lookup"] = "No non-nearest cellular lookup index"
MAPPED = families.FAMILIES - EXCLUDED.keys()
SHAPES = {
    shape for shape in itertools.product(MAPPED, (2, 3, 4), families.LAYOUTS)
    if shape[1] == 4 or shape[2] != "tileable"
}


def output(command, cwd=HERE):
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest():
    for source, revision in ((SOURCE, PIN), (SIMD, SIMD_PIN)):
        if (output(["git", "rev-parse", "HEAD"], source) != revision or
                output(["git", "status", "--porcelain"], source)):
            raise ValueError(f"expected clean checkout of {revision} at {source}")
    if output(["git", "rev-list", "-n", "1", "v1.1.1"], SOURCE) != PIN:
        raise ValueError("unexpected FastNoise2 tag")
    cache = (FAST / "CMakeCache.txt").read_text().splitlines()
    for option in ("FASTNOISE2_STRICT_FP:BOOL=OFF", "BUILD_SHARED_LIBS:BOOL=OFF",
                   "CMAKE_GENERATOR_PLATFORM:INTERNAL=x64", "CMAKE_GENERATOR_TOOLSET:INTERNAL=ClangCL"):
        if option not in cache:
            raise ValueError(f"expected {option} in pinned reference cache")
    source = next(line.split("=", 1)[1] for line in cache if line.startswith("FN2_SOURCE:"))
    if Path(source).resolve() != SOURCE:
        raise ValueError("reference cache points to a different checkout")
    sources = families.source_hashes()
    for path in (HERE / "CMakeLists.txt", HERE / "main.cpp", HERE / "compare.py",
                 GRAIN / "run.py", BENCH / "timing.py", LIBRARY, FAST / "CMakeCache.txt"):
        sources[path.relative_to(BENCH.parent).as_posix()] = sha(path)
    return sources


def build(folder, compiler):
    for args in (["fetch", "--locked", "--offline"], ["fmt", "--check"],
                 ["lint", "--offline", "--locked", "--test", "--deny-warnings"],
                 ["build", "--offline", "--locked", "--release", "-o", folder / "families.exe"]):
        subprocess.run([compiler, *args], cwd=GRAIN, check=True)
    subprocess.run(["cmake", "-S", HERE, "-B", folder, "-T", "ClangCL", "-A", "x64"],
                   check=True)
    subprocess.run(["cmake", "--build", folder, "--config", "Release",
                    "--target", "family_reference"], check=True)
    return {"grain": folder / "families.exe",
            "fastnoise2": folder / "Release/family_reference.exe"}


def measurements(exe, backend, rounds, grain, cpu, timing, preflight):
    command = [exe, str(rounds), "fast" if grain else backend]
    with subprocess.Popen(command, cwd=HERE, text=True, stdout=subprocess.PIPE) as runner:
        if cpu is not None:
            try:
                timing.affinity(runner.pid, cpu)
            except Exception:
                runner.terminate()
                raise
        data, _ = runner.communicate()
        if runner.returncode:
            raise subprocess.CalledProcessError(runner.returncode, command)
    if grain:
        _, rows = families.summarize(data, rounds)
        for row in rows:
            key = row["family"], row["dim"], row["layout"], row["backend"]
            if row["digest"] != preflight.setdefault(key, row["digest"]):
                raise ValueError(f"Grain validation digest changed for {key}")
        rows = [row for row in rows if row["backend"] == backend and row["family"] in MAPPED]
    else:
        rows = list(csv.DictReader(io.StringIO(data)))
        for row in rows:
            for key in ("dim", "round", "samples", "calls", "ns", "digest"):
                row[key] = int(row[key])
    trials = {shape: [] for shape in SHAPES}
    for row in rows:
        shape = row["family"], row["dim"], row["layout"]
        if (shape not in trials or row["backend"] != backend or
                row["samples"] != families.LAYOUTS[row["layout"]] or
                row["calls"] < 3 or row["calls"] > 3072 or row["calls"] % 3 or
                row["ns"] <= 0 or row["round"] != len(trials[shape])):
            raise ValueError(f"unexpected observation {row}")
        trials[shape].append(row)
    for shape, values in trials.items():
        if len(values) != rounds or len({r["digest"] for r in values}) != 1:
            raise ValueError(f"incomplete or nonrepeatable case {shape} on {backend}")
    return trials


def summarize(passes):
    summary = []
    for family, dim, layout in sorted(SHAPES):
        key = family, dim, layout
        values = {}
        for engine in ("grain", "fastnoise2"):
            trials = [trial for pair in passes for trial in pair[engine][key]]
            if len({r["digest"] for r in trials}) != 1:
                raise ValueError(f"{engine} digest changed across passes for {key}")
            rates = [r["ns"] / (r["samples"] * r["calls"]) for r in trials]
            values[engine] = statistics.median(rates)
        ratio = values["grain"] / values["fastnoise2"]
        summary.append(dict(family=family, dim=dim, layout=layout,
                            grain_ns_per_sample=values["grain"],
                            fastnoise2_ns_per_sample=values["fastnoise2"],
                            grain_time_over_fastnoise2=ratio,
                            grain_elapsed_change_percent=(ratio - 1) * 100))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", default="agni")
    parser.add_argument("--isa", choices=("avx2", "avx512"), default="avx2")
    parser.add_argument("--rounds", type=int, default=3, help="rounds in each of two passes")
    parser.add_argument("--cpu", type=int, help="pin both suites to one Windows logical CPU")
    parser.add_argument("--output", type=Path, required=True, help="destination JSON file")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".json" or not 1 <= args.rounds <= 100:
        parser.error("provide a .json output and a round count between 1 and 100")
    compiler = shutil.which(args.agni)
    if not compiler:
        parser.error(f"Agni executable unavailable at {args.agni}")
    compiler = Path(compiler).resolve()
    timing = load_driver("timing", BENCH / "timing.py") if args.cpu is not None else None
    topology = timing.topology(args.cpu) if timing else None
    inputs = manifest()
    passes = []
    observations = []
    grain_digests = []
    with tempfile.TemporaryDirectory(dir=WORK, prefix="family-build-") as work:
        folder = Path(work)
        executables = build(folder, compiler)
        identities = {name: sha(exe) for name, exe in executables.items()}
        cpp = next((folder / "CMakeFiles").glob("*/CMakeCXXCompiler.cmake"))
        compiler_info = [line for line in cpp.read_text().splitlines()
                         if line.startswith(("set(CMAKE_CXX_COMPILER_ID ",
                                             "set(CMAKE_CXX_COMPILER_VERSION "))]
        if timing:
            topology["verified_mask"] = timing.affinity(os.getpid(), args.cpu, set_mask=True)
        for index, order in enumerate((("grain", "fastnoise2"), ("fastnoise2", "grain"))):
            pair = {}
            preflight = {}
            for sequence, name in enumerate(order):
                print(f"Pass {index + 1}, measuring {name} on {args.isa}", flush=True)
                trials = measurements(executables[name], args.isa, args.rounds, name == "grain",
                                      args.cpu, timing, preflight)
                pair[name] = trials
                for shape in sorted(trials):
                    for row in trials[shape]:
                        observations.append(dict(engine=name, pass_index=index,
                                                 suite_order=sequence, **row))
            passes.append(pair)
            grain_digests.append([
                dict(family=family, dim=dim, layout=layout, backend=backend, digest=digest)
                for (family, dim, layout, backend), digest in sorted(preflight.items())
            ])
    if grain_digests[0] != grain_digests[1]:
        raise ValueError("Grain preflight changed between passes")
    if manifest() != inputs:
        raise ValueError("inputs changed during timing")
    summary = summarize(passes)
    report = {
        "scope": "Diagnostic only, matched ISA and workload families. Outputs differ.",
        "machine": {"cpu": families.cpu_name(), "platform": platform.platform(), "affinity": topology,
                    "architecture": platform.machine(), "logical_cpus": os.cpu_count()},
        "agni": output([compiler, "--version"]),
        "agni_sha256": sha(compiler),
        "cpp": compiler_info,
        "input_sha256": inputs,
        "executable_sha256": identities,
        "fastnoise2": PIN,
        "fastsimd": SIMD_PIN,
        "isa": args.isa,
        "profile": "fast",
        "rounds_per_pass": args.rounds,
        "seeds": [0, 1337, -1729],
        "excluded": EXCLUDED,
        "grain_preflight_by_pass": grain_digests,
        "summary": summary,
        "observations": observations,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with args.output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    print(f"Saved {len(summary)} comparisons and {len(observations)} timings to {args.output}")


if __name__ == "__main__":
    main()
