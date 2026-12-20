#!/usr/bin/env python3
"""Would a 4x bigger world (every pixel doubled) need fewer tiles? (test, no ROM change)

  make rom FEATURES=topdown SIZE=8m      # writes the area cache this reads
  python3 tools/x4_tiles.py build/ow-areas18-<md5>-k0-g1-f1-x1.npz

Takes the pre-drawn world of the 8 MB build (tools/ow_atlas.py areas: per area
its distinct 8x8 tiles and tile map) and compares, at the same world places:
  1x    the world as it is now
  2x    every tile pixel-doubled into 4 tiles (each quarter blown up)
  flat  1x with every texture tile (used > 24 times) one solid colour
Per screen: distinct tiles in the 42 x 28 loaded window (the runtime's 1182
VRAM slots). Per step: name-table cells written and tile uploads while the
camera follows an iso walk ((16, 8) px a step, x2 at 2x), LRU of 1182 slots.
"""
import collections
import pickle
import random
import sys

import numpy as np

WR, WC, SLOTS = 28, 42, 1182


def nib(u):
    b = u.reshape(-1, 8, 4)
    return np.stack([b >> 4, b & 15], -1).reshape(-1, 8, 8)


def pack(p):
    return (p[..., 0::2] << 4 | p[..., 1::2]).astype(np.uint8).reshape(len(p), 32)


def dedupe(tiles):
    _, inv = np.unique(tiles, axis=0, return_inverse=True)
    return int(inv.max()) + 1, inv.ravel()


def scale2(u, t):
    p = nib(u)
    q = np.stack([pack(p[:, 4 * i:4 * i + 4, 4 * j:4 * j + 4].repeat(2, 1).repeat(2, 2))
                  for i in range(2) for j in range(2)], 1)
    n, inv = dedupe(q.reshape(-1, 32))
    inv = inv.reshape(-1, 4)
    T = np.empty((2 * t.shape[0], 2 * t.shape[1]), np.int64)
    for i in range(2):
        for j in range(2):
            T[i::2, j::2] = inv[t, 2 * i + j]
    return n, T


def flat(u, t, thr=24):
    p = nib(u).copy()
    for k in np.nonzero(np.bincount(t.ravel(), minlength=len(u)) > thr)[0]:
        p[k] = np.bincount(p[k].ravel(), minlength=16).argmax()
    n, inv = dedupe(pack(p))
    return n, inv[t]


def walk(T, scale, steps=6000, seed=2):
    R, C = T.shape
    H, W = R * 8, C * 8
    rng = random.Random(seed)
    cache = collections.OrderedDict()
    up = 0

    def load(k):
        nonlocal up
        if k in cache:
            cache.move_to_end(k)
        else:
            cache[k] = 1
            up += 1
            if len(cache) > SLOTS:
                cache.popitem(last=False)

    x, y = W // 2, H // 2
    r0, c0 = y // 8 - WR // 2, x // 8 - WC // 2
    for k in T[r0:r0 + WR, c0:c0 + WC].ravel():
        load(k)
    up = cells = 0
    dirs = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    d = rng.choice(dirs)
    for _ in range(steps):
        if rng.random() < 0.15:
            d = rng.choice(dirs)
        nx, ny = x + d[0] * 16 * scale, y + d[1] * 8 * scale
        if not (WC * 8 < nx < W - WC * 8 and WR * 8 < ny < H - WR * 8):
            d = (-d[0], -d[1])
            continue
        x, y = nx, ny
        n0, m0 = y // 8 - WR // 2, x // 8 - WC // 2
        for r in range(n0, n0 + WR):
            for c in range(m0, m0 + WC):
                k = T[r, c]
                if r0 <= r < r0 + WR and c0 <= c < c0 + WC:
                    if k in cache:
                        cache.move_to_end(k)
                else:
                    cells += 1
                    load(k)
        r0, c0 = n0, m0
    return cells / steps, up / steps


def report(name, u, t, n=3000):
    n2, T2 = scale2(u, t)
    nf, TF = flat(u, t)
    R, C = t.shape
    rng = np.random.default_rng(5)
    a, b, f = [], [], []
    for _ in range(n):
        r = rng.integers(WR // 2, R - WR // 2)
        c = rng.integers(WC // 2, C - WC // 2)
        a.append(len(np.unique(t[r - WR // 2:r + WR // 2, c - WC // 2:c + WC // 2])))
        b.append(len(np.unique(T2[2 * r - WR // 2:2 * r + WR // 2, 2 * c - WC // 2:2 * c + WC // 2])))
        f.append(len(np.unique(TF[r - WR // 2:r + WR // 2, c - WC // 2:c + WC // 2])))
    a, b, f = map(np.array, (a, b, f))
    busy = a >= np.percentile(a, 75)
    print(f"== {name}: {C * 8} x {R * 8} px")
    for lab, s, N, T, sc in (("1x", a, len(u), t, 1), ("2x", b, n2, T2, 2), ("flat", f, nf, TF, 1)):
        cw, uw = walk(T, sc)
        print(f"  {lab:5s} tiles in area {N:6d} | per screen: all {s.mean():4.0f}, busiest 25% "
              f"{s[busy].mean():4.0f}, max {s.max():4d} | per step: cells {cw:5.1f}, uploads {uw:5.1f}")


def main():
    ow, rooms = pickle.load(open(sys.argv[1], "rb"))
    report("overworld", ow[0], ow[1])
    report("location 156 (Buc)", rooms[156][0], rooms[156][1])


if __name__ == "__main__":
    main()
