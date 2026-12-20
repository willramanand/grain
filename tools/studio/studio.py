"""Grain Studio. Sample a recipe in Agni or serve the local visual editor."""

import argparse
from dataclasses import dataclass
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock

HERE = Path(__file__).resolve().parent
BIN = HERE.parents[1] / "examples/studio/.agni/build/release/grain_studio"
RUNNER = BIN.with_suffix(".exe") if sys.platform == "win32" else BIN
MAX_RECIPE = 32 + 256 * 56
BACKENDS = ("auto", "scalar", "portable4", "avx2", "avx512")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/studio.css": ("studio.css", "text/css"),
    "/studio.js": ("studio.js", "text/javascript"),
    "/graph.js": ("graph.js", "text/javascript"),
    "/surface.js": ("surface.js", "text/javascript"),
    "/volume.js": ("volume.js", "text/javascript"),
}
ERRORS = {
    1: "Invalid node parameter",
    2: "Unsupported backend",
    3: "Invalid sampling axis",
    4: "Coordinates exceed the field's input limit",
    5: "Output size overflow",
    6: "Incorrect buffer length",
    7: "Invalid graph connection",
    8: "Graph exceeds resource limits",
    9: "Invalid Grain recipe",
    10: "Unsupported recipe revision",
    11: "Incompatible dimensions",
    50: "Native file error",
    51: "Invalid preview request",
    52: "Tileable mode requires a 4D recipe",
    53: "Volumes require a 3D or 4D recipe without tiling",
}


class NodeError(ValueError):
    """Native validation found an invalid record in the serialized graph."""

    def __init__(self, message, number):
        self.number = number
        super().__init__(f"{message} (recipe node {number})")


@dataclass(frozen=True)
class View:
    side: int = 160
    seed: int = 1337
    step: float = 1.0
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    w: float = 0.0
    tileable: bool = False
    depth: int = 1
    backend: str = "auto"

    def packet(self):
        if type(self.side) is not int or not 1 <= self.side <= 1024:
            raise ValueError("Use 1 to 1024 samples per side")
        if type(self.seed) is not int or not -(2**31) <= self.seed < 2**31:
            raise ValueError("Seed must be a signed 32-bit integer")
        if type(self.depth) is not int or not 1 <= self.depth <= 1024 or self.side**2 * self.depth > 1024**2:
            raise ValueError("Use 1 to 1024 slices and at most 1,048,576 total samples")
        if self.backend not in BACKENDS:
            raise ValueError("Unknown backend. Choose " + ", ".join(BACKENDS))
        values = (self.step, self.x, self.y, self.z, self.w)
        for n in values:
            if type(n) not in (int, float) or not math.isfinite(n) or abs(n) > 3.4028234663852886e38:
                raise ValueError("Use finite binary32 coordinates")
        if type(self.tileable) is not bool:
            raise ValueError("Expected a boolean tileable flag")
        if self.tileable and any(values[1:]):
            raise ValueError("Tileable mode uses a full period without offsets")
        data = struct.pack("<Ii5f3I", self.side, self.seed, *values, self.tileable,
                           self.depth, BACKENDS.index(self.backend))
        if struct.unpack_from("<f", data, 8)[0] <= 0:
            raise ValueError("Step must be positive in binary32")
        return data


def sample(recipe: bytes, view: View = View()) -> tuple[dict, bytes]:
    """Return plan metadata and raw x-fastest little-endian binary32 samples."""
    if not 32 <= len(recipe) <= MAX_RECIPE:
        raise ValueError("Incorrect recipe length")
    packet = view.packet()
    if not RUNNER.is_file():
        raise FileNotFoundError("Build examples/studio in release mode first")
    with TemporaryDirectory(prefix="grain-studio-") as directory:
        root = Path(directory)
        (root / "source.grain").write_bytes(recipe)
        (root / "view.bin").write_bytes(packet)
        run = subprocess.run(
            [RUNNER], cwd=root, capture_output=True, text=True,
            timeout=30, stdin=subprocess.DEVNULL,
        )
        fields = run.stdout.strip().split()
        if run.returncode:
            message = ERRORS.get(run.returncode, f"Native sampler failed ({run.returncode})")
            if len(fields) == 2 and fields[0] == "NODE":
                raise NodeError(message, int(fields[1]))
            raise ValueError(message)
        if len(fields) != 13 or fields[0] != "PLAN":
            raise OSError("Unexpected native response")
        pixels = (root / "surface.f32").read_bytes()
        if len(pixels) != 4 * view.side**2 * view.depth:
            raise OSError("Truncated sample buffer")
    plan = {
        "revision": int(fields[1]),
        "dimensions": int(fields[2]),
        "backend": fields[3],
        "lanes": int(fields[4]),
        "evaluations": int(fields[5]),
        "live_slots": int(fields[6]),
        "scratch_bytes": int(fields[7]),
        "side": view.side,
        "tileable": view.tileable,
        "depth": view.depth,
        "fill_ns": int(fields[12]),
    }
    for key, bits in zip(("input_limit", "output_bound", "min", "max"), fields[8:]):
        plan[key] = struct.unpack("<f", struct.pack("<I", int(bits)))[0]
    return plan, pixels


class Editor(ThreadingHTTPServer):
    """Serial processing bounds native workers and orders successful previews."""

    def __init__(self, port):
        self.latest = (None, None)
        self.worker = Lock()
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = f"http://{self.host}"


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, *args):
        pass

    def send(self, status, body=b"", media="text/plain; charset=utf-8", headers=None):
        self.send_response(status)
        self.send_header("Content-Type", media)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        for key, val in (headers or {}).items():
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.send(403)
        path = self.path.partition("?")[0]
        if path == "/favicon.ico":
            return self.send(204)
        etag, recipe = self.server.latest
        if path == "/latest.grain" and recipe:
            if self.headers.get("If-None-Match") == etag:
                return self.send(304, headers={"ETag": etag})
            return self.send(200, recipe, "application/octet-stream", {"ETag": etag})
        if path not in ASSETS:
            return self.send(404)
        name, media = ASSETS[path]
        self.send(200, (HERE / name).read_bytes(), media)

    def do_POST(self):
        if (self.path not in ("/preview", "/validate") or self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != self.server.url
                or self.headers.get("Content-Type") != "application/octet-stream"):
            return self.send(403)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n < 32 or n > MAX_RECIPE:
                return self.send(413, b"Incorrect recipe length")
            config = json.loads(self.headers.get("X-View", "{}"))
            view = View(**config)
            recipe = self.rfile.read(n)
            if len(recipe) != n:
                raise ValueError("Incomplete request")
            with self.server.worker:
                plan, pixels = sample(recipe, view)
                metadata = json.dumps(plan, allow_nan=False)
                if self.path == "/preview":
                    self.server.latest = f'"{sha256(recipe).hexdigest()}"', recipe
        except NodeError as exc:
            return self.send(400, str(exc).encode(), headers={"X-Grain-Node": str(exc.number)})
        except (ValueError, OverflowError, TypeError, RecursionError) as exc:
            return self.send(400, str(exc).encode())
        except subprocess.TimeoutExpired:
            return self.send(408, b"Render took over 30 seconds. Reduce resolution or complexity.")
        except OSError:
            return self.send(500, b"Could not run the native sampler")
        self.send(200, pixels, "application/octet-stream", {"X-Plan": metadata})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    server = commands.add_parser("serve", help="Start the visual graph editor")
    server.add_argument("--port", type=int, default=0)
    render = commands.add_parser("render", help="Render an XY slice or XYZ volume and print JSON metadata")
    render.add_argument("recipe", type=Path)
    render.add_argument("output", type=Path, help="New .f32 file")
    for name, value in vars(View()).items():
        if name == "tileable":
            render.add_argument("--tileable", action="store_true", help="Use a 4D field on a torus")
        else:
            render.add_argument("--" + name, type=type(value), default=value)
    args = parser.parse_args()
    try:
        if not RUNNER.is_file():
            raise FileNotFoundError("Build examples/studio in release mode first")
        if args.mode == "serve":
            with Editor(args.port) as local:
                print(local.url, flush=True)
                local.serve_forever()
        else:
            view = View(**{key: getattr(args, key) for key in vars(View())})
            with args.recipe.open("rb") as source:
                plan, pixels = sample(source.read(MAX_RECIPE + 1), view)
            with args.output.open("xb") as target:
                target.write(pixels)
            print(json.dumps(plan, allow_nan=False))
    except KeyboardInterrupt:
        return
    except (ValueError, OSError, subprocess.TimeoutExpired, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
