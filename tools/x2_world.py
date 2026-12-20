#!/usr/bin/env python3
"""The overworld drawn 2x bigger around same-size figures (test, no ROM change).

  python3 tools/x2_world.py                 # tiles per screen and per step, now vs 2x
  python3 tools/x2_world.py --png X Y out   # one screen at cell (X, Y), now | 2x

Every cell becomes a 32x16 diamond (2x the 16-px grid). Plain fields (flat
cells whose kind usually sits among its own kind: grass, sand, road, water)
repeat the original cell 2x2, so their texture keeps its grain; every other
cell (shores, slopes, trees, houses, rocks, walls) is the original cell
pixel-doubled. Figures, text and the HUD keep their size. Counts use the
runtime's 42 x 28 loaded window and its 1182 tile slots (tools/x4_tiles.py).
"""
import argparse
import collections
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e358_atlas import overworld_cells  # noqa: E402
from grid_atlas import GridAB  # noqa: E402
import x4_tiles as X  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


class World:
    def __init__(self, rom):
        self.ab = GridAB(rom)
        self.rom = rom
        self.M = np.array([t for _, _, t in overworld_cells(self.ab)], np.int64).reshape(224, 352)
        self._r, self._s, self._h, self._d = {}, {}, {}, {}
        ids = self.M & 0x1FF
        sim, n = collections.Counter(), collections.Counter()
        for dy, dx in ((0, 1), (1, 0)):
            for u, v in zip(ids[:224 - dy, :352 - dx].ravel().tolist(), ids[dy:, dx:].ravel().tolist()):
                if self.flat(u) and self.flat(v):
                    n[u] += 1
                    n[v] += 1
                    if 1 - 0.5 * np.abs(self.hist(u) - self.hist(v)).sum() >= 0.9:
                        sim[u] += 1
                        sim[v] += 1
        self.field = {k for k in n if sim[k] / n[k] >= 0.3}

    def rows(self, t):          # screen rows the cell paints at height 0
        k = t & 0x1FFF
        if k not in self._r:
            C, _ = self.ab.render([(0, 0, k)])
            self._r[k] = int((C > 0).any(1).sum())
        return self._r[k]

    def side(self, t):          # the cell's top has its own one-level side
        k = t & 0x1FFF
        if k not in self._s:
            s = self.ab.cell_calls(k, 4, 4, 0, complete=True)[-1][0]
            self._s[k] = (self.ab.props(s) >> 7) & 1
        return self._s[k]

    def hist(self, t):
        k = t & 0x1FF
        if k not in self._h:
            C, _ = self.ab.render([(0, 0, k)])
            v = C[C > 0]
            self._h[k] = np.bincount(v, minlength=16) / max(1, len(v))
        return self._h[k]

    def flat(self, t):
        return not self.side(t) and self.rows(t) <= 15

    def repeat(self, t):
        return self.flat(t) and (t & 0x1FF) in self.field

    def doubled(self, t):
        if t not in self._d:
            C, (ox, oy) = self.ab.render([(0, 0, t)])
            self._d[t] = (C.repeat(2, 0).repeat(2, 1), 2 * ox, 2 * oy)
        return self._d[t]

    def render1(self, R):
        h, w = R.shape
        C, o = self.ab.render([(x, y, int(R[y, x])) for y in range(h) for x in range(w)])
        return C[:C.shape[0] // 8 * 8, :C.shape[1] // 8 * 8], o

    def render2(self, R):
        h, w = R.shape
        items = []
        for y in range(h):
            for x in range(w):
                t = int(R[y, x])
                if self.repeat(t):
                    parts = self.ab.cells([(0, 0, t & 0x1FFF)])[0][3]
                    lift = 16 * ((t >> 13) & 7)
                    for j in range(2):
                        for i in range(2):
                            for s, d3, _ in parts:
                                img, m = self.ab.call(s, d3)
                                items.append((2 * (x + y) + i + j, x, 16 * (2 * x - 2 * y + i - j),
                                              8 * (2 * x + 2 * y + i + j) - lift, img, m))
                else:
                    C2, ox2, oy2 = self.doubled(t)
                    items.append((2 * (x + y) + 1, x, 32 * (x - y) - 56 + ox2,
                                  16 * (x + y) - 88 + oy2, C2, C2 > 0))
        ox = min(it[2] for it in items)
        oy = min(it[3] for it in items)
        Wd = max(it[2] + it[4].shape[1] for it in items) - ox
        Hd = max(it[3] + it[4].shape[0] for it in items) - oy
        C = np.zeros(((Hd + 7) // 8 * 8, (Wd + 7) // 8 * 8), np.uint8)
        for _, _, x, y, img, m in sorted(items, key=lambda a: (a[0], a[1])):
            C[y - oy:y - oy + img.shape[0], x - ox:x - ox + img.shape[1]][m] = img[m]
        return C, (ox, oy)


def cut(C):
    H, W = C.shape
    t = C.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    pk = np.ascontiguousarray((t[:, 0::2] << 4 | t[:, 1::2]).astype(np.uint8))
    _, inv = np.unique(pk.view(np.dtype((np.void, 32))).ravel(), return_inverse=True)
    return int(inv.max()) + 1, inv.reshape(H // 8, W // 8)


def centre(o, cx, cy, k):       # pixel of cell (cx, cy)'s middle in a canvas
    return ((56 + 16 * (cx - cy)) - o[0], 96 + 8 * (cx + cy) - o[1]) if k == 1 else \
           (32 * (cx - cy) - o[0], 16 * (cx + cy) + 8 - o[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", nargs=3)
    a = ap.parse_args()
    w = World((ROOT / "rop-original.gen").read_bytes())
    C1, o1 = w.render1(w.M)
    C2, o2 = w.render2(w.M)
    if a.png:
        from PIL import Image
        import render_tiles
        pal = np.array(render_tiles.get_palette(w.rom, 10), np.uint8)[:, :3]
        cx, cy = int(a.png[0]), int(a.png[1])
        ims = []
        for C, o, k in ((C1, o1, 1), (C2, o2, 2)):
            px, py = centre(o, cx, cy, k)
            ims.append(pal[C[py - 112:py + 112, px - 160:px + 160]])
        Image.fromarray(np.concatenate([ims[0], np.zeros((224, 6, 3), np.uint8), ims[1]], 1)).save(a.png[2])
        return
    print("plain fields repeated: %.0f%% of cells" % (100 * np.mean([w.repeat(int(t)) for t in w.M.ravel()])))
    n1, T1 = cut(C1)
    n2, T2 = cut(C2)
    rng = np.random.default_rng(7)
    s1, s2 = [], []
    for _ in range(4000):
        cx, cy = rng.integers(20, 332), rng.integers(20, 204)
        win = []
        for T, o, k in ((T1, o1, 1), (T2, o2, 2)):
            px, py = centre(o, cx, cy, k)
            win.append(T[py // 8 - 14:py // 8 + 14, px // 8 - 21:px // 8 + 21])
        if all(x.shape == (28, 42) for x in win):
            s1.append(len(np.unique(win[0])))
            s2.append(len(np.unique(win[1])))
    s1, s2 = np.array(s1), np.array(s2)
    land = s1 >= 300
    print("tiles stored: now %d, 2x %d" % (n1, n2))
    print("per screen: all %d -> %d, land %d -> %d, max %d -> %d" % (
        s1.mean(), s2.mean(), s1[land].mean(), s2[land].mean(), s1.max(), s2.max()))
    for lab, T in (("now", T1), ("2x", T2)):
        c, u = X.walk(T, 1, steps=5000)
        print("%-3s per 16-px step: cells %.0f, uploads %.1f" % (lab, c, u))


if __name__ == "__main__":
    main()
