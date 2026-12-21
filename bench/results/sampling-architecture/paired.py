"""Audit the supplemental same-host Grain measurements and compute paired ratios."""

import argparse
import argparse
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent


def shape(row):
    return row["family"], int(row["dim"]), row["layout"]


BUILDS = ("199a544", "3c4d5ed")
DRIVER_SHA256 = "8fba6a6e2870c6a60dae1d75fb27178c36530fe35c0974667460264f37d64e48"


def materialize_driver(path, reference):
    """Generate the separate Grain-only consumer in a scratch checkout."""
    names = sorted({r["family"] for r in reference["summary"]})
    text = (HERE.parents[1] / "families/src/main.agni").read_text()
    guard = " && ".join(f'id != "{name}"' for name in names)
    at = text.index("    var two = ArrayList<Work2>")
    text = text[:at] + "    if (" + guard + "){return ok();}\n" + text[at:]
    text = text.replace("let backends: g::Backend[4] = [.scalar, .portable4, .avx2, .avx512];",
                        "let backends: g::Backend[2] = [.scalar, .avx2];")
    text = text.replace("            let calls = cycles[i];",
                        "            if (info.backend != .avx2) {continue;}\n            let calls = cycles[i];")
    with path.open("x", encoding="utf8") as out:
        out.write(text)
    print(f"Format {path} with the pinned Agni compiler. Expected LF SHA-256 {DRIVER_SHA256}")


def estimates(readings, build):
    return [median(readings[i, build, j] for j in range(7)) for i in range(6)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", type=Path, help="Write a new scratch consumer instead of auditing")
    args = parser.parse_args()
    reference = json.loads((HERE / "comparison.json").read_bytes())
    if args.driver:
        materialize_driver(args.driver, reference)
        return
    digests = {shape(r): r["digest"] for r in reference["observations"] if r["engine"] == "grain"}
    if len(digests) != 273:
        raise ValueError("Expected all 273 cases")
    times = defaultdict(dict)
    with (HERE / "pairs.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            case = shape(row)
            index = int(row["pair"]), row["build"], int(row["round"])
            samples, calls, ns = (int(row[k]) for k in ("samples", "calls", "ns"))
            if (index in times[case] or row["backend"] != "avx2" or int(row["digest"]) != digests[case]
                    or samples != (1051 if row["layout"] == "positions" else 1056)
                    or calls not in {3 << i for i in range(11)} or ns <= 0):
                raise ValueError(f"Invalid observation {row}")
            times[case][index] = ns / (samples * calls)
    metrics = []
    for case in sorted(digests):
        readings = times[case]
        if len(readings) != 84:
            raise ValueError(f"Incomplete measurements for {case}")
        old, new = (estimates(readings, build) for build in BUILDS)
        ratios = [b / a for a, b in zip(old, new)]
        metrics.append((*case, median(old), median(new), *ratios, median(ratios), sum(v < 1 for v in ratios)))
    with (HERE / "paired-summary.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["family", "dim", "layout", "old_ns", "new_ns",
                         *(f"pair_{i}" for i in range(6)), "median_ratio", "lower_pairs"])
        writer.writerows(metrics)
    print("Cases with lower paired median", sum(row[-2] < 1 for row in metrics))
    print("Median time ratio", median(row[-2] for row in metrics))


if __name__ == "__main__":
    main()
