"""Run the isolated probe programs and inspect the Windows release image with CDB."""
import argparse
import hashlib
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
    wide = HERE / "simd/wide_abi.agni"
    run(agni, "check", wide, "--lint")
    run(agni, "run", wide)
    run(agni, "run", wide, "--release")
    run(agni, "run", HERE / "enum_equality.agni", "--release")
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


def image_base(log):
    address = re.search(r"^ModLoad: (\w+\x60\w+) \S+\s+.*grain-probe\.exe", log, re.M)
    if address is None:
        raise RuntimeError("CDB did not load grain-probe.exe")
    return int(address[1].replace("`", ""), 16)


def inspect_symbol(cdb, offset, size, name):
    # Several modules have their own grid function. Disassemble by relative
    # address, resolve the source file from line records and use the exact
    # procedure size from this build's debug symbols.
    body = f"u grain_probe+{offset:#x} grain_probe+{offset + size - 1:#x}"
    log = run(cdb, "-y", ".", "-lines", "-c", f"{body}; q", IMAGE.name, cwd=IMAGE.parent)
    # CDB sometimes prints an inlined intrinsic before its enclosing
    # procedure. Match the requested procedure's own source record.
    source = re.search(
        rf"^(?:grain_probe![^\r\n]*? \[inlined in )?grain_probe!{re.escape(name)} "
        r"\[[^\]\r\n]*[\\/](\w+)\.agni @ \d+\]\]*:", log, re.M)
    if source is None:
        raise RuntimeError(f"Missing source location for {name}")
    lo = image_base(log) + offset
    cursor = lo
    calls = Counter()
    opcodes = Counter()
    stores = loads = 0
    for addr, raw, op, args in re.findall(
            r"^(\w+\x60\w+) ([0-9a-f]+) +(\w+) *(.*)$", log, re.M):
        address = int(addr.replace("`", ""), 16)
        if not lo <= address < lo + size:
            continue
        if address != cursor:
            raise RuntimeError(f"Gap at {cursor - lo:#x} in {name}")
        cursor += len(raw) // 2
        opcodes[op] += 1
        if op == "call":
            calls[args.split()[0]] += 1
        if "ymmword ptr [rsp" in args.split(",")[0]:
            stores += 1
        elif "ymmword ptr [rsp" in args:
            loads += 1
    if cursor != lo + size:
        raise RuntimeError(f"Incomplete disassembly for {name}, got {cursor-lo} of {size} bytes")
    return f"{source[1]}::{name}", {
        "code_bytes": size,
        "static_instructions": sum(opcodes.values()),
        "calls": calls,
        "ymm_stack_stores": stores,
        "ymm_stack_reads": loads,
        "opcodes": opcodes,
    }


def codegen(cdb):
    symbols = run(cdb, "-y", ".", "-c", "x /v grain_probe!*; q", IMAGE.name, cwd=IMAGE.parent)
    base = image_base(symbols)
    names = {
        "grid", "grid8", "evaluate8", "block8", "fractal2x8", "block4",
        "fractal2x4", "fill", "perlin2", "branch", "octave", "accumulate",
        "interpolate", "ramp", "face", "corner", "combine", "volume", "plane",
        "block2", "block3", "corner2", "corner3", "evaluate2", "evaluate3",
        "columns", "table2", "table3", "encode3", "start2", "start3", "execute",
        "tiles", "prepare", "valid_prefix", "positions", "positions8", "positions2", "positions3",
        "nibble", "position_table2", "execute4", "execute8", "execute16",
        "run4", "run8", "run16", "ranked", "simplex4", "simplex8", "simplex16",
        "packed", "periodic", "sine_grid", "warp", "fractal", "noise",
        "direct", "regular_grid", "dense_cells", "dense_value", "dense_grid", "white_grid", "strip8",
        "box8", "populate8", "cached8", "warp_by", "cube8", "simplex_layers", "layers", "square_table",
        "warp_strip", "warp_basis", "periodic_point", "amplitude", "column_tail",
        "project", "project_xy", "perlin_rows", "blend_pair", "pair_table", "cubes",
        "cube_plane", "plane", "volume", "scan", "direction8", "dot8", "prefix8",
        "apply8", "scan8", "smooth8", "vector8", "lattice8",
        "norm", "sine", "sine4", "power4", "cells", "neighbors8", "corner8", "roots8",
        "grid4", "valid_prefix4", "warp4", "shared_planes4", "shared_planes8", "shared_cube",
        "perlin3x8", "fractal3x8", "plane8", "run_octaves", "sparse_plane",
    }
    report = {}
    for addr, length, name in re.findall(
            r"^prv func +(\w+\x60\w+) +([0-9a-f]+) grain_probe!(\w+) ", symbols, re.M):
        if name not in names:
            continue
        offset = int(addr.replace("`", ""), 16) - base
        key, stats = inspect_symbol(cdb, offset, int(length, 16), name)
        # Several const specializations may share one symbol name.
        if key in report:
            key = f"{key}@{offset:x}"
        report[key] = stats
    baseline = {"bulk::fill", "cpu::block4", "cpu::fractal2x4", "kernel::perlin2",
                "schedule4::execute", "schedule::execute"}
    required = baseline | {"plane::grid", "volume::grid", "bulk::grid8",
                           "schedule8::execute", "bulk::valid_prefix", "bulk::valid_prefix4",
                           "support::shared_planes4", "support::shared_planes8"}
    if not any(key.startswith("simplex::") for key in report):
        raise RuntimeError("Missing simplex disassembly")
    if missing := required.difference(report):
        raise RuntimeError(f"Missing procedure evidence: {sorted(missing)}")
    for name, stats in report.items():
        for op in stats["opcodes"]:
            if op.startswith(("vfm", "vfnm")):
                raise RuntimeError(f"Unexpected fused operation {op} in {name}")
            if name.split("@")[0] in baseline and op.startswith("v"):
                raise RuntimeError(f"Unexpected vector extension {op} in {name}")
    for procedure in ("schedule8::execute", "schedule8::run_octaves"):
        variants = [stats for name, stats in report.items() if name.split("@")[0] == procedure]
        if len(variants) != 2:
            raise RuntimeError(f"Missing AVX2 schedule specialization for {procedure}")
        for variant in variants:
            if not any(op.startswith("v") for op in variant["opcodes"]):
                raise RuntimeError(f"Missing vector instructions in {procedure}")
    return report


def source_hashes():
    sources = [*sorted((ROOT / "src").glob("*.agni")), CONSUMER / "src/main.agni"]
    return {
        path.relative_to(ROOT).as_posix():
        hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()
        for path in sources
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", type=Path, default=ROOT / ".work/pin/bin/agni.exe")
    parser.add_argument("--cdb", type=Path, default=Path(
        "C:/Program Files (x86)/Windows Kits/10/Debuggers/x64/cdb.exe"))
    parser.add_argument("--skip-debugger", action="store_true")
    args = parser.parse_args()
    agni = args.agni.resolve()
    report = {
        "version": run(agni, "--version").strip(),
        "expected_rejections": EXPECTED,
        "source_sha256_lf": source_hashes(),
    }
    probe(agni)
    if not args.skip_debugger:
        report["requested_bytes_by_event"] = allocations(args.cdb.resolve())
        report["inspection"] = codegen(args.cdb.resolve())
    if source_hashes() != report["source_sha256_lf"]:
        raise RuntimeError("Library or probe source changed during measurement")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
