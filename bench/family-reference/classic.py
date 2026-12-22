"""Recheck selected families in alternating Grain builds using a private family driver."""
import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path
from statistics import median

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH))
import timing

FAMILIES = ("perlin", "simplex", "perlin_fbm", "perlin_ridged")
WARPS = ("super_simplex",) + tuple(
    f"{basis}_{mode}"
    for basis in ("gradient_grid", "super_outer", "super_matrix")
    for mode in ("warp", "independent", "progressive")
)
# All seven shapes of the three families flagged by the warp recheck.
RECHECK = ("super_outer_warp", "super_outer_progressive", "gradient_grid_progressive")
VECTOR = tuple(
    f"{basis}_{mode}"
    for basis in ("gradient_grid", "simplex_outer", "simplex_matrix", "super_outer", "super_matrix")
    for mode in ("warp", "independent", "progressive")
)
FLAGGED = ("gradient_grid_progressive", "super_outer_progressive")
SUITES = {"classic": FAMILIES, "warps": WARPS, "recheck": RECHECK,
          "vector": VECTOR, "confirmation": VECTOR, "flagged": FLAGGED}
ROUNDS = 9
ORDER = ("before", "after", "after", "before", "after", "before", "before", "after")


def key(row):
    return row["family"], int(row["dim"]), row["layout"], row["backend"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build(directory, revision, compiler, manifest, families):
    # Build only from sources recorded by the full run. Never change the checkout.
    if sha(compiler.read_bytes()) != manifest["agni_sha256"]:
        raise ValueError("Compiler differs from paired run")
    files = {p: h for p, h in manifest["input_sha256"].items()
             if p.startswith(("src/", "bench/families/")) or p.startswith("agni")}
    archive = subprocess.check_output(["git", "archive", "--format=zip", revision, *files],
                                      cwd=BENCH.parent)
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        for name, digest in files.items():
            data = package.read(name)
            if sha(data) != digest:
                raise ValueError(f"Unexpected source for {name} at {revision}")
            dest = directory / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    driver = directory / "bench/families"
    main = driver / "src/main.agni"
    code = main.read_text(encoding="utf8")
    index = code.index("    var two = ArrayList<Work2>")
    condition = " && ".join(f'id != "{family}"' for family in families)
    guard = f"    if ({condition}) {{return ok();}}\n"
    main.write_bytes((code[:index] + guard + code[index:]).encode())
    exe = directory / "classic.exe"
    for command in (["fmt", "src"], ["lint", "--locked", "--offline", "--deny-warnings"],
                    ["build", "--locked", "--offline", "--release", "-o", exe]):
        subprocess.run([compiler, *command], cwd=driver, check=True)
    # Drivers before 7868e34 require a profile. Later ones accept only the rounds.
    return [exe, str(ROUNDS), *(["fast"] if "g::Profile" in code else [])]


def summarize(rows, expected):
    times = defaultdict(dict)
    for row in rows:
        i, r = int(row["pass"]), int(row["round"])
        k = key(row)
        ns, calls, count = (int(row[f]) for f in ("ns", "calls", "samples"))
        if (row["build"] != ORDER[i] or int(row["digest"]) != expected[k]
                or not 0 < calls <= 3072 or calls % 3 or ns <= 0
                or count != (1051 if k[2] == "positions" else 1056)
                or (i, r) in times[k]):
            raise ValueError(f"Invalid observation {row}")
        times[k][i, r] = ns / (calls * count)
    trials = {(i, r) for i in range(len(ORDER)) for r in range(ROUNDS)}
    if set(times) != set(expected) or any(set(t) != trials for t in times.values()):
        raise ValueError("Incomplete focused run")
    results = []
    for k, samples in sorted(times.items()):
        per_pass = [median(samples[i, r] for r in range(ROUNDS)) for i in range(len(ORDER))]
        ratios = []
        for j in range(0, len(ORDER), 2):
            a, b = (j, j + 1) if ORDER[j] == "before" else (j + 1, j)
            ratios.append(per_pass[b] / per_pass[a])
        results.append(dict(family=k[0], dim=k[1], layout=k[2], backend=k[3],
                            median_ratio=median(ratios), faster_pairs=sum(t < 1 for t in ratios),
                            **{f"pair_{j + 1}": t for j, t in enumerate(ratios)}))
    return results


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--agni", type=Path)
    parser.add_argument("--suite", choices=SUITES, default="classic")
    parser.add_argument("--before")
    parser.add_argument("--after")
    parser.add_argument("--before-report", type=Path,
                        help="full baseline run when its archive lives in another directory")
    parser.add_argument("--cpu", type=int, default=6)
    args = parser.parse_args()
    folder = args.directory
    families = SUITES[args.suite]
    if families in (VECTOR, FLAGGED) and args.agni and not (args.before and args.after):
        parser.error("specify --before and --after for a new vector or flagged run")
    before = args.before or ("d450828" if args.suite == "classic" else "424cfb0")
    after = args.after or ("1398527" if args.suite == "classic" else "1e651ed")
    baseline = args.before_report or folder / "before.json"
    reports = [json.loads(path.read_bytes()) for path in (baseline, folder / "comparison.json")]
    if reports[0]["agni_sha256"] != reports[1]["agni_sha256"]:
        raise ValueError("Compiler changed across builds")
    if reports[0]["grain_preflight_by_pass"] != reports[1]["grain_preflight_by_pass"]:
        raise ValueError("Preflight changed across builds")
    expected = {key(row): row["digest"] for row in reports[0]["grain_preflight_by_pass"][0]
                if row["family"] in families}
    if {k[0] for k in expected} != set(families):
        raise ValueError("Missing preflight families")
    path = folder / f"{args.suite}-trials.csv"
    if args.agni:
        with tempfile.TemporaryDirectory() as tmp:
            runs = {name: build(Path(tmp) / name, revision, args.agni.resolve(), report, families)
                    for name, revision, report in zip(("before", "after"),
                                                       (before, after), reports)}
            timing.affinity(os.getpid(), args.cpu, set_mask=True)
            rows = []
            for i, name in enumerate(ORDER):
                out = subprocess.check_output(runs[name], text=True)
                rows.extend({"pass": i, "build": name, **r} for r in csv.DictReader(io.StringIO(out)))
                print(i + 1, name, flush=True)
            summarize(rows, expected)
            write(path, rows)
    with path.open(encoding="utf8", newline="") as stream:
        results = summarize(csv.DictReader(stream), expected)
    write(folder / f"{args.suite}.csv", results)


if __name__ == "__main__":
    main()
