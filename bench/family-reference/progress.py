"""Audit the two paired runs against the starting build, then produce a 273-row report."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import median


def key(row):
    return row["family"], row["dim"], row["layout"]


def load(folder, name, original=None):
    data = json.loads((folder / name).read_text(encoding="utf8"))
    if original is not None:
        # Recordings made before Grain dropped its profiles also hold "profile".
        for field in ("agni_sha256", "fastnoise2", "fastsimd", "isa", "seeds", "profile",
                      "machine", "grain_preflight_by_pass"):
            if original.get(field) != data.get(field):
                raise ValueError(f"{name} changed {field}")
        for path, digest in original["input_sha256"].items():
            if not path.startswith("src/") and data["input_sha256"].get(path) != digest:
                raise ValueError(f"{name} changed {path}")
    checks = data["grain_preflight_by_pass"]
    if len(checks) != 2 or checks[0] != checks[1] or len(checks[0]) != 1449:
        raise ValueError(f"{name} incomplete or inconsistent preflight")
    digests = {(key(r), r["backend"]): r["digest"] for r in checks[0]}
    if len(digests) != 1449 or len(data["summary"]) != 273:
        raise ValueError(f"{name} incorrect number of unique preflight entries or summary rows")
    groups = defaultdict(dict)
    fingerprints = {}
    for r in data["observations"]:
        shape = key(r)
        engine = r["engine"]
        ident = shape, engine
        batch = r["pass_index"], r["round"]
        if (r["backend"] != data["isa"] or batch in groups[ident] or r["ns"] <= 0
                or engine not in ("grain", "fastnoise2")
                or r["samples"] != (1051 if r["layout"] == "positions" else 1056)
                or not 3 <= r["calls"] <= 3072 or r["calls"] % 3):
            raise ValueError(f"{name} invalid observation {r}")
        if r["suite_order"] != (r["pass_index"] if engine == "grain" else 1 - r["pass_index"]):
            raise ValueError(f"{name} unexpected timing order for {ident}")
        if fingerprints.setdefault(ident, r["digest"]) != r["digest"]:
            raise ValueError(f"{name} changing output in {ident}")
        if engine == "grain" and digests[shape, r["backend"]] != r["digest"]:
            raise ValueError(f"{name} digest mismatch for {ident}")
        groups[ident][batch] = r["ns"] / (r["calls"] * r["samples"])
    expected = {(i, j) for i in range(2) for j in range(data["rounds_per_pass"])}
    if len(groups) != 546 or any(set(batches) != expected for batches in groups.values()):
        raise ValueError(f"{name} missing trials")
    times = {}
    for r in data["summary"]:
        shape = key(r)
        for engine in ("grain", "fastnoise2"):
            t = median(groups[shape, engine].values())
            if t != r[engine + "_ns_per_sample"]:
                raise ValueError(f"{name} incorrect median for {shape}")
        times[shape] = (r["grain_ns_per_sample"], r["fastnoise2_ns_per_sample"])
        if r["grain_time_over_fastnoise2"] != times[shape][0] / times[shape][1]:
            raise ValueError(f"{name} incorrect ratio for {shape}")
    if len(times) != 273:
        raise ValueError(f"{name} missing shapes")
    return data, times, groups, fingerprints


def pass_times(batches, shape, engine, index):
    return median(value for (order, _), value in batches[shape, engine].items()
                  if order == index)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    folder = parser.parse_args().directory
    baseline, before, _, original = load(folder, "before.json")
    first, a, left, fp = load(folder, "comparison.json", baseline)
    second, b, right, check = load(folder, "repeat.json", baseline)
    if any(r["rounds_per_pass"] != 3 for r in (baseline, first, second)):
        raise ValueError("The published report uses three rounds per pass")
    if original != fp or fp != check or first["input_sha256"] != second["input_sha256"]:
        raise ValueError("Different outputs or different candidate sources")
    rows = []
    for shape, (old, _) in sorted(before.items()):
        grain, fast = (median([*left[shape, e].values(), *right[shape, e].values()])
                       for e in ("grain", "fastnoise2"))
        ra, rb = a[shape][0] / a[shape][1], b[shape][0] / b[shape][1]
        passes = [pass_times(batches, shape, "grain", i) /
                  pass_times(batches, shape, "fastnoise2", i)
                  for batches in (left, right) for i in range(2)]
        rows.append(dict(family=shape[0], dim=shape[1], layout=shape[2],
                         before_ns=old, grain_ns=grain, fastnoise2_ns=fast,
                         speedup=old / grain, ratio=grain / fast,
                         vs_fastnoise2_pct=100 * (grain / fast - 1),
                         gap_ns=grain - fast, vs_start_pct=100 * (grain / old - 1),
                         ratio_a=ra, ratio_b=rb,
                         ratio_a1=passes[0], ratio_a2=passes[1],
                         ratio_b1=passes[2], ratio_b2=passes[3],
                         passes_won=sum(r < 1 for r in passes),
                         faster_both=max(ra, rb) < 1,
                         improved_both=max(a[shape][0], b[shape][0]) < old))
    with (folder / "workloads.csv").open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    improved = sum(r["speedup"] > 1 for r in rows)
    wins = sum(r["ratio"] < 1 for r in rows)
    stable = sum(r["faster_both"] for r in rows)
    print(f"Improved {improved}, faster {wins}, faster both {stable}")
    print(f"Median speedup {median(r['speedup'] for r in rows):.4f}, "
          f"median time ratio {median(r['ratio'] for r in rows):.4f}")
    template = Path(__file__).with_name("workloads.html").read_text(encoding="utf8")
    page = template.replace("/*DATA*/[]", json.dumps(rows).replace("<", "\\u003c"))
    (folder / "workloads.html").write_bytes(page.encode("utf8"))


if __name__ == "__main__":
    main()
