"""Count AVX2 gradient warp instructions in the measured FastNoise2 library."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LIB = ".work/ref-fast/fn2/src/Release/FastNoise.lib"


def inspect(disassembly):
    """Read the three Warp overloads from ClangCL's AVX2 object only."""
    shapes = {}
    avx2 = False
    body = None
    for line in disassembly.splitlines():
        if "file format" in line:
            avx2 = "FastSIMD_FastNoise_AVX2.obj)" in line
            body = None
        elif re.match(r"^[0-9a-f]+ <", line):
            body = None
            if avx2 and "<?Warp@?$DispatchClass@VDomainWarpGradient@FastNoise@@" in line:
                # The first float vector is the amplitude. Repeated type
                # references before the mutable outputs count the axes.
                signature = re.search(r"U34@(1+)AEAU", line)
                if not signature:
                    raise ValueError(f"Unrecognized gradient warp signature {line}")
                dim = len(signature[1])
                if dim in shapes:
                    raise ValueError(f"Ambiguous {dim}D overload")
                body = Counter()
                shapes[dim] = body
        elif body is not None:
            match = re.match(r"^\s*[0-9a-f]+:\s+(\w+)", line)
            if match:
                body[match[1]] += 1
    if set(shapes) != {2, 3, 4} or any(not op["retq"] for op in shapes.values()):
        raise ValueError("Incomplete AVX2 disassembly")
    return shapes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison", type=Path)
    parser.add_argument("--objdump", default=shutil.which("llvm-objdump") or
                        "C:/Program Files/LLVM/bin/llvm-objdump.exe")
    args = parser.parse_args()
    source = json.loads(args.comparison.read_bytes())
    digest = hashlib.sha256((ROOT / LIB).read_bytes()).hexdigest()
    if source["isa"] != "avx2" or digest != source["input_sha256"][LIB]:
        raise ValueError("Expected an AVX2 comparison using this library")
    asm = subprocess.check_output(
        [args.objdump, "-d", "--no-show-raw-insn", ROOT / LIB], text=True
    )
    version = subprocess.check_output([args.objdump, "--version"], text=True)
    report = {
        "scope": "Static counts for FastSIMD_FastNoise_AVX2.obj, DomainWarpGradient::Warp",
        "library_sha256": digest,
        "fastnoise2": source["fastnoise2"],
        "objdump": next(line.strip() for line in version.splitlines() if "LLVM version" in line),
        "opcodes_by_dimension": inspect(asm),
    }
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
