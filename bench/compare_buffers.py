"""Compare repeated writes with rotating destinations on two Grain builds."""

import argparse
import csv
import os
from pathlib import Path
import subprocess

from timing import ROOT, affinity, digest, save

EXE = Path("bench/diagnostics/.agni/build/release/diagnostics.exe")
SOURCE = Path("bench/diagnostics/src/main.agni")


def measure(exe):
    lines = subprocess.check_output([str(exe)], text=True).splitlines()
    rows = [row for row in csv.DictReader(lines) if row["kind"] == "buffers2"]
    if [row["parameter"] for row in rows] != ["1", "64"]:
        raise ValueError("expected one fixed and one rotating buffer measurement")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("choose a new output file")
    if digest(args.before / SOURCE) != digest(ROOT / SOURCE):
        raise ValueError("both builds must use the same diagnostic source")
    affinity(os.getpid(), args.cpu, set_mask=True)
    paths = {"before": args.before / EXE, "after": ROOT / EXE}
    results = dict(cpu=args.cpu, runner=digest(ROOT / SOURCE),
                   executables={key: digest(path) for key, path in paths.items()}, pairs=[])
    for i in range(6):
        order = reversed(paths) if i % 2 else paths
        results["pairs"].append({key: measure(paths[key]) for key in order})
    save(args.output, results)


if __name__ == "__main__":
    main()
