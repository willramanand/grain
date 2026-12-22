"""Pair two Grain builds with the same workload runner. Never scores FastNoise2."""

import argparse
import ctypes as ct
import datetime as dt
import math
import os
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from timing import (CASES, ROOT, SEEDS, SPEC, WORK, Runner, affinity, collect,
                    command, digest, host, save, score, topology)

EXE = Path("bench/candidate/.agni/build/release/candidate.exe")
WORKLOADS = {
    "P2": ["positions 65537", "sparse"],
    "P3": ["positions 1", "positions 257", "positions 4096", "positions 65537", "sparse"],
    "S2": ["grid", "sparse", "positions 65537", "width 15"],
    "S3": ["grid", "sparse", "positions 65537", "width 15"],
    "F2": ["width 1", "width 7", "width 9", "width 17", "width 33", "sparse"],
    "F3": ["sparse", "positions 65537"],
    "H2": ["grid"],
    "G2": ["grid", "positions 65537"],
    "G3": ["grid", "positions 65537"],
}


def parse_mode(value):
    if value in ("grid", "sparse"):
        return value
    name, _, number = " ".join(value.split()).rpartition(" ")
    if name in ("positions", "width", "sparse width") and number.isascii() and number.isdigit():
        count = int(number)
        if 1 <= count <= 1048576:
            return f"{name} {count}"
    raise argparse.ArgumentTypeError(
        "expected grid, sparse, 'positions N', 'width N' or 'sparse width N' with N in 1..1048576")


def dimensions(case, mode):
    shape = {"G2": [512, 512], "G3": [64, 64, 64]}.get(case)
    if not shape:
        shape = CASES[case]["shape"]
    if mode.startswith("positions"):
        return [int(mode.split()[1])]
    if mode.startswith(("width ", "sparse width ")):
        return [int(mode.split()[-1]), 35] + ([11] if len(shape) == 3 else [])
    return shape


class Meter:
    """Count cycles charged to this child, including command handling outside its timer."""

    def __init__(self, runner):
        self.runner = runner
        self.cycles = []

    def read(self):
        count = ct.c_uint64()
        handle = ct.c_void_p(int(self.runner.proc._handle))
        if not ct.windll.kernel32.QueryProcessCycleTime(handle, ct.byref(count)):
            raise ct.WinError()
        return count.value

    def batch(self, count):
        start = self.read()
        ns = self.runner.batch(count)
        self.cycles.append(self.read() - start)
        return ns


def measure(before, after, case, mode, cpu):
    shape = dimensions(case, mode)
    size = math.prod(shape)
    args = ["auto"] + ([] if mode == "grid" else mode.split())
    with TemporaryDirectory(dir=WORK) as a, TemporaryDirectory(dir=WORK) as b, \
            Runner(a, before, case, args) as old, Runner(b, after, case, args) as new:
        prev, curr = old.preflight(size, cpu), new.preflight(size, cpu)
        if curr["validation"] != prev["validation"]:
            raise ValueError(f"{case} {mode} results differ")
        if curr["alignment_mod64"] or prev["alignment_mod64"]:
            raise ValueError("unaligned comparison")
        evidence = {}
        left, right = Meter(new), Meter(old)
        pairs = collect(case, left.batch, right.batch, evidence, initial=128 if size == 1 else 1)
        for runner, record in ((old, prev), (new, curr)):
            record["affinity_after"] = affinity(runner.proc.pid, cpu)
    ratios = [n / o for _, _, _, _, n, o in pairs]
    samples = size * len(SEEDS) * pairs[0][3]
    # Each runner's final 30 invocations belong to the retained pairs.
    after_cycles = left.cycles[-len(pairs):]
    before_cycles = right.cycles[-len(pairs):]
    return dict(shape=shape, before=prev, after=curr,
                after_before_process_cycles=list(zip(after_cycles, before_cycles)),
                before_cycles_per_sample=median(before_cycles) / samples,
                after_cycles_per_sample=median(after_cycles) / samples,
                before_ns_per_sample=median(row[5] for row in pairs) / samples,
                after_ns_per_sample=median(row[4] for row in pairs) / samples,
                median_after_over_before=median(ratios),
                ci95=score.estimate(ratios, SPEC["timing"]),
                warm_before=evidence["reference_calibration"],
                warm_after=evidence["grain_calibration"],
                discarded=evidence.get("discarded", []), cycles=pairs[0][3],
                after_before_ns=[row[4:] for row in pairs])


def build_info(folder):
    return dict(revision=command("git", "-C", folder, "rev-parse", "HEAD"),
                binary=digest(folder / EXE), runner=digest(folder / "bench/candidate/src/main.agni"),
                sources={file.name: digest(file) for file in sorted((folder / "src").glob("*.agni"))})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="older checkout with this run's candidate source")
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    parser.add_argument("--cases", nargs="+", choices=WORKLOADS, default=list(WORKLOADS))
    parser.add_argument("--modes", nargs="+", type=parse_mode,
                        help="override default modes for all selected cases")
    args = parser.parse_args()
    if len(set(args.cases)) != len(args.cases) or (args.modes and len(set(args.modes)) != len(args.modes)):
        parser.error("duplicate cases or modes would overwrite observations")
    if args.output.exists():
        parser.error("choose a new output file")
    baseline = args.before.resolve()
    previous, current = build_info(baseline), build_info(ROOT)
    if previous["runner"] != current["runner"]:
        raise ValueError("both builds must use the same candidate source")
    results = dict(scope="Grain automatic backend, after first for even pairs. GF means after then before.",
                   timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
                   before=previous, after=current, host=host(),
                   compiler=digest(WORK / "pin/bin/agni.exe"), cpu_sets=topology(args.cpu),
                   seeds=SEEDS, workloads={})
    affinity(os.getpid(), args.cpu, set_mask=True)
    results["host"]["power_affinity"] = results["host"]["power_affinity"].replace(
        "OS scheduling", f"Windows logical CPU {args.cpu}")
    for case in args.cases:
        for mode in args.modes or WORKLOADS[case]:
            data = measure(baseline / EXE, ROOT / EXE, case, mode, args.cpu)
            results["workloads"][f"{case} {mode}"] = data
            print(case, mode, round(data["median_after_over_before"], 3), flush=True)
            save(args.output, results)


if __name__ == "__main__":
    main()
