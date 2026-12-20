"""Independent binary32 oracle for Grain native revision 1.

All operations use numpy float32 arrays. The only unsigned wrapping is in
the lattice mixer and octave seed. Lists of corners follow x-fastest order.
"""

from itertools import product

import numpy as np

F = np.float32
U = np.uint32
PRIMES = (0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D)

# Eight unit directions at odd multiples of pi/8. The low three hash bits
# index this table directly. No sign-selection logic from Grain is used.
A, B = np.cos(np.pi / 8), np.sin(np.pi / 8)
CIRCLE = np.array([
    (A, B), (-A, B), (A, -B), (-A, -B),
    (B, A), (-B, A), (B, -A), (-B, -A),
], dtype=F)

# Four directions in each of the XY, XZ and YZ planes.
EDGES = np.array([
    (1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0),
    (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
    (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1),
], dtype=F)


def mix(corner, seed):
    h = np.full(corner.shape[1], seed & 0xFFFFFFFF, dtype=U)
    for axis, prime in zip(corner, PRIMES):
        h += axis.astype(U) * U(prime)
    for shift, multiplier in [(16, 0x7FEB352D), (15, 0x846CA68B)]:
        h = (h ^ (h >> shift)) * U(multiplier)
    return h ^ (h >> 16)


def dot(corner, delta, seed):
    h = mix(corner, seed)
    if len(corner) == 2:
        gradient = CIRCLE[h % len(CIRCLE)].T
    else:
        plane = np.searchsorted([0x55555555, 0xAAAAAAAA], h, side="right")
        gradient = EDGES[plane * 4 + h % 4].T
    return np.add.reduce(gradient * delta, axis=0)


def perlin(p, seed):
    dims = len(p)
    base = np.floor(p)
    fraction = p - base
    values = []
    for high in product((0, 1), repeat=dims):
        offset = np.array(high[::-1], dtype=F)[:, None]
        corner = base.astype(np.int32) + offset.astype(np.int32)
        values.append(dot(corner, fraction - offset, seed))
    layer = np.stack(values)
    for t in fraction:
        w = t * t * t * (t * (t * 6 - 15) + 10)
        even, odd = layer[::2], layer[1::2]
        layer = even + w * (odd - even)
    return layer[0] * F(np.sqrt(2) if dims == 2 else 0.965)


def simplex(p, seed):
    if len(p) == 2:
        skew = F((np.sqrt(3) - 1) / 2)
        unskew = F((3 - np.sqrt(3)) / 6)
        radius, gain = F(0.5), F(100)
    else:
        skew, unskew = F(1 / 3), F(0.5)
        radius, gain = F(0.6), F(32)

    tilted = p + p.sum(axis=0) * skew
    origin = np.floor(tilted)
    d = tilted - origin
    # Stable descending sort keeps X, then Y, then Z for tied coordinates.
    order = np.argsort(-d, axis=0, kind="stable")
    offset = np.zeros_like(d)
    value = np.zeros(p.shape[1], dtype=F)
    for i in range(1 + len(p)):
        if i:
            offset[order[i-1], np.arange(p.shape[1])] = F(1)
        vertex = origin.astype(np.int32) + offset.astype(np.int32)
        relative = d - offset
        delta = relative - relative.sum(axis=0) * unskew
        attenuation = radius
        for component in delta:
            attenuation = attenuation - component * component
        squared = np.square(np.maximum(attenuation, F(0)))
        value += squared * squared * dot(vertex, delta, seed)
    return value * gain


def fractal(coords, seed, scale, count, ridged, normalized):
    weight = F(1)
    divisor = F(0)
    value = np.zeros(coords.shape[1], dtype=F)
    for octave in range(count):
        n = perlin(coords * scale, seed + octave)
        if ridged:
            n = F(1) - F(2) * np.abs(n)
        value += n * weight
        divisor += weight
        scale *= F(2)
        weight *= F(0.5)
    return value / divisor if normalized else value


def evaluate(name, coordinates, seed, size):
    dims = int(name[-1])
    coords = coordinates[:dims]
    scale = F(1) / F(size)
    family = name[:-1]
    if family == "P":
        result = perlin(coords * scale, seed)
    elif family == "S":
        result = simplex(coords * scale, seed)
    elif family in ("F", "R", "rawF", "rawR"):
        ridged = family.endswith("R")
        count = 5 if ridged else (6 if dims == 2 else 4)
        result = fractal(coords, seed, scale, count, ridged, not family.startswith("raw"))
    elif family in ("B", "rawB"):
        normalized = family == "B"
        first = fractal(coords, seed, scale, 6, False, normalized)
        second = fractal(coords, seed, scale * F(4), 5, True, normalized)
        mask = perlin(coords * (scale * F(2)), seed)
        result = first + second * mask
    elif family == "G":
        result = perlin(coords * scale, seed)
        for i in range(7 if dims == 2 else 8):
            offset = np.array([i + 0.375, -1.0, 0.125][:dims], dtype=F)
            transformed = coords * F(-0.75) + offset[:, None]
            result += perlin(transformed * scale, seed)
        result = (np.clip(result, F(-0.75), F(0.5)) + F(1)) * F(1.75)
    else:
        raise ValueError(name)
    assert result.dtype == F and np.isfinite(result).all()
    result[result == 0] = F(0)
    return result
