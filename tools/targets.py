"""Check all pinned Agni targets and inspect release objects without cross-linking."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import TemporaryDirectory

from verify import AGNI, DIGEST, ROOT, WORK, check_diagnostics, run, sha, stdlib_digest

FORMATS = {
    "windows-x64": "coff-x86-64",
    "linux-x64": "elf64-x86-64",
    "macos-x64": "mach-o 64-bit x86-64",
    "windows-arm64": "coff-arm64",
    "linux-arm64": "elf64-littleaarch64",
    "macos-arm64": "mach-o arm64",
}
# Use the same two package roots as probes/consumer/agni.toml. Object emission
# is a standalone build option. A source plan retains the actual module names.
PLAN = """schema_version=2
entry_package="app"
[[packages]]
id="app"
root="probes/consumer"
entry="src/main.agni"
dependencies={grain="grain"}
[[packages]]
id="grain"
root="."
entry="src/lib.agni"
"""


def source_digest():
    files = []
    for package in (ROOT, ROOT / "probes/consumer", ROOT / "bench/families"):
        files.extend((package / "src").glob("*.agni"))
        files.extend(package / name for name in ("agni.toml", "agni.lock", "agni-lint.toml", "agni-fmt.toml"))
    files.extend((ROOT / "tests").glob("*.agni"))
    files.append(ROOT / "bench/families/run.py")
    # Hash text as stored in Git, including manifests from older checkouts.
    lines = []
    for path in sorted(files):
        digest = hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        lines.append(f"{path.relative_to(ROOT).as_posix()} {digest}\n")
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def instruction(disassembly, symbol, pattern):
    body = re.search(r"^.* <[^>\n]*" + re.escape(symbol) + r">:\n([\s\S]*?)(?:\n\n|\Z)",
                     disassembly, re.MULTILINE)
    if body:
        for line in body[1].splitlines():
            match = re.search(pattern, line)
            if match:
                return " ".join(line[match.start():].split())
    raise RuntimeError(f"Missing packed instruction in {symbol}")


def inspect(objdump, directory, target):
    objects = sorted(directory.glob("cgu-*.o"))
    if not objects:
        raise RuntimeError(f"No object files for {target}")
    headers = run(objdump, "--section-headers", *objects)
    formats = re.findall(r"file format ([^\n]+)", headers)
    if formats != [FORMATS[target]] * len(objects):
        raise RuntimeError(f"Unexpected {target} object formats: {set(formats)}")
    kernels = []
    arm = target.endswith("arm64")
    for obj in objects:
        data = obj.read_bytes()
        if b"grain.cpu$block4" in data or b"grain.wide$perlin2" in data:
            kernels.append(obj)
        if arm and (b"grain.cpu$block8" in data or b"grain.wide$" in data):
            raise RuntimeError(f"x86 kernel referenced by {obj}")
    listing = run(objdump, "--disassemble", *kernels)
    if arm:
        packed = [instruction(listing, "grain.cpu$block4", r"\bfmul(?:\.4s\s+v\d+|\s+v\d+\.4s)")]
    else:
        packed = [
            instruction(listing, "grain.cpu$block4", r"\bmulps\s+%xmm"),
            instruction(listing, "grain.cpu$block8", r"\bvmulps\s+%ymm"),
            instruction(listing, "grain.wide$perlin2", r"\bvmulps\s+%zmm"),
        ]
    return {"objects": len(objects), "format": FORMATS[target], "perlin2_instructions": packed}


def check_target(directory, target, objdump):
    for cwd, command in ((ROOT, ["check", "--test"]), (ROOT, ["lint", "--test"]),
                         (ROOT / "probes/consumer", ["check"])):
        report = run(AGNI, *command, "--target", target, "--deny-warnings",
                     "--locked", "--offline", "--format", "json", cwd=cwd)
        check_diagnostics(json.loads(report))
    out = directory / target
    run(AGNI, "build", "probes/consumer/src/main.agni", "--source-plan", directory / "plan.toml",
        "--target", target, "--emit-obj", "--release", "-o", out)
    return inspect(objdump, out, target)


def portable16(directory):
    """Exercise unchanged 16-lane math without requiring AVX512F hardware."""
    copy = directory / "portable16"
    for rel in ("src", "tests", "bench/families", "agni.toml", "agni-lint.toml", "agni-fmt.toml", "agni.lock"):
        src = ROOT / rel
        if src.is_dir():
            shutil.copytree(src, copy / rel, ignore=shutil.ignore_patterns(".agni", "__pycache__"))
        else:
            shutil.copyfile(src, copy / rel)
    # Change only the feature attributes and the two checks that select this path.
    # The temporary copy is discarded with all timing data. No processor feature
    # is forced in the compiler or at runtime.
    changes = {
        '@codegen::target_feature("avx512f")\n': '',
        'return arch::has_feature("avx512f");': 'return true;',
        'p.info.backend == .avx512 && arch::has_feature("avx512f")': 'p.info.backend == .avx512',
    }
    counts = dict.fromkeys(changes, 0)
    for file in (copy / "src").glob("*.agni"):
        source = file.read_text(encoding="utf8")
        if "avx512f" not in source:
            continue
        for pattern, replacement in changes.items():
            counts[pattern] += source.count(pattern)
            source = source.replace(pattern, replacement)
        if "avx512f" in source or "_mm512_" in source:
            raise RuntimeError(f"Unsupported target-specific code in {file}")
        file.write_text(source, encoding="utf8", newline="\n")
    annotations, capability, dispatch = counts.values()
    if annotations == 0 or capability != 1 or dispatch != 1:
        raise RuntimeError("Unexpected feature gates in portable 16-lane copy")
    tests = run(AGNI, "test", "--offline", "--locked", "--release", cwd=copy)
    output = directory / "portable.json"
    run(sys.executable, "bench/families/run.py", "--agni", AGNI, "--rounds", "1",
        "--output", output, cwd=copy)
    rows = json.loads(output.read_bytes())["observations"]
    packets = [r for r in rows if r["backend"] == "avx512"]
    if not packets or "tests/generators.agni ... ok" not in tests:
        raise RuntimeError("Missing 16-lane family comparisons or tail test")
    return {"profile": "strict", "target_feature_removed": True,
            "test_programs": tests.count(" ... ok"),
            "families": len({r["family"] for r in packets}), "cases": len(packets),
            "seeds": [0, 1337, -1729]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--objdump", default=shutil.which("llvm-objdump") or
                        "C:/Program Files/LLVM/bin/llvm-objdump.exe")
    parser.add_argument("--portable16", action="store_true",
                        help="Also compare baseline-compiled 16-lane arithmetic against scalar")
    parser.add_argument("--output", type=Path, help="Write a JSON summary")
    args = parser.parse_args()
    if sha(AGNI) != DIGEST:
        raise RuntimeError("Use the pinned compiler from tools/pin.ps1")
    targets = json.loads(run(AGNI, "capabilities", "--format", "json"))["targets"]
    if {t["name"] for t in targets} != FORMATS.keys():
        raise RuntimeError("Unexpected target set")
    before = source_digest()
    report = {"compiler": run(AGNI, "--version"), "compiler_sha256": DIGEST,
              "stdlib_sha256": stdlib_digest(), "sources_sha256": before,
              "objdump": run(args.objdump, "--version").splitlines()[0].strip(),
              "checks": ["check --test", "lint --test", "consumer check", "consumer release objects"],
              "targets": {}}
    with TemporaryDirectory(dir=WORK, prefix="targets-") as tmp:
        directory = Path(tmp)
        (directory / "plan.toml").write_text(PLAN, encoding="utf8")
        for target in FORMATS:
            result = check_target(directory, target, args.objdump)
            report["targets"][target] = result
            print(target, result, flush=True)
        if args.portable16:
            report["portable16"] = portable16(directory)
            print("Portable 16-lane arithmetic", report["portable16"])
    if before != source_digest():
        raise RuntimeError("Sources changed during target checks. Run them again.")
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
