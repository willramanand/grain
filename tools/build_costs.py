"""Measure a clean public consumer. Only temporary source copies are edited."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
AGNI = WORK / "pin/bin/agni.exe"


def run(folder, *args):
    start = time.perf_counter_ns()
    p = subprocess.run([AGNI, *args], cwd=folder, capture_output=True, text=True)
    elapsed = round((time.perf_counter_ns() - start) / 1e6, 2)
    if p.returncode or "warning W" in p.stderr or "advisory " in p.stderr:
        raise RuntimeError(f"{args} exit {p.returncode}\n{p.stdout}\n{p.stderr}")
    return elapsed


def measure(n):
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        folder = Path(tmp)
        library = folder / "grain"
        shutil.copytree(ROOT / "src", library / "src")
        for name in ("agni.toml", "agni.lock", "agni-lint.toml", "agni-fmt.toml"):
            shutil.copyfile(ROOT / name, library / name)
        consumer = library / "examples/basic"
        shutil.copytree(ROOT / "examples/basic", consumer, ignore=shutil.ignore_patterns(".agni"))
        main = consumer / "src/main.agni"
        text = main.read_text()
        line = "let hills = Noise::perlin(64.0);"
        body = text[text.index("fn tile"):text.index("fn main")]
        assert line in body
        header = text[:text.index("fn tile")]
        functions = [body.replace("fn tile", f"fn tile{i}").replace(
            line, f"let hills = Noise::perlin({64 + i}.0);") for i in range(n)]
        calls = "".join(f"    try tile{i}();\n" for i in range(n))
        main.write_text(header + "".join(functions) + "fn tile() fails grain::Error {\n"
                        + calls + "    return ok();\n}\n\n" + text[text.index("fn main"):])
        run(consumer, "fmt", "src")
        result = {"recipes": n, "cold_check_ms": run(consumer, "check", "--offline", "--locked")}
        run(consumer, "lint", "--test", "--deny-warnings", "--offline", "--locked")
        run(consumer, "run", "--offline", "--locked")
        build = ("build", "--release", "--offline", "--locked")
        result["release_ms"] = run(consumer, *build)
        result["warm_ms"] = run(consumer, *build)
        exe = consumer / ".agni/build/release/basic.exe"
        result["executable_bytes"] = exe.stat().st_size
        subprocess.run([exe], cwd=consumer, check=True)
        kernel = library / "src/kernel.agni"
        before = kernel.read_text()
        after = before.replace("a + t * (b - a)", "a + (b - a) * t", 1)
        assert after != before
        kernel.write_text(after)
        result["private_edit_ms"] = run(consumer, *build)
        lib = library / "src/lib.agni"
        before = lib.read_text()
        after = before.replace("pub fn Noise::perlin(feature_size: f32): Noise",
                               "pub fn Noise::perlin(feature_size: f32, detail: f32): Noise")
        after = after.replace("recipe::perlin(feature_size)", "recipe::perlin(feature_size + detail)")
        assert after != before
        lib.write_text(after)
        main.write_text(re.sub(r"(Noise::perlin\(\d+\.0)\);", r"\1, 0.0);", main.read_text()))
        run(consumer, "fmt", "src")
        result["signature_and_callers_ms"] = run(consumer, *build)
        subprocess.run([exe], cwd=consumer, check=True)
        return result


if __name__ == "__main__":
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in sorted((ROOT / "src").glob("*.agni"))}
    print(json.dumps({"source": hashes, "samples": [measure(n) for n in (1, 10, 100)]}, indent=2))
