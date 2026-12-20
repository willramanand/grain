"""Conformance fixtures and differential test driver. See README.md."""

import argparse
import csv
from functools import cache
import io
from pathlib import Path
import struct
import subprocess

import numpy as np

from reference import F, U, evaluate

GOLD = Path(__file__).resolve().parents[2] / "fixtures" / "native-v1.csv"
SEEDS = (0, 1, -1, 1337, -1729, 2147483647, -2147483648)
CASES = (
    "P2", "P3", "S2", "S3", "F2", "F3", "R2", "R3",
    "rawF2", "rawF3", "rawR2", "rawR3", "B2", "rawB2", "G2", "G3",
)
SIZES = (1, 64, 0.5, 17, 256, 128, 3)
BATCH = 17 * 13 * 7


def edges():
    points = [
        (0, 0, 0), (1, -2, 3), (-1, -1, -1), (-0.0, 0, -0.0),
        (0.5, 0, 0), (0, -0.5, 0), (0.25, 0.25, 0.25),
        (-0.125, 0.5, 0.125), (-1.25, -1.25, 0.625),
        (-321.25, 67.5, -23.75), (-16, -8, -4),
        (0.25, 0.25, 0.5), (-0.5, 0.25, 0.25), (-0.5, 0.25, -0.5),
    ]
    for cell in (-1, 0, 1):
        for target in (-np.inf, np.inf):
            near = np.nextafter(F(cell), F(target))
            points.extend([(near, 0.25, -0.75), (0, near, 0.5), (0.5, -0.125, near)])
    return np.array(points, dtype=F).T


def corpus(index):
    rng = np.random.Generator(np.random.PCG64(9231 + index))
    random_points = rng.uniform(-127, 127, (3, BATCH)).astype(F)
    anchors = edges() * F(SIZES[index])
    random_points[:, :anchors.shape[1]] = anchors
    return random_points


def golden():
    text = io.StringIO()
    output = csv.writer(text, lineterminator="\n")
    output.writerow(("case", "seed", "size", "x_bits", "y_bits", "z_bits", "result_bits"))
    for case in CASES:
        for i, (seed, size) in enumerate(zip(SEEDS, SIZES)):
            points = edges() * F(size)
            results = evaluate(case, points, seed, size)
            for j in range(points.shape[1]):
                if i == 0 or j in (6, 7, 9):
                    words = (*points[:, j].view(U), results[j].view(U))
                    output.writerow((case, seed, size, *(f"{w:08x}" for w in words)))
    return text.getvalue()


BACKENDS = ("scalar", "portable4", "avx2", "auto")
PROFILES = ("strict", "fast")


def grid(dimension):
    indices = np.arange(BATCH)
    x = (indices % 17 - 13) * 0.625 - 0.125
    y = (indices // 17 % (91 if dimension == 2 else 13) - 6) * 0.25 + 0.75
    z = (indices // (17 * 13) - 8) * 1.25 + 0.25
    return np.array([x, y, z], dtype=F)


def compare(run, coordinates, api, expected, observed):
    context = f"{run} {api}"
    if not np.isfinite(observed).all():
        raise ValueError(f"{context} nonfinite output")
    absolute = np.abs(observed.astype(np.float64) - expected)
    base, scale = (0.0001, 0.00005) if "B2 " in run else (0.00002, 0.00002)
    tolerance = base + scale * np.abs(expected.astype(np.float64))
    unequal = observed.view(U) != expected.view(U)
    bad = unequal if "strict" in run or run.startswith("G") else absolute > tolerance
    if bad.any():
        j = np.flatnonzero(bad)[0]
        relative = absolute[j] / abs(float(expected[j])) if expected[j] else np.inf
        raise ValueError(
            f"{context} first mismatch at {coordinates[:, j].tolist()} index {j} "
            f"expected {expected[j].view(U):08x}, got {observed[j].view(U):08x}, "
            f"abs {absolute[j]}, rel {relative}, failures {bad.sum()}"
        )
    return absolute, unequal.sum()


@cache
def batch(case, i):
    xyz = corpus(i)
    lattice = grid(int(case[-1]))
    points = evaluate(case, xyz, SEEDS[i], SIZES[i])
    tile = evaluate(case, lattice, SEEDS[i], SIZES[i])
    return xyz, lattice, points, tile


def check(executable, case, backend, profile):
    differences = []
    bit_count = 0
    label = f"{case} {backend} {profile}"
    requests = []
    for i, (seed, size) in enumerate(zip(SEEDS, SIZES)):
        header = struct.pack("<ifBBBB", seed, size, BACKENDS.index(backend),
                             PROFILES.index(profile), CASES.index(case), int(case[-1]))
        xyz = batch(case, i)[0]
        requests.append(header + xyz.astype("<f4").tobytes())
    process = subprocess.run([executable], input=b"".join(requests), stdout=subprocess.PIPE)
    if process.returncode:
        i = len(process.stdout) // (3 * BATCH * 4)
        raise RuntimeError(f"{label} batch {i} failed with status {process.returncode}")
    output = np.frombuffer(process.stdout, dtype="<f4").reshape(len(SEEDS), 3, BATCH)
    for i, samples in enumerate(output):
        run = f"{label} seed={SEEDS[i]} size={SIZES[i]}"
        xyz, lattice, points, tile = batch(case, i)
        for api, coords, expected, actual in (
            ("point", xyz, points, samples[0]),
            ("positions", xyz, points, samples[1]),
            ("grid", lattice, tile, samples[2]),
        ):
            delta, count = compare(run, coords, api, expected, actual)
            differences.append(delta)
            bit_count += count
    errors = np.concatenate(differences)
    print(f"{label} n={len(errors)} changed_bits_samples={bit_count} "
          f"max={errors.max():g} rms={np.sqrt(np.mean(errors**2)):g} "
          f"p95={np.percentile(errors, 95):g}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--emit", type=Path, help="write a new file for manual review")
    parser.add_argument("--backend", action="append", choices=BACKENDS)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("runner", nargs="?", type=Path)
    args = parser.parse_args()
    if args.emit:
        with args.emit.open("x", encoding="utf-8", newline="") as stream:
            stream.write(golden())
        return
    if GOLD.read_text(encoding="utf-8") != golden():
        raise ValueError("Unexpected changes to the native-v1 fixture corpus")
    if args.runner:
        for case in args.case or CASES:
            for backend in args.backend or ("scalar", "auto"):
                if case.startswith("G") and backend not in ("scalar", "auto"):
                    # The general schedule exposes a scalar backend only.
                    continue
                for profile in PROFILES:
                    check(args.runner.resolve(), case, backend, profile)


if __name__ == "__main__":
    main()
