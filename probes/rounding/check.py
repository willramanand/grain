"""Run a binary32 differential test of Grain's AVX2 interval filters."""
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def prepare(folder):
    source = folder / "src"
    source.mkdir()
    manifest = (ROOT / "agni.toml").read_text(encoding="utf8")
    (folder / "agni.toml").write_bytes(manifest.replace("src/lib.agni", "src/main.agni").encode())
    shutil.copyfile(ROOT / "agni-lint.toml", folder / "agni-lint.toml")
    for name in ("generators.agni", "kernel.agni"):
        shutil.copyfile(ROOT / "src" / name, source / name)
    shutil.copyfile(HERE / "main.agni", source / "main.agni")

    # Expose only the private helper in this disposable package. All function
    # bodies, including the scalar norm and the target guards, are unchanged.
    module = (ROOT / "src/rounded.agni").read_text(encoding="utf8")
    marker = '@codegen::inline\n@codegen::target_feature("avx2")\nfn power('
    if module.count(marker) != 1:
        raise ValueError("Expected a single AVX2 power helper")
    exposed = '/// Evaluate the power filter for differential testing.\n' + marker.replace(
        "fn power(", "pub(pkg) fn power(")
    (source / "rounded.agni").write_bytes(module.replace(marker, exposed).encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agni", type=Path, default=ROOT / ".work/pin/bin/agni.exe")
    agni = parser.parse_args().agni.resolve()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        prepare(folder)

        def run(*args):
            subprocess.run([agni, *args], check=True, cwd=folder)

        run("fetch", "--offline")
        run("fmt", "--check")
        run("lint", "--offline", "--locked", "--deny-warnings")
        for mode, flags in (("dev", []), ("release", ["--release"])):
            run("build", "--offline", "--locked", *flags)
            binary = "grain.exe" if os.name == "nt" else "grain"
            result = subprocess.run([folder / ".agni/build" / mode / binary], cwd=folder)
            if result.returncode == 99:
                raise SystemExit("The differential test requires AVX2")
            result.check_returncode()
            print(f"{mode} matched 25,165,832 sines, 25,165,824 powers and 8,388,608 norms")


if __name__ == "__main__":
    main()
