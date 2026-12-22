"""Time several Grain builds in one interleaved session and attribute the differences.

Builds are named NAME=EXE[,ARG...]. Pass one executable under two names to get
an A/A control.
Unlike compare_paths.py, the builds may give different samples, so every row
keeps its output digest. Each `run` writes one pass to its own CSV file and
replaces an existing one. `report` reads all passes. Never scores FastNoise2.
"""
import argparse
import csv
import hashlib
import io
import os
from collections import defaultdict
from pathlib import Path
from statistics import median
import subprocess
import tempfile

import timing

FIELDS = ("suite", "pass", "position", "build", "family", "dim", "layout", "backend", "round",
          "samples", "calls", "ns", "digest")
CASES = ("P2", "P3", "S2", "S3", "F2", "F3", "R3", "C3", "T2", "H2", "B2", "G2", "G3")
SEEDS = (0, 1337, -1729)


def build(text):
    name, _, command = text.partition("=")
    exe, *args = command.split(",")
    path = Path(exe).resolve()
    if not name or not path.is_file():
        raise argparse.ArgumentTypeError(f"Expected NAME=EXE[,ARG...], got {text}")
    return name, path, args


def rotated(items, index):
    """Rotate, and reverse every other pass, so no build keeps one neighbour."""
    turn = index % len(items)
    order = items[turn:] + items[:turn]
    return order[::-1] if index % 2 else order


def families(builds, index, rounds):
    for position, (name, exe, args) in enumerate(rotated(builds, index)):
        out = subprocess.check_output([exe, str(rounds), *args], text=True)
        for row in csv.DictReader(io.StringIO(out)):
            yield {"suite": "families", "pass": index, "position": position, "build": name,
                   **{k: row[k] for k in FIELDS[4:]}}


class Worker:
    """One candidate process holding a prepared field."""

    def __init__(self, exe, case, mode):
        self.folder = tempfile.TemporaryDirectory()
        self.proc = subprocess.Popen([exe, case, *mode], cwd=self.folder.name, text=True,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        ready = self.proc.stdout.readline().split()
        if len(ready) != 5 or ready[0] != "READY":
            raise RuntimeError(f"{exe} {case} {mode}: {ready}")
        self.backend = ready[1]
        digest = hashlib.sha256()
        for seed in SEEDS:
            data = (Path(self.folder.name) / f"{seed}.bin").read_bytes()
            self.samples = len(data) // 4
            digest.update(data)
        self.digest = digest.hexdigest()[:16]

    def time(self, cycles):
        self.proc.stdin.write(f"{cycles}\n")
        self.proc.stdin.flush()
        return int(self.proc.stdout.readline().split()[0])

    def close(self):
        self.proc.stdin.write("0\n")
        self.proc.stdin.close()
        self.proc.wait(timeout=30)
        self.proc.stdout.close()
        self.folder.cleanup()


def graphs(builds, index, rounds, cases, modes, target):
    for case in cases:
        for mode in modes:
            workers = {}
            try:
                for name, exe, _ in builds:
                    workers[name] = Worker(exe, case, mode)
                first = next(iter(workers.values()))
                cycles = 1
                while first.time(cycles) < target:
                    cycles *= 2
                for number in range(rounds):
                    for position, (name, _, _) in enumerate(rotated(builds, index + number)):
                        worker = workers[name]
                        ns = worker.time(cycles)
                        yield {"suite": "graphs", "pass": index, "position": position,
                               "build": name, "family": case, "dim": case[1],
                               "layout": "positions" if "positions" in mode else "grid",
                               "backend": worker.backend, "round": number,
                               "samples": worker.samples, "calls": cycles * len(SEEDS),
                               "ns": ns, "digest": worker.digest}
            finally:
                for worker in workers.values():
                    worker.close()


def summarize(paths, pairs):
    """Median over passes of the per-pass ratio of medians, for each build pair."""
    times = defaultdict(lambda: defaultdict(list))
    digests = defaultdict(set)
    for path in paths:
        with path.open(encoding="utf8", newline="") as stream:
            for row in csv.DictReader(stream):
                shape = tuple(row[k] for k in ("suite", "family", "dim", "layout", "backend"))
                ns = int(row["ns"]) / (int(row["calls"]) * int(row["samples"]))
                times[shape, row["build"]][int(row["pass"])].append(ns)
                digests[shape, row["build"]].add(row["digest"])
    shapes = sorted({shape for shape, _ in times})
    names = sorted({name for _, name in times})
    for shape, name in times:
        if len(digests[shape, name]) != 1:
            raise ValueError(f"{name} {shape} changed its output between passes")
    for shape in shapes:
        row = dict(zip(("suite", "family", "dim", "layout", "backend"), shape))
        medians = {n: {p: median(v) for p, v in times[shape, n].items()}
                   for n in names if (shape, n) in times}
        for name in names:
            row[f"{name}_ns"] = f"{median(medians[name].values()):.4f}" if name in medians else ""
        for a, b in pairs:
            ratios = ([medians[b][p] / medians[a][p] for p in medians[a] if p in medians[b]]
                      if a in medians and b in medians else [])
            for label, pick in (("", median), ("_min", min), ("_max", max)):
                row[f"{b}/{a}{label}"] = f"{pick(ratios):.4f}" if ratios else ""
            same = ratios and digests[shape, a] == digests[shape, b]
            row[f"{b}/{a}_same_output"] = ("yes" if same else "no") if ratios else ""
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="record one pass")
    run.add_argument("suite", choices=("families", "graphs"))
    run.add_argument("output", type=Path)
    run.add_argument("--build", dest="builds", type=build, action="append", required=True)
    run.add_argument("--pass", dest="index", type=int, required=True)
    run.add_argument("--rounds", type=int, default=5)
    run.add_argument("--cpu", type=int, required=True)
    run.add_argument("--cases", nargs="+", choices=CASES, default=list(CASES))
    run.add_argument("--backend", default="auto")
    run.add_argument("--positions", type=int, default=0,
                     help="also time this many separate positions for each graph")
    run.add_argument("--target-ms", type=float, default=4)
    report = commands.add_parser("report", help="summarize recorded passes")
    report.add_argument("output", type=Path)
    report.add_argument("inputs", type=Path, nargs="+")
    report.add_argument("--pair", dest="pairs", nargs=2, action="append", required=True,
                        metavar=("BEFORE", "AFTER"))
    args = parser.parse_args()
    if args.command == "report":
        rows = list(summarize(args.inputs, args.pairs))
    else:
        if len({name for name, _, _ in args.builds}) != len(args.builds):
            parser.error("every --build needs its own name")
        timing.affinity(os.getpid(), args.cpu, set_mask=True)
        if args.suite == "families":
            rows = list(families(args.builds, args.index, args.rounds))
        else:
            modes = [[args.backend]]
            if args.positions:
                modes.append([args.backend, "positions", str(args.positions)])
            rows = list(graphs(args.builds, args.index, args.rounds, args.cases, modes,
                               args.target_ms * 1e6))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(args.output, len(rows), "rows")


if __name__ == "__main__":
    main()
