#!/usr/bin/env python3
"""The 9x overworld, drawn whole from 3x3 pieces (ROP_X3=1).

Every game cell is a block of 48 x 48 ground units (3 x 3 display cells) and
a height level is 24 px, 3 times the game's 8 each way, so hills, cliffs and
waterfalls keep the shapes the game gives them. A cell is painted as

  its cliff faces, where a cell in front of it is lower
  its ground: a field at the art's own size, a road, river or shore with its
      outline scaled 3x, or a slope through the corners the game raises
  what stands on it (tools/x9_models.py)

in the game's paint order. The world wraps, so past an edge the other side
goes on. render_world() hands tools/ow_atlas.py tiles, not a picture: the
whole is 27,648 x 14,000 px and is made in bands.

  python3 tools/x9_land.py X Y out.png [zoom]     one place, 720 x 448
  python3 tools/x9_land.py corners                ta_corn for patches/topdown/feature.s
"""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import OWN0, GridAB  # noqa: E402
import x9_models as M  # noqa: E402
from x9_models import (B, BLACK, BROWN, DBLUE, DGREEN, DGREY, E, GREEN, GREY, LAND, LGREEN, LGREY, MAROON, MBLUE,  # noqa: E402
                       TOPF, UF, VF, WHITE, Model, box, noise, pick)

W, H = 352, 224
GRASS, SAND, SEA, DEEP, COBBLE, GRAVEL, DOCK = 0x000, 0x060, 0x010, 0x01C, 0x0AC, 0x07D, 0x05D
RIVERS = {0x030, 0x032, 0x033, 0x034, 0x036, 0x038, 0x03A, 0x03C, 0x03E, 0x04C, 0x0AE, 0x0AF, 0x1D5}
WATER = RIVERS | {0x010, 0x011, *range(0x012, 0x024), 0x025, 0x027, 0x029, 0x02A, 0x02B, 0x02D, 0x040, 0x041, 0x042, 0x043,
                  *range(0x061, 0x06B), 0x0B0, 0x0B1, 0x0B6, 0x0B7, 0x1D9, 0x046, 0x047, 0x049, 0x04A, 0x088}
FALLS = {0x1DB: "full", 0x1DC: "full", 0x1D7: "spring", 0x1D8: "spring"}
FOAM = 0x1D9
NATIVE = {0x0B6: SEA, 0x0B7: SEA, 0x110: GRASS, 0x111: GRASS}     # reeds, flames: small things, 3 x 3 of the game's own
# the game's own trees, palms, cacti and rocks, 3 x 3, as before the models (a smaller ROM)
OLD = (0x054, 0x055, 0x056, 0x057, 0x059, 0x05A, 0x058, 0x0B5, 0x08B, 0x06C, 0x06D, 0x00E, 0x00F, 0x0C7, 0x042, 0x043, 0x02F, 0x048, 0x050, 0x051)
DROWNED = (0x017, 0x02A, 0x033)  # each on the map once (Dayset: full water there)
QUAYS = {0x05C: "far", 0x05E: "near"}
TERRAIN = {0x230: "earth", 0x236: "rock", 0x237: "deep", 0x23B: "rubble", 0x23C: "cobble"}
CUBES = {0x07A: GRASS, 0x0C6: SAND, 0x04B: SAND, 0x086: GRASS, 0x087: GRASS, 0x0AE: GRASS, 0x0AF: GRASS, 0x1D5: GRASS}    # ground on a level of its own
STANDS = {t: g for g, ts in ((GRASS, (0x054, 0x055, 0x056, 0x057, 0x059, 0x05A, 0x00E, 0x00F, 0x07E, 0x07F, 0x08E, 0x08F, 0x097, 0x09A, 0x09B, 0x0AD, 0x0B2, 0x0B3, 0x0B4, 0x0CE)),
                             (SAND, (0x058, 0x0B5, 0x08B, 0x06C, 0x06D, 0x0C7)), (SEA, (0x042, 0x043, 0x0AA, 0x0AB, 0x0B0, 0x0B1)), (COBBLE, (0x0BC, 0x1E5))) for t in ts}
NATIVE.update({t: STANDS.get(t, GRASS) for t in OLD})
# corners a slope raises, T (0, 0) R (48, 0) L (0, 48) B (48, 48); the engine lifts Buc by the same table
CORNERS = {0x002: "RB", 0x003: "LB", 0x004: "TR", 0x005: "TL", 0x006: "B", 0x007: "R", 0x008: "L", 0x009: "T", 0x00A: "LRB", 0x00B: "TRB", 0x00C: "TLB", 0x00D: "TLR",
           0x06E: "RB", 0x06F: "LB", 0x070: "TR", 0x071: "TL", 0x072: "B", 0x073: "R", 0x074: "L", 0x075: "T", 0x078: "LRB", 0x079: "TRB", 0x076: "TLB", 0x077: "TLR",
           0x038: "RB", 0x03A: "LB", 0x03C: "TR", 0x03E: "TL", 0x082: "RB", 0x083: "LB", 0x084: "TR", 0x085: "TL",
           0x044: "TR", 0x045: "LB", 0x11C: "TR", 0x1EC: "TR", 0x1ED: "LB"}
# flat cells redrawn at 3x: id -> (cell whose outline it has, mirrored)
FLAT = {t: (t, 0) for r in ((0x012, 0x01C), (0x01E, 0x024), (0x025, 0x02E), (0x030, 0x037), (0x061, 0x06B), (0x0C3, 0x0C6)) for t in range(*r)}
FLAT.update({t: (t, 0) for t in (0x04C, 0x04E, 0x04F, 0x080, 0x081, 0x0C8)})
FLAT.update({0x082: (0x04E, 1), 0x083: (0x04E, 0), 0x084: (0x04E, 0), 0x085: (0x04E, 1), 0x086: (0x04E, 1), 0x087: (0x04E, 0),
             0x038: (0x030, 0), 0x03A: (0x030, 1), 0x03C: (0x030, 1), 0x03E: (0x030, 0), 0x0AE: (0x030, 1), 0x0AF: (0x030, 1), 0x1D5: (0x030, 1),
             0x040: (0x04C, 0), 0x041: (0x04C, 0)})
CLASSES = {                     # material: its colours, the ground cell that fills it
    "grass": ((3, 5, 8), 0x000), "gravel": ((9, 11), 0x07D), "shallow": ((2, 4), 0x010), "deep": ((1,), 0x01C),
    "sand": ((14, 15, 11), 0x060), "snow": ((15,), 0x024)}
LINES = {frozenset(("grass", "shallow")): BLACK, frozenset(("sand", "shallow")): WHITE, frozenset(("snow", "shallow")): BLACK,
         frozenset(("grass", "gravel")): DGREY}


def materials(t):
    if t in RIVERS or 0x012 <= t <= 0x01B:
        return "grass", "shallow"
    if 0x01E <= t <= 0x023:
        return "shallow", "deep"
    if 0x025 <= t <= 0x02D:
        return "snow", "shallow"
    if 0x061 <= t <= 0x06A:
        return "sand", "shallow"
    if 0x0C3 <= t <= 0x0C5:
        return "sand", "grass"
    return "grass", "gravel"


class Flats:
    """a flat cell at 3x: the outline is scaled, the texture is not"""

    def __init__(self, ab):
        self.ab, self._f, self._p = ab, {}, {}
        self.Y, self.X = np.mgrid[0:B, -B:B]
        self.on = np.abs(2 * self.X + 1) // 4 <= np.minimum(self.Y, B - 2 - self.Y)

    def fill(self, t):          # 3x3 of a ground cell, cut to the block
        if t not in self._f:
            C, (ox, oy) = GridAB.render(self.ab, [(x, y, t) for x in range(-2, 5) for y in range(-2, 5)])
            self._f[t] = C[88 - oy:88 - oy + B, 56 - B - ox:56 + B - ox]
        return self._f[t]

    def picture(self, t, flip):
        key = (t, flip)
        if key not in self._p:
            C, (ox, oy) = GridAB.render(self.ab, [(0, 0, t)])
            a = C[88 - oy:88 - oy + 16, 56 - 16 - ox:56 + 16 - ox]
            names = materials(t)
            score = []
            big = max(names, key=lambda n: np.isin(a, CLASSES[n][0]).sum())
            known = np.isin(a, sum((CLASSES[n][0] for n in names), ()))
            for n in names:
                q = np.isin(a, CLASSES[n][0]).astype(np.float32)
                if names == ("snow", "shallow") and n == "shallow":     # (the ice has blue specks)
                    q = cv2.erode(q, np.ones((2, 2)))
                k = known.astype(np.float32)
                for _ in range(24):     # carry each side on past the cell's rim
                    q2, k2 = cv2.blur(q, (3, 3)), cv2.blur(k, (3, 3))
                    g = (k == 0) & (k2 > 0)
                    q[g], k[g] = q2[g] / k2[g], 1
                pad = cv2.copyMakeBorder(q, 8, 8, 8, 8, cv2.BORDER_REPLICATE)
                pad = cv2.GaussianBlur(pad, (0, 0), 1.0)
                pad = cv2.resize(pad, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
                score.append(pad[24:24 + B, 24:24 + 2 * B] + (n == big) * 1e-4)
            side = np.argmax(np.stack(score), 0)
            if flip:
                side = side[:, ::-1]
            out = np.where(side == 0, self.fill(CLASSES[names[0]][1]), self.fill(CLASSES[names[1]][1]))
            line = LINES.get(frozenset(names))
            if line and t in RIVERS:
                line = DGREY
            if line:
                e = np.zeros_like(self.on)
                for dy, dx in ((1, 0), (0, 1), (0, -1)):
                    nb = np.roll(side, (dy, dx), (0, 1))
                    e |= (nb != side) & (side == names.index("shallow" if "shallow" in names else "grass"))
                e[0] = e[:, 0] = e[:, -1] = False
                if line == WHITE:       # surf: two more broken rows
                    e2 = e | np.roll(e, 1, 0)
                    e = (e2 | np.roll(e2, 2, 0) & (noise(self.X, self.Y, 41) < .5)) & (side == 1)
                if line == DGREY and "gravel" in names:
                    e &= noise(self.X, self.Y, 42) < .5
                out = np.where(e, line, out)
            self._p[key] = (np.where(self.on, out, 0), np.where(self.on, side == names.index("shallow"), False)
                            if "shallow" in names else np.zeros_like(self.on))
        return self._p[key]

    def edge(self, t, flip, far):       # the water's reach along the block's v = 0 / v = 48 edge
        base, f = FLAT[t]
        W = self.picture(base, bool(f) != flip)[1]
        a = [u for u in range(B) if W[min(((u + 45) if far else (u + 3)) // 2, B - 2), B + u - (45 if far else 3)]]
        return (a[0], a[-1] + 1) if a else None



# ---- ground pieces ----------------------------------------------------------
def corners(t, flip):
    c = CORNERS.get(t, "")
    return c.translate(str.maketrans("LR", "RL")) if flip else c


def rise(c):
    """the height (0..1) over the block, x and y 0..1, of a slope that raises corners c"""
    c = "".join(k for k in "TRLB" if k in c)
    X, Y = (lambda x, y: x), (lambda x, y: y)       # noqa: E731
    near = {"T": lambda x, y: np.maximum(x, y), "R": lambda x, y: np.maximum(1 - x, y), "L": lambda x, y: np.maximum(x, 1 - y), "B": lambda x, y: np.maximum(1 - x, 1 - y)}
    if len(c) == 1:
        return lambda x, y: 1 - near[c](x, y)
    if len(c) == 3:
        low = next(k for k in "TRLB" if k not in c)
        return near[low]
    return {"TR": lambda x, y: 1 - y, "TL": lambda x, y: 1 - x, "RB": X, "LB": Y}[c]


def slope(F, pic, c):           # the picture of a flat cell laid over a slope
    m = Model()
    m.fig = "floor"
    f = rise(c)

    def h(u, v):
        return .02 + LAND * np.clip(f(u / B, v / B), 0, 1)
    P = pic
    grass = np.isin(P, (GREEN, LGREEN, DGREEN)).mean() > .5

    def col(u, v, z, face, lit, eu, ev, ez):
        y, x = np.floor((eu + ev) / 2 - .5).astype(int), np.floor(eu - ev).astype(int) + B
        k = P[np.clip(y, 0, B - 2), np.clip(x, 0, 2 * B - 1)]
        k = pick(k == 0, P[np.clip(y + 1, 0, B - 2), np.clip(x, 0, 2 * B - 1)], k)
        k = pick(k == 0, GREEN if grass else P[B // 2, B], k)
        if grass:               # a side that faces the light, one that faces away
            up = h(eu, ev + .5) < h(eu, ev) - .1
            off = (h(eu + .5, ev) > h(eu, ev) + .1) | (h(eu, ev + .5) > h(eu, ev) + .1)
            k = pick(up & (k == GREEN), LGREEN, pick(up & (k == DGREEN), GREEN, k))
            k = pick(off & (k == LGREEN), GREEN, pick(off & (k == GREEN) & (noise(u, v, 45) < .3), DGREEN, k))
        return pick((face == TOPF) | (ez > h(eu, ev) - 1.3), k, earth(np.where(face == VF, u, v), z, lit))    # (no earth in its rim)
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < h(u, v)), col, (0, B, 0, B, 0, LAND + 1), False)
    return m.done()


def earth(a, z, lit):           # broken brown soil with dark clefts
    r = z // 5
    n = noise((a + 3 * (r % 2)) // 6, r, 71)
    c = pick(lit, pick(n < .35, MAROON, BROWN), pick(n < .35, BLACK, MAROON))
    cleft = ((z % 5 == 0) & (noise(a // 2, r, 72) < .6)) | (((a + 3 * (r % 2)) % 6 == 0) & (noise(a, r, 73) < .55))
    return pick(cleft, BLACK, pick(noise(a, z, 74) < .08, pick(lit, MAROON, BROWN), c))


def rocky(a, z, lit):
    n = noise(a // 4 + z // 9, z // 7, 75) * .6 + noise(a // 2, z // 3, 76) * .4
    return pick(lit, np.select([n < .3, n < .48, n < .75], [BLACK, DGREY, GREY], LGREY), np.select([n < .42, n < .7], [BLACK, DGREY], GREY))


def rubble(a, z, lit):
    r = z // 4
    n = noise((a + 2 * (r % 2)) // 4, r, 77)
    return pick(((a + 2 * (r % 2)) % 4 == 0) | (z % 4 == 0), pick(lit, DGREY, BLACK), pick(lit, pick(n < .4, GREY, LGREY), pick(n < .4, DGREY, GREY)))


CLIFFS = {"earth": earth, "rock": rocky, "rubble": rubble, "cobble": M.stone, "deep": lambda a, z, lit: pick(noise(a, z, 78) < .1, MBLUE, DBLUE)}


def column(kinds, low):         # a cell's cliff, levels low .. top
    m = Model(joins=("u-", "u+", "v-", "v+"))
    def wall(a, z, f, lit):     # noqa: E306
        c = np.zeros(np.shape(a), int)
        for i, k in enumerate(kinds):
            c = pick(z // LAND == i, CLIFFS[k](a, z + LAND * low, lit), c)
        return pick((a == 0) & (f == UF) | (a == B - 1) & (f == VF), pick(noise(z, 0, 79) < .7, BLACK, c), c)     # its front corner
    box(m, 0, B, 0, B, 0, LAND * len(kinds), wall, line=False)
    return m.done()


def quay(kind):                 # planks, posts along the water's side
    m = Model(joins=("v-", "v+"))
    m.fig = "floor"
    a, s = (B, -1) if kind == "far" else (0, 1)
    e = sorted((a, a + 2 * s))
    m.solid(lambda u, v, z: (u >= e[0]) & (u < e[1]) & (v >= 0) & (v < B) & (z >= 0) & (z < .5), lambda u, v, z, *_: pick(noise(u, v, 80) < .2, MBLUE, DBLUE), (*e, 0, B, 0, 1), False)
    q = sorted((a + 2 * s, a + 5 * s))
    for v in (6, 22, 38):
        m.fig = q[0] // 16 + v // 16
        box(m, *q, v, v + 3, 0, 9, lambda a, z, f, lit: pick(lit, LGREY, DGREY), lambda u, v: np.full(u.shape, WHITE))
    return m


class Land:
    def __init__(self, rom):
        self.rom = rom
        self.ab = GridAB(rom)
        words = [w for ch in range(77) for w in (self.ab.chunk_words(ch),)]
        self.M = np.array([[words[(y // 32) * 11 + x // 32][(y % 32) * 32 + x % 32] for x in range(W)] for y in range(H)], np.int64)
        self.F = Flats(self.ab)
        self._img, self._cell, self._stack = {}, {}, {}
        ids = self.M & 0x1FF
        self.house = np.isin(ids, list(M.HOUSES))
        self.low = self._grounds()

    def at(self, x, y):
        return int(self.M[y % H, x % W])

    def stack(self, t):         # the layers under a cell's own picture
        if t not in self._stack:
            self._stack[t] = [s for s, _, _ in self.ab.cells([(0, 0, t)])[0][3][:-1]]
        return self._stack[t]

    def earthen(self, t):       # how many of them, from the bottom, are ground
        n = 0
        for s in self.stack(t):
            if s not in TERRAIN:
                break
            n += 1
        return n

    def _grounds(self):         # the level a building stands on: its own ground, or the
        low = self.M >> 13      # lowest beside it (one level for all its cells)
        seen = np.zeros_like(self.house)
        for y0, x0 in zip(*np.nonzero(self.house)):
            if seen[y0, x0]:
                continue
            comp, st, gs = [], [(y0, x0)], []
            seen[y0, x0] = True
            while st:
                y, x = st.pop()
                comp.append((y, x))
                for b, a in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                    b, a = b % H, a % W
                    if not self.house[b, a]:
                        gs.append(self.floor(a, b))
                    elif not seen[b, a]:
                        seen[b, a] = True
                        st.append((b, a))
            g = min(gs) if gs else 0
            for y, x in comp:
                t = int(self.M[y, x])
                low[y, x] = max(self.earthen(t), min(g, t >> 13))
        return low

    def floor(self, x, y):      # the lowest level of a cell's ground
        t = self.at(x, y)
        return (t >> 13) + ((t & 0x1FF) in CUBES)

    def base(self, x, y):       # the level its cliff reaches
        t, n = self.at(x, y), t_id(self.at(x, y))
        if n in M.HOUSES:
            return int(self.low[y % H, x % W])
        if n == 0x0B2:          # (its trunk is a level of its own)
            return self.earthen(t)
        if n in FALLS:
            return self.basin(x, y)
        return self.floor(x, y)

    def basin(self, x, y):      # the level a fall drops to
        t = self.at(x, y)
        a, b = (x + 1, y) if t >> 12 & 1 else (x, y + 1)
        return min(self.floor(a, b), t >> 13)

    def edge_level(self, x, y, side):       # the ground's level along a side (its lower corner)
        t = self.at(x, y)
        c = corners(t & 0x1FF, t >> 12 & 1)
        return self.floor(x, y) + all(k in c for k in {"u-": "TL", "u+": "RB", "v-": "TR", "v+": "LB"}[side])

    def under(self, x, y, among):
        n = {}
        for b in range(y - 2, y + 3):
            for a in range(x - 2, x + 3):
                k = t_id(self.at(a, b))
                k = CUBES.get(k, STANDS.get(k, k))
                if k in among:
                    n[k] = n.get(k, 0) + (3 if abs(b - y) + abs(a - x) == 1 else 1)
        return max(n, key=lambda k: (n[k], -k)) if n else among[0]

    def joins(self, x, y, g):
        t, s = self.at(x, y), ""
        fam = M.HOUSES if t_id(t) in M.HOUSES else M.SMALL
        for n, a, b in (("u-", x - 1, y), ("u+", x + 1, y), ("v-", x, y - 1), ("v+", x, y + 1)):
            q = self.at(a, b)
            if t_id(q) in fam and fam[t_id(q)][0] is fam[t_id(t)][0] and q >> 13 == t >> 13 and self.base(a, b) == g:
                s += {"u-": "v-", "u+": "v+", "v-": "u-", "v+": "u+"}[n] if t >> 12 & 1 else n
        return "".join(sorted(s[i:i + 2] for i in range(0, len(s), 2)))

    def cell(self, x, y):
        """-> [(lift px, figure level, piece key)] of a cell, back to front"""
        x, y = x % W, y % H
        if (x, y) in self._cell:
            return self._cell[x, y]
        t = self.at(x, y)
        n, h, f = t & 0x1FF, t >> 13, t >> 12 & 1
        if n in DROWNED:                # one-off shores and river bits: open water
            n = self.under(x, y, (SEA, DEEP))
            t = t & 0xE000 | n
        g = self.base(x, y)
        out = []
        low = min(g, *(min(self.floor(a, b), self.base(a, b)) for a, b in ((x + 1, y), (x, y + 1))))
        if low < g:
            kinds = [TERRAIN.get(s, "earth") for s in self.stack(t)]
            kinds = (kinds + ["earth"] * 9)[:g] if n not in FALLS else ["rock"] * g
            out.append((LAND * low, g, ("cliff", tuple(kinds[low:]), low)))
        put = lambda key, z=g, lv=g: out.append((LAND * z, lv, key))      # noqa: E731
        c = corners(n, f)
        if n in M.HOUSES:
            put(("field", GRAVEL if n == 0x08A else self.under(x, y, (GRASS, SAND, COBBLE, GRAVEL, DOCK, 0x024, 0x0D5))))
            put(("piece", n, bool(f), h - g, self.joins(x, y, g), None))
        elif n == 0x11C:                # stairs: the game's own on the third that
            put(("field", self.under(x, y, (COBBLE, GRASS))))   # climbs, cobbles
            put(("native", t & 0x1FFF, "back"))     # on the other two
        elif n in (0x0F0, 0x0F1):       # fountains: the game's own, 3 x 3
            put(("field", COBBLE))
            put(("native", t & 0x1FFF))
        elif n in M.SMALL:
            if n in (0x046, 0x047):
                put(("flat", 0x030, not f))
            else:
                put(("field", self.under(x, y, (SEA, DEEP))))
            put(("piece", n, bool(f), 0, "", None), g, g + (n in (0x049, 0x04A)))
        elif n in FALLS:
            put(("field", SEA))
            put(("piece", "cascade", bool(f), LAND * (h + 1 - g), "", FALLS[n]))
        elif n == FOAM:
            d = []
            for dx, dy in ((-1, 0), (0, -1)):
                i = next((i for i in range(1, 4) if t_id(self.at(x + i * dx, y + i * dy)) in FALLS), 10)
                d.append(i - 1)
            put(("field", SEA))
            put(("piece", "mist", False, 0, "", tuple(d)))
        elif n in FLAT:
            put(("flat", n, bool(f)) if not c else ("slope", n, bool(f)))
            if n in (0x040, 0x041):
                put(("piece", n, bool(f), 0, "", None))
        elif n in CORNERS and n not in M.NATURE:
            put(("slope", n, bool(f)))
        elif n in CUBES:
            put(("field", CUBES[n]))
        elif n in NATIVE:
            put(("field", self.under(x, y, (GRASS, SAND, SEA)) if NATIVE[n] == GRASS else NATIVE[n]))
            put(("native", t & 0x1FFF))
        elif n in QUAYS:
            put(("field", DOCK))
            put(("quay", QUAYS[n], bool(f)))
        elif n in M.NATURE:
            if n == 0x05B:
                put(("field", SEA))
                put(("native", 0x0B6))
            elif n not in (0x1EC, 0x1ED):
                put(("field", STANDS.get(n) if n in STANDS else self.under(x, y, (GRASS, SAND, SEA, 0x024, COBBLE))))
            put(("piece", n, bool(f), h - g if n == 0x0B2 else 0, "", None))
        else:
            put(("field", n))
        if n in RIVERS:                 # a river that steps down falls there
            for a, b, e, s, fl in ((x, y + 1, "v+", "v-", False), (x + 1, y, "u+", "u-", True)):
                q = self.at(a, b)
                if t_id(q) not in WATER:
                    continue
                top, d = self.edge_level(x, y, e), self.edge_level(a, b, s)
                r = self.F.edge(n, bool(f) != fl, True) if d < top else None        # (along the turned edge)
                if r:
                    out.append((LAND * top, d, ("piece", "step", fl, LAND * (top - d), "", r)))
        self._cell[x, y] = out
        return out

    def image(self, key, phase):
        """-> index image, nearness (u + v, the larger in front), figures' depth, stands-up flag, x, y"""
        moving = key[0] == "native" or key[0] == "piece" and (key[1] in ("cascade", "step", "mist") or key[1] in (0x09E, 0x09F, 0x0A8, 0x0A9, 0x0AB, 0x0F0, 0x0F1))
        k = (key, phase if moving else 0)
        if k in self._img:
            return self._img[k]
        kind = key[0]
        if kind == "piece":
            r = M.piece(key[1], key[2], key[3], phase, key[4], key[5])
        elif kind == "cliff":
            r = column(key[1], key[2])
        elif kind == "quay":
            m = quay(key[1])
            r = m.done()
            if key[2]:
                r = (r[0][:, ::-1], r[1][:, ::-1], r[2][:, ::-1], r[3][:, ::-1], -(r[4] + r[0].shape[1]), r[5])
        elif kind == "slope":
            n, f = key[1:]
            if n in FLAT:
                b, m = FLAT[n]
                pic = self.F.picture(b, bool(m) != f)[0]
            else:
                pic = self.F.fill(GRASS if n < 0x10 else SAND)
            P, d, fig, up, ix, iy = (np.pad(q, ((1, 0), (0, 0))) if np.ndim(q) else q for q in slope(self.F, pic, corners(n, f)))
            j = np.flatnonzero(P.any(0))        # one row more at its back edge: the cliff behind it showed there
            i = (P[:, j] > 0).argmax(0)
            for q in (P, d, fig, up):
                q[i - 1, j] = q[i, j]
            d[i - 1, j] += 4
            r = P, d, fig, up, ix, iy - 1
        elif kind == "native":
            C, (ox, oy) = self.ab.render([(x, y, key[1]) for x in range(3) for y in range(3)
                                        if len(key) < 3 or not (x if key[1] >> 12 & 1 else y)], phase, True)
            on = (self.ab.own >= 0) & (C > 0)
            a, b = np.flatnonzero(on.any(1)), np.flatnonzero(on.any(0))
            sl = (slice(a[0], a[-1] + 1), slice(b[0], b[-1] + 1))
            d = np.where(on, self.ab.own - OWN0, 0)[sl].astype(np.int16)
            r = (np.where(on, C, 0)[sl], 16 * d + 24, d, (self.ab.lvl[sl] == 15).astype(np.uint8), b[0] + ox - 56, a[0] + oy - 88)
        else:                           # flat ground
            if kind == "field":
                P = np.where(self.F.on, self.F.fill(key[1]), 0)
            else:
                b, m = FLAT[key[1]]
                P = self.F.picture(b, bool(m) != key[2])[0]
            Y, X = self.F.Y, self.F.X
            u, v = np.clip((Y * 2 + 1 + X) // 2, 0, B - 1), np.clip((Y * 2 - X) // 2, 0, B - 1)
            d = (u // 16 + v // 16).astype(np.int16)
            r = (P, (2 * Y + 1).astype(np.int16), d, np.zeros(P.shape, np.uint8), -B, 0)
        if kind in ("field", "flat", "slope", "cliff"):       # (land hides as one cell: its middle's depth)
            r = (*r[:2], np.full_like(r[2], 2), *r[3:])
        self._img[k] = r
        return r

    def band(self, x0, y0, w, h, phase=0):
        """the world picture at cell-space x0, y0 (tools/ow_atlas.py), w x h
        -> image, figure depths (+ OWN0, -1 none), figure levels"""
        C = np.zeros((h, w), np.uint8)
        Z, O = np.full((h, w), -32768, np.int16), np.full((h, w), -1, np.int16)
        L = np.zeros((h, w), np.uint8)
        px, py = x0 - 56, y0 - 89           # from cell (0, 0)'s back corner
        for s in range(int(np.floor(py / E)) - 2, (py + h + 9 * E + 80) // E + 1):
            d0, d1 = (px - 80) // B, (px + w + 80) // B + 1
            for d in range(d0 + (d0 + s) % 2, d1 + 1, 2):
                x, y = (s + d) // 2, (s - d) // 2
                if not (-9 <= x < W + 9 and -9 <= y < H + 9):
                    continue
                for z, lv, key in self.cell(x, y):
                    img, near, fig, up, ix, iy = self.image(key, phase)
                    X, Y = B * d + ix - px, E * s + iy - z - py
                    ih, iw = img.shape
                    a, b, c, e = max(0, -Y), min(ih, h - Y), max(0, -X), min(iw, w - X)
                    if a >= b or c >= e:
                        continue
                    img = img[a:b, c:e]
                    sl = (slice(Y + a, Y + b), slice(X + c, X + e))
                    dep = near[a:b, c:e] + B * s + 2 * z    # (lifted: nearer on the same line of sight)
                    m = (img > 0) & (dep >= Z[sl])
                    C[sl][m], Z[sl][m] = img[m], dep[m]
                    O[sl][m] = (fig[a:b, c:e] + 3 * s + OWN0)[m]
                    L[sl][m] = np.where((up[a:b, c:e] > 0) & (key[0] in ("piece", "native", "quay")), 15, lv)[m]
        return C, O, L

    def view(self, x, y, w=720, h=448, phase=0):
        """the picture around the middle of game cell (x, y)"""
        z = LAND * self.base(x, y)
        return self.band(56 + B * (x - y) - w // 2, 89 + E * (x + y) + E - z - h // 2, w, h, phase)[0]


def t_id(t):
    return t & 0x1FF


if __name__ == "__main__":
    from PIL import Image
    import render_tiles
    if sys.argv[1] == "corners":
        T = bytearray(512)              # bit 0 T, 1 R, 2 L, 3 B
        for t, c in CORNERS.items():
            T[t] = sum(1 << "TRLB".index(q) for q in c)
        print("\n".join("\tdc.b\t" + ",".join("$%02X" % (T[i + j] | T[i + j + 1] << 4) for j in range(0, 32, 2)) for i in range(0, 512, 32)))
    else:
        rom = (Path(__file__).resolve().parents[1] / "rop-original.gen").read_bytes()
        pal = np.array(render_tiles.get_palette(rom, 10), np.uint8)[:, :3]
        q = int(sys.argv[4]) if len(sys.argv) > 4 else 1
        Image.fromarray(pal[Land(rom).view(int(sys.argv[1]), int(sys.argv[2]))].repeat(q, 0).repeat(q, 1)).save(sys.argv[3])
