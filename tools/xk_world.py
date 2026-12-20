#!/usr/bin/env python3
"""The overworld drawn 2x or 3x bigger per side around same-size figures (test, no ROM change).

  python3 tools/xk_world.py                 # tiles per screen and per step, now vs 2x
  python3 tools/xk_world.py --scene out.png  # Buc, a sign, 3 bushes: now | 4x | 9x spread
  python3 tools/xk_world.py --place X Y out  # an overworld place: now | 4x | 9x spread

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
SIDES = ("x-1", "x+1", "y-1", "y+1")
GRAVEL = 0x7D                   # plain gravel
FENCE = {0x97, 0x9A}            # 9x: a fence stays one line along its run
SIGN = {0xAD}                   # 9x: a sign stands once, in the middle
ACADEMY = {0x05F, 0x08D, 0x090, 0x091, 0x092, 0x093, 0x094, 0x095, 0x096, 0x098, 0x099, 0x09C, 0x0A8, 0x0A9, 0x0CB, 0x0CC, 0x0CF, 0x1E0, 0x1E1, 0x1E2, 0x1E4}   # 9x (Dayset): buildings 3 times taller (feature.s ta_tall: same ids)
EDGE = {0x5C: (0x5D, "x+1"),    # 9x (Dayset): an edge piece: its plain ground on 2x3,
        0x5E: (0x5D, "x-1")}    # a line of it on its edge's side
SLOPES = {0x000: {"LT": 0x005, "TR": 0x004, "LTR": 0x00D, "T": 0x009}}   # (Dayset) grass
SHIPS = {0xC0, 0xC1}            # 9x (Dayset): a ship once, on the side nearest the land
MIRROR = 9 << 20                # synthetic cell: the cell mirrored (x and y swapped)
SHORE = {"x-1": 0x13, "x+1": 0x15, "y-1": MIRROR | 0x13, "y+1": MIRROR | 0x15,   # thin
         "x-1y-1": 0x18, "x-1y+1": 0x16, "x+1y+1": 0x1A, "x+1y-1": MIRROR | 0x16}   # shore lines


class SynthAB(GridAB):
    """GridAB plus half-road cells made from the originals (Dayset's road
    rule): word ((side + 1) << 20) | cell keeps the cell's top on that side
    of its middle (x-1: u < 0, x+1: u > 0, y-1: v < 0, y+1: v > 0) and
    plain gravel on the other"""

    def cell_calls(self, tile, row=4, col=4, phase=0, complete=False):
        if tile < 0x100000:
            return GridAB.cell_calls(self, tile, row, col, phase, complete)
        calls = GridAB.cell_calls(self, tile & 0xFFFF, row, col, phase, complete)
        s, d0, d1, d3 = calls[-1]
        calls[-1] = ((tile >> 20) << 16 | s, d0, d1, d3)
        return calls

    def props(self, stream):
        return GridAB.props(self, stream & 0xFFFF)

    def footprint(self, tile, phase=0):
        return GridAB.footprint(self, tile & 0xFFFF, phase)

    def call(self, s, d3):
        if s < 0x10000:
            return GridAB.call(self, s, d3)
        if (s, d3) not in self._p and s >> 16 == 9:     # mirrored: x and y swapped
            img, m = GridAB.call(self, s & 0xFFFF, d3)
            mi, mm = np.zeros_like(img), np.zeros_like(m)
            mi[:, :112], mm[:, :112] = img[:, 111::-1], m[:, 111::-1]
            self._p[(s, d3)] = (mi, mm)
        if (s, d3) not in self._p:
            from grid_atlas import FH, NW
            img, m = GridAB.call(self, s & 0xFFFF, d3)
            gi, gm = GridAB.call(self, GRAVEL, 0)
            Y, X = np.mgrid[:FH, :NW]
            u = ((X - 56) / 16 + (Y - 96) / 8) / 2
            v = ((Y - 96) / 8 - (X - 56) / 16) / 2
            keep = (u < 0, u > 0, v < 0, v > 0)[(s >> 16) - 1]
            self._p[(s, d3)] = (np.where(keep, img, gi), np.where(keep, m, gm))
        return self._p[(s, d3)]


class World:
    def __init__(self, rom):
        self.ab = SynthAB(rom)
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
        self.M_ids = set(ids.ravel().tolist())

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

    def slope(self, t):         # a tilted field (one level up toward a side)
        k = t & 0x1FFF
        if not hasattr(self, "_slope"):
            self._slope = {}
        if k not in self._slope:
            C, _ = self.ab.render([(0, 0, k)])
            m = C > 0
            cols = np.flatnonzero(m.any(0))
            top = np.array([np.flatnonzero(m[:, c])[0] for c in cols])
            holes = sum((np.diff(np.flatnonzero(m[:, c])) > 1).sum() for c in cols)
            hh = self.hist(k)
            self._slope[k] = (not self.side(k) and self.rows(k) == 22 and holes == 0
                              and (np.abs(np.diff(top, 2)) > 1).mean() < 0.05
                              and hh[9] + hh[10] + hh[13] < 0.3)
        return self._slope[k]

    def raised(self, t):        # which corners of a slope stand a level up
        k = t & 0x1FFF
        if not hasattr(self, "_raised"):
            self._raised = {}
            C0, _ = self.ab.render([(0, 0, 0)])
            m0 = C0 > 0
            self._cols = np.flatnonzero(m0.any(0))
            self._top0 = {c: np.flatnonzero(m0[:, c])[0] for c in self._cols}
        if k not in self._raised:
            C, _ = self.ab.render([(0, 0, k)])
            m = C > 0
            cl, cr = self._cols[0], self._cols[-1]
            ct = (cl + cr) // 2
            up = lambda c: m[:, c].any() and self._top0[c] - np.flatnonzero(m[:, c])[0] >= 4     # noqa: E731
            self._raised[k] = "".join(n for n, c in (("L", cl), ("T", ct), ("R", cr)) if up(c))
        return self._raised[k]

    def stair(self, t):         # steps: a non-green one-level rise toward a back side
        return (self.rows(t) == 22 and not self.side(t) and not self.slope(t)
                and self.hist(t)[[3, 5, 8]].sum() <= 0.4 and self.raised(t) in ("LT", "TR"))

    def slope_like(self, t, sig):   # the straight slope of t's ground toward sig
        if not hasattr(self, "_sl"):
            self._sl = {}
        if (t, sig) not in self._sl:
            base = self.like(t & 0x1FF, [f for f in sorted(self.field) if not self.raised(f)])
            if base in SLOPES and sig in SLOPES[base]:
                self._sl[(t, sig)] = SLOPES[base][sig]
                return self._sl[(t, sig)]
            f = self.like(t, sorted(self.field))
            vs = [v for v in sorted(self.M_ids) if v < 512 and self.slope(v) and self.raised(v) == sig]
            same = [v for v in vs if self.like(v, sorted(self.field)) == f]
            near = sorted(vs, key=lambda v: np.abs(self.hist(v) - self.hist(t)).sum())
            self._sl[(t, sig)] = same[0] if same else near[0] if near else t   # nearest look
        return self._sl[(t, sig)]

    def road(self, t):          # gravel with grass along some sides -> those sides
        k = t & 0x1FF
        if not hasattr(self, "_road"):
            self._road = {}
            C0, _ = self.ab.render([(0, 0, 0)])
            m0 = C0 > 0
            ys, xs = np.nonzero(m0)
            cy, cx = (ys.min() + ys.max() + 1) / 2, (xs.min() + xs.max() + 1) / 2
            Y, X = np.mgrid[:C0.shape[0], :C0.shape[1]]
            u = ((X - cx) / 16 + (Y - cy) / 8) / 2
            v = ((Y - cy) / 8 - (X - cx) / 16) / 2
            self._rq = (m0, (u < -0.25, u > 0.25, v < -0.25, v > 0.25))
        if k not in self._road:
            hh = self.hist(k)
            out = ()
            if self.rows(k) <= 15 and not self.side(k) and hh[[7, 9, 11, 13]].sum() > 0.3:
                C, _ = self.ab.render([(0, 0, k)])
                m0, q = self._rq
                g = np.isin(C, [3, 5, 8]) & m0
                out = tuple(n for n, r in zip(SIDES, q) if g[r & m0].mean() > 0.7)
                if len(out) > 2:        # (grass with a rock in it)
                    out = ()
            self._road[k] = out
        return self._road[k]

    def rock(self, t):          # mountains and rocks: grey, own side
        hh = self.hist(t)
        return bool(self.side(t)) and hh[7] + hh[9] + hh[11] + hh[13] > 0.6

    def like(self, t, fields):  # the field whose colours are nearest
        k = (t & 0x1FF, tuple(fields))
        if not hasattr(self, "_like"):
            self._like = {}
        if k not in self._like:
            self._like[k] = min(fields, key=lambda f: np.abs(self.hist(f) - self.hist(k[0])).sum())
        return self._like[k]

    def water(self, t):         # share of water colours
        hh = self.hist(t)
        return hh[1] + hh[2] + hh[4]

    def repeat(self, t):
        return self.flat(t) and (t & 0x1FF) in self.field

    def doubled(self, t, k=2):
        if (t, k) not in self._d:
            C, (ox, oy) = self.ab.render([(0, 0, t)])
            self._d[(t, k)] = (C.repeat(k, 0).repeat(k, 1), k * ox, k * oy)
        return self._d[(t, k)]

    def render1(self, R):
        h, w = R.shape
        C, o = self.ab.render([(x, y, int(R[y, x])) for y in range(h) for x in range(w)])
        return C[:C.shape[0] // 8 * 8, :C.shape[1] // 8 * 8], o

    def spread(self, R, k=3, group=16, big=False, edges=False):
        green = lambda t: self.hist(int(t))[[3, 5, 8]].sum() > 0.4      # noqa: E731

        """Dayset's 9x: the map k times bigger per side, nothing enlarged. Fields,
        shores, slopes and rocks fill their k x k block (rivers and coasts stay
        whole); a tree, sign or house stands once, at its place scaled k times,
        on the field most common around it; a group of up to `group` touching
        such cells (a house of several cells, a castle) keeps its shape
        -> cell map to draw at the normal size"""
        h, w = R.shape
        out = np.repeat(np.repeat(R, k, 0), k, 1)
        F = sorted(self.field)
        FL = [f for f in F if not self.raised(f)]       # truly flat ground (no raised corner)
        if edges:
            F = FL
        raised = lambda t: (self.side(t) and not self.rock(t) and          # noqa: E731
                            (1 - 0.5 * np.abs(self.hist(t) - self.hist(self.like(t, F))).sum() >= 0.8
                             or (edges and green(t) and self.rows(t) <= 24)))   # a grass cube
        obj = np.vectorize(lambda t: (self.rows(int(t)) > 16 + 8 * self.side(int(t))
                                      and not (edges and (self.slope(int(t)) or self.stair(int(t)))))
                           or (edges and self.side(int(t)) and not self.rock(int(t)) and not raised(int(t))))(R)
        seen = np.zeros_like(obj)
        put = []
        for y in range(h):
            for x in range(w):
                if not obj[y, x] or seen[y, x]:
                    continue
                comp, st = [], [(y, x)]
                seen[y, x] = True
                while st:
                    j, i = st.pop()
                    comp.append((j, i))
                    for dj in (-1, 0, 1):
                        for di in (-1, 0, 1):
                            jj, ii = j + dj, i + di
                            if 0 <= jj < h and 0 <= ii < w and obj[jj, ii] and not seen[jj, ii]:
                                seen[jj, ii] = True
                                st.append((jj, ii))
                if edges:               # (Dayset) trees and palms fill their blocks; a
                    tree = lambda c: not self.side(int(R[c]))   # noqa: E731   building of
                    ship = lambda c: int(R[c]) & 0x1FF in SHIPS     # noqa: E731
                    keep = [c for c in comp if not tree(c) and not ship(c)]   # several cells
                    parts = ([keep] if 1 < len(keep) <= group else [[c] for c in keep]) + \
                        [[c] for c in comp if tree(c) or ship(c)]          # keeps its shape
                else:
                    parts = [comp] if len(comp) <= group else [[c] for c in comp]
                for part in parts:
                    t0 = int(R[part[0]]) & 0x1FF
                    if edges and t0 in SHIPS:
                        for j, i in part:
                            t = int(R[j, i])
                            nb = [int(R[b, a]) & 0x1FF for b in range(max(0, j - 1), min(h, j + 2))
                                  for a in range(max(0, i - 1), min(w, i + 2))
                                  if self.repeat(int(R[b, a])) and self.water(int(R[b, a])) > 0.6]
                            sea = collections.Counter(nb).most_common(1)[0][0] if nb else \
                                self.like(0x10, [f for f in F if self.water(f) > 0.6])   # its water
                            out[j * k:(j + 1) * k, i * k:(i + 1) * k] = sea | (t & 0xE000)
                            pj, pi = k // 2, k // 2
                            for dj, di, qj, qi in ((0, -1, k // 2, 0), (0, 1, k // 2, k - 1),
                                                   (-1, 0, 0, k // 2), (1, 0, k - 1, k // 2)):
                                b, a = j + dj, i + di
                                if 0 <= b < h and 0 <= a < w and (int(R[b, a]) & 0x1FF) not in SHIPS \
                                        and self.water(int(R[b, a])) < 0.5:
                                    pj, pi = qj, qi
                                    break
                            out[j * k + pj, i * k + pi] = t
                        continue
                    if edges and len(part) == 1 and t0 in FENCE:
                        j, i = part[0]
                        fx = any(0 <= i + d < w and int(R[j, i + d]) & 0x1FF in FENCE for d in (-1, 1))
                        fy = any(0 <= j + d < h and int(R[j + d, i]) & 0x1FF in FENCE for d in (-1, 1))
                        nb = [self.like(int(R[b, a]), F) | (int(R[b, a]) & 0xE000)
                              for b in range(max(0, j - 1), min(h, j + 2))
                              for a in range(max(0, i - 1), min(w, i + 2)) if self.repeat(int(R[b, a]))]
                        g = collections.Counter(nb).most_common(1)
                        out[j * k:(j + 1) * k, i * k:(i + 1) * k] = (g[0][0] & 0x1FFF if g else 0) | (int(R[j, i]) & 0xE000)
                        for m in range(k):      # the fence along its run, ground beside it
                            if fx or not fy:
                                out[j * k + k // 2, i * k + m] = R[j, i]
                            if fy:
                                out[j * k + m, i * k + k // 2] = R[j, i]
                        continue
                    if edges and t0 not in SIGN and (not self.side(int(R[part[0]])) or len(part) <= 3 or collections.Counter(
                            int(R[c]) & 0x1FF for c in part).most_common(1)[0][1] * 2 >= len(part)):
                        for j, i in part:   # (Dayset) a fountain, a small house: the cell
                            out[j * k:(j + 1) * k, i * k:(i + 1) * k] = R[j, i]   # fills its block
                        continue
                    cy = sum(c[0] for c in part) // len(part)
                    cx = sum(c[1] for c in part) // len(part)
                    for j, i in part:
                        nb = [self.like(int(R[b, a]), F) | (int(R[b, a]) & 0xE000) if edges else int(R[b, a]) & 0x1FFF
                              for b in range(max(0, j - 1), min(h, j + 2))
                              for a in range(max(0, i - 1), min(w, i + 2)) if self.repeat(int(R[b, a]))]
                        g = collections.Counter(nb).most_common(1)
                        out[j * k:(j + 1) * k, i * k:(i + 1) * k] = (g[0][0] if g else 0) | (int(R[j, i]) & 0xE000)
                        f = 2 if big else 1
                        put.append((k * cy + k // 2 + f * (j - cy), k * cx + k // 2 + f * (i - cx), int(R[j, i])))
        if edges:                       # every flat cell repeats: a shore, bank or road
            fields = FL                     # edge as the field it is most like; a raised
            for y in range(h):              # block as that field one level up; rocks as
                for x in range(w):          # they are. The edge tile itself stays only
                    t = int(R[y, x])        # where two kinds of ground meet.
                    if self.repeat(t) and self.raised(t) and not obj[y, x]:     # grass with a
                        out[y * k:(y + 1) * k, x * k:(x + 1) * k] = self.like(t, fields) | (t & 0xE000)
                        continue                                    # raised corner: flat
                    if self.repeat(t) or obj[y, x] or self.rock(t) or self.slope(t) or self.stair(t):
                        continue
                    mm = self.like(t, fields) | (t & 0xE000)
                    if 0.15 < self.water(t) < 0.6:  # a shore: water, its tile only along land
                        mm = self.like(t, [f for f in fields if self.water(f) > 0.6]) | (t & 0xE000)
                    # (Dayset) a raised grass block is flat ground at its own height
                    out[y * k:(y + 1) * k, x * k:(x + 1) * k] = mm
            for y in range(h):          # a slope (Dayset): flat ground at its low
                for x in range(w):      # level, its tile only on the block's side
                    t = int(R[y, x])    # that faces the higher ground
                    st = self.stair(t)
                    if not self.slope(t) and not st:
                        continue
                    sig = self.raised(t)
                    nb = [self.like(int(R[b, a]), fields) for b in range(max(0, y - 1), min(h, y + 2))
                          for a in range(max(0, x - 1), min(w, x + 2)) if self.repeat(int(R[b, a]))]
                    g = collections.Counter(nb).most_common(1)
                    base = (g[0][0] if st and g else self.like(t, fields)) & 0x1FFF
                    out[y * k:(y + 1) * k, x * k:(x + 1) * k] = base | (t & 0xE000)
                    hb = t & 0xE000
                    for j in range(k):
                        for i in range(k):
                            if sig == "LTR":            # inner corner: both back sides
                                v = t if i == 0 and j == 0 else \
                                    self.slope_like(t, "LT") if i == 0 else \
                                    self.slope_like(t, "TR") if j == 0 else None
                            elif sig == "LT":           # toward x - 1
                                v = t if i == 0 else None
                            elif sig == "TR":           # toward y - 1
                                v = t if j == 0 else None
                            else:                       # a corner (x - 1, y - 1)
                                v = t if i == 0 and j == 0 else None
                            if v is not None:
                                out[y * k + j, x * k + i] = (v & 0x1FFF) | hb if v != t else t
            for y in range(h):          # a road (Dayset): grass + gravel only on the
                for x in range(w):      # block's sides that face grass, full gravel
                    t = int(R[y, x])    # between: one road, not three side by side
                    S = self.road(t)
                    if not S or obj[y, x]:
                        continue
                    for j in range(k):
                        for i in range(k):
                            g = [n for n, c in (("x-1", i == 0), ("x+1", i == k - 1),
                                                ("y-1", j == 0), ("y+1", j == k - 1)) if c and n in S]
                            out[y * k + j, x * k + i] = (
                                GRAVEL | (t & 0xE000) if not g else t if len(g) == len(S)
                                else (SIDES.index(g[0]) + 1) << 20 | t)
            top = np.full((h, w), -9)   # ground top level: a field at its height, a
            for y in range(h):          # raised block one more
                for x in range(w):
                    t = int(R[y, x])
                    if obj[y, x] or self.rock(t):
                        continue
                    if self.repeat(t) or self.side(t) or self.road(t) or self.slope(t) or self.stair(t):
                        top[y, x] = t >> 13
            for y in range(h):          # one level up toward a back neighbour (Dayset):
                for x in range(w):      # the block stays flat, the slope tile only on
                    if top[y, x] < 0 or self.slope(int(R[y, x])) or self.stair(int(R[y, x])):
                        continue        # (the side that goes up)
                    L = top[y, x]
                    up = lambda b, a: 0 <= b < h and 0 <= a < w and top[b, a] == L + 1   # noqa: E731
                    ux, uy, ud = up(y, x - 1), up(y - 1, x), up(y - 1, x - 1)
                    f = int(out[y * k + k // 2, x * k + k // 2])
                    hb = f & 0xE000
                    tl = lambda sig: self.slope_like(f & 0x1FF, sig)    # noqa: E731
                    for j in range(k):
                        for i in range(k):
                            v = None
                            if ux and uy:
                                v = tl("LTR") if i == 0 and j == 0 else tl("LT") if i == 0 else \
                                    tl("TR") if j == 0 else None
                            elif ux:
                                v = tl("LT") if i == 0 else None
                            elif uy:
                                v = tl("TR") if j == 0 else None
                            elif ud:
                                v = tl("T") if i == 0 and j == 0 else None
                            if v is not None and v != (f & 0x1FF):
                                out[y * k + j, x * k + i] = v | hb
            kind = np.vectorize(lambda v: int(v) & 0x1FF)(out)
            for y in range(h):
                for x in range(w):
                    t = int(R[y, x])
                    if self.repeat(t) or obj[y, x] or self.rock(t) or self.side(t) or self.slope(t) or self.stair(t):
                        continue
                    shore = 0.15 < self.water(t) < 0.6
                    for j in range(y * k, (y + 1) * k):
                        for i in range(x * k, (x + 1) * k):
                            if any(0 <= j + b < h * k and 0 <= i + a < w * k and kind[j + b, i + a] != kind[j, i]
                                   and not (shore and self.water(int(kind[j + b, i + a])) > 0.15)
                                   for b, a in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                                out[j, i] = t       # (Dayset) a shore tile only where it meets land
            green_shore = lambda t: (not self.side(t) and self.rows(t) <= 15 and      # noqa: E731
                                     self.water(t) > 0.3 and self.hist(t)[[3, 5, 8]].sum() > 0.03)
            sea = self.like(0x10, [f for f in F if self.water(f) > 0.6])
            for y in range(h):          # (Dayset) a grass shore: shallow sea, a thin straight
                for x in range(w):      # line only where it meets the land, one corner piece
                    t = int(R[y, x])    # where land is on two sides; open sea has no lines
                    if green_shore(t) and not obj[y, x]:
                        out[y * k:(y + 1) * k, x * k:(x + 1) * k] = sea | (t & 0xE000)
            kind = np.vectorize(lambda v: int(v) & 0x1FF)(out)
            land = lambda j, i: (0 <= j < h * k and 0 <= i < w * k and         # noqa: E731
                                 self.water(int(kind[j, i])) < 0.15)
            for y in range(h):
                for x in range(w):
                    t = int(R[y, x])
                    if not green_shore(t) or obj[y, x]:
                        continue
                    for j in range(y * k, (y + 1) * k):
                        for i in range(x * k, (x + 1) * k):
                            sx = "x-1" if land(j, i - 1) else "x+1" if land(j, i + 1) else ""
                            sy = "y-1" if land(j - 1, i) else "y+1" if land(j + 1, i) else ""
                            if sx or sy:
                                out[j, i] = SHORE[sx + sy] | (t & 0xE000)
            ac = np.isin(R & 0x1FF, list(ACADEMY))
            seen2 = np.zeros_like(ac)
            for y0, x0 in zip(*np.nonzero(ac)):     # each building: its height above
                if seen2[y0, x0]:                   # the ground it stands on, x3
                    continue
                comp, st = [], [(y0, x0)]
                seen2[y0, x0] = True
                while st:
                    y, x = st.pop()
                    comp.append((y, x))
                    for b in (y - 1, y, y + 1):
                        for a in (x - 1, x, x + 1):
                            if 0 <= b < h and 0 <= a < w and ac[b, a] and not seen2[b, a]:
                                seen2[b, a] = True
                                st.append((b, a))
                gs = [int(R[b, a]) >> 13 for y, x in comp
                      for b, a in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
                      if 0 <= b < h and 0 <= a < w and not ac[b, a]]
                g = min(gs) if gs else 0
                for y, x in comp:       # (a block's top is a level above its height)
                    hh = min(7, g + 3 * max(0, (int(R[y, x]) >> 13) - g + 1) - 1)
                    blk = out[y * k:(y + 1) * k, x * k:(x + 1) * k]
                    blk[:] = (blk & ~0xE000) | (hh << 13)
            for y in range(h):
                for x in range(w):
                    t = int(R[y, x])
                    if (t & 0x1FF) not in EDGE or obj[y, x]:
                        continue
                    base, side = EDGE[t & 0x1FF]
                    blk = out[y * k:(y + 1) * k, x * k:(x + 1) * k]
                    blk[:] = base | (t & 0xE000)
                    if side == "x-1":
                        blk[:, 0] = t
                    elif side == "x+1":
                        blk[:, k - 1] = t
                    elif side == "y-1":
                        blk[0, :] = t
                    else:
                        blk[k - 1, :] = t
        if big:
            return out, put
        for j, i, t in put:
            if 0 <= j < h * k and 0 <= i < w * k:
                out[j, i] = t
        return out

    def render_mix(self, R, k=3):
        """9x spread fields, objects pixel-doubled (the 4x size) in the middle of
        their blocks, painted over the fields in depth order"""
        out, objs = self.spread(R, k, big=True, edges=True)
        C, o = self.render1(out)
        for j, i, t in sorted(objs, key=lambda a: (a[0] + a[1], a[1])):
            C2, ox2, oy2 = self.doubled(t, 2)
            x = 16 * (i - j) + 56 - 112 + ox2 - o[0]
            y = 8 * (i + j) + 96 - 192 + oy2 - o[1]
            if x < 0 or y < 0 or y + C2.shape[0] > C.shape[0] or x + C2.shape[1] > C.shape[1]:
                continue
            m = C2 > 0
            C[y:y + C2.shape[0], x:x + C2.shape[1]][m] = C2[m]
        return C, o

    def render2(self, R, k=2, extra=()):
        """k: the world k times bigger per side (k x k repeats, k-fold objects);
        extra: (img, mask, x, y) sprites painted last at canvas-space x, y"""
        h, w = R.shape
        items = []
        for y in range(h):
            for x in range(w):
                t = int(R[y, x])
                if self.repeat(t):
                    parts = self.ab.cells([(0, 0, t & 0x1FFF)])[0][3]
                    lift = 8 * k * ((t >> 13) & 7)
                    for j in range(k):
                        for i in range(k):
                            for s, d3, _ in parts:
                                img, m = self.ab.call(s, d3)
                                items.append((k * (x + y) + i + j, x, 16 * (k * x - k * y + i - j),
                                              8 * (k * x + k * y + i + j) - lift, img, m))
                else:
                    C2, ox2, oy2 = self.doubled(t, k)
                    items.append((k * (x + y) + k - 1, x, 16 * k * (x - y) + 56 - 56 * k + ox2,
                                  8 * k * (x + y) + 8 * (k - 1) + 96 - 96 * k + oy2, C2, C2 > 0))
        for img, m, x, y in extra:
            items.append((10 ** 9, 0, x, y, img, m))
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


def centre(o, cx, cy, k):       # pixel of cell (cx, cy)'s middle in a canvas (world k x)
    return (16 * k * (cx - cy) + 56 - o[0], 8 * k * (cx + cy) + 8 * (k - 1) + 96 - o[1])


FIG = ROOT / "build"            # tools/ow_atlas.py figs(): ow-figs1-<md5>.bin


def figure(w, stream, pal_rom):
    """32x32 index image of a pre-drawn figure stream (384: Buc standing)"""
    import hashlib
    sys.path.insert(0, str(ROOT / "tools"))
    import ow_atlas
    b = ow_atlas.figs(pal_rom)
    t = np.frombuffer(b[stream * 2 * 512:stream * 2 * 512 + 512], np.uint8).reshape(16, 8, 4)
    px = np.stack([t >> 4, t & 15], -1).reshape(16, 8, 8)
    out = np.zeros((32, 32), np.uint8)
    for c in range(4):
        for r in range(4):
            out[8 * r:8 * r + 8, 8 * c:8 * c + 8] = px[4 * c + r]
    return out


def scene(w, k, spread=False):
    """Dayset's test scene: a grass field, a sign, three grass tufts, Buc beside
    the sign at his own size; -> 320 x 224 index image, distinct tiles in it"""
    n = 14
    R = np.zeros((n, n), np.int64)              # plain grass ($000)
    R[7, 7] = 0xAD                              # the sign
    for y, x in ((5, 9), (9, 5), (9, 9)):
        R[y, x] = 0x5A                          # grass tufts
    buc = figure(w, 384, w.rom)
    by, bx = np.nonzero(buc)
    if spread:
        R, sk, kk = w.spread(R, k), k, 1
    else:
        sk, kk = 1, k
    pos = lambda c: sk * c + sk // 2          # noqa: E731
    o_guess = w.render2(R, kk)[1]
    cx, cy = centre(o_guess, pos(6), pos(8), kk)        # Buc's cell: next to the sign
    fx, fy = cx + o_guess[0] - (bx.min() + bx.max()) // 2, cy + o_guess[1] - by.max()
    C, o = w.render2(R, kk, [(buc, buc > 0, fx, fy)])
    px, py = centre(o, pos(7), pos(7), kk)
    win = C[py - 112:py + 112, px - 160:px + 160]
    return win, len(np.unique(win.reshape(28, 8, 40, 8).transpose(0, 2, 1, 3).reshape(-1, 64), axis=0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", help="write now | 4x | 9x of the test scene to this PNG")
    ap.add_argument("--place", nargs=3, help="X Y out.png: that overworld place, now | 4x | 9x")
    a = ap.parse_args()
    w = World((ROOT / "rop-original.gen").read_bytes())
    if a.place:
        from PIL import Image
        import render_tiles
        pal = np.array(render_tiles.get_palette(w.rom, 10), np.uint8)[:, :3]
        cx, cy = int(a.place[0]), int(a.place[1])
        R = w.M[cy - 20:cy + 20, cx - 20:cx + 20]
        ims = []
        for C, o, c in ((*w.render1(R), (20, 20, 1)), (*w.render2(R, 2), (20, 20, 2)),
                        (*w.render1(w.spread(R, 3, edges=True)), (61, 61, 1)), (*w.render_mix(R, 3), (61, 61, 1))):
            px, py = centre(o, *c)
            ims += [pal[C[py - 112:py + 112, px - 160:px + 160]], np.zeros((224, 6, 3), np.uint8)]
        Image.fromarray(np.concatenate(ims[:-1], 1)).save(a.place[2])
        return
    if a.scene:
        from PIL import Image
        import render_tiles
        pal = np.array(render_tiles.get_palette(w.rom, 10), np.uint8)[:, :3]
        ims = []
        for k, sp in ((1, False), (2, False), (3, True)):
            win, nt = scene(w, k, sp)
            print("scene world x%d%s: %d distinct tiles on screen" % (k * k, " spread" if sp else "", nt))
            ims += [pal[win], np.zeros((224, 6, 3), np.uint8)]
        Image.fromarray(np.concatenate(ims[:-1], 1)).save(a.scene)
        return
    print("plain fields repeated: %.0f%% of cells" % (100 * np.mean([w.repeat(int(t)) for t in w.M.ravel()])))
    out = {}
    for k in (1, 2, 3, 4):              # 1: now, 2: 4x enlarged, 3: 9x with edge rules, 4: + 4x objects
        C, o = (w.render1(w.M) if k == 1 else w.render2(w.M, 2) if k == 2 else
                w.render1(w.spread(w.M, 3, edges=True)) if k == 3 else w.render_mix(w.M, 3))
        out[k] = (o,) + cut(C)
        del C
    rng = np.random.default_rng(7)
    s = {k: [] for k in out}
    for _ in range(4000):
        cx, cy = rng.integers(20, 332), rng.integers(20, 204)
        win = {}
        for k, (o, n, T) in out.items():
            px, py = centre(o, cx, cy, 2) if k == 2 else centre(o, 3 * cx + 1, 3 * cy + 1, 1) if k >= 3 \
                else centre(o, cx, cy, 1)
            win[k] = T[py // 8 - 14:py // 8 + 14, px // 8 - 21:px // 8 + 21]
        if all(v.shape == (28, 42) for v in win.values()):
            for k in out:
                s[k].append(len(np.unique(win[k])))
    land = np.array(s[1]) >= 300
    for k, (o, n, T) in out.items():
        v = np.array(s[k])
        c, u = X.walk(T, 1, steps=5000)
        print(("now", "4x enlarged", "9x edge rules", "9x rules + 4x objects")[k - 1] + ": tiles stored %d | per land screen %d (max %d) | per 16-px step cells %.0f, uploads %.1f"
              % (n, v[land].mean(), v.max(), c, u))


if __name__ == "__main__":
    main()
