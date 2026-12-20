"""Independent C header/linker, ctypes and Studio comparisons."""

import ctypes as c
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NATIVE = HERE.parent / "native"
BUILD = NATIVE / ".agni"
WINDOWS = os.name == "nt"
LIBRARY = BUILD / ("grain.dll" if WINDOWS else "libgrain.dylib" if sys.platform == "darwin" else "libgrain.so")
LINK = BUILD / "grain.lib" if WINDOWS else LIBRARY
STUDIO = ROOT / "tools" / "studio" / "studio.py"
FIXTURE = (ROOT / "fixtures" / "replay" / "tile.grain").read_bytes()
BACKENDS = ("auto", "scalar", "portable4", "avx2", "avx512")
FloatPtr = c.POINTER(c.c_float)


class Axis(c.Structure):
    _fields_ = [("origin", c.c_int64), ("count", c.c_size_t),
                ("step", c.c_float), ("offset", c.c_float)]


class Slice(c.Structure):
    _fields_ = [("data", FloatPtr), ("length", c.c_size_t)]


class Span(c.Structure):
    _fields_ = [("min", c.c_float), ("max", c.c_float)]


class Info(c.Structure):
    _fields_ = [
        ("revision", c.c_uint32), ("dimensions", c.c_uint32),
        ("profile", c.c_uint32), ("backend", c.c_uint32),
        ("lanes", c.c_size_t), ("evaluations", c.c_size_t),
        ("live_slots", c.c_size_t), ("scratch_bytes", c.c_size_t),
        ("input_limit", c.c_float), ("output_bound", c.c_float),
    ]


def load_library():
    dll = c.CDLL(str(LIBRARY))
    u32, i32, size, pointer = c.c_uint32, c.c_int32, c.c_size_t, c.c_void_p
    tail = [i32, FloatPtr, size, c.POINTER(Span)]

    def bind(name, result, *args):
        function = getattr(dll, "grain_" + name)
        function.argtypes = list(args)
        function.restype = result

    bind("abi_version", u32)
    bind("prepare", pointer, c.POINTER(c.c_uint8), size, u32, c.POINTER(i32))
    bind("destroy", None, pointer)
    bind("describe", i32, pointer, c.POINTER(Info))
    bind("grid", i32, pointer, c.POINTER(Axis), size, *tail)
    bind("positions", i32, pointer, c.POINTER(Slice), size, *tail)
    bind("tileable", i32, pointer, size, size, c.c_float, c.c_float, *tail)
    return dll


def recipe(dim, *, gradient=False):
    header = struct.pack("<4s7I", b"GRAN", 2, 2, 2, dim, int(not gradient), 1, 1)
    # A closed-form linear field for layout checks, or seeded Value noise.
    op, args = (22, [1, 2, 4, 8]) if gradient else (13, [7.25, 0, 0, 0])
    record = struct.pack("<3I4fi2f4I", op, 0, 0, *args, 1, .5, 2, 1, 0, 0, 0)
    return header + record


def studio(data, **options):
    with TemporaryDirectory(prefix="grain-abi-studio-") as temp:
        source, raster = Path(temp) / "input.grain", Path(temp) / "output.f32"
        source.write_bytes(data)
        command = [sys.executable, STUDIO, "render", source, raster]
        for key, value in options.items():
            command.append("--" + key)
            if value is not True:
                command.append(str(value))
        proc = subprocess.run(command, stdout=subprocess.PIPE, text=True, check=True, timeout=45)
        return json.loads(proc.stdout), raster.read_bytes()


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = load_library()

    def prepare(self, data, backend=0):
        encoded = (c.c_uint8 * len(data)).from_buffer_copy(data)
        status = c.c_int32(-1)
        field = self.lib.grain_prepare(encoded, len(data), backend, c.byref(status))
        self.assertEqual(status.value, 0)
        self.assertTrue(field)
        self.addCleanup(self.lib.grain_destroy, field)
        c.memset(encoded, 0, len(data))
        return field

    def test_header_and_linker(self):
        self.assertEqual(self.lib.grain_abi_version(), 1)
        generated = BUILD / "grain.h"
        header = generated
        if WINDOWS:
            header = NATIVE / "include" / "grain.h"
            self.assertEqual(generated.read_bytes(), header.read_bytes())
        # MSBuild requires its intermediates to live outside the OS temp tree.
        with TemporaryDirectory(prefix="grain-c11-", dir=BUILD) as temp:
            binary = Path(temp) / ("consumer.exe" if WINDOWS else "consumer")
            data = Path(temp) / "gradient.grain"
            data.write_bytes(recipe(4, gradient=True))
            subprocess.run(["cmake", "-S", HERE, "-B", temp,
                            f"-DGRAIN_INCLUDE:PATH={header.parent}", f"-DGRAIN_LIBRARY:FILEPATH={LINK}"],
                           cwd=temp, check=True, timeout=90)
            subprocess.run(["cmake", "--build", temp, "--config", "Release"],
                           cwd=temp, check=True, timeout=90)
            env = dict(os.environ, PATH=str(BUILD) + os.pathsep + os.environ["PATH"])
            subprocess.run([binary, data], cwd=temp, env=env, check=True, timeout=30)

    def test_studio_grid_and_positions(self):
        for data in (FIXTURE, recipe(2), recipe(3), recipe(4)):
            dims = data[16]
            for backend in (0, 1, 2):
                with self.subTest(revision=data[4], dims=dims, backend=backend):
                    side, depth = 9, (3 if dims >= 3 else 1)
                    length, seed = side * side * depth, -1729
                    offsets = [-1.25, .5, -7.75, 11.125]
                    plan, expected = studio(data, side=side, depth=depth, seed=seed, step=.25,
                                            x=offsets[0], y=offsets[1], z=offsets[2], w=offsets[3],
                                            backend=BACKENDS[backend])
                    field = self.prepare(data, backend)
                    info = Info()
                    self.assertEqual(self.lib.grain_describe(field, c.byref(info)), 0)
                    self.assertEqual(info.profile, data[20])
                    self.assertEqual(BACKENDS[info.backend], plan["backend"])
                    for key in ("revision", "dimensions", "lanes", "evaluations", "live_slots",
                                "scratch_bytes", "input_limit", "output_bound"):
                        self.assertEqual(getattr(info, key), plan[key], key)
                    counts = [side, side, depth, 1]
                    grid = (Axis * dims)()
                    sparse = (Slice * dims)()
                    stride = 1
                    for axis in range(dims):
                        grid[axis] = Axis(-3, counts[axis], .25, offsets[axis] + .75)
                        coords = (c.c_float * length)(*(
                            offsets[axis] + .25 * ((i // stride) % counts[axis]) for i in range(length)))
                        sparse[axis] = Slice(coords, length)
                        stride *= counts[axis]
                    for fn, axes in [(self.lib.grain_grid, grid), (self.lib.grain_positions, sparse)]:
                        storage = (c.c_float * (length + 2))(*([91] * (length + 2)))
                        out = c.cast(c.byref(storage, 4), FloatPtr)
                        span = Span(91, 91)
                        self.assertEqual(fn(field, axes, dims, seed, out, length, c.byref(span)), 0)
                        self.assertEqual((storage[0], storage[-1]), (91, 91))
                        self.assertEqual(bytes(storage)[4:-4], expected)
                        self.assertEqual((span.min, span.max), (plan["min"], plan["max"]))

    def test_tileable_and_seed_reuse(self):
        data = recipe(4)
        field = self.prepare(data)
        out = (c.c_float * 289)()
        original = None
        for seed in (-2**31, 2**31 - 1, -2**31):
            plan, expected = studio(data, side=17, seed=seed, tileable=True, step=.5)
            span = Span()
            self.assertEqual(self.lib.grain_tileable(
                field, 17, 17, .5, .5, seed, out, len(out), c.byref(span)), 0)
            self.assertEqual(bytes(out), expected)
            self.assertEqual((span.min, span.max), (plan["min"], plan["max"]))
            if original is None:
                original = bytes(out)
            else:
                self.assertEqual(bytes(out) == original, seed < 0)

    def test_forced_vector_backends(self):
        data = recipe(4)
        source = (c.c_uint8 * len(data)).from_buffer_copy(data)
        _, expected = studio(data, side=17, seed=-1729, backend="scalar")
        grid = (Axis * 4)(Axis(0, 17, 1, 0), Axis(0, 17, 1, 0),
                         Axis(0, 1, 1, 0), Axis(0, 1, 1, 0))
        for backend, lanes in ((3, 8), (4, 16)):
            status = c.c_int32(-1)
            field = self.lib.grain_prepare(source, len(data), backend, c.byref(status))
            if not field:
                self.assertEqual(status.value, 2)
                continue
            self.addCleanup(self.lib.grain_destroy, field)
            self.assertEqual(status.value, 0)
            info = Info()
            self.assertEqual(self.lib.grain_describe(field, c.byref(info)), 0)
            self.assertEqual((info.backend, info.lanes), (backend, lanes))
            out = (c.c_float * 289)()
            self.assertEqual(self.lib.grain_grid(field, grid, 4, -1729, out, len(out), None), 0)
            self.assertEqual(bytes(out), expected)

    def test_decode_and_backend_errors(self):
        data = recipe(3)
        for bad, backend, code in [
            (data[:31], 0, 9), (data[:-1], 0, 9), (data + bytes(14369), 0, 9),
            (data[:4] + b"\x05" + data[5:], 0, 10),
            (data[:44] + bytes(4) + data[48:], 0, 1), (data, 99, 2)
        ]:
            status = c.c_int32(-1)
            source = (c.c_uint8 * len(bad)).from_buffer_copy(bad)
            self.assertIsNone(self.lib.grain_prepare(source, len(bad), backend, c.byref(status)))
            self.assertEqual(status.value, code)
        status = c.c_int32(-1)
        self.assertIsNone(self.lib.grain_prepare(None, len(data), 0, c.byref(status)))
        self.assertEqual(status.value, 12)
        self.assertIsNone(self.lib.grain_prepare(None, len(data), 0, None))
        source = (c.c_uint8 * len(data)).from_buffer_copy(data)
        field = self.lib.grain_prepare(source, len(data), 0, None)
        self.assertTrue(field)
        self.lib.grain_destroy(field)
        self.lib.grain_destroy(None)

    def test_atomic_errors_and_empty_inputs(self):
        field = self.prepare(recipe(2))
        volume = self.prepare(recipe(4))
        span = Span(23, 41)
        out = (c.c_float * 2)(17, 37)
        grid = (Axis * 2)(Axis(0, 2, 1, 0), Axis(0, 1, 1, 0))
        pos = (Slice * 2)(Slice((c.c_float * 2)(1, 2), 2), Slice((c.c_float * 2)(3, 4), 2))
        self.assertEqual(self.lib.grain_describe(None, c.byref(Info())), 12)
        self.assertEqual(self.lib.grain_describe(field, None), 12)
        for fn, axes in [(self.lib.grain_grid, grid), (self.lib.grain_positions, pos)]:
            self.assertEqual(fn(None, axes, 2, 0, out, 2, c.byref(span)), 12)
            self.assertEqual(fn(field, None, 2, 0, out, 2, c.byref(span)), 12)
            self.assertEqual(fn(field, axes, 2, 0, None, 2, c.byref(span)), 12)
            self.assertEqual(fn(field, axes, 1, 0, out, 2, c.byref(span)), 11)
            self.assertEqual(fn(field, axes, 2, 0, out, 1, c.byref(span)), 6)
            self.assertEqual(fn(field, axes, 2, 0, None, c.c_size_t(-1), c.byref(span)), 5)
        for step in (0, -1, math.nan):
            grid[0].step = step
            self.assertEqual(self.lib.grain_grid(field, grid, 2, 0, out, 2, c.byref(span)), 3)
        pos[1].data[1] = math.inf
        self.assertEqual(self.lib.grain_positions(field, pos, 2, 0, out, 2, c.byref(span)), 4)
        pos[1] = Slice(out, 2)
        self.assertEqual(self.lib.grain_positions(field, pos, 2, 0, out, 2, c.byref(span)), 12)
        pos[1] = Slice(None, 2)
        self.assertEqual(self.lib.grain_positions(field, pos, 2, 0, out, 2, c.byref(span)), 12)
        tile = self.lib.grain_tileable
        self.assertEqual(tile(field, 1, 2, 1, 1, 0, out, 2, c.byref(span)), 11)
        self.assertEqual(tile(volume, 0, 2, 1, 1, 0, out, 2, c.byref(span)), 3)
        self.assertEqual(tile(volume, 2, 2, 1, 1, 0, out, 2, c.byref(span)), 6)
        self.assertEqual(tile(volume, 1, 2, 1, 1, 0, None, 2, c.byref(span)), 12)
        grid[0] = Axis(0, 0, 1, 0)
        empty = (Slice * 2)()
        self.assertEqual(self.lib.grain_grid(field, grid, 2, 0, None, 0, c.byref(span)), 0)
        self.assertEqual(self.lib.grain_positions(field, empty, 2, 0, None, 0, c.byref(span)), 0)
        self.assertEqual(list(out), [17, 37])
        self.assertEqual((span.min, span.max), (23, 41))


if __name__ == "__main__":
    unittest.main(verbosity=2)
