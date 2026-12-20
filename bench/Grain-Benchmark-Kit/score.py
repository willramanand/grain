"""Offline paired-time arithmetic for grain-fn2-v1. No benchmarking or certification."""
import argparse
import csv
import json
import math
from pathlib import Path
import random
from statistics import median
import sys

CONTRACT = json.loads(Path(__file__).with_name("contract.json").read_text(encoding="utf-8"))
FIELDS = "case,pair,order,cycles,grain_ns,fn2_ns".split(",")


def nearest(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def estimate(ratios, settings):
    # Resample complete pairs by sampling the ratios derived from those pairs.
    rng = random.Random(settings["bootstrap_seed"])
    draws = [median(rng.choices(ratios, k=len(ratios)))
             for _ in range(settings["bootstrap_replicates"])]
    return nearest(draws, .025), nearest(draws, .975)


def parse(rows, contract):
    specs = {s["id"]: s for s in contract["cases"]}
    settings = contract["timing"]
    groups = {key: {} for key in specs}
    for line, row in enumerate(rows, start=2):
        if set(row) != set(FIELDS) or any(not row[f] for f in FIELDS):
            raise ValueError(f"line {line} incomplete or extra fields")
        name = row["case"]
        if name not in specs:
            raise ValueError(f"line {line} unknown case {name}")
        index, cycles, grain, fn2 = (int(row[k]) for k in ("pair", "cycles", "grain_ns", "fn2_ns"))
        if not (0 <= index < settings["pairs"]) or index in groups[name]:
            raise ValueError(f"line {line} duplicate or out-of-range pair")
        expected = settings["order_even" if index % 2 == 0 else "order_odd"]
        if row["order"] != expected:
            raise ValueError(f"line {line} order must be {expected}")
        if cycles < 1 or min(grain, fn2) < settings["min_batch_ns"]:
            raise ValueError(f"line {line} invalid cycles or very short batch")
        groups[name][index] = (cycles, grain, fn2)
    return groups


def score(rows, contract=CONTRACT):
    t = contract["timing"]
    groups = parse(rows, contract)
    results = []
    for spec in contract["cases"]:
        name = spec["id"]
        pairs = groups[name]
        if len(pairs) != t["pairs"]:
            results.append(dict(case=name, pairs=len(pairs), timing="missing"))
            continue
        data = [pairs[i] for i in range(t["pairs"])]
        cycles = data[0][0]
        if any(n != cycles for n, _, _ in data):
            raise ValueError(f"{name} cycle count changed within case")
        samples = cycles * len(contract["seeds"]) * math.prod(spec["shape"])
        g = [a / samples for _, a, b in data]
        f = [b / samples for _, a, b in data]
        ratios = [a / b for _, a, b in data]
        lo, hi = estimate(ratios, t)
        tail = nearest(g, .95) / nearest(f, .95)
        limit = spec["limit"]
        state = "within" if hi <= limit else "over" if lo > limit else "uncertain"
        if tail > t["max_tail_ratio"]:
            state = "tail-over"
        results.append(dict(case=name, pairs=len(pairs), timing=state, limit=limit,
                            median_paired_ratio=median(ratios), ci95=[lo, hi], p95_ratio=tail,
                            grain_median_ns_per_sample=median(g), fn2_median_ns_per_sample=median(f),
                            grain_p95_ns_per_sample=nearest(g,.95), fn2_p95_ns_per_sample=nearest(f,.95)))
    return {"contract": contract["id"], "scope": "timing arithmetic only",
            "all_timings_within": all(x["timing"] == "within" for x in results), "cases": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timings", type=Path)
    args = parser.parse_args()
    try:
        with args.timings.open(newline="", encoding="utf-8-sig") as stream:
            rows = csv.DictReader(stream)
            if rows.fieldnames != FIELDS:
                raise ValueError("expected CSV header " + ",".join(FIELDS))
            report = score(rows)
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0 if report["all_timings_within"] else 1
    except (ValueError, OSError, csv.Error, OverflowError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
