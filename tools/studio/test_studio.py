"""Run after building examples/studio with the pinned Agni release."""

from http.client import HTTPConnection
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from studio import Editor, HERE, NodeError, View, sample

FIXTURE = HERE.parents[1] / "fixtures/replay"
RECIPE = (FIXTURE / "tile.grain").read_bytes()
# A single revision 2 Perlin operation in 4D.
FOUR = (struct.pack("<4s7I", b"GRAN", 2, 2, 2, 4, 0, 1, 1) +
        struct.pack("<3I4fi2f4I", 1, 0, 0, 16, 0, 0, 0, 1, .5, 2, 1, 0, 0, 0))


class StudioTests(unittest.TestCase):
    def test_replay(self):
        # Equivalent binary-exact offsets for the top-left 32 by 32 samples.
        view = View(side=32, seed=1337, x=-127.25, y=-63.5)
        plan, data = sample(RECIPE, view)
        self.assertEqual(plan["dimensions"], 2)
        self.assertEqual(plan["revision"], 1)
        self.assertEqual(len(data), 32 * 32 * 4)
        floats = struct.unpack("<1024f", data)
        self.assertEqual(plan["min"], min(floats))
        self.assertEqual(plan["max"], max(floats))
        image = (FIXTURE / "tile.pgm").read_bytes().split(b"\n", 3)[3]
        for j in range(32):
            for i in range(32):
                n = floats[j * 32 + i]
                f32 = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
                gray = max(0, min(255, int(f32(f32(n + 1) * 127.5))))
                self.assertEqual(gray, image[j * 257 + i])

    def test_four_dimensions(self):
        plan, frame = sample(FOUR, View(side=8))
        self.assertEqual(plan["dimensions"], 4)
        self.assertNotEqual(frame, sample(FOUR, View(side=8, w=5.5))[1])

    def test_volume_and_backends(self):
        # Four independent gradient weights make axis swaps observable.
        recipe = FOUR[:32] + struct.pack("<3I4fi2f4I", 22, 0, 0, 1, 2, 4, 8, 1, .5, 2, 1, 0, 0, 0)
        for backend in ("auto", "scalar", "portable4"):
            view = View(side=5, depth=3, backend=backend, x=1, y=2, z=3, w=4, step=.25)
            plan, frame = sample(recipe, view)
            if backend != "auto":
                self.assertEqual(plan["backend"], backend)
            self.assertGreaterEqual(plan["fill_ns"], 0)
            self.assertEqual(plan["depth"], 3)
            expected = [49 + i*.25 + j*.5 + k
                        for k in range(3) for j in range(5) for i in range(5)]
            self.assertEqual(frame, struct.pack("<75f", *expected))
            self.assertEqual((plan["min"], plan["max"]), (min(expected), max(expected)))
        with self.assertRaisesRegex(ValueError, "3D"):
            sample(RECIPE, View(side=8, depth=3))
        with self.assertRaisesRegex(ValueError, "3D"):
            sample(FOUR, View(side=8, depth=3, tileable=True))

    def test_optional_backends(self):
        expected = sample(FOUR, View(side=17, backend="scalar"))[1]
        for backend, width in (("avx2", 8), ("avx512", 16)):
            try:
                plan, pixels = sample(FOUR, View(side=17, backend=backend))
            except ValueError as error:
                self.assertEqual(str(error), "Unsupported backend")
            else:
                self.assertEqual((plan["backend"], plan["lanes"]), (backend, width))
                self.assertEqual(pixels, expected)

    def test_tileable(self):
        # Doubling sample density with the same period preserves shared points.
        plan, coarse = sample(FOUR, View(side=8, tileable=True))
        self.assertTrue(plan["tileable"])
        dense = sample(FOUR, View(side=16, step=.5, tileable=True))[1]
        self.assertNotEqual(coarse, sample(FOUR, View(side=8))[1])
        for j in range(8):
            for i in range(8):
                offset = 4 * (j * 8 + i)
                other = 4 * (j * 32 + i * 2)
                self.assertEqual(coarse[offset:offset+4], dense[other:other+4])
        with self.assertRaisesRegex(ValueError, "4D"):
            sample(RECIPE, View(tileable=True))
        with self.assertRaisesRegex(ValueError, "offsets"):
            sample(FOUR, View(tileable=True, z=1))

    def test_node_error(self):
        bad_size = FOUR[:44] + struct.pack("<f", 0) + FOUR[48:]
        with self.assertRaises(NodeError) as caught:
            sample(bad_size)
        self.assertEqual(caught.exception.number, 1)

    def test_refusals(self):
        for view in (View(side=0), View(side=1025), View(seed=2**31),
                     View(depth=0), View(depth=1025), View(depth=2, side=1024),
                     View(backend="invalid"),
                     View(x=float("nan")), View(step=-1), View(step=1e-60)):
            with self.assertRaises(ValueError):
                sample(RECIPE, view)
        with self.assertRaises(ValueError):
            sample(RECIPE[:-1])
        with self.assertRaises(ValueError):
            sample(RECIPE + b"\0" * 16384)

    def test_cli(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "image.f32"
            cmd = [sys.executable, HERE / "studio.py", "render", FIXTURE / "tile.grain",
                   out, "--side", "8", "--seed", "-1729"]
            subprocess.run(cmd, capture_output=True, check=True)
            expected = sample(RECIPE, View(side=8, seed=-1729))[1]
            self.assertEqual(out.read_bytes(), expected)
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(out.read_bytes(), expected)

    def test_live(self):
        with Editor(0) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def request(path, body=None, **kwargs):
                conn = HTTPConnection(server.host, timeout=10)
                try:
                    conn.request("POST" if body else "GET", path, body, kwargs)
                    res = conn.getresponse()
                    return res.status, res.headers, res.read()
                finally:
                    conn.close()

            try:
                self.assertEqual(request("/")[0], 200)
                self.assertEqual(request("/latest.grain")[0], 404)
                self.assertEqual(request("/preview", RECIPE)[0], 403)
                headers = {"Content-Type": "application/octet-stream", "Origin": server.url,
                           "X-View": '{"side":8}'}
                self.assertEqual(request("/validate", RECIPE, **headers)[0], 200)
                self.assertEqual(request("/latest.grain")[0], 404)
                code, info, raw = request("/preview", RECIPE, **headers)
                self.assertEqual(code, 200)
                self.assertIn("X-Plan", info)
                self.assertEqual(raw, sample(RECIPE, View(side=8))[1])
                self.assertEqual(request("/preview", RECIPE[:-1], **headers)[0], 400)
                code, info, raw = request("/latest.grain")
                self.assertEqual((code, raw), (200, RECIPE))
                headers["X-View"] = '{"side":16}'
                self.assertEqual(request("/preview", RECIPE, **headers)[0], 200)
                self.assertEqual(request("/latest.grain", **{"If-None-Match": info["ETag"]})[0], 304)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
