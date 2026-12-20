"""Unscored, same-core comparison of two Grain grid implementations."""

import argparse
import math
import os
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory

from timing import CASES, STRETCH, HERE, WORK, Runner, affinity, digest, save


def measure(case, shape, before, after, cpu):
    size = math.prod(shape)
    with TemporaryDirectory(dir=WORK) as a, TemporaryDirectory(dir=WORK) as b, \
            Runner(a, before, case, ["fast", "auto"]) as old, \
            Runner(b, after, case, ["fast", "auto"]) as new:
        prev, curr = old.preflight(size, cpu), new.preflight(size, cpu)
        if curr["validation"] != prev["validation"] or curr["backend"] != prev["backend"]:
            raise ValueError(f"{case} results differ")
        cycles = math.ceil(20_000_000 / min(old.batch(2), new.batch(2)) * 2)
        for runner in (old, new):
            runner.batch(cycles)
        pairs = []
        for i in range(12):
            if i % 2:
                x, y = old.batch(cycles), new.batch(cycles)
            else:
                y, x = new.batch(cycles), old.batch(cycles)
            pairs.append([x, y])
        return dict(cycles=cycles, before_after_ns=pairs, backend=curr["backend"],
                    alignment_mod64=[prev["alignment_mod64"], curr["alignment_mod64"]],
                    median_after_over_before=statistics.median(y / x for x, y in pairs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cpu", type=int, required=True)
    args = parser.parse_args()
    before = args.before.resolve()
    after = HERE / "candidate/.agni/build/release/candidate.exe"
    mask = affinity(os.getpid(), args.cpu, set_mask=True)
    results = dict(scope="Diagnostic only, Grain fast auto, short warmup, new first on even pairs",
                   cpu_mask=mask, before=digest(before), after=digest(after), cases={})
    for case, spec in [*CASES.items(), ("B2", STRETCH)]:
        data = measure(case, spec["shape"], before, after, args.cpu)
        results["cases"][case] = data
        print(case, round(data["median_after_over_before"], 3), flush=True)
    save(args.output, results)


if __name__ == "__main__":
    main()
