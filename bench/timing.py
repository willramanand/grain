"""Drive two native, long-lived runners. Run from the repository root."""

import argparse
import ctypes as ct
import csv
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess as sp
import sys
import tempfile

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np

HERE = Path(__file__).resolve().parent
KIT = HERE / "Grain-Benchmark-Kit"
ROOT = HERE.parent
WORK = ROOT / ".work"
sys.path.insert(0, str(KIT))
import score

SPEC = score.CONTRACT
CASES = {c["id"]: c for c in SPEC["cases"]}
STRETCH = SPEC["fused_stretch"]
SEEDS = SPEC["seeds"]
FLOOR = SPEC["timing"]["min_batch_ns"]
PAIRS = SPEC["timing"]["pairs"]


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args):
    return sp.check_output(args, text=True, cwd=ROOT).strip()


def samples(path, size):
    if path.stat().st_size != size * 4:
        raise ValueError(f"{path}: wrong output length")
    x = np.fromfile(path, dtype="<f4")
    if not np.all(np.isfinite(x)) or (size > 1 and x.min() == x.max()):
        raise ValueError(f"{path}: nonfinite or constant output")
    return x


def topology(logical):
    """Read Windows CPU set records, preserving the OS's efficiency classes."""
    if sys.platform != "win32" or not 0 <= logical < 64:
        raise ValueError("--cpu requires a Windows group-0 logical CPU in [0, 63]")
    api = ct.windll.kernel32
    if api.GetActiveProcessorGroupCount() != 1:
        raise ValueError("the affinity driver supports one processor group")
    length = ct.c_ulong()
    query = api.GetSystemCpuSetInformation
    query(None, 0, ct.byref(length), None, 0)
    buf = ct.create_string_buffer(length.value)
    if not query(buf, length, ct.byref(length), None, 0):
        raise ct.WinError()
    cpus = []
    offset = 0
    while offset < length.value:
        size, kind = ct.c_ulong.from_buffer(buf, offset).value, ct.c_ulong.from_buffer(buf, offset + 4).value
        if size < 20 or offset + size > length.value:
            raise ValueError("invalid SYSTEM_CPU_SET_INFORMATION")
        if kind == 0:
            record = buf.raw[offset:offset + size]
            cpus.append(dict(logical=record[14], core=record[15], efficiency_class=record[18]))
        offset += size
    if not any(cpu["logical"] == logical for cpu in cpus):
        raise ValueError("requested CPU missing from OS CPU sets")
    return dict(source="GetSystemCpuSetInformation", requested=logical, cpus=cpus)


def affinity(pid, logical, set_mask=False):
    """Operate only on the timing driver and its own child processes."""
    api = ct.windll.kernel32
    api.OpenProcess.restype = ct.c_void_p
    rights = 0x1000 | (0x0200 if set_mask else 0)  # QUERY_LIMITED_INFORMATION and SET_INFORMATION
    handle = ct.c_void_p(api.OpenProcess(rights, False, pid))
    if not handle:
        raise ct.WinError()
    try:
        wanted = 1 << logical
        if set_mask and not api.SetProcessAffinityMask(handle, ct.c_size_t(wanted)):
            raise ct.WinError()
        process, system = ct.c_size_t(), ct.c_size_t()
        if not api.GetProcessAffinityMask(handle, ct.byref(process), ct.byref(system)):
            raise ct.WinError()
        if process.value != wanted:
            raise RuntimeError(f"expected affinity {wanted:#x}, observed {process.value:#x}")
        return hex(process.value)
    finally:
        api.CloseHandle(handle)


class Runner:
    def __init__(self, directory, exe, case, args):
        self.directory = directory
        self.proc = sp.Popen([exe, case, *args], cwd=directory,
                             stdin=sp.PIPE, stdout=sp.PIPE, text=True)

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        if self.proc.poll() is None:
            print(0, file=self.proc.stdin, flush=True)
        code = self.proc.wait(timeout=10)
        self.proc.stdin.close()
        self.proc.stdout.close()
        if code and kind is None:
            raise RuntimeError(f"{self.proc.args}: exit {code}")

    def line(self):
        result = self.proc.stdout.readline().split()
        if not result:
            raise RuntimeError(f"{self.proc.args}: no response, status {self.proc.poll()}")
        return result

    def preflight(self, size, cpu=None):
        status, backend, prep, first, offset = self.line()
        if status != "READY" or not 0 <= int(offset) < 64 or int(offset) % 4:
            raise ValueError("bad runner preflight")
        evidence = dict(backend=backend, prep_ns=int(prep), first_fill_ns=int(first),
                        alignment_mod64=int(offset), validation={})
        if cpu is not None:
            evidence["affinity_before"] = affinity(self.proc.pid, cpu)
        for seed in SEEDS:
            path = Path(self.directory) / f"{seed}.bin"
            x = samples(path, size)
            self.expected = [float(x.min()), float(x.max())]
            evidence["validation"][seed] = dict(sha256=digest(path), range=self.expected,
                                                mean=float(x.mean(dtype="d")),
                                                std=float(x.std(dtype="d")))
        if len({v["sha256"] for v in evidence["validation"].values()}) != len(SEEDS):
            raise ValueError("seed repetition")
        return evidence

    def batch(self, cycles):
        print(cycles, file=self.proc.stdin, flush=True)
        ns, lo, hi = self.line()
        if int(ns) <= 0 or not np.array_equal(np.array([lo, hi], "f"), self.expected):
            raise ValueError(f"invalid batch {ns} {lo} {hi}, expected {self.expected}")
        return int(ns)


def calibrate(run, initial):
    # Grow short probes into ~50 ms chunks per side. Use only in-runner elapsed time.
    count, total, probes = initial, 0, []
    while total < 1_000_000_000:
        ns = run(count)
        probes.append((count, ns))
        total += ns
        count = max(1, min(count * 128, math.ceil(count * 50_000_000 / ns)))
    times = [ns / c for c, ns in probes[-10:]]
    return min(times), dict(warm_ns=total, probes=probes)


def collect(case, grain, reference, evidence, initial=1):
    g, evidence["grain_calibration"] = calibrate(grain, initial)
    f, evidence["reference_calibration"] = calibrate(reference, initial)
    target = 50_000_000 if max(g, f) < 5 * min(g, f) else 32_000_000
    cycles = max(1, math.ceil(target / min(g, f)))
    for attempt in range(5):
        rows = []
        for pair in range(PAIRS):
            order = "GF" if pair % 2 == 0 else "FG"
            runs = {"G": grain, "F": reference}
            measured = {key: runs[key](cycles) for key in order}
            rows.append([case, pair, order, cycles, measured["G"], measured["F"]])
            if min(measured.values()) < FLOOR:
                evidence.setdefault("discarded", []).append(
                    dict(reason="batch below floor", rows=rows))
                cycles = math.ceil(cycles * target / min(measured.values()))
                break
        else:
            return rows
    raise RuntimeError("failed calibration")


def run_case(case, args, reference, candidate):
    spec = STRETCH if case == "B2" else CASES[case]
    size = math.prod(spec["shape"])
    extra = [args.isa] if args.isa != "auto" else []
    options = [args.profile, args.backend]
    print(case, "preflight", flush=True)
    with tempfile.TemporaryDirectory(dir=WORK, prefix="ref-g-") as g, \
            tempfile.TemporaryDirectory(dir=WORK, prefix="ref-f-") as f:
        if args.abi:
            with Runner(f, reference, case, extra) as fn:
                data = dict(reference=fn.preflight(size, args.cpu))
                rows = collect(case, lambda n: fn.batch(-n), fn.batch, data)
                if args.cpu is not None:
                    data["reference"]["affinity_after"] = affinity(fn.proc.pid, args.cpu)
        else:
            with Runner(g, candidate, case, options) as gn:
                data = dict(grain=gn.preflight(size, args.cpu))
                extra.append(f"offset={data['grain']['alignment_mod64']}")
                with Runner(f, reference, case, extra) as fn:
                    data["reference"] = fn.preflight(size, args.cpu)
                    if data["reference"]["alignment_mod64"] != data["grain"]["alignment_mod64"]:
                        raise ValueError("alignment mismatch")
                    rows = collect(case, gn.batch, fn.batch, data)
                    if args.cpu is not None:
                        data["reference"]["affinity_after"] = affinity(fn.proc.pid, args.cpu)
                        data["grain"]["affinity_after"] = affinity(gn.proc.pid, args.cpu)
    print(case, "cycles", rows[0][3], "median ratio",
          round(statistics.median(g / f for *_, g, f in rows), 3), flush=True)
    return rows, data


def host():
    ps = "powershell.exe"
    return dict(cpu=command(ps, "-NoProfile", "-Command", "(Get-CimInstance Win32_Processor).Name"),
                os=platform.platform(), workers=1, clock="unlocked, no frequency control",
                memory=int(command(ps, "-NoProfile", "-Command",
                                   "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory")),
                power_affinity=command("powercfg.exe", "/GETACTIVESCHEME") + ", OS scheduling",
                features=[k for k, v in np._core._multiarray_umath.__cpu_features__.items() if v],
                python=sys.version, numpy=np.__version__)


def manifest(args, candidate, reference):
    doc = json.loads((KIT / "run-manifest.template.json").read_text())
    doc.update(session=args.output.name, timestamp_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
               host=host(), profile=args.profile, classification="diagnostic",
               policy="best-available" if (args.isa, args.backend) == ("auto", "auto") else "forced")
    if not args.abi:
        doc["grain"].update(revision=command("git", "rev-parse", "HEAD"),
                            agni_build=command(WORK / "pin/bin/agni.exe", "--version"),
                            compiler_sha256=digest(WORK / "pin/bin/agni.exe"),
                            source_sha256={str(p.relative_to(ROOT)): digest(p)
                                           for d in (ROOT / "src", HERE / "candidate/src")
                                           for p in sorted(d.rglob("*.agni"))},
                            stdlib="matching release archive",
                            target="x86_64-pc-windows-msvc", flags="--release", backend=args.backend,
                            build_command="agni fetch && agni build --release (bench/candidate)",
                            run_command=f"candidate.exe CASE {args.profile} {args.backend}",
                            sha256=digest(candidate))
    else:
        doc["grain"] = {"role": "C bulk entry on same C++ node, no Grain"}
    if not args.abi and args.frozen:
        prior = json.loads(args.frozen.read_text())["grain"]
        if prior["sha256"] != doc["grain"]["sha256"]:
            raise ValueError("frozen executable changed")
        for k in ("revision", "source_sha256", "agni_build", "compiler_sha256"):
            doc["grain"][k] = prior[k]
    build = reference.parents[1]
    simd = command("git", "-C", build / "_deps/fastsimd-src", "rev-parse", "HEAD")
    rev = command("git", "-C", WORK / "ref-src", "rev-parse", "HEAD")
    if rev != SPEC["baseline"]["commit"] or simd != "16450dae9528727e500e7254f635a671f9c7ee2d":
        raise ValueError("unverified reference")
    doc["reference"].update(verified_commit=rev, fastsimd=simd, sha256=digest(reference),
                            toolchain="ClangCL, see reference build record", backend=args.isa,
                            flags=f"Release FASTNOISE2_STRICT_FP={args.profile == 'strict'}",
                            cmake_cache="bench/results/reference-build.json",
                            build_command="pwsh -File bench/reference/build.ps1" +
                                          (" -Strict" if args.profile == "strict" else ""),
                            run_command=f"reference.exe CASE (ISA {args.isa}) offset=N")
    doc["protocol"].update(warmup_seconds_per_side=">=1", optimizer_barrier="hint::black_box / asm memory",
                           elapsed_timer="std::time::Instant / steady_clock",
                           buffer_policy="one reused per runner, identical residue mod 64")
    doc["evidence"].update(raw_timings="timings.csv", score_report="timing-report.json",
                           work_mapping_and_quality="bench/reference/README.md",
                           issues="No qualification inference. See per-case evidence.")
    if args.abi:
        doc["protocol"].update(optimizer_barrier="asm memory, both", elapsed_timer="steady_clock")
    return doc


def diagnostic(rows, abi):
    """Unscored stretch and C-entry comparisons, independent of the kit scorer."""
    results = []
    for case in dict.fromkeys(row["case"] for row in rows):
        group = [r for r in rows if r["case"] == case]
        spec = STRETCH if case == "B2" else CASES[case]
        if len(group) != PAIRS or len({r["cycles"] for r in group}) != 1:
            raise ValueError("incomplete diagnostic")
        count = math.prod(spec["shape"]) * len(SEEDS) * int(group[0]["cycles"])
        first = [int(r["grain_ns"]) for r in group]
        second = [int(r["fn2_ns"]) for r in group]
        if min(first + second) < FLOOR or count <= 0:
            raise ValueError("short diagnostic")
        for i, row in enumerate(group):
            if int(row["pair"]) != i or row["order"] != ("GF" if i % 2 == 0 else "FG"):
                raise ValueError("diagnostic pair order")
        ratios = [g / f for g, f in zip(first, second)]
        results.append(dict(case=case, pairs=PAIRS, median_paired_ratio=statistics.median(ratios),
                            ci95=score.estimate(ratios, SPEC["timing"]),
                            p95_ratio=score.nearest(first, .95) / score.nearest(second, .95),
                            first_ns_per_sample=statistics.median(first) / count,
                            second_ns_per_sample=statistics.median(second) / count))
    return {"scope": "C / direct C++" if abi else "B2 stretch only, Grain / direct C++",
            "scored": False, "cases": results}


def summarize(table, abi=False):
    with table.open(newline="") as file:
        rows = list(csv.DictReader(file))
    if abi or {r["case"] for r in rows} == {"B2"}:
        return diagnostic(rows, abi)
    return score.score(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cases", nargs="+", choices=[*CASES, "B2"], default=list(CASES))
    parser.add_argument("--candidate", type=Path, default=HERE / "candidate/.agni/build/release/candidate.exe")
    parser.add_argument("--frozen", type=Path, help="use verified binary metadata from prior manifest")
    parser.add_argument("--backend", choices=["auto", "scalar", "portable4", "avx2"], default="auto")
    parser.add_argument("--isa", choices=["auto", "sse2", "avx2", "scalar"], default="auto")
    parser.add_argument("--profile", choices=["fast", "strict"], default="fast")
    parser.add_argument("--abi", action="store_true", help="C vs C++ on same reference graph")
    parser.add_argument("--cpu", type=int, help="pin the driver and both Windows runners to one logical CPU")
    args = parser.parse_args()
    if len(set(args.cases)) != len(args.cases) or "B2" in args.cases and len(args.cases) != 1:
        parser.error("provide unique cases and collect B2 separately")
    output = args.output
    output.mkdir(parents=True, exist_ok=False)
    reference = WORK / f"ref-{args.profile}/Release/reference.exe"
    candidate = args.candidate.resolve()
    doc = manifest(args, candidate, reference)
    if args.cpu is not None:
        doc["host"]["cpu_sets"] = topology(args.cpu)
        mask = affinity(os.getpid(), args.cpu, set_mask=True)
        policy = doc["host"]["power_affinity"].removesuffix(", OS scheduling")
        doc["host"]["power_affinity"] = f"{policy}, Windows CPU {args.cpu}, verified mask {mask}"
    table = output / ("abi.csv" if args.abi else "timings.csv")
    if args.abi:
        doc["evidence"]["raw_timings"] = table.name
    with table.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(score.FIELDS)
        for case in args.cases:
            rows, data = run_case(case, args, reference, candidate)
            data["class"] = "D"
            data["reason"] = "Diagnostic pending quality and eligibility review"
            doc["case_review"][case] = data
            writer.writerows(rows)
            file.flush()
            save(output / "run-manifest.json", doc)
    save(output / "timing-report.json", summarize(table, args.abi))


if __name__ == "__main__":
    main()
