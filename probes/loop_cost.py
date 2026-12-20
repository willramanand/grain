"""Inspect a reviewed path through one iteration of a release x64 vector loop."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess


def disassemble(binary, llvm):
    command = [llvm / "llvm-objdump.exe", "-d", "--no-show-raw-insn",
               "--x86-asm-syntax=intel", binary]
    text = subprocess.check_output(command, text=True)
    code = {}
    for line in text.splitlines():
        match = re.match(r"^([0-9a-f]+):\s+(\w+)\s*(.*)$", line)
        if match:
            address, opcode, args = match.groups()
            code[int(address, 16)] = opcode, args.split("#")[0].split("<")[0].strip()
    return code


def iteration(code, start, taken):
    """Follow fallthrough except for unconditional and selected jumps."""
    next_address = dict(zip(code, list(code)[1:]))
    pc = start
    visited = set()
    result = []
    while pc not in visited:
        visited.add(pc)
        op, args = code[pc]
        following = next_address[pc]
        if op.startswith("j"):
            if op == "jmp" or pc in taken:
                following = int(args, 16)
                taken.discard(pc)
            args = "path_target"
        elif op in ("call", "ret", "int3"):
            raise ValueError(f"nonlocal control flow at {pc:#x}")
        result.append((op, args))
        pc = following
    if pc != start or taken:
        raise ValueError("path must close at the specified start and take all selected branches")
    return result


def model(llvm, code):
    # Branch destinations are symbolic. The path is already linearized.
    asm = ".intel_syntax noprefix\n" + "\n".join(f"{op} {args}" for op, args in code)
    cmd = [llvm / "llvm-mca.exe", "-mcpu=raptorlake", "-iterations=100", "--json"]
    report = json.loads(subprocess.check_output(cmd, input=asm, text=True))
    region, = report["CodeRegions"]
    if len(region["Instructions"]) != len(code):
        raise ValueError("model did not consume the entire path")
    summary = region["SummaryView"]
    return dict(cpu="raptorlake", block_throughput=summary["BlockRThroughput"],
                uops=summary["TotaluOps"] / summary["Iterations"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("start", type=lambda value: int(value, 0))
    parser.add_argument("taken", nargs="*", type=lambda value: int(value, 0))
    parser.add_argument("--llvm", type=Path, default=Path("C:/Program Files/LLVM/bin"))
    args = parser.parse_args()
    code = iteration(disassemble(args.binary, args.llvm), args.start, set(args.taken))
    ops = Counter(op for op, _ in code)
    slots = [operands for _, operands in code if "ymmword ptr [rsp" in operands]
    stores = sum(s.startswith("ymmword ptr [rsp") for s in slots)
    version = subprocess.check_output([args.llvm / "llvm-mca.exe", "--version"], text=True)
    print(json.dumps(dict(sha256=hashlib.sha256(args.binary.read_bytes()).hexdigest(),
                          start=hex(args.start), taken=list(map(hex, args.taken)),
                          instructions=len(code), opcodes=ops, ymm_stack_reads=len(slots) - stores,
                          ymm_stack_stores=stores, llvm=version.splitlines()[1].strip(),
                          model=model(args.llvm, code)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
