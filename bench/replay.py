"""Verify a new build against the measured executable's output receipts."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math

from timing import HERE, ROOT, WORK, CASES, STRETCH, Runner, digest, save


def main():
    results = HERE / "results"
    candidate = HERE / "candidate/.agni/build/release/candidate.exe"
    manifest = json.loads((results / "fast-a/run-manifest.json").read_text())
    previous = manifest["grain"]
    changed = []
    hashes = {}
    for folder in (ROOT / "src", HERE / "candidate/src"):
        for path in sorted(folder.rglob("*.agni")):
            key = str(path.relative_to(ROOT))
            hashes[key] = digest(path)
            if hashes[key] != previous["source_sha256"].get(key):
                changed.append(key)
    report = dict(measured=previous["sha256"], replay=digest(candidate),
                  compiler=digest(WORK / "pin/bin/agni.exe"), source_sha256=hashes,
                  files_with_different_bytes=changed, cases={})
    if report["compiler"] != previous["compiler_sha256"]:
        raise ValueError("different compiler pin")
    for case, spec in [*CASES.items(), ("B2", STRETCH)]:
        if case == "B2":
            manifest = json.loads((results / "b2-a/run-manifest.json").read_text())
        size = math.prod(spec["shape"])
        expected = manifest["case_review"][case]["grain"]["validation"]
        checks = {}
        for profile, backend in [("fast", "auto"), ("strict", "scalar"),
                                 ("strict", "portable4"), ("strict", "avx2")]:
            with TemporaryDirectory(dir=WORK, prefix="ref-replay-") as out:
                with Runner(out, candidate, case, [profile, backend]) as runner:
                    data = runner.preflight(size)
                    runner.batch(1)
                for seed, receipt in data["validation"].items():
                    if receipt["sha256"] != expected[str(seed)]["sha256"]:
                        raise ValueError(f"changed output {case} {profile} {backend} {seed}")
                checks[f"{profile}-{backend}"] = data["backend"]
        report["cases"][case] = dict(samples_per_path=size * len(expected),
                                     matching_backends=checks)
    print(sum(d["samples_per_path"] for d in report["cases"].values()),
          "matching samples per tested path")
    save(WORK / "replay.json", report)


if __name__ == "__main__":
    main()
