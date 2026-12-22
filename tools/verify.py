"""Verify production, tests, public consumers and recorded replay on the Windows pin."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
AGNI = WORK / "pin/bin/agni.exe"
DIGEST = "ec9a0a208694d01216542aa61e6db4695c744f293816f1e4bd5da5eb3f83dbf8"
PIN = WORK / "pin/share/agni/stdlib"
TILE = "12f1f582eb689d4b897b121e5ba768a2b48826de6bd296348f0585dd96b9a829"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stdlib_digest():
    files = sorted(p for p in PIN.rglob("*") if p.is_file())
    lines = [f"{sha(p)}  {p.relative_to(PIN).as_posix()}\n" for p in files]
    return hashlib.sha256("".join(lines).encode()).hexdigest()


def run(*args, cwd=ROOT, mask=False):
    env = os.environ.copy()
    if mask:
        env["AGNI_CPU_FEATURES"] = "-avx2,-fma"
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
    if p.returncode or "warning W" in p.stderr or "advisory " in p.stderr:
        raise RuntimeError(f"{cwd} {args}\n{p.returncode}\n{p.stdout}\n{p.stderr}")
    return p.stdout.strip()


def check_diagnostics(report):
    if report.get("diagnostics") or report.get("exit_code", 0):
        raise RuntimeError(report)
    if report.get("compiler_report_json"):
        check_diagnostics(json.loads(report["compiler_report_json"]))
    for test in report.get("tests", []):
        check_diagnostics(test)


def verify_package(root):
    for name in ("agni-lint.toml", "agni-fmt.toml"):
        if (root / name).read_text().strip() != 'profile = "first-party"':
            raise RuntimeError(f"Expected the first-party profile in {root / name}")
    run(AGNI, "fmt", "--check", cwd=root)
    for command in (["check"], ["lint", "--test", "--deny-warnings"]):
        check_diagnostics(json.loads(run(AGNI, *command, "--format", "json",
                                         "--locked", "--offline", cwd=root)))
    print(root.relative_to(ROOT), "first-party format, check and lint passed", flush=True)


def verify_examples(profile, release):
    run(AGNI, "run", "--locked", "--offline", *release, cwd=ROOT / "examples/basic")
    showcase = ROOT / "examples/showcase"
    run(AGNI, "build", "--locked", "--offline", *release, cwd=showcase)
    exe = showcase / ".agni/build" / profile / "showcase.exe"
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        print(run(exe, cwd=folder))
        if sha(folder / "tile.f32") != TILE:
            raise RuntimeError("Replay diverged from the frozen tile digest")
        for reference in (ROOT / "fixtures/replay").glob("tile.*"):
            if reference.read_bytes() != (folder / reference.name).read_bytes():
                raise RuntimeError(f"Replay fixture changed: {reference}")
        print(run(exe, "replay", cwd=folder, mask=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--oracle", action="store_true", help="also run full AVX2 host matrix using NumPy")
    parser.add_argument("--native", action="store_true", help="also build and test the C ABI with CMake and C11")
    args = parser.parse_args()
    if sha(AGNI) != DIGEST or stdlib_digest() != "390e36c6d1283044c046a49a4901fee48db29b2cac97306f24c615dc1e3ba97f":
        raise RuntimeError("Unexpected compiler or standard library. See tools/pin.ps1")
    print(run(AGNI, "--version"), stdlib_digest())
    json.loads(run(AGNI, "capabilities", "--format", "json"))
    for template in ("packets", "search", "support"):
        run(sys.executable, ROOT / f"tools/{template}.py", "--check", "--agni", AGNI)
    print("SIMD lattice specializations match the formatted source templates")
    packages = [ROOT]
    for name in ("examples", "tests", "probes", "bench", "bindings"):
        packages.extend(sorted(p.parent for p in (ROOT / name).glob("*/agni.toml")))
    for package in packages:
        verify_package(package)
    check_diagnostics(json.loads(run(AGNI, "check", "--doc-check", "--deny-warnings", "--format", "json")))
    run(AGNI, "doc", "--out", WORK / "api")
    run(AGNI, "fmt", "--check", ROOT / "probes")
    for probe in (ROOT / "probes/simd").glob("*.agni"):
        run(AGNI, "check", probe, "--lint", "--deny-warnings")
    for profile, release in (("dev", []), ("release", ["--release"])):
        print(profile, run(AGNI, "test", "--locked", "--offline", *release), flush=True)
        print("masked", run(AGNI, "test", "--locked", "--offline", *release, mask=True))
        verify_examples(profile, release)
        if args.oracle:
            oracle = ROOT / "tests/oracle"
            run(AGNI, "build", "--offline", "--locked", *release, cwd=oracle)
            binary = oracle / ".agni/build" / profile / "grain-oracle.exe"
            results = run(sys.executable, oracle / "check.py", binary, "--backend", "scalar",
                          "--backend", "portable4", "--backend", "avx2", "--backend", "auto")
            print(f"{profile} oracle passed, {len(results.splitlines())} rows")
            print(run(sys.executable, "-B", ROOT / "tests/parity_oracle/check.py", *release), flush=True)
    studio = ROOT / "tools/studio"
    run(AGNI, "build", "--locked", "--offline", "--release", cwd=ROOT / "examples/studio")
    run(sys.executable, "-B", "-m", "unittest", "test_studio", cwd=studio)
    print("Studio sampler and loopback checks passed")
    print(run("node", "--test", "graph.test.mjs", "interop.test.mjs", cwd=studio))
    print(run(sys.executable, "-m", "unittest", "test_score", cwd=ROOT / "bench/Grain-Benchmark-Kit"))
    if args.native:
        run(sys.executable, "-B", ROOT / "bindings/native/build.py", "--agni", AGNI)
        run(sys.executable, "-B", ROOT / "bindings/tests/check.py")
        print("C header, linker, handle lifetime and sampler comparisons passed")
    print("Verification passed")


if __name__ == "__main__":
    main()
