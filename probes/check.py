"""Run the isolated probe programs and inspect the Windows release image with CDB."""
import argparse
from collections import Counter
import json
from pathlib import Path
import os
import re
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONSUMER = HERE / "consumer"
IMAGE = CONSUMER / ".agni/build/release/grain-probe.exe"
EXPECTED = {
    "aliasing": "E0202",
    "allocator": "E0801",
    "capture": "E0202",
    "generic": "E0102",
    "guard": "E0851",
    "signature": "E0901",
}


def run(*args, cwd=ROOT, mask=None, reject=None):
    env = os.environ.copy()
    if mask is not None:
        env["AGNI_CPU_FEATURES"] = mask
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
    log = p.stdout + p.stderr
    if reject:
        if not p.returncode or f"error {reject}:" not in log:
            raise RuntimeError(f"{args} failed to emit {reject}\n{log}")
    elif p.returncode or re.search(r"(warning|advisory) [WA]\d+", log):
        raise RuntimeError(f"{args} exited {p.returncode}\n{log[-3000:]}")
    return log


def probe(agni):
    work = ROOT / ".work/probes"
    work.mkdir(parents=True, exist_ok=True)
    for name, code in EXPECTED.items():
        target = work / f"{name}.agni"
        shutil.copyfile(HERE / "simd" / f"{name}.agni.txt", target)
        run(agni, "check", target, reject=code)
    arithmetic = HERE / "simd/arithmetic.agni"
    run(agni, "fmt", "--check", HERE)
    run(agni, "check", arithmetic, "--lint")
    candidate = HERE / "simd/conversion.agni"
    run(agni, "check", candidate, "--lint")
    run(agni, "run", candidate)
    run(agni, "run", candidate, "--release")
    run(agni, "lint", "--test", "--deny-warnings", cwd=CONSUMER)
    run(agni, "run", arithmetic)
    run(agni, "run", cwd=CONSUMER)
    run(agni, "lint", "--test", "--deny-warnings", cwd=HERE / "workers")
    run(agni, "run", cwd=HERE / "workers")
    run(agni, "run", "--release", cwd=HERE / "workers")
    run(agni, "build", "--release", "--debug=full", cwd=CONSUMER)
    for mask in ("", "-fma", "-avx2,-fma"):
        run(agni, "run", arithmetic, "--release", mask=mask)
        run(IMAGE, mask=mask, cwd=CONSUMER)


def allocations(cdb):
    log = run(cdb, "-y", ".", "-cf", HERE / "allocations.cdb", IMAGE.name,
              cwd=IMAGE.parent, mask="")
    phases = ["control", "recipes", "prepare", "cold", "warm", "rejected"]
    events = {p: {k: [] for k in ("ALLOC", "REALLOC", "HEAP", "RESIZE")} for p in phases}
    stage = 0
    for event, size in re.findall(r"^(PHASE|ALLOC|REALLOC|HEAP|RESIZE) (\d+)$", log, re.M):
        if event == "PHASE":
            if int(size) != stage + 1:
                raise RuntimeError("Skipped or repeated allocation marker")
            stage = int(size)
        elif 1 <= stage <= len(phases):
            events[phases[stage - 1]][event].append(int(size))
    if stage != 7 or not all(events["control"].values()):
        raise RuntimeError(f"Allocation control failed\n{log}")
    if any(any(events[k].values()) for k in ("warm", "rejected")):
        raise RuntimeError(f"Observed allocation during evaluation\n{events}")
    return events


def codegen(cdb, function):
    log = run(cdb, "-y", ".", "-c", f"x grain_probe!*; u grain_probe!{function} L700; q",
              IMAGE.name, cwd=IMAGE.parent)
    # Bound each symbol by the next function in this image. CDB's uf may
    # include adjacent functions and lose labels for inlined sites.
    symbols = {name: int(addr.replace(chr(96), ""), 16)
               for addr, name in re.findall(r"^(\w+\x60\w+) grain_probe!(\S+) \(", log, re.M)}
    lo = symbols[function]
    hi = min(address for address in symbols.values() if address > lo)
    ops = {}
    for addr, op, args in re.findall(r"^(\w+\x60\w+) [0-9a-f]+ +(\w+) *(.*)$", log, re.M):
        address = int(addr.replace(chr(96), ""), 16)
        if lo <= address < hi and op != "int":
            ops[address] = (op, args)
    if not ops or max(ops) + 32 < hi:
        raise RuntimeError(f"Incomplete disassembly for {function}")
    calls = Counter()
    opcodes = Counter()
    stores = 0
    for op, args in ops.values():
        opcodes[op] += 1
        if op == "call":
            calls[args.split()[0]] += 1
        if "ymmword ptr [rsp" in args.split(",")[0]:
            stores += 1
    return {
        "static_instructions": len(ops),
        "calls": calls,
        "ymm_stack_stores": stores,
        "opcodes": opcodes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", type=Path, default=ROOT / ".work/pin/bin/agni.exe")
    parser.add_argument("--cdb", type=Path, default=Path(
        "C:/Program Files (x86)/Windows Kits/10/Debuggers/x64/cdb.exe"))
    parser.add_argument("--skip-debugger", action="store_true")
    args = parser.parse_args()
    agni = args.agni.resolve()
    probe(agni)
    report = {"version": run(agni, "--version").strip(), "expected_rejections": EXPECTED}
    if not args.skip_debugger:
        report["requested_bytes_by_event"] = allocations(args.cdb.resolve())
        functions = ("grid8", "evaluate8", "block8", "fractal2x8", "block4", "fractal2x4",
                     "fill", "perlin2")
        report["inspection"] = {f: codegen(args.cdb.resolve(), f) for f in functions}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
