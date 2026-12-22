"""Validate and time Grain's public bulk APIs. No external baseline is implied."""

import argparse
from collections import defaultdict
import csv
import hashlib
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
ROOT = HERE.parents[1]
FAMILIES = set(
    """perlin simplex continuous super_simplex value white sine checkerboard
    constant gradient distance cell_value cell_lookup cell_distance cell_second
    cell_difference cell_sum cell_product cell_ratio perlin_fbm perlin_ridged
    minkowski ranked_value ranked_lookup ranked_first ranked_second ranked_difference
    ranked_sum ranked_product ranked_ratio fbm ridged weighted_fbm weighted_ridged dynamic_fbm dynamic_ridged""".split()
)
FAMILIES.update(
    f"{source}_{mode}"
    for source in ("value", "perlin", "simplex", "continuous", "super_simplex",
                   "gradient_grid", "simplex_matrix", "simplex_outer", "super_matrix",
                   "super_outer", "dynamic")
    for mode in ("warp", "progressive", "independent")
)
LAYOUTS = {"grid": 1056, "positions": 1051, "tileable": 1056}


def cpu_name():
    if os.name == "nt":
        import winreg

        key = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            return winreg.QueryValueEx(handle, "ProcessorNameString")[0].strip()
    if Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor()


def source_hashes():
    files = [Path(__file__).resolve()]
    for folder in (ROOT, HERE):
        files.extend((folder / "src").rglob("*.agni"))
        files.extend(folder / name for name in ("agni.toml", "agni.lock", "agni-lint.toml", "agni-fmt.toml"))
    return {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(files)
    }


def summarize(output, rounds):
    rows = list(csv.DictReader(io.StringIO(output)))
    groups = defaultdict(list)
    digests = {}
    for row in rows:
        for key in ("dim", "round", "order", "samples", "calls", "ns", "digest"):
            row[key] = int(row[key])
        shape = row["family"], row["dim"], row["layout"]
        if row["digest"] != digests.setdefault(shape, row["digest"]):
            raise ValueError(f"validation digests disagree for {shape}")
        if (
            row["samples"] != LAYOUTS[row["layout"]]
            or row["calls"] <= 0
            or row["calls"] % 3
            or row["ns"] <= 0
        ):
            raise ValueError(f"invalid observation {row}")
        groups[shape + (row["backend"],)].append(row)

    backends = ["scalar", "portable4"]
    for backend in ("avx2", "avx512"):
        if any(row["backend"] == backend for row in rows):
            backends.append(backend)
    expected = {
        case for case in itertools.product(FAMILIES, (2, 3, 4), LAYOUTS, backends)
        if case[1] == 4 or case[2] != "tileable"
    }
    if expected != set(groups):
        raise ValueError(f"unexpected or missing cases {expected.symmetric_difference(groups)}")

    summary = []
    for case, trials in sorted(groups.items()):
        if [row["round"] for row in trials] != list(range(rounds)):
            raise ValueError(f"missing or duplicated trial for {case}")
        times = []
        for row in trials:
            if (row["round"] + row["order"]) % len(backends) != backends.index(case[3]):
                raise ValueError(f"wrong backend order in {row}")
            times.append(row["ns"] / (row["samples"] * row["calls"]))
        summary.append(
            dict(
                family=case[0],
                dim=case[1],
                layout=case[2],
                backend=case[3],
                median_ns_per_sample=statistics.median(times),
                min_ns_per_sample=min(times),
                max_ns_per_sample=max(times),
            )
        )
    return summary, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", default="agni")
    parser.add_argument("--profile", choices=("strict", "fast"), default="strict")
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.rounds <= 100:
        parser.error("--rounds must be between 1 and 100")
    compiler = shutil.which(args.agni)
    if compiler is None:
        parser.error(f"could not find compiler {args.agni}")
    compiler = Path(compiler).resolve()
    before = source_hashes()
    version = subprocess.check_output([compiler, "--version"], text=True).strip()
    with tempfile.TemporaryDirectory() as directory:
        exe = Path(directory) / ("families.exe" if os.name == "nt" else "families")
        for command in (
            ["fetch", "--offline", "--locked"],
            ["fmt", "--check"],
            ["lint", "--offline", "--locked", "--test", "--deny-warnings"],
            ["build", "--offline", "--locked", "--release", "-o", exe],
        ):
            subprocess.run([compiler, *command], cwd=HERE, check=True)
        run = subprocess.run(
            [exe, str(args.rounds), args.profile],
            cwd=HERE,
            stdout=subprocess.PIPE,
            text=True,
        )
        if run.returncode:
            previous = run.stdout.splitlines()[-1:] or ["no complete trials"]
            raise SystemExit(f"benchmark exited {run.returncode}, last output {previous[0]}")
        summary, rows = summarize(run.stdout, args.rounds)
        binary_hash = hashlib.sha256(exe.read_bytes()).hexdigest()
    if before != source_hashes():
        raise SystemExit("sources changed during run, refusing to write measurements")
    report = {
        "machine": {
            "cpu": cpu_name(),
            "logical_cpus": os.cpu_count(),
            "architecture": platform.machine(),
            "platform": platform.platform(),
        },
        "compiler": version,
        "compiler_sha256": hashlib.sha256(compiler.read_bytes()).hexdigest(),
        "executable_sha256": binary_hash,
        "source_sha256": before,
        "build": "release",
        "profile": args.profile,
        "rounds": args.rounds,
        "seeds": [0, 1337, -1729],
        "summary": summary,
        "observations": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{len(summary)} cases, {len(rows)} observations saved to {args.output}")


if __name__ == "__main__":
    main()
