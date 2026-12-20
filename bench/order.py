"""Recompute paired summaries and expose drift without removing observations."""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

from timing import CASES, STRETCH, SEEDS, save, summarize


def percent(a, b):
    return 100 * (a / b - 1)


def inspect(folder):
    path = folder / "timings.csv"
    report = summarize(path)
    if json.loads(json.dumps(report)) != json.loads((folder / "timing-report.json").read_text()):
        raise ValueError(f"recorded score disagrees with {path}")
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))
    cases = {}
    for score in report["cases"]:
        case = score["case"]
        spec = STRETCH if case == "B2" else CASES[case]
        group = [row for row in rows if row["case"] == case]
        samples = math.prod(spec["shape"]) * len(SEEDS) * int(group[0]["cycles"])
        grain = [int(row["grain_ns"]) / samples for row in group]
        fn2 = [int(row["fn2_ns"]) / samples for row in group]
        ratios = [int(r["grain_ns"]) / int(r["fn2_ns"]) for r in group]
        center = median(ratios)
        cases[case] = dict(
            grain_ns_per_sample=grain, fn2_ns_per_sample=fn2,
            grain_Msample_s=1000 / median(grain), fn2_Msample_s=1000 / median(fn2),
            overhead_pct=percent(center, 1), grain_first_median=median(ratios[::2]),
            reference_first_median=median(ratios[1::2]),
            order_pct=percent(median(ratios[::2]), median(ratios[1::2])),
            first10_median=median(ratios[:10]), last10_median=median(ratios[-10:]),
            drift_pct=percent(median(ratios[-10:]), median(ratios[:10])),
            grain_max_over_median=max(grain) / median(grain),
            fn2_max_over_median=max(fn2) / median(fn2),
            flagged_pairs=[i for i, r in enumerate(ratios) if abs(r / center - 1) > .25])
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("sessions", nargs="+", type=Path)
    args = parser.parse_args()
    save(args.output, {path.name: inspect(path) for path in args.sessions})


if __name__ == "__main__":
    main()
