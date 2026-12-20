"""Build Grain's optional C ABI using the standalone Agni library driver."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE / ".agni"
HEADER = HERE / "include/grain.h"
LIBRARY = {"win32": "grain.dll", "darwin": "libgrain.dylib"}.get(sys.platform, "libgrain.so")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", default=ROOT / ".work/pin/bin/agni.exe", type=Path)
    parser.add_argument("--update-header", action="store_true",
                        help="Replace the tracked Windows x64 header after reviewing ABI changes")
    args = parser.parse_args()
    compiler = args.agni.resolve(strict=True)

    def run(*argv, cwd=ROOT):
        proc = subprocess.run([compiler, *argv], cwd=cwd, text=True, capture_output=True)
        diagnostics = proc.stdout + proc.stderr
        if proc.returncode or "warning W" in diagnostics or "advisory " in diagnostics:
            raise SystemExit(diagnostics or f"Agni exited with code {proc.returncode}")

    run("fmt", "--check", cwd=HERE)
    run("check", "--locked", "--offline", "--deny-warnings", cwd=HERE)
    run("lint", "--test", "--locked", "--offline", "--deny-warnings", cwd=HERE)
    # --emit-header is a standalone build option. Keep the actual grain
    # package boundary so the consumer cannot access package-only functions.
    source = ("bindings/native/src/lib.agni", "--source-plan", "bindings/native/plan.toml")
    run("check", *source, "--lint", "--deny-warnings")
    OUT.mkdir(exist_ok=True)
    header = OUT / "grain.h"
    run("build", *source, "--release", "--lib", "shared", "--emit-header", header,
        "-o", OUT / LIBRARY)
    if args.update_header:
        if sys.platform != "win32":
            parser.error("Regenerate the tracked header on the pinned Windows x64 host")
        HEADER.parent.mkdir(exist_ok=True)
        shutil.copyfile(header, HEADER)
    elif sys.platform == "win32" and header.read_bytes() != HEADER.read_bytes():
        raise SystemExit("Generated header differs from include/grain.h. Review the ABI change.")
    print(OUT / LIBRARY)
    print(header)


if __name__ == "__main__":
    main()
