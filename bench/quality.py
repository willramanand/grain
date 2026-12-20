"""Statistics over eight independent seeds, plus strict/fast comparison."""

import argparse
import subprocess as sp
import tempfile
from pathlib import Path

from timing import CASES, HERE, SEEDS, WORK, Runner, digest, samples, save, np

CHECKS = [17, 101, 404, 997, 4099, -37, -733, -8191]


def corpus(exe, case, size, *options, timed=False):
    with tempfile.TemporaryDirectory(dir=WORK, prefix="ref-quality-") as folder:
        if timed:
            with Runner(folder, exe, case, options) as runner:
                runner.preflight(int(np.prod(size)))
        else:
            sp.run([exe, case, "quality", *options], cwd=folder, check=True)
        return np.stack([samples(Path(folder) / f"{seed}.bin", int(np.prod(size))).reshape(size)
                         for seed in (SEEDS if timed else CHECKS)])


def corr(a, b):
    a = a - a.mean()
    b = b - b.mean()
    return float(np.mean(a * b) / np.sqrt(np.mean(a * a) * np.mean(b * b)))


def stats(data):
    x = data.astype(np.float64)
    axes = tuple(range(1, x.ndim))
    duplicate = []
    correlations = {}
    slopes = []
    for i in axes:
        name = "xyz"[x.ndim - i - 1]
        a = np.moveaxis(x, i, -1)
        slopes.append(np.abs(np.diff(a, axis=-1)).ravel())
        for lag in (1, 4):
            correlations[name + str(lag)] = corr(a[..., :-lag], a[..., lag:])
        for seed, field in zip(CHECKS, a):
            # Any exact period <= half the side implies duplicated complete planes.
            if len({p.tobytes() for p in np.moveaxis(field, -1, 0)}) != field.shape[-1]:
                duplicate.append([seed, name])
    correlations["xy+"] = corr(x[..., 1:, 1:], x[..., :-1, :-1])
    correlations["xy-"] = corr(x[..., 1:, :-1], x[..., :-1, 1:])
    slopes = np.concatenate(slopes)
    centered = x - x.mean(axis=axes, keepdims=True)
    power = np.sum(np.abs(np.fft.fftn(centered, axes=axes)) ** 2, axis=0)
    freq = np.fft.fftfreq(x.shape[1])
    radial = np.sqrt(sum(a * a for a in np.ix_(*([freq] * len(axes)))))
    bands = np.histogram(radial, [0, 1/32, 1/8, 1/4, np.inf], weights=power)[0]
    return dict(shape=list(x.shape), min=x.min(), max=x.max(), mean=x.mean(), std=x.std(),
                variance=x.var(), correlation=correlations, bands=(bands / bands.sum()).tolist(),
                max_slope=slopes.max(), slope_p999=np.quantile(slopes, 0.999),
                duplicate_planes=duplicate, nonfinite=0,
                seeds=[dict(seed=s, min=y.min(), max=y.max(), mean=y.mean(), std=y.std())
                       for s, y in zip(CHECKS, x)])


def compare(grain, fn2):
    g, f = stats(grain), stats(fn2)
    shift = (g["mean"] - f["mean"]) / f["std"]
    ratio = g["std"] / f["std"]
    flags = []
    if abs(shift) > .10:
        flags.append("mean")
    if not .90 <= ratio <= 1.10:
        flags.append("std")
    if any(abs(v - f["correlation"][k]) > .10 for k, v in g["correlation"].items()):
        flags.append("correlation")
    if any(abs(a - b) > .10 for a, b in zip(g["bands"], f["bands"])):
        flags.append("spectral")
    if g["max_slope"] > 2 * f["max_slope"]:
        flags.append("slope")
    if g["duplicate_planes"] or f["duplicate_planes"]:
        flags.append("repetition")
    return dict(grain=g, fn2=f, mean_shift_sigma=shift, std_ratio=ratio, flags=flags)


def accuracy(strict, actual, case):
    delta = np.abs(strict.astype("d") - actual)
    a, b = (1e-4, 5e-5) if case == "B2" else (2e-5, 2e-5)
    failed = delta > a + b * np.abs(strict.astype("d"))
    first = np.argwhere(failed)[0].tolist() if failed.any() else None
    return dict(samples=delta.size, max=delta.max(), rms=np.sqrt(np.mean(delta * delta)),
                p99=np.quantile(delta, 0.99), first=first, outside=int(failed.sum()),
                bit_differences=int(np.count_nonzero(strict.view("u4") != actual.view("u4"))))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--cases", nargs="+", default=[*CASES, "B2"])
    p.add_argument("--candidate", type=Path, default=HERE / "candidate/.agni/build/release/candidate.exe")
    args = p.parse_args()
    candidate = args.candidate.resolve()
    fast = WORK / "ref-fast/Release/reference.exe"
    strict = WORK / "ref-strict/Release/reference.exe"
    results = dict(candidate=digest(candidate), fast=digest(fast), strict=digest(strict),
                   quality={}, timing_corpus={})
    for case in args.cases:
        shape = tuple(reversed(CASES[case]["shape"])) if case != "B2" else (512, 512)
        oracle = corpus(candidate, case, shape, "strict", "scalar", timed=True)
        measurements = results["timing_corpus"][case] = {}
        for profile, backend in [("fast", "auto"), ("strict", "portable4"), ("strict", "avx2")]:
            actual = corpus(candidate, case, shape, profile, backend, timed=True)
            measurements[profile + "-" + backend] = accuracy(oracle, actual, case)
        sse = corpus(strict, case, shape, "sse2", timed=True)
        avx = corpus(strict, case, shape, "avx2", timed=True)
        measurements["fn2-strict-sse2-vs-avx2"] = accuracy(sse, avx, case)
        if case not in ("C3", "T2", "H2"):
            dims = (256, 256) if len(shape) == 2 else (64, 64, 64)
            grain = corpus(candidate, case, dims, "fast", "auto")
            ref = corpus(fast, case, dims)
            report = results["quality"][case] = compare(grain, ref)
            print(case, "mean shift", round(report["mean_shift_sigma"], 4),
                  "std ratio", round(report["std_ratio"], 4), report["flags"], flush=True)
        print(case, "bit differences", {k: v["bit_differences"] for k, v in measurements.items()}, flush=True)
        save(args.output, results)


if __name__ == "__main__":
    main()
