"""Independent lattice enumeration checks for Grain's revision-two kernels."""

import argparse
import itertools
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
F = np.float32
U = np.uint32
PRIMES = np.array([0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D, 0x27D4EB2F], U)
SEEDS = (0, 1337, -1729, -2147483648, 2147483647)


def build(source, compiler, folder, release):
    """Use the exact production modules with a private packet reader as entry."""
    for name in ("agni.toml", "agni-lint.toml", "agni-fmt.toml"):
        shutil.copyfile(source / name, folder / name)
    (folder / "src").mkdir()
    for name in ("generators.agni", "kernel.agni"):
        shutil.copyfile(source / "src" / name, folder / "src" / name)
    manifest = folder / "agni.toml"
    manifest.write_text(manifest.read_text().replace("src/lib.agni", "src/main.agni"))
    shutil.copyfile(HERE / "probe.agni", folder / "src/main.agni")
    subprocess.run([compiler, "fetch", "--offline"], cwd=folder, check=True)
    subprocess.run([compiler, "fmt", "--check"], cwd=folder, check=True)
    subprocess.run([compiler, "lint", "--locked", "--offline", "--deny-warnings"],
                   cwd=folder, check=True)
    args = [compiler, "build", "--locked", "--offline"]
    if release:
        args.append("--release")
    subprocess.run(args, cwd=folder, check=True)
    return folder / ".agni/build" / ("release" if release else "dev") / "grain.exe"


def mix(code):
    h = (code ^ (code >> 16)) * U(0x7FEB352D)
    h = (h ^ (h >> 15)) * U(0x846CA68B)
    return h ^ (h >> 16)


def key_at(cell, seed):
    total = cell.astype(U) @ PRIMES[:cell.shape[-1]]
    return total + U(seed & 0xffffffff)


def hash_at(cell, seed):
    return mix(key_at(cell, seed))


def amplitude(h):
    return (h.view(np.int32) >> 8).astype(F) / F(8388608)


def gradients(h, dim):
    """Construct the complete gradient vector before taking a dot product."""
    if dim == 2:
        pair = np.array([[np.cos(np.pi / 8), np.sin(np.pi / 8)],
                         [np.sin(np.pi / 8), np.cos(np.pi / 8)]], F)
        unsigned = pair[(h >> 2) & 1]
    else:
        missing = np.where(h < 0x55555555, 2, np.where(h < 0xAAAAAAAA, 1, 0))
        if dim == 4:
            missing = h >> 30
        unsigned = (np.arange(dim) != missing[..., None]).astype(F)
    sign_id = np.maximum(0, np.cumsum(unsigned != 0, axis=-1) - 1)
    return np.where((h[..., None] >> sign_id) & 1, -unsigned, unsigned)


def interpolation(points, seed):
    """Sum corner contributions in double precision in Cartesian product order."""
    dim = points.shape[-1]
    base = np.floor(points)
    u = (points - base).astype(np.float64)
    fade = 6 * u**5 - 15 * u**4 + 10 * u**3
    value = np.zeros(len(points))
    perlin = np.zeros(len(points))
    for corner in itertools.product((0, 1), repeat=dim):
        h = hash_at(base + corner, seed)
        weight = np.prod(np.where(corner, fade, 1 - fade), axis=1)
        value += amplitude(h) * weight
        perlin += np.sum(gradients(h, dim) * (u - corner), axis=1) * weight
    return value, perlin * 0.85


def points_for(dim, seed):
    rng = np.random.default_rng((seed & 0xffffffff) + dim)
    points = rng.uniform(-50, 50, (96, dim)).astype(F)
    edges = [np.full(dim, v, F) for v in (0, -0., 1., -1., 0.5, -0.5,
                                          4194304., -4194304., 4194303.75)]
    for x in (-1., 0., 0.5, 1.):
        for direction in (-np.inf, np.inf):
            for axis in range(dim):
                p = np.full(dim, x, F)
                p[axis] = np.nextafter(F(x), F(direction))
                edges.append(p)
    if dim == 3:
        edges.extend(rank_boundary())
    if dim == 4:
        # Sites at +e_i - e_j in the lifted five-dimensional lattice
        # are inside radius^2 = 0.8 here. Testing masks alone misses them.
        for i, j in itertools.permutations(range(5), 2):
            lifted = np.zeros(5)
            lifted[i], lifted[j] = 0.397, -0.397
            skewed = lifted[:4] - lifted[4]
            edges.append((skewed - skewed.sum() * ((1 - 1 / np.sqrt(5)) / 4)).astype(F))
    return np.concatenate([np.asarray(edges, F), points])


def rank_boundary():
    return np.array([[x, 0xbe2cacad, 0xbf2babac]
                     for x in (0xbe2cacad, 0xbe2cacae)], U).view(F)


def check(name, observed, expected, points, seed, tolerance=0.):
    delta = np.abs(observed.astype(np.float64) - expected)
    bad = ~(delta <= tolerance)
    if bad.any():
        i = np.flatnonzero(bad)[0]
        raise ValueError(f"{name} dim={points.shape[-1]} seed={seed} at {points[i]} "
                         f"got {observed[i]} expected {expected[i]} delta={delta[i]}")


def probe(exe, points, seed, jitter):
    dim = points.shape[-1]
    data = bytearray(struct.pack("<I", len(points)))
    for p, j in zip(points, jitter):
        data.extend(struct.pack("<Iif4f", dim, seed, j, *p, *([0.] * (4 - dim))))
    raw = subprocess.run([exe], input=data, stdout=subprocess.PIPE, check=True)
    values = np.frombuffer(raw.stdout, dtype="<f4").reshape(len(points), 287)
    if not np.isfinite(values).all():
        raise ValueError("nonfinite probe result")
    if (values[:, :8].view(U) == 0x80000000).any():
        raise ValueError("negative zero in scalar generator output")
    return values


def basic(points, seed, data):
    value, perlin = interpolation(points, seed)
    check("value", data[:, 0], value, points, seed, 1.0e-5)
    h = np.full(len(points), seed & 0xffffffff, U)
    for axis, column in enumerate(points.T):
        h = mix(h + (column + F(0.)).view(U) * PRIMES[axis])
    check("white", data[:, 1], amplitude(h), points, seed)
    parity = np.floor(points).astype(np.int64).sum(axis=1) % 2
    check("checkerboard", data[:, 2], 2 * parity - 1, points, seed)
    check("sine", data[:, 3], np.prod(np.sin(points.astype(float)), axis=1),
          points, seed, 5.0e-7)
    if points.shape[-1] == 4:
        check("perlin4", data[:, 6], perlin, points, seed, 1.0e-5)


def directions(hash_words, dim):
    shifts = np.arange(dim, dtype=U) * 8
    components = (hash_words[..., None] >> shifts) & 255
    v = components.astype(float) * 2 - 255
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def grid_vectors(points, seed, data):
    dim = points.shape[-1]
    base = np.floor(points)
    t = (points - base).astype(float)
    weights = 3 * t**2 - 2 * t**3
    result = np.zeros_like(t)
    for corner in itertools.product((0, 1), repeat=dim):
        weight = np.prod(np.where(corner, weights, 1 - weights), axis=1)
        result += weight[:, None] * directions(hash_at(base + corner, seed), dim)
    for axis in range(dim):
        check(f"gradient vector axis={axis}", data[:, 43 + axis], result[:, axis],
              points, seed, 1.e-6)


def simplex(points, seed, data):
    """Enumerate a containing box. No nearest vertex or subset search is used."""
    dim = points.shape[-1]
    skew = F((np.sqrt(dim + 1) - 1) / dim)
    projected = points + (np.add.accumulate(points, axis=1)[:, -1:] * skew)
    base = np.floor(projected)
    u = projected - base
    inverse = 0.5 if dim == 3 else (1 - 1 / np.sqrt(dim + 1)) / dim
    offsets = np.array(list(itertools.product(range(-1, 3), repeat=dim)))
    delta = u[:, None] - offsets
    d = delta - inverse * delta.sum(axis=-1, keepdims=True)
    squared = np.sum(d**2, axis=-1)
    h = hash_at(base[:, None] + offsets, seed)
    dot = np.sum(gradients(h, dim) * d, axis=-1)

    def full_sum(support, gain):
        return np.sum(np.maximum(support - squared, 0)**4 * dot, axis=1) * gain

    continuous = full_sum(0.5, {2: 100, 3: 76, 4: 62}[dim])
    smooth = full_sum(dim / (dim + 1), {2: 18, 3: 8, 4: 5}[dim])
    check("continuous", data[:, 4], continuous, points, seed, 4.0e-6)
    check("super_simplex", data[:, 5], smooth, points, seed, 4.0e-6)
    order = np.argsort(-u, axis=1, kind="stable")
    ranked = np.take_along_axis(offsets[None], order[:, None], axis=2)
    prefix = (ranked[:, :, 0] <= 1) & (ranked[:, :, -1] >= 0)
    prefix &= (np.diff(ranked, axis=-1) <= 0).all(axis=2)
    if dim == 4:
        # The classic five-corner variant intentionally has larger support
        # than the tetrahedron faces, so only include the ranked prefix sets.
        expected = np.sum(np.maximum(0.6 - squared, 0)**4 * dot * prefix, axis=1) * 25
        check("simplex4", data[:, 7], expected, points, seed, 4.0e-6)


    # Construct full matrices independently, including every row and
    # column. Orthogonal products preserve length, outer products have
    # unit left and right vectors and rank one.
    words = key_at(base[:, None] + offsets, seed)
    normal = directions(mix(words ^ U(0xA24BAED5)), dim)
    signs = np.where((h[..., None] >> np.arange(dim, dtype=U)) & 1, -1., 1.)
    reflect = np.eye(dim) - 2 * normal[..., :, None] * normal[..., None, :]
    orthogonal = signs[..., :, None] * reflect
    gradient = gradients(h, dim)
    gradient /= np.linalg.norm(gradient, axis=-1, keepdims=True)
    outer = normal[..., :, None] * gradient[..., None, :]
    support = 0.5 if dim == 2 else 0.6
    classic = prefix * np.maximum(support - squared, 0)**4 * {2: 99, 3: 32, 4: 25}[dim]
    smooth = np.maximum(dim / (dim + 1) - squared, 0)**4 * {2: 18, 3: 8, 4: 5}[dim]
    for kind, (weight, matrix) in enumerate(itertools.product((classic, smooth),
                                                               (orthogonal, outer)), 1):
        values = np.einsum("ij,ijab,ijb->ia", weight, matrix, d)
        for axis in range(dim):
            check(f"warp kind={kind} axis={axis}", data[:, 43 + kind * 4 + axis],
                  values[:, axis], points, seed, 5.e-6)
    for kind in range(5):
        if data[:, 43 + kind * 4 + dim:47 + kind * 4].any():
            raise ValueError("inactive warp component is nonzero")


def cellular(points, seed, jitter, data, radius=3):
    """Enumerate three complete rings for all metrics, including every tie."""
    dim = points.shape[-1]
    offsets = np.array(list(itertools.product(range(-radius, radius + 1), repeat=dim)), F)[:, ::-1]
    base = np.floor(points)
    centers = base[:, None] + offsets
    key = key_at(centers, seed)
    h = mix(key)
    components = (h[..., None] >> np.arange(dim, dtype=U) * 8) & 255
    direction = components.astype(F) * 2 - 255
    scale = (jitter[:, None] * F(0.35)) / np.linalg.norm(direction, axis=2)
    shift = direction * scale[..., None]
    local = points - base - F(0.5)
    delta = np.abs((local[:, None] - offsets) - shift)
    squares = delta * delta
    # Check the original first/second contract without size jitter.
    for metric in range(5):
        partial = (squares, squares, delta, delta + squares, delta)[metric]
        reduce = np.maximum if metric == 4 else np.add
        costs = reduce.accumulate(partial, axis=-1)[:, :, -1]
        first = np.argmin(costs, axis=1)
        minima = np.partition(costs, 1, axis=1)[:, :2]
        if metric == 0:
            minima = np.sqrt(minima)
        winners = (np.arange(len(points)), first)
        nearest = centers[winners] + (F(0.5) + shift[winners])
        values = amplitude(mix(key[winners] ^ U(0xd1b54a35)))
        expected = np.column_stack((minima, values, nearest))
        for col, vector in enumerate(expected.T):
            check(f"cellular metric={metric} column={col}", data[:, 8 + metric * 7 + col],
                  vector, points, seed)


    # Check four ranks, including reversed pairs and size variation.
    # Outside the enumerated box a component is at least radius + .15.
    # Repeat with a wider box if a fourth candidate can still change.
    size = F(1) + jitter[:, None] * ((h >> 8).astype(F) / F(16777216))
    for variant in range(8):
        if variant < 5:
            partial = (squares, squares, delta, delta + squares, delta)[variant]
            reduce = np.maximum if variant == 4 else np.add
            costs = reduce.accumulate(partial, axis=-1)[:, :, -1] * size
        else:
            power = (1., 1.5, 16.)[variant - 5]
            if power == 1.:
                costs = np.add.accumulate(delta, axis=-1)[:, :, -1] * size
            else:
                # Preserve binary32 ties for hashes and sites. Check distances
                # against the direct binary64 norm independently below.
                scale = np.max(delta, axis=2)
                unit = delta / np.where(scale == 0, F(1), scale)[..., None]
                partial = np.power(unit.astype(float), power).astype(F)
                total = np.add.accumulate(partial, axis=-1)[:, :, -1]
                root = np.power(total.astype(float), float(F(1 / power))).astype(F)
                costs = scale * root * size
        order = np.argsort(costs, axis=1, kind="stable")[:, :4]
        ordered = np.take_along_axis(costs, order, axis=1)
        if variant == 0:
            ordered = np.sqrt(ordered)
        elif variant >= 5:
            reference = np.linalg.norm(delta.astype(float), ord=power, axis=2) * size
            ordered = np.partition(reference, (0, 1, 2, 3), axis=1)[:, :4]
        lower = radius + .14
        if variant == 1:
            lower = lower**2
        elif variant == 3:
            lower += lower**2
        expand = ordered[:, 3] >= lower
        if expand.any():
            if radius >= 6:
                raise ValueError("insufficient exhaustive reference radius")
            cellular(points[expand], seed, jitter[expand], data[expand], 6)
        for rank in range(4):
            winners = (np.arange(len(points)), order[:, rank])
            nearest = centers[winners] + (F(0.5) + shift[winners])
            values = amplitude(mix(key[winners] ^ U(0xd1b54a35)))
            expected = np.column_stack((ordered[:, rank], ordered[:, 3 - rank],
                                        values, nearest))
            for col, vec in enumerate(expected.T):
                name = f"weighted metric={variant} rank={rank} column={col}"
                observed = data[:, 63 + (4 * variant + rank) * 7 + col]
                tolerance = 3.e-6 if variant >= 5 and col < 2 else 0.
                check(name, observed[~expand], vec[~expand], points[~expand], seed,
                      tolerance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true")
    parser.add_argument("--agni", type=Path, default=ROOT / ".work/pin/bin/agni.exe")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        exe = build(ROOT, args.agni.resolve(), Path(work), args.release)
        pair = probe(exe, rank_boundary(), 0, [1., 1.])[:, 4]
        jump = abs(float(pair[1]) - float(pair[0]))
        if jump > 1.e-6:
            raise ValueError(f"continuous 3D jump at frozen rank boundary: {jump}")
        print(f"continuous 3D rank pair absolute delta {jump:.9g}")
        for dim in (2, 3, 4):
            total = 0
            for seed in SEEDS:
                points = points_for(dim, seed)
                for jitter in (0., 0.375, 1.):
                    radii = np.full(len(points), jitter, F)
                    data = probe(exe, points, seed, radii)
                    if jitter == 0.:
                        basic(points, seed, data)
                        simplex(points, seed, data)
                        grid_vectors(points, seed, data)
                    cellular(points, seed, radii, data)
                total += len(points)
            print(f"{dim}D passed, {total} point/seed pairs, {total * 15} basic cellular "
                  f"searches and {total * 96} ranked queries")


if __name__ == "__main__":
    main()
