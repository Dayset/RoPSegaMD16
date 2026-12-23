#!/usr/bin/env python3
"""New art for the 9x overworld: one 3x3 piece instead of nine small ones.

The 9x world (tools/xk_world.py spread) repeats a game cell on its 3x3
display cells. Plain ground may repeat; a house, wall, bridge, road edge,
river bank or waterfall may not. Here such a cell is a small 2.5D model,
48 x 48 ground units (u right-down, v left-down) and z up, 3 times the
original cell each way, seen exactly as the game sees it:

  screen x = u - v,  screen y = (u + v) / 2 - z

Every screen pixel takes one ray, one hit, one palette index: no smoothing,
no blending, no resampling, so edges are clean 2:1 pixel steps and the
texture keeps the grain of the original art. Light comes from the left on
every piece (a mirrored cell is the model turned, not the picture flipped).

Flat cells (roads, rivers, shores) are redrawn instead: the outline between
their materials is scaled 3 times, then each side is filled with the game's
own ground cells at normal size.

  python3 tools/x9_models.py sheet out.png          every model, original x3 beside it
  python3 tools/x9_models.py place X Y out.png      9x place: old rules | models
"""
import collections
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import OWN0, GridAB  # noqa: E402
import xk_world  # noqa: E402

DBLUE, MBLUE, DGREEN, LBLUE, GREEN, MAROON, DGREY, LGREEN, GREY, BROWN, LGREY, RED, BLACK, YELLOW, WHITE = range(1, 16)
B = 48                          # a block: 3 display cells of 16
E = 24                          # a building level: 3 x 8 px
PX, UP = 72, 330                # canvas: x -PX..PX-1, y -UP..B+7
TOPF, VF, UF = 0, 1, 2          # hit faces: top, front (v) and end (u) walls


# ---- textures: whole units in, palette index out ---------------------------
def noise(a, b, s=0):
    x = (np.asarray(a, np.int64) % 48 * 7919 + np.asarray(b, np.int64) * 104729 + s * 15485863 + 12345) & 0x7FFFFFFF
    x = (x ^ (x >> 7)) * 48271 & 0x7FFFFFFF
    x = (x ^ (x >> 11)) * 69621 & 0x7FFFFFFF
    return (x >> 8 & 1023) / 1024


def pick(cond, a, b):
    return np.where(cond, a, b)


def plaster(a, z, lit):
    n = noise(a // 2, z, 1)
    return pick(lit, pick(n < .04, LGREY, WHITE), pick(n < .05, GREY, LGREY))


def stone(a, z, lit):           # courses of 6, blocks of 12
    r = z // 6
    joint = (z % 6 == 0) | ((a + 6 * (r % 2)) % 12 == 0)
    n = noise((a + 6 * (r % 2)) // 12, r, 2)
    c = pick(lit, pick(n < .2, GREY, LGREY), pick(n < .25, DGREY, GREY))
    dots = joint & (noise(a, z, 3) < .75)
    return pick(dots, pick(lit, GREY, DGREY), c)


def timber(a, z, lit):          # upright boards of 6
    c = pick(lit, BROWN, MAROON)
    c = pick(a % 6 == 0, pick(lit, MAROON, BLACK), c)
    return pick((a % 6 == 3) & (noise(a, z // 3, 4) < .25), pick(lit, MAROON, BLACK), c)


def pillars(a, z, lit):         # the cathedral's ribbed wall
    k = a % 12
    return np.select([k < 2, k < 4, k == 8], [WHITE, pick(lit, LGREY, GREY), pick(lit, GREY, DGREY)],
                     pick(lit, LGREY, GREY))


def tiles(a, d, lit):           # roof tiles: courses of 4 down the slope, joints of 6
    r = d // 4
    j = (a + 3 * (r % 2)) % 6 == 0
    c = pick(lit, BROWN, MAROON)
    dk = pick(lit, MAROON, BLACK)
    return pick((d % 4 == 3) & (noise(a // 2, r, 5) < .6) | j & (d % 4 == 2), dk, c)


def dark_tiles(a, d, lit):
    c = tiles(a, d, False)
    return pick((c == MAROON) & (noise(a, d, 6) < .16) & lit, BROWN, c)


def thatch(a, d, lit):
    n = noise(a, d // 3, 7)
    c = pick(n < .10, BROWN, pick(lit, YELLOW, pick(n > .86, BROWN, YELLOW)))
    return pick((d % 12 == 11) & (noise(a, d, 8) < .5), BROWN, c)


def slate(a, d, lit):
    r = d // 4
    return pick((d % 4 == 3) | ((a + 3 * (r % 2)) % 6 == 0) & (d % 4 == 2), pick(lit, GREY, BLACK), DGREY)


def check(c1, c2):              # the red town's chequered roofs
    return lambda a, d, lit: pick((a + d) % 2 == 0, pick(lit, YELLOW, c1), pick(lit, c1, c2))


def planks(a, b):               # deck boards across a, 4 wide, staggered ends
    r = b // 4
    c = pick((b % 4 == 0) & (noise(a, b, 9) < .85), MAROON, BROWN)
    c = pick(((a + 11 * r) % 24 == 0) & (b % 4 > 0), MAROON, c)
    return c


def flatgrey(a, z, lit):
    n = noise(a, z, 10)
    return pick(lit, pick(n < .03, GREY, LGREY), pick(n < .04, DGREY, GREY))


def fall(a, z, ph):             # falling water: streaks, moving down with the phase
    s = noise(a, 0, 11)
    y = (z + (4 if ph else 0) + (s * 8).astype(np.int64)) % 8
    n = noise(a, y, 12)
    return np.select([n < .22, n < .34, n < .72], [WHITE, DBLUE, LBLUE], MBLUE)


# ---- openings: (a0, a1, z0, z1) in wall units, painted over a wall texture --
def opening(c, a, z, a0, a1, z0, z1, fill, frame=None, arch=False):
    m = (a >= a0) & (a < a1) & (z >= z0) & (z < z1)
    if arch:
        r = (a1 - a0) / 2
        m &= (z < z1 - r) | ((a + .5 - a0 - r) ** 2 + (z + .5 - z1 + r) ** 2 <= r * r)
    if frame is not None:
        g = (a >= a0 - 1) & (a < a1 + 1) & (z >= z0 - 1) & (z < z1 + 1)
        if arch:
            r = (a1 - a0) / 2 + 1
            g &= (z < z1 + 1 - r) | ((a + .5 - a0 + 1 - r) ** 2 + (z + .5 - z1 - 1 + r) ** 2 <= r * r)
        c = pick(g, frame, c)
    return pick(m, fill, c)


def glass(c, a, z, a0, a1, z0, z1, frame=BLACK):    # a blue pane with a glint and a cross bar
    c = opening(c, a, z, a0, a1, z0, z1, pick((a - a0) - (z - z0) == 0, WHITE, pick(z < (z0 + z1) // 2, MBLUE, LBLUE)), frame)
    return opening(c, a, z, (a0 + a1) // 2, (a0 + a1) // 2 + 1, z0, z1, frame)


def slits(c, a, z, lit, top=99, w=5, at=(10, 33)):  # a level's windows
    y = z % E
    for x in at:
        c = opening(c, a, y, x, x + w, 7, 18, BLACK, None)
        c = opening(c, a, y, x - 1, x + w + 1, 5, 7, pick(lit, LGREY, GREY))
    return c


# ---- the model -------------------------------------------------------------
class Model:
    """solids seen along the game's line of sight; the nearest hit wins"""

    def __init__(self, flip=False, phase=0, joins=""):
        self.flip, self.phase, self.joins = flip, phase, joins
        self.Y, self.X = np.mgrid[-UP:B + 8, -PX:PX]
        s = self.X.shape
        self.w = np.full(s, -1e9)               # u + v of the hit: nearer is larger
        self.C = np.zeros(s, np.uint8)
        self.u, self.v, self.z = np.zeros(s), np.zeros(s), np.zeros(s)
        self.id = np.zeros(s, np.int16)
        self.lines = {}
        self.n = 0

    def solid(self, inside, colour, box, line=True):
        """inside(u, v, z); colour(u, v, z whole units, face, lit, exact u, v, z);
        box = u0, u1, v0, v1, z0, z1. In model axes: a mirrored cell swaps u, v"""
        self.n += 1
        self.lines[self.n] = line
        u0, u1, v0, v1, z0, z1 = box
        if self.flip:
            u0, u1, v0, v1 = v0, v1, u0, u1
        x0, x1 = max(int(u0 - v1) - 1, -PX), min(int(u1 - v0) + 2, PX)
        y0, y1 = max(int((u0 + v0) / 2 - z1) - 2, -UP), min(int((u1 + v1) / 2 - z0) + 2, B + 8)
        sl = (slice(y0 + UP, y1 + UP), slice(x0 + PX, x1 + PX))
        D, S = self.X[sl] + .5, self.Y[sl] + 1 - 1 / 128
        f = (lambda u, v, z: inside(v, u, z)) if self.flip else inside
        at = lambda w: ((w + D) / 2, (w - D) / 2, w / 2 - S)            # noqa: E731
        hit = np.full(D.shape, -1e9)
        for w in np.arange(u1 + v1 + 1, u0 + v0 - 1, -1.0):
            m = (hit < -1e8) & f(*at(np.full(D.shape, w)))
            hit[m] = w
        ok = hit > -1e8
        lo, hi = hit.copy(), hit + 1            # lo inside, hi outside
        for _ in range(12):
            mid = (lo + hi) / 2
            m = f(*at(mid)) & ok
            lo, hi = np.where(m, mid, lo), np.where(m, hi, mid)
        ok &= lo > self.w[sl] + 1e-6
        ui, vi, zi = at(lo)
        uo, vo, zo = at(hi)
        top = ~f(ui, vi, zo)
        lf = ~top & ~f(ui, vo, zi)              # the wall facing front-left
        rt = ~top & ~lf & ~f(uo, vi, zi)        # (none of the three: a slope)
        face = np.where(lf | rt, np.where(lf != self.flip, VF, UF), TOPF)
        mu, mv = (vi, ui) if self.flip else (ui, vi)
        fl = lambda x: np.floor(x + 1 / 64).astype(np.int64)             # noqa: E731
        c = colour(fl(mu), fl(mv), fl(zi), face, lf, mu, mv, zi)
        c = np.broadcast_to(c, D.shape)
        ok &= c > 0                             # (0: a hole)
        for dst, src in ((self.w, lo), (self.C, c), (self.u, ui), (self.v, vi), (self.z, zi)):
            dst[sl][ok] = src[ok]
        self.id[sl][ok] = self.n

    def dot(self, u, v, z, rows, colours):      # a small upright picture at a point
        if self.flip:
            u, v = v, u
        x0, y0 = int(u - v) - len(rows[0]) // 2, int((u + v) / 2 - z) - len(rows)
        self.n += 1
        self.lines[self.n] = False
        for j, r in enumerate(rows):
            for i, ch in enumerate(r):
                if ch in colours:
                    p = (y0 + j + UP, x0 + i + PX)
                    if u + v >= self.w[p]:
                        self.w[p], self.C[p], self.u[p], self.v[p], self.z[p], self.id[p] = \
                            u + v, colours[ch], u, v, z + len(rows) - j, self.n

    def done(self):
        """black line on every edge that stands out from what is behind it,
        but not where the same building goes on in the next block"""
        C, w = self.C.copy(), self.w
        on = w > -1e8
        edge = np.zeros_like(on)
        for dy, dx in ((-1, 0), (0, -1), (0, 1)):
            nw = np.roll(w, (-dy, -dx), (0, 1))
            ni = np.roll(self.id, (-dy, -dx), (0, 1))
            edge |= on & (ni != self.id) & (nw < w - 3)
        edge &= np.isin(self.id, [k for k, v in self.lines.items() if v]) & (self.z > 1.5)
        u, v = (self.v, self.u) if self.flip else (self.u, self.v)
        for side, m in (("u-", u < 2), ("u+", u > B - 2), ("v-", v < 2), ("v+", v > B - 2)):
            if side in self.joins:
                edge &= ~m
        C[edge] = BLACK
        cell = np.clip(self.u // 16, 0, 2) + np.clip(self.v // 16, 0, 2)
        if not on.any():
            on = on | (self.X == 0) & (self.Y == 0)     # (an empty piece: one clear pixel)
        r, c = np.flatnonzero(on.any(1)), np.flatnonzero(on.any(0))
        sl = (slice(r[0], r[-1] + 1), slice(c[0], c[-1] + 1))
        return (np.where(on, C, 0)[sl], cell[sl].astype(np.int16), np.where(self.z > 1.5, 1, 0)[sl].astype(np.uint8),
                c[0] - PX, r[0] - UP)


# ---- building parts ----------------------------------------------------------
def box(m, u0, u1, v0, v1, z0, z1, wall, top=None, line=True):
    """wall(a, z, face, lit) -> index; a runs along the wall"""
    def col(u, v, z, f, lit, *_):
        a = np.where(f == VF, u, v)
        c = wall(a, z, f, lit)
        t = top(u, v) if top else c
        return np.where(f == TOPF, t, c)
    m.solid(lambda u, v, z: (u >= u0) & (u < u1) & (v >= v0) & (v < v1) & (z >= z0) & (z < z1),
            col, (u0, u1, v0, v1, z0, z1), line)


def mat(t, *cuts):              # a wall texture with openings: cuts(c, a, z, f, lit)
    def w(a, z, f, lit):
        c = t(a, z, lit)
        for k in cuts:
            c = k(c, a, z, f, lit)
        return c
    return w


def on(face, fn):               # an opening on one face only
    return lambda c, a, z, f, lit: np.where(f == face, fn(c, a, z, lit), c)


def gable(m, z0, ridge, rise, tex, end, axis="u", u0=0, u1=B, v0=0, v1=B, over=0, line=True, curve=False, eave=1):
    """a two-sided roof, its ridge along `axis` at `ridge` across it; end:
    texture of the gable triangle (a, z, face, lit)"""
    lo, hi = (v0, v1) if axis == "u" else (u0, u1)
    s0, s1 = rise / max(ridge - lo, 1e-6), rise / max(hi - ridge, 1e-6)

    def h(c):
        d = np.where(c < ridge, (ridge - c) * s0, (c - ridge) * s1) / rise
        return z0 + rise * (np.sqrt(np.clip(1 - d * d, 0, 1)) if curve else 1 - d)

    def inside(u, v, z):
        c = v if axis == "u" else u
        return (u >= u0 - over * (axis == "v")) & (u < u1 + over * (axis == "v")) & (v >= v0 - over * (axis == "u")) \
            & (v < v1 + over * (axis == "u")) & (z >= z0 - 1 - over * max(s0, s1)) & (z < h(c))

    def col(u, v, z, f, lit, eu, ev, ez):
        c, a, ec = (v, u, ev) if axis == "u" else (u, v, eu)
        d = np.abs(np.floor(ec - ridge)).astype(np.int64)
        near = ec >= ridge                      # the slope that faces us
        side = near & ((axis == "u") != m.flip)     # and faces the light
        r = np.where(near, tex(a, d, side), pick(tex(a, d, False) == BLACK, BLACK, MAROON if tex is tiles else tex(a, d, False)))
        r = pick(d == 0, BLACK, r)
        isend = f == (UF if axis == "u" else VF)
        e = end(c, z, f, lit)
        e = pick(z >= np.floor(h(ec)) - 2, BLACK, e)
        return np.where(isend, e, r)
    m.solid(inside, col, (u0 - over, u1 + over, v0 - over, v1 + over, z0 - 1 - over * max(s0, s1), z0 + rise), line)


def corner(m, z0, rise, tex, r=16):             # the roof turns: a hip at the front corner
    def h(u, v):
        d = np.maximum(u, v) - r
        return z0 + rise * np.where(d >= 0, 1 - d / (B - r), 1 - np.minimum(r - u, r - v) / r)

    def col(u, v, z, f, lit, eu, ev, ez):
        d = np.maximum(eu, ev) - r
        L = (ev > eu) != m.flip                 # the slope facing front-left
        c = tex(np.where(ev > eu, u, v), np.abs(np.floor(d)).astype(np.int64), L & (d >= 0))
        return pick((np.abs(eu - ev) < .8) & (d >= 0) | (np.floor(d) == 0), BLACK, c)
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= z0 - 1) & (z < h(u, v)),
            col, (0, B, 0, B, z0 - 1, z0 + rise))


def hip(m, z0, rise, tex, over=2, u0=0, u1=B, v0=0, v1=B):
    cu, cv, r = (u0 + u1) / 2, (v0 + v1) / 2, (u1 - u0) / 2 + over
    def col(u, v, z, f, lit, eu, ev, ez):       # noqa: E306
        fu, fv = np.abs(eu - cu), np.abs(ev - cv)
        front = np.where(fv >= fu, ev >= cv, eu >= cu)
        L = (fv >= fu) != m.flip                # (faces front-left)
        a = np.where(fv >= fu, u, v)
        d = np.floor(np.maximum(fu, fv)).astype(np.int64)
        c = tex(a, d, front & L)
        c = pick(~front, BLACK, c)
        c = pick(z < z0 + 1, BLACK, c)
        return pick((np.abs(fu - fv) < .75) & (d > 1), BLACK, c)
    m.solid(lambda u, v, z: (z >= z0 - 1) & (z < z0 + rise * (1 - np.maximum(np.abs(u - cu), np.abs(v - cv)) / r))
            | (z >= z0 - 1) & (z < z0 + .9) & (np.maximum(np.abs(u - cu), np.abs(v - cv)) < r),
            col, (u0 - over, u1 + over, v0 - over, v1 + over, z0 - 1, z0 + rise))


def plane(m, za, zb, axis, tex, end, z0=0):
    """a lean-to: its top runs from za (at 0) to zb (at 48) across `axis`"""
    h = lambda c: za + (zb - za) * c / B         # noqa: E731

    def col(u, v, z, f, lit, eu, ev, ez):
        c, a, ec = (v, u, ev) if axis == "v" else (u, v, eu)
        up = zb < za                            # slopes down toward us
        r = tex(a, np.floor(ec).astype(np.int64), up and (axis == "v") != m.flip)
        e = end(np.where(f == VF, u, v), z, f, lit)
        e = pick(z >= np.floor(h(ec)) - 2, BLACK, e)
        return np.where(f == (UF if axis == "v" else VF), e, np.where((f == TOPF) | np.array(up), r, e))
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= z0) & (z < h(v if axis == "v" else u)),
            col, (0, B, 0, B, z0, max(za, zb)))


def merlons(m, z, tex, sides, h=8, t=4):        # battlements on some sides
    w = mat(tex)
    for s in sides:
        r = {"v+": (0, B, B - t, B), "v-": (0, B, 0, t), "u+": (B - t, B, 0, B), "u-": (0, t, 0, B)}[s]
        box(m, *r, z, z + h - 4, w)
        for k in range(0, B, 12):
            q = (k + 3, k + 9) + r[2:] if s[0] == "v" else r[:2] + (k + 3, k + 9)
            box(m, *q, z + h - 4, z + h, w)


def posts(m, pts, z0, z1, c1=LGREY, c2=GREY, t=2):
    for u, v in pts:
        box(m, u, u + t, v, v + t, z0, z1, lambda a, z, f, lit: pick(lit, c1, c2), lambda u, v: np.full(u.shape, c1))


# ---- the pieces: k = whole levels under the cell's own ----------------------
def white_house(m, k, kind):
    top = E * (k + 1)
    w = [lambda c, a, z, f, lit: slits(c, a, z, lit)]
    if kind == "door":          # an arched door on its end wall
        w = [on(VF, lambda c, a, z, lit: slits(c, a, z + 99 * (z < E), lit)),
             on(UF, lambda c, a, z, lit: slits(c, a, z, lit)),
             on(VF, lambda c, a, z, lit: opening(c, a, z, 15, 33, 0, 21, BLACK, GREY, True))]
    w.append(lambda c, a, z, f, lit: pick(z >= top - 2, BLACK, c))
    box(m, 0, B, 0, B, 0, top, mat(plaster, *w))
    end = mat(plaster)
    if kind == "corner":
        corner(m, top, 16, tiles)
    elif kind == "door":
        gable(m, top, 16, 16, tiles, end, "v")
    else:
        gable(m, top, 16, 16, tiles, end, "u")


def stone_house(m, k, kind):
    top = E * (k + 1)
    cuts = [on(VF, lambda c, a, z, lit: opening(c, a, z % E, 9, 17, 8, 17, BLACK, DGREY)),
            on(VF, lambda c, a, z, lit: opening(c, a, z % E, 30, 38, 8, 17, BLACK, DGREY))]
    if kind == "door":
        cuts += [on(UF, lambda c, a, z, lit: opening(c, a, z, 6, 24, 0, 21, BLACK, BLACK, True)),
                 on(UF, lambda c, a, z, lit: opening(c, a, z, 31, 39, 8, 17, BLACK, DGREY)),
                 on(UF, lambda c, a, z, lit: pick(z >= E, opening(c, a, z % E, 9, 17, 8, 17, BLACK, DGREY), c))]
    else:                       # a wooden balcony on the end wall
        cuts += [on(UF, lambda c, a, z, lit: opening(c, a, z % E, 8, 40, 8, 19, BLACK, DGREY)),
                 on(UF, lambda c, a, z, lit: opening(c, a, z, 18, 31, 0, 19, BLACK, DGREY, True) if k else c),
                 on(UF, lambda c, a, z, lit: pick((a >= 6) & (a < 42) & (z % E >= 5) & (z % E < 13)
                                                  & ((z % E == 12) | (z % E == 5) | (a % 4 == 0)) & (z >= E * k), LGREY, c))]
    box(m, 0, B, 0, B, 0, top, mat(stone, *cuts))
    hip(m, top, 24, tiles)


def tower(m, k, kind):          # city wall towers
    top = E * (k + 1)
    body = mat(stone, lambda c, a, z, f, lit: pick((a < 4) | (a >= B - 4), pick((z // 6 + (a < 4)) % 2 == 0, pick(lit, WHITE, LGREY), pick(lit, GREY, DGREY)), c),
               lambda c, a, z, f, lit: opening(c, a, z % E, 22, 26, 6, 18, BLACK))
    base = top - E if kind != "flag" else top
    if base > 0:
        box(m, 0, B, 0, B, 0, base, body)
    if kind == "flag":
        box(m, 0, B, 0, B, base - 1, top + 1, mat(stone), lambda u, v: tiles(u, v, True))
        merlons(m, top + 1, stone, ("v-", "u-", "v+", "u+"))
        box(m, 22, 26, 22, 26, top, top + 48, lambda a, z, f, lit: np.where(lit, DGREY, BLACK), line=False)
        box(m, 21, 27, 21, 27, top + 48, top + 52, lambda a, z, f, lit: np.where(lit, YELLOW, BROWN))
        ph = 3 if m.phase else 0

        def flag(u, v, z):
            s = u - v if not m.flip else v - u
            wave = 2.5 * np.sin((s + ph * 3) / 5)
            return (np.abs(u + v - 48) < 1.5) & (s > 2) & (s < 42) & (z > top + 24 + wave) & (z < top + 45 + wave)
        m.solid(flag, lambda u, v, z, f, lit, eu, ev, ez: np.where(
            np.sin(((eu - ev) * (-1 if m.flip else 1) + ph * 3) / 5 + .9) > .2, LBLUE, np.where(np.sin(((eu - ev) * (-1 if m.flip else 1) + ph * 3) / 5 + .9) > -.6, MBLUE, DBLUE)),
            (0, B, 0, B, top + 18, top + 50))
        return
    box(m, -2, B + 2, -2, B + 2, base, base + 3, mat(stone, lambda c, a, z, f, lit: np.where(lit, DGREY, BLACK)))
    box(m, -2, B + 2, -2, B + 2, base + 3, top, mat(stone, *[
        (lambda x: lambda c, a, z, f, lit: opening(c, a, z - base, x, x + 7, 8, 17, BLACK, pick(lit, GREY, DGREY)))(x) for x in (4, 20, 37)]))
    hip(m, top, 24, tiles, 3)
    if kind == "finial":
        box(m, 21, 27, 21, 27, top + 18, top + 31, mat(stone))


def wall_walk(m, k, _):         # the city wall, its walk between two battlements
    top = E * k + 8 if k else 8
    band = lambda c, a, z, f, lit: pick((z >= top - 9) & (z < top - 6), pick(lit, DGREY, BLACK), c)         # noqa: E731
    box(m, 0, B, 0, B, 0, top, mat(stone, band), lambda u, v: tiles(u, v, True))
    merlons(m, top, stone, ("v+", "v-"), 10, 6)


def flat_house(m, k, kind):     # flat roof behind a rim
    top = E * (k + 1)
    t = plaster if kind == "white" else stone
    cuts = [lambda c, a, z, f, lit: opening(c, a, z % E, 7, 16, 8, 16, BLACK, pick(lit, GREY, DGREY)) if kind == "white" else glass(c, a, z % E, 6, 17, 8, 16)]
    cuts += [on(VF, lambda c, a, z, lit: opening(c, a, z, 27, 39, 0, 19, BLACK, DGREY)),
             on(UF, lambda c, a, z, lit: opening(c, a, z % E, 30, 39, 8, 16, BLACK, DGREY) if kind == "white" else glass(c, a, z % E, 30, 41, 8, 16))]
    box(m, 0, B, 0, B, 0, top, mat(t, *cuts), lambda u, v: slate(u, v, False))
    w = mat(plaster if kind == "white" else flatgrey)
    for r in ((0, B, 0, 4), (0, 4, 0, B), (0, B, B - 4, B), (B - 4, B, 0, B)):
        box(m, *r, top, top + 6, w, lambda u, v: np.full(u.shape, WHITE if kind == "white" else LGREY))


def thatch_house(m, k, kind):
    w0 = 12 if kind == "cottage" else 8
    if kind == "barn":          # round thatch, an open door in its stone end
        end = mat(flatgrey, lambda c, a, z, f, lit: pick((a // 6) % 2 == 0, BROWN, c),
                  lambda c, a, z, f, lit: opening(c, a, z, 15, 33, 0, 24, BLACK, MAROON, True))
        box(m, 0, B, 2, B - 2, 0, w0, end)
        gable(m, w0, 24, 30, thatch, end, "u", over=0, curve=True)
        return
    if kind == "tent":
        end = mat(flatgrey, lambda c, a, z, f, lit: pick((a > 14) & (a < 34) & (z < 26), pick(a % 5 == 0, MAROON, BROWN), c),
                  lambda c, a, z, f, lit: opening(c, a, z, 18, 30, 0, 20, BLACK, MAROON, True))
        box(m, 2, B - 2, 0, B, 0, 6, end)
        gable(m, 6, 24, 38, thatch, end, "v")
        return
    end = mat(timber, lambda c, a, z, f, lit: glass(c, a, z, 7, 16, 8, 17, MAROON),
              lambda c, a, z, f, lit: opening(c, a, z, 24, 38, 0, 20, MAROON, BLACK, True),
              lambda c, a, z, f, lit: opening(c, a, z, 35, 36, 8, 10, YELLOW))
    box(m, 1, B - 1, 0, B, 0, w0, mat(timber))
    box(m, 1, B - 1, 0, B, 0, w0 + 1, end, line=False)
    gable(m, w0, 24, 28, thatch, end, "v", curve=True)
    box(m, 14, 23, 9, 18, w0 + 18, w0 + 38, mat(stone), lambda u, v: np.full(u.shape, BLACK))
    box(m, 13, 24, 8, 19, w0 + 36, w0 + 39, mat(flatgrey), lambda u, v: pick((u > 14) & (u < 22) & (v > 9) & (v < 17), BLACK, LGREY))


def shed(m, k, _):              # grey walls with crossed beams, plank roof
    def beams(c, a, z, f, lit):
        x = np.abs((a % 24) - z) < 1.5
        y = np.abs(23 - (a % 24) - z) < 1.5
        return pick(x | y | (a % 24 == 0) | (z > E - 3), pick(lit, DGREY, BLACK), c)
    box(m, 0, B, 0, B, 0, E, mat(flatgrey, beams))
    gable(m, E, 24, 14, tiles, mat(flatgrey), "v", over=1)


def shop(m, k, kind):
    if kind == "wood":          # two floors of boards, blue panes, an arrow sign
        H = E * (k + 1)
        cuts = [on(UF, lambda c, a, z, lit: glass(c, a, z % E, 8, 17, 8, 17)), on(UF, lambda c, a, z, lit: glass(c, a, z % E, 30, 39, 8, 17)),
                on(VF, lambda c, a, z, lit: pick(z >= E, glass(c, a, z % E, 8, 17, 8, 17), c)),
                on(VF, lambda c, a, z, lit: glass(c, a, z, 32, 41, 8, 17)),
                on(VF, lambda c, a, z, lit: opening(c, a, z, 15, 28, 0, 19, BLACK, MAROON)),
                on(VF, lambda c, a, z, lit: pick((z >= E + 4) & (z < E + 20) & (a >= 24) & (a < 42) & (
                    (np.abs(z - E - 12) < 2) & (a < 36) | (a >= 32) & (np.abs(z - E - 12) <= 41 - a)), WHITE, c) if k else c)]
        box(m, 0, B, 0, B, 0, H, mat(timber, *cuts))
        gable(m, H, 16, 10, tiles, mat(timber), "u")
    elif kind == "red":
        sign = on(UF, lambda c, a, z, lit: pick((z >= 21) & (z < 25) & (a >= 6) & (a < 28), pick((a + z) % 3 == 0, MBLUE, LBLUE), c))
        door = on(UF, lambda c, a, z, lit: opening(c, a, z, 9, 23, 0, 19, pick(a == 20, YELLOW, RED), BLACK))
        lamp = lambda x: lambda c, a, z, f, lit: opening(c, a, z, x, x + 7, 9, 16, pick(noise(a, z, 13) < .15, WHITE, RED), BLACK, True)     # noqa: E731
        box(m, 0, B, 0, B, 0, E + 4, mat(timber, on(VF, lambda c, a, z, lit: lamp(8)(c, a, z, VF, lit)), on(VF, lambda c, a, z, lit: lamp(32)(c, a, z, VF, lit)),
                                         on(UF, lambda c, a, z, lit: lamp(32)(c, a, z, UF, lit)), door, sign))
        gable(m, E + 4, 24, 12, tiles, mat(timber), "u", over=1)
    else:                       # grey shop with a red awning
        box(m, 4, B - 4, 4, B - 4, 0, E, mat(stone, on(VF, lambda c, a, z, lit: opening(c, a, z, 11, 25, 7, 17, pick((a == 18) | (z == 12), BLACK, RED), BLACK)),
                                             on(UF, lambda c, a, z, lit: opening(c, a, z, 22, 36, 0, 17, pick(a % 5 == 0, MAROON, BROWN), BLACK)),
                                             on(UF, lambda c, a, z, lit: opening(c, a, z, 9, 17, 7, 16, BLACK, DGREY))))
        m.solid(lambda u, v, z: (u >= B - 4) & (u < B + 1) & (v >= 8) & (v < 40) & (z >= 23 - (u - B + 4) - 3) & (z < 23 - (u - B + 4)),
                lambda u, v, z, *_: pick(v // 4 % 2 == 0, RED, WHITE), (B - 4, B + 1, 8, 40, 14, 24))
        gable(m, E, 24, 14, slate, mat(stone), "u", 2, B - 2, 2, B - 2, over=1)


def desert_house(m, k, _):
    t = lambda a, z, lit: pick(lit, WHITE, pick(noise(a, z, 14) < .08, LGREY, YELLOW))      # noqa: E731
    box(m, 0, B, 0, B, 0, E, mat(t, lambda c, a, z, f, lit: opening(c, a, z, 16, 31, 0, 19, BLACK, MAROON, True),
                                 lambda c, a, z, f, lit: pick((a == 0) | (a == B - 1) | (z > E - 3), MAROON, c)))
    hip(m, E, 22, lambda a, d, lit: pick((a + d) % 2 == 0, YELLOW, pick(lit, WHITE, LGREY)))


def cross_house(m, k, _):
    H = E * (k + 1)
    sign = on(VF, lambda c, a, z, lit: pick((np.abs(a - 24) < 3) & (z > H - 34) & (z < H - 4) | (np.abs(z - H + 14) < 3) & (np.abs(a - 24) < 10), YELLOW,
                                            pick((np.abs(a - 24) < 4) & (z > H - 35) & (z < H - 3) | (np.abs(z - H + 14) < 4) & (np.abs(a - 24) < 11), BLACK, c)))
    box(m, 0, B, 0, B, 0, H, mat(stone, on(UF, lambda c, a, z, lit: opening(c, a, z % E, 8, 16, 8, 17, BLACK, DGREY)),
                                 on(UF, lambda c, a, z, lit: opening(c, a, z % E, 31, 39, 8, 17, BLACK, DGREY)), sign,
                                 on(VF, lambda c, a, z, lit: opening(c, a, z, 3, 13, 0, 18, BLACK, DGREY, True))))
    gable(m, H, 16, 10, tiles, mat(stone), "u")


def chapel(m, k, _):
    glasses = on(UF, lambda c, a, z, lit: opening(c, a, z, 14, 34, 9, 18, np.choose((a // 4 + z // 3) % 4, [RED, YELLOW, LBLUE, GREEN]), BLACK, True))
    door = on(VF, lambda c, a, z, lit: opening(c, a, z, 27, 39, 0, 20, BLACK, DGREY, True))
    crossm = on(VF, lambda c, a, z, lit: pick((np.abs(a - 15) < 2) & (z > 5) & (z < 33) | (np.abs(z - 24) < 2) & (np.abs(a - 15) < 8), LGREY,
                                              pick((np.abs(a - 14) < 2) & (z > 4) & (z < 32) | (np.abs(z - 23) < 2) & (np.abs(a - 14) < 8), BLACK, c)))
    box(m, 0, B, 0, B, 0, E, mat(plaster, glasses, door, crossm))
    gable(m, E, 24, 20, slate, mat(plaster, crossm), "v", curve=True)


def big_roof(m, k, kind):       # the hall that spans three cells
    if kind == "front":
        plane(m, E + 1, 1, "v", dark_tiles, mat(plaster, lambda c, a, z, f, lit: opening(c, a, z, 6, 18, 5, 14, BLACK, GREY)))
        return
    if kind == "back":
        plane(m, 1, E, "v", dark_tiles, mat(plaster, lambda c, a, z, f, lit: opening(c, a, z, 30, 42, 5, 14, BLACK, GREY)))
        return
    box(m, 0, B, 0, B, 0, E * k, mat(plaster, lambda c, a, z, f, lit: opening(c, a, z, 15, 33, 0, 21, BLACK, GREY, True)))
    gable(m, E * k, 24, 12, dark_tiles, mat(plaster, lambda c, a, z, f, lit: opening(c, a, z, 20, 28, E * k + 1, E * k + 7, BLACK, GREY)), "u")
    box(m, 6, 15, 6, 15, E * k + 2, E * k + 30, mat(stone), lambda u, v: np.full(u.shape, BLACK))
    for i in range(5):          # its smoke
        u, r = 12 + 7 * i + (3 if m.phase else 0), 5 - .5 * i
        m.solid(lambda x, y, z, u=u, r=r, i=i: ((x - u) ** 2 + (y - 11 + 5 * i) ** 2) / 1.6 + (z - E * k - 36 - 2 * i) ** 2 < r * r,
                lambda u, v, z, f, lit, *_: pick(noise(u, z, 15) < .35, LGREY, WHITE), (0, 64, -36, 24, E * k + 26, E * k + 60), False)


def cathedral(m, k, kind):
    top = E * k
    pane = lambda c, a, z, f, lit: opening(c, a, z % E, 17, 31, 0, 24, np.choose((a // 3 + z // 4) % 5, [RED, YELLOW, LBLUE, GREEN, YELLOW]), BLACK)    # noqa: E731
    if kind in ("flat", "pane"):
        box(m, 0, B, 0, B, 0, top + E, mat(pillars, *([pane] if kind == "pane" else [])), lambda u, v: flatgrey(u, v, True))
        return
    if k:
        box(m, 0, B, 0, B, 0, top, mat(pillars))
    if kind == "back":
        plane(m, top, top + E, "u", tiles, mat(pillars), max(top - 1, 0))
    else:
        plane(m, top + E + 1, top + 1, "v", tiles, mat(pillars), max(top - 1, 0))


def red_town(m, k, kind):
    top = E * k
    wall = mat(timber, on(UF, lambda c, a, z, lit: opening(c, a, z % E, 8, 18, 8, 17, BLACK)), on(UF, lambda c, a, z, lit: opening(c, a, z % E, 30, 40, 8, 17, BLACK)),
               on(VF, lambda c, a, z, lit: opening(c, a, z % E, 8, 18, 8, 17, BLACK)), on(VF, lambda c, a, z, lit: opening(c, a, z, 27, 39, 0, 19, BLACK)))
    if top:
        box(m, 0, B, 0, B, 0, top, wall)
    t = check(RED, MAROON)
    if kind == "hip":
        hip(m, top, 34, lambda a, d, lit: pick((a + d) % 2 == 0, RED, pick(lit, YELLOW, BROWN)))
    elif kind == "back":
        plane(m, top, top + E, "u", t, wall, max(top - 1, 0))
    else:
        plane(m, top + E + 1, top + 1, "v", t, wall, max(top - 1, 0))


def cube(m, k, kind):
    top = E * (k + 1)
    if kind == "wood":
        box(m, 0, B, 0, B, 0, top, mat(timber), lambda u, v: planks(u, v))
    elif kind == "gold":
        box(m, 0, B, 0, B, 0, top, mat(lambda a, z, lit: pick(lit, WHITE, pick((a + z) % 2 == 0, YELLOW, RED)), lambda c, a, z, f, lit: pick(z % E > E - 3, RED, c)),
            lambda u, v: np.full(u.shape, YELLOW))
    else:
        edge = lambda c, a, z, f, lit: pick(z % E > E - 5, pick(lit, WHITE, LGREY), pick(z % E == 0, pick(lit, GREY, BLACK), pick((a < 3) & lit, WHITE, c)))     # noqa: E731
        box(m, 0, B, 0, B, 0, top, mat(lambda a, z, lit: pick(noise(a // 2, z, 16) < .04, GREY, pick(lit, LGREY, DGREY)), edge),
            lambda u, v: pick((u < 3) | (v < 3) | (u > 44) | (v > 44), GREY, pick(noise(u, v, 17) < .04, GREY, DGREY)))


def dome(m, k, kind):           # one dome over four cells: this cell's quarter
    cu, cv = {"n": (B, B), "e": (0, B), "s": (0, 0), "w": (B, 0)}[kind]
    top = E * k
    box(m, 0, B, 0, B, 0, top + 1, mat(plaster, lambda c, a, z, f, lit: slits(c, a, z, lit)), lambda u, v: tiles(u, v, True))
    R = 42

    def ring(u, v):
        return (u - cu) ** 2 + (v - cv) ** 2
    inb = lambda u, v: (u >= 0) & (u < B) & (v >= 0) & (v < B)       # noqa: E731

    def shade(eu, ev):          # -1 left .. 1 right around the drum, screen axes
        x = (eu - cu) - (ev - cv)
        return (-x if m.flip else x) / (R * 1.41)

    def drum(u, v, z, f, lit, eu, ev, ez):
        s = shade(eu, ev)
        a = np.floor((np.arcsin(np.clip(s, -1, 1)) + 2) * 32).astype(np.int64)
        c = pick(s < .25, WHITE, pick((u + v + z) % 2 == 0, pick(s < .6, WHITE, GREY), LGREY))
        c = opening(c, a % 16, z - top, 5, 10, 7, 18, BLACK)
        return pick(z > top + 21, BLACK, c)
    m.solid(lambda u, v, z: inb(u, v) & (ring(u, v) < R * R) & (z >= top) & (z < top + 24), drum, (0, B, 0, B, top, top + 24), False)

    def roof(u, v, z, f, lit, eu, ev, ez):
        s = shade(eu, ev) - (ez - top - 24) / 60
        n = noise(u, v, 18)
        return pick(ez < top + 25, BLACK, pick(n < .05, BROWN, pick((s > .25) & ((u + v + z) % 2 == 0), BROWN, RED)))
    m.solid(lambda u, v, z: inb(u, v) & (z >= top + 24) & (ring(u, v) / (R + 2) ** 2 + ((z - top - 24) / 40) ** 2 < 1),
            roof, (0, B, 0, B, top + 24, top + 64), False)
    m.solid(lambda u, v, z: inb(u, v) & (ring(u, v) + (z - top - 67) ** 2 < 36), lambda u, v, z, f, lit, *_: pick(lit, YELLOW, BROWN),
            (0, B, 0, B, top + 61, top + 73))


def stairs(m, k, _):            # up one game level (8 px: figures walk it) toward v = 0
    n = 8
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < n - np.floor(v / 6)),
            lambda u, v, z, f, lit, *_: pick(f == TOPF, pick(v % 6 == 5, WHITE, pick(noise(u // 2, v, 19) < .12, GREY, LGREY)), pick(lit, DGREY, BLACK)),
            (0, B, 0, B, 0, n), False)
    for side, u in (("u-", 0), ("u+", B - 3)):
        if side in m.joins:
            continue
        for v in (1, 16, 31, 44):
            box(m, u, u + 3, v, v + 3, 0, 8 - v // 6 + 13, lambda a, z, f, lit: pick(lit, BROWN, MAROON))
        m.solid(lambda u_, v, z, u=u: (u_ >= u) & (u_ < u + 3) & (v >= 0) & (v < B) & (z >= 18 - v / 6) & (z < 22 - v / 6),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, BROWN, pick(lit, BROWN, MAROON)), (u, u + 3, 0, B, 8, 22))


def pier(m, k, _):              # the long plank bridge (figures stand 8 px up)
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 16) & (v < 44) & (z >= 0) & (z < .5),
            lambda u, v, z, *_: pick(noise(u, v, 20) < .15, MBLUE, DBLUE), (0, B, 16, 44, 0, 1), False)
    for u in (4, 28):
        for v in (12, 33):
            box(m, u, u + 3, v, v + 3, 0, 7, lambda a, z, f, lit: pick(lit, BROWN, MAROON))
    box(m, 0, B, 10, 38, 5, 8, lambda a, z, f, lit: pick(z == 5, BLACK, pick((a % 4 == 0) | ~lit, MAROON, BROWN)), lambda u, v: planks(v, u))
    for u in (5, 29):
        for v in (10, 35):
            box(m, u, u + 3, v, v + 3, 8, 17, lambda a, z, f, lit: pick(lit, GREY, DGREY), lambda u, v: np.full(u.shape, LGREY))
    for v in (11, 36):
        m.solid(lambda u, v_, z, v=v: (v_ >= v) & (v_ < v + 1) & (u >= 0) & (u < B) & (np.abs(z - 13.5 - ((u - 18) % 24 - 12) ** 2 / 48) < .9),
                lambda u, v, z, *_: np.full(u.shape, MAROON), (0, B, v, v + 1, 11, 18), False)


def bridge(m, k, kind):         # a road bridge over a river: boards, kerbs, end posts
    lo, hi = 9, 39
    box(m, 0, B, lo, hi, 0, 2, lambda a, z, f, lit: pick(lit, MAROON, BLACK), lambda u, v: planks(v, u), False)
    for v in (lo, hi - 3):
        box(m, 0, B, v, v + 3, 2, 4, lambda a, z, f, lit: pick(lit, BROWN, MAROON), lambda u, v: pick(u % 12 == 0, MAROON, BROWN))
        for u in (3, 22, 41):
            box(m, u, u + 4, v, v + 3, 2, 11, lambda a, z, f, lit: pick(lit, LGREY, DGREY), lambda u, v: np.full(u.shape, WHITE))
        box(m, 5, 43, v + 1, v + 2, 8, 10, lambda a, z, f, lit: pick(lit, BROWN, MAROON))


def arch(m, k, kind):           # the stone bridge, two cells long, its top in the middle
    H = 9.0

    def h(v):                   # near half falls toward us, far half rises away
        x = v / B if kind == "near" else 1 - v / B
        return H * (1 - x * x)
    out = lambda v: v if kind == "near" else B - v      # noqa: E731

    def under(v, z):            # the opening for the river
        x = out(v)
        return (x < 30) & (z < 7 * np.sqrt(np.clip(1 - (x / 30) ** 2, 0, 1)))
    m.solid(lambda u, v, z: (u >= 8) & (u < 40) & (v >= 0) & (v < B) & (z >= 0) & (z < 1 + h(v)) & ~under(v, z),
            lambda u, v, z, f, lit, *_: pick(f == TOPF, planks(u, v), stone(v, z, lit)), (8, 40, 0, B, 0, 11), False)
    for u0 in (6, 38):
        m.solid(lambda u, v, z, u0=u0: (u >= u0) & (u < u0 + 5) & (v >= 0) & (v < B) & (z >= 0) & (z < 7 + h(v)) & ~under(v, z),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, pick(v % 12 == 0, DGREY, LGREY), stone(v, z, lit)), (u0, u0 + 5, 0, B, 0, 18))
    for u0 in (5, 37):
        v0 = B - 6 if kind == "near" else 0
        box(m, u0, u0 + 7, v0, v0 + 6, 0, 13, mat(stone), lambda u, v: np.full(u.shape, LGREY))


def fountain(m, k, kind):
    ph = m.phase ^ (kind == "b")
    def ground(u, v, z, *_):    # noqa: E306
        r = np.hypot(u - 24, v - 24).astype(np.int64)
        return pick(((r + (3 if ph else 0)) % 9 == 0) & (noise(u, v, 21) < .7) & (r < 22), WHITE, pick(noise(u, v, 22) < .5, LBLUE, MBLUE))
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < .5), ground, (0, B, 0, B, 0, 1), False)
    for side, r in (("u-", (0, 4, 0, B)), ("v-", (0, B, 0, 4)), ("u+", (B - 4, B, 0, B)), ("v+", (0, B, B - 4, B))):
        if side not in m.joins:                 # a stone kerb around the basin
            box(m, *r, 0, 5, mat(stone), lambda u, v: pick(noise(u, v, 31) < .1, GREY, LGREY))
    m.solid(lambda u, v, z: ((u - 24) ** 2 + (v - 24) ** 2 < 30) & (z >= 0) & (z < 9), lambda u, v, z, f, lit, *_: pick(f == TOPF, BLACK, pick(lit, LGREY, DGREY)), (17, 31, 17, 31, 0, 9))
    top = 48 if ph else 42
    r = lambda z: 1.6 + 4.5 * np.clip((z - top + 18) / 14, 0, 1) * np.sqrt(np.clip((top - z) / 5, 0, 1))     # noqa: E731
    m.solid(lambda u, v, z: ((u - 24) ** 2 + (v - 24) ** 2 < r(z) ** 2) & (z >= 8) & (z < top),
            lambda u, v, z, *_: pick(noise(u - v, z + 4 * ph, 23) < .25, LBLUE, WHITE), (16, 32, 16, 32, 8, top), False)
    for a in range(12):         # drops falling back
        an = a * np.pi / 6
        for t in np.arange(.25, 1.0, .125) + (.06 if ph else 0):
            u, v, z = 24 + 15 * t * np.cos(an), 24 + 15 * t * np.sin(an), top - 6 + 14 * t - 54 * t * t
            if z > 1:
                m.dot(u, v, z, ["#"] if a % 2 else ["##"], {"#": WHITE if (a + int(8 * t)) % 3 else LBLUE})


def ship(m, k, _):              # a two-master, bow along +u
    hull = lambda u, z: 12 * np.sqrt(np.clip(1 - ((u - 24) / (20 + z * .25)) ** 4, 0, 1)) * (.62 + .038 * np.clip(z, 0, 10))     # noqa: E731
    deck = lambda u: 13 + np.clip((np.abs(u - 24) - 10) * .35, 0, 5)       # noqa: E731
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < .5),
            lambda u, v, z, *_: pick((np.abs(v - 24) > hull(u, 0)) & (np.abs(v - 24) < hull(u, 0) + 3) & (np.abs(u - 24) < 23) & (noise(u, v, 24) < .5), LBLUE, 0),
            (0, B, 0, B, 0, 1), False)
    m.solid(lambda u, v, z: (z >= 0) & (z < deck(u)) & (np.abs(v - 24) < hull(u, z)),
            lambda u, v, z, f, lit, *_: pick(f == TOPF, pick(v % 3 == 0, MAROON, BROWN), pick(z >= deck(u) - 2, pick(lit, BROWN, MAROON), pick((z == 9) & (u % 5 == 2), YELLOW, pick(lit, MAROON, BLACK)))),
            (0, B, 8, 40, 0, 19))
    for u0, s in ((15, .85), (31, 1.0)):
        m.solid(lambda u, v, z, u0=u0, s=s: ((u - u0) ** 2 + (v - 24) ** 2 < 1.7) & (z >= 8) & (z < 17 + 48 * s), lambda u, v, z, f, lit, *_: pick(lit, BROWN, MAROON),
                (u0 - 2, u0 + 2, 22, 26, 8, 67), False)
        for z0, z1, w in ((26, 40, 14), (42, 54, 10), (56, 62, 6)):
            z0, z1 = 9 + (z0 - 9) * s, 9 + (z1 - 9) * s
            m.solid(lambda u, v, z, u0=u0, z0=z0, z1=z1, w=w: (np.abs(v - 24) < w) & (z >= z0) & (z < z1) & (
                np.abs(u - u0 - 2 - 3 * np.sin(np.clip((z - z0) / (z1 - z0), 0, 1) * np.pi)) < 1.2),
                lambda u, v, z, f, lit, eu, ev, ez, w=w: pick((np.abs(v - 24) <= 1) & (w > 6), RED, pick(((v + 40) % 9 == 0) | (noise(v, z, 26) < .05), LGREY, WHITE)),
                (u0, u0 + 7, 24 - w, 24 + w, z0, z1))


def gate_arch(m, k, kind):      # the two halves of a white arch: post and curved arm
    H = E * (k + 1) + 12

    def inside(u, v, z):
        x = v if kind == "l" else B - v
        curve = 26 * np.sqrt(np.clip(1 - ((x - 14) / 34) ** 2, 0, 1)) + H - 40
        return (u >= 17) & (u < 31) & (v >= 0) & (v < B) & (z >= 0) & (z < H) & ((x < 14) | (z > curve) & (z < H - np.clip(x - 14, 0, 99) * .1)) & (x > 2)
    m.solid(inside, lambda u, v, z, f, lit, *_: pick(f == TOPF, LGREY, pick(lit, pick(noise(v, z, 27) < .04, LGREY, WHITE), pick(noise(v, z, 27) < .05, GREY, DGREY))),
            (17, 31, 0, B, 0, H))


def sig_post(m, k, _):          # church door with its red mat
    m.solid(lambda u, v, z: (u >= 6) & (u < 42) & (v >= 14) & (v < B) & (z >= 0) & (z < .5),
            lambda u, v, z, *_: pick((u < 9) | (u >= 39) | (v < 17) | (v >= 45), YELLOW, RED), (6, 42, 14, B, 0, 1), False)

    def door(u, v, z):
        return (v < 5) & (v >= 0) & (np.abs(u - 24) < 17) & (z >= 0) & (z < 26 + np.sqrt(np.clip(289 - (u - 24) ** 2, 0, None)))
    m.solid(door, lambda u, v, z, f, lit, *_: pick((np.abs(u - 24) < 1) | (u % 6 == 0), BLACK, pick((np.abs(np.abs(u - 24) - 4) < 2) & (z > 16) & (z < 21), YELLOW, pick(z % 15 == 0, DGREY, BROWN))),
            (7, 41, 0, 5, 0, 45))


def yard(m, k, _):              # graveyard gate and railings: iron bars, seen through
    bars = lambda a, z, f, lit: pick((a % 5 == 0) | (z % 14 == 3) | (z % 14 == 4), BLACK, 0)     # noqa: E731
    box(m, 1, 23, 14, 15, 0, 34, bars, lambda u, v: np.full(u.shape, BLACK), False)
    box(m, 44, 45, 6, 26, 0, 28, bars, lambda u, v: np.full(u.shape, BLACK), False)
    posts(m, ((0, 13), (22, 13), (43, 5), (43, 25)), 0, 38, DGREY, BLACK, 3)


def cascade(m, k, kind):        # a big fall, k px high: its water covers the front face
    q = 0 if kind == "full" else 22             # (a spring comes out of a rock)

    def lip(v):                 # the water bends over the edge
        return k - np.clip(v - 40, 0, 8) ** 2 / 14

    def col(u, v, z, f, lit, eu, ev, ez):
        run = noise(u, v // 5, 28)              # (only what falls moves: 240 tiles a frame)
        c = np.select([run < .16, run < .4], [WHITE, MBLUE], LBLUE)
        c = pick((ev > 40) & (noise(u, v, 32) < .45), WHITE, c)
        side = pick(noise(v // 3, z // 4, 33) < .35, BLACK, pick(noise(v // 4, z // 6, 34) < .3, GREY, DGREY))
        s = fall(u, z, m.phase)
        s = pick((z < 7) & (noise(u, z + 2 * m.phase, 35) < .8 - z / 12), WHITE, s)
        return np.select([f == TOPF, f == VF], [c, s], side)
    if q:
        rock(m, 0, B, 0, q + 6, 0, k + 14)
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= q) & (v < B) & (z >= 0) & (z < lip(v)), col, (0, B, q, B, 0, k), False)


def step_fall(m, k, kind):      # a river's step down: kind = the water's reach along the edge
    a0, a1 = kind
    m.solid(lambda u, v, z: (u >= a0) & (u < a1) & (v >= B - 1) & (v < B + 2 - z / 8) & (z >= -k) & (z < 1),
            lambda u, v, z, f, lit, *_: pick((z < 3 - k) | (z >= -1), pick(noise(u, z + 2 * m.phase, 36) < .75, WHITE, LBLUE), fall(u, z, m.phase)),
            (a0, a1, B - 1, B + 3, -k, 1), False)
    m.solid(lambda u, v, z: (u >= a0 - 1) & (u < a1 + 1) & (v >= B) & (v < B + 11) & (z >= -k) & (z < .5 - k),
            lambda u, v, z, *_: pick(noise(u, v + 5 * m.phase, 37) < 1.05 - (v - B) / 10, WHITE, 0),     # foam at its foot
            (a0 - 1, a1 + 1, B, B + 11, -k, 1 - k), False)


def mist(m, k, kind):           # foam below a big fall: thick at its foot, thin away from it
    du, dv = kind               # cells to the fall toward u- and v- (9: none)

    def dist(u, v):
        return np.minimum(u + B * du, v + B * dv)

    def col(u, v, z, f, lit, eu, ev, ez):
        d = dist(u, v)
        n = noise(u // 2, v // 2, 38) * .6 + noise(u, v, 39) * .4
        return np.select([n > .18 + d / 95, n > .12 + d / 110], [WHITE, LBLUE], 0)
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < .5), col, (0, B, 0, B, 0, 1), False)
    for i in range(5):          # clouds of spray against the falling water
        for along, near in ((True, dv), (False, du)):
            if near:
                continue
            a, r = 5 + 9.5 * i, 6 + 3 * ((i * 7 + m.phase * 3) % 4) / 3
            u0, v0 = (a, 4) if along else (4, a)
            m.solid(lambda u, v, z, u0=u0, v0=v0, r=r: (u - u0) ** 2 + (v - v0) ** 2 + ((z - r * .5) * .8) ** 2 < r * r,
                    lambda u, v, z, f, lit, *_: pick(noise(u + v, z + 5 * m.phase, 40) < .82 - z * .03, WHITE, 0),
                    (u0 - 12, u0 + 12, v0 - 12, v0 + 12, 0, 18), False)


def rock(m, u0, u1, v0, v1, z0, z1):
    bump = lambda u, v: z1 - 7 + 5 * np.sin(u * .33 + v * .21) + 4 * np.sin(u * .17 - v * .4 + 1) \
        - .02 * (np.clip(np.abs(u - (u0 + u1) / 2) - (u1 - u0) / 3, 0, 99)) ** 2       # noqa: E731

    def col(u, v, z, f, lit, eu, ev, ez):
        g = bump(eu + 1, ev) - bump(eu, ev) - (bump(eu, ev + 1) - bump(eu, ev))
        if m.flip:
            g = -g
        g = g + (noise(u // 2, v // 2 + z // 3, 29) - .5) * 1.6
        c = np.select([g > .9, g > 0, g > -.9], [LGREY, GREY, DGREY], BLACK)
        return pick(f == TOPF, c, pick(noise(np.where(f == VF, u, v) // 3, z // 5, 30) < .3, BLACK, pick(lit, GREY, DGREY)))
    m.solid(lambda u, v, z: (u >= u0) & (u < u1) & (v >= v0) & (v < v1) & (z >= z0) & (z < bump(u, v)), col, (u0, u1, v0, v1, z0, z1 + 4))


HOUSES = {                      # tile id -> (builder, kind)
    0x05F: (chapel, 0), 0x08A: (yard, 0), 0x08D: (thatch_house, "barn"), 0x090: (stone_house, "door"), 0x091: (stone_house, "rail"),
    0x092: (thatch_house, "cottage"), 0x093: (shed, 0), 0x094: (shop, "wood"), 0x095: (shop, "grey"), 0x096: (shop, "red"),
    0x098: (flat_house, "grey"), 0x099: (flat_house, "white"), 0x09C: (desert_house, 0), 0x09D: (cross_house, 0),
    0x09E: (tower, "flag"), 0x09F: (tower, "flag"), 0x0A0: (tower, "finial"), 0x0A1: (tower, "plain"),
    0x0A8: (big_roof, "top"), 0x0A9: (big_roof, "top"), 0x0CB: (big_roof, "front"), 0x0CF: (big_roof, "back"), 0x0CC: (thatch_house, "tent"),
    0x052: (cathedral, "flat"), 0x053: (cathedral, "pane"), 0x0A2: (cathedral, "back"), 0x0A4: (cathedral, "back"), 0x0A5: (cathedral, "back"),
    0x0A3: (cathedral, "front"), 0x0A6: (cathedral, "front"), 0x0A7: (cathedral, "front"),
    0x1E0: (white_house, "u"), 0x1E1: (white_house, "u"), 0x1E2: (white_house, "corner"), 0x1E4: (white_house, "door"),
    0x1E6: (wall_walk, 0), 0x1E7: (wall_walk, 0), 0x1E3: (red_town, "hip"), 0x1EA: (red_town, "back"), 0x1EB: (red_town, "front"),
    0x0D3: (cube, "stone"), 0x0FD: (cube, "wood"), 0x11F: (cube, "gold"),
    0x1F0: (dome, "n"), 0x1F1: (dome, "e"), 0x1F2: (dome, "s"), 0x1F3: (dome, "w"),
    0x1E8: (gate_arch, "l"), 0x0C2: (gate_arch, "r"), 0x1E9: (sig_post, 0),
}
SMALL = {                       # pieces at the game's own height (figures walk them, or water)
    0x049: (pier, 0), 0x04A: (pier, 0), 0x046: (bridge, 0), 0x047: (bridge, 0), 0x088: (bridge, 0),
    0x044: (arch, "near"), 0x045: (arch, "far"), 0x0F0: (fountain, "a"), 0x0F1: (fountain, "b"),
    0x0C0: (ship, 0), 0x0C1: (ship, 0), 0x11C: (stairs, 0),
}
WALKED = {0x044, 0x045, 0x046, 0x047, 0x049, 0x04A, 0x088, 0x11C}
TERRAIN = {0x230, 0x236, 0x237, 0x23C}          # stack layers that are earth, sand or rock, not wall

_made = {}
FILL = {0x010, 0x011, 0x01C, 0x01D, 0x042, 0x043, 0x06C, 0x06D, 0x07E, 0x07F, *range(0x054, 0x05C), *range(0x0B0, 0x0B8)}
#   open water (never a hill's slope in it), rocks in water; trees, palms and reeds fill their block
DOCKS = (0x05C, 0x05D, 0x05E)
SINGLE = {0x09B, 0x0AA, 0x0AB, 0x0CE, 0x08E, 0x08F, 0x0BC}      # one of it, in the middle of its block
RIVERS = {0x030, 0x032, 0x033, 0x034, 0x036, 0x038, 0x03A, 0x03C, 0x03E, 0x04C, 0x0AE, 0x0AF, 0x1D5}
FALLS = {0x1DB: "full", 0x1DC: "full", 0x1D7: "spring", 0x1D8: "spring"}
FOAM = 0x1D9
# flat cells redrawn at 3x: id -> (cell whose outline it has, mirrored, side that ramps up)
FLAT = {t: (t, 0, "") for r in ((0x012, 0x01C), (0x01E, 0x024), (0x025, 0x02E), (0x030, 0x037), (0x061, 0x06B), (0x0C3, 0x0C6))
        for t in range(*r)}
FLAT.update({t: (t, 0, "") for t in (0x04C, 0x04E, 0x04F, 0x080, 0x081, 0x0C8)})
FLAT.update({0x082: (0x04E, 1, "u+"), 0x083: (0x04E, 0, "v+"), 0x084: (0x04E, 0, "v-"), 0x085: (0x04E, 1, "u-"),
             0x086: (0x04E, 1, ""), 0x087: (0x04E, 0, ""), 0x038: (0x030, 0, "u+"), 0x03A: (0x030, 1, "v+"),
             0x03C: (0x030, 1, "v-"), 0x03E: (0x030, 0, "u-"), 0x0AE: (0x030, 1, ""), 0x0AF: (0x030, 1, ""), 0x1D5: (0x030, 1, "")})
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
        base, f, _ = FLAT[t]
        W = self.picture(base, bool(f) != flip)[1]
        a = [u for u in range(B) if W[min(((u + 45) if far else (u + 3)) // 2, B - 2), B + u - (45 if far else 3)]]
        return (a[0], a[-1] + 1) if a else None


def ground(F, t, flip):         # a flat cell as a piece (a ramp fills its last third)
    base, f, ramp = FLAT[t]
    P = F.picture(base, bool(f) != flip)[0]
    if not ramp:
        r, c = np.nonzero(P)
        u, v = np.clip((F.Y * 2 + 1 + F.X) // 2, 0, B - 1), np.clip((F.Y * 2 - F.X) // 2, 0, B - 1)
        return P, (u // 16 + v // 16).astype(np.int16), np.zeros(P.shape, np.uint8), -B, 0
    m = Model(flip)
    # (the picture is already turned: look it up by screen place)

    def h(u, v):
        c = {"u-": u, "u+": B - u, "v-": v, "v+": B - v}[ramp]
        return .02 + 8 * np.clip((16 - c) / 16, 0, 1)

    def col(u, v, z, face, lit, eu, ev, ez):
        su, sv = (ev, eu) if flip else (eu, ev)
        y, x = np.floor((su + sv) / 2 - .5).astype(int), np.floor(su - sv).astype(int)
        c = P[np.clip(y, 0, B - 2), np.clip(x + B, 0, 2 * B - 1)]
        c = pick(c == 0, P[np.clip(y + 1, 0, B - 2), np.clip(x + B, 0, 2 * B - 1)], c)
        c = pick(c == 0, GREEN, c)
        up = {"u-": UF, "u+": -1, "v-": VF, "v+": -1}[ramp]
        return pick((face == TOPF) | (face == up), c, pick(noise(np.where(face == VF, u, v), z, 43) < .4, BLACK, pick(lit, BROWN, MAROON)))
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < h(u, v)), col, (0, B, 0, B, 0, 9), False)
    return m.done()


HILLS = {0x002: "RB", 0x003: "LB", 0x006: "B", 0x007: "R", 0x008: "L", 0x00A: "LRB", 0x00B: "TRB", 0x00C: "LTB",
         0x06E: "RB", 0x06F: "LB", 0x072: "B", 0x073: "R", 0x074: "L", 0x076: "LTB", 0x078: "LRB", 0x079: "TRB"}


def hill(F, t, flip):           # a slope by the corners it raises; it climbs in the last third
    c = HILLS[t]
    if flip:
        c = c.translate(str.maketrans("LR", "RL"))
    q = {k: 8.0 * (k in c) for k in "LTRB"}     # T (0, 0)  R (48, 0)  L (0, 48)  B (48, 48)
    H = np.zeros((4, 4))                        # [v][u] at 0, 16, 32, 48
    H[0, 0], H[0, 3], H[3, 0], H[3, 3] = q["T"], q["R"], q["L"], q["B"]
    H[0, 1:3], H[3, 1:3] = min(q["T"], q["R"]), min(q["L"], q["B"])
    H[1:3, 0], H[1:3, 3] = min(q["T"], q["L"]), min(q["R"], q["B"])

    def h(u, v):
        x, y = np.clip(u / 16, 0, 2.999), np.clip(v / 16, 0, 2.999)
        i, j = x.astype(int), y.astype(int)
        x, y = x - i, y - j
        return .02 + (H[j, i] * (1 - x) + H[j, i + 1] * x) * (1 - y) + (H[j + 1, i] * (1 - x) + H[j + 1, i + 1] * x) * y
    P = F.fill(0x000 if t < 0x10 else 0x060)

    def col(u, v, z, f, lit, eu, ev, ez):
        c = P[np.clip(np.floor((eu + ev) / 2 - .5).astype(int), 0, B - 1), np.clip(np.floor(eu - ev).astype(int) + B, 0, 2 * B - 1)]
        up = h(eu, ev + .5) < h(eu, ev) - .1    # climbs away from us on the left: in the light
        c = pick(up & (c == GREEN), LGREEN, pick(up & (c == DGREEN), GREEN, c))
        return pick(f == TOPF, c, pick(noise(np.where(f == VF, u, v), z, 43) < .4, BLACK, pick(lit, BROWN, MAROON)))
    m = Model()
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < h(u, v)), col, (0, B, 0, B, 0, 9), False)
    return m.done()


BUILD = {"cascade": cascade, "step": step_fall, "mist": mist}


def piece(t, flip=False, k=0, phase=0, joins="", arg=None):
    """-> index image, display-cell depth 0..4, stands-up flag, x, y of its
    top-left from the block's top corner"""
    key = (t, flip, k, phase, joins, arg)
    if key not in _made:
        fn, kind = (BUILD[t], arg) if t in BUILD else HOUSES.get(t) or SMALL[t]
        m = Model(flip, phase, joins)
        fn(m, k, kind)
        _made[key] = m.done()
    return _made[key]


class ModelAB(xk_world.SynthAB):
    """SynthAB that also paints the 3x3 pieces: self.pieces = [(X, Y of the
    block's first display cell, lift px, ground level, piece key)]"""
    pieces = ()

    def images(self, key, phase):
        if key[0] == "flat":
            return ground(self.F, key[1], key[2])
        if key[0] == "hill":
            return hill(self.F, key[1], key[2])
        t, flip, k, joins, arg = key
        return piece(t, flip, k, phase, joins, arg)

    def render(self, cells, phase=0, own=False, dy0=0):
        C, (ox, oy) = super().render(cells, phase, True, dy0)
        O, L = self.own, self.lvl
        Z = O.copy()                            # paint order
        H, W = C.shape
        if not hasattr(self, "F"):
            self.F = Flats(self)
        for X0, Y0, z, g, key in sorted(self.pieces, key=lambda p: (p[4][0] not in ("flat", "hill"), p[0] + p[1], p[0])):
            img, cell, up, x, y = self.images(key, phase)
            x += 16 * (X0 - Y0) + 56 - ox
            y += 8 * (X0 + Y0) + 88 - oy + dy0 - z
            h, w = img.shape
            a, b, c, d = max(0, -y), min(h, H - y), max(0, -x), min(w, W - x)
            if a >= b or c >= d:
                continue
            img, cell, up = img[a:b, c:d], cell[a:b, c:d], up[a:b, c:d]
            sl = (slice(y + a, y + b), slice(x + c, x + d))
            dep = X0 + Y0 + cell + OWN0
            m = (img > 0) & (dep >= Z[sl])
            if key[0] == "flat":                # (the next cell's grass tips do not lie on it)
                m |= (img > 0) & (Z[sl] - dep <= 2) & (L[sl] == g)
            C[sl][m], Z[sl][m] = img[m], dep[m]
            # for figures: one depth for a whole house, its middle (he walks
            # up to a door in front of it); on bridges and stairs none is hidden
            if key[0] in WALKED:
                O[sl][m], L[sl][m] = dep[m], g + (key[0] in (0x049, 0x04A))
            elif key[0] in ("flat", "hill"):
                O[sl][m], L[sl][m] = dep[m], g
            else:
                O[sl][m] = np.where(up > 0, X0 + Y0 + 2 + OWN0, dep)[m]
                L[sl][m] = np.where(up > 0, 15, g)[m]
        self.own, self.lvl = O, L               # (the fills above draw with this too)
        return C, (ox, oy)


def plan(w, R, k=3):
    """the 9x cell map of R with ground under every piece -> map, pieces"""
    S = w.spread(R, k, edges=True)
    h, wd = R.shape
    ids, lev, fl = R & 0x1FF, R >> 13, (R >> 12) & 1
    F = Flats(w.ab)
    earth = {}
    inside = lambda y, x: 0 <= y < h and 0 <= x < wd        # noqa: E731

    def layers(t):
        if t not in earth:
            n = 0
            for s, _, _ in w.ab.cells([(0, 0, int(t))])[0][3][:-1]:
                if s not in TERRAIN:
                    break
                n += 1
            earth[t] = n
        return earth[t]
    house = np.isin(ids, list(HOUSES))
    base = np.zeros_like(lev)
    seen = np.zeros_like(house)
    for y0, x0 in zip(*np.nonzero(house)):      # a building stands on the lowest ground
        if seen[y0, x0]:                        # beside it (its cells keep one level)
            continue
        comp, st = [], [(y0, x0)]
        seen[y0, x0] = True
        while st:
            y, x = st.pop()
            comp.append((y, x))
            for b, a in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if inside(b, a) and house[b, a] and not seen[b, a]:
                    seen[b, a] = True
                    st.append((b, a))
        gs = [lev[b, a] for y, x in comp for b, a in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1))
              if inside(b, a) and not house[b, a]]
        g = min(gs) if gs else 0
        for y, x in comp:
            base[y, x] = max(layers(R[y, x]), min(g, lev[y, x]))
    plain = [f for f in sorted(w.field) if not w.raised(f) and f not in FLAT]
    dry = [f for f in plain if w.water(f) < .15 and f not in HILLS]
    wet = [f for f in plain if w.water(f) > .6]

    def under(y, x, among):     # the ground most common around a piece
        n = collections.Counter(int(ids[b, a]) for b in range(y - 2, y + 3) for a in range(x - 2, x + 3)
                                if inside(b, a) and int(ids[b, a]) in among
                                for _ in range(3 if abs(b - y) + abs(a - x) == 1 else 1))
        return n.most_common(1)[0][0] if n else among[0]
    out = []
    kk = np.where(house, lev - base, 0)

    def joins(y, x, fam):
        s = ""
        for n, b, a in (("u-", y, x - 1), ("u+", y, x + 1), ("v-", y - 1, x), ("v+", y + 1, x)):
            if inside(b, a) and int(ids[b, a]) in fam and fam[int(ids[b, a])][0] is fam[int(ids[y, x])][0] \
                    and lev[b, a] == lev[y, x] and base[b, a] == base[y, x]:
                s += {"u-": "v-", "u+": "v+", "v-": "u-", "v+": "u+"}[n] if fl[y, x] else n
        return "".join(sorted(s[i:i + 2] for i in range(0, len(s), 2)))
    for y in range(h):
        for x in range(wd):
            t, L, f = int(ids[y, x]), int(lev[y, x]), bool(fl[y, x])
            X0, Y0 = k * x, k * y
            blk = (slice(Y0, Y0 + k), slice(X0, X0 + k))
            if t in HOUSES:
                g = int(base[y, x])
                S[blk] = (0x07D if t == 0x08A else under(y, x, dry)) | g << 13
                out.append((X0, Y0, 8 * g, g, (t, f, int(kk[y, x]), joins(y, x, HOUSES), None)))
            elif t in SMALL:
                S[blk] = under(y, x, dry if t == 0x11C else wet) | L << 13
                if t in (0x046, 0x047):
                    S[blk] = L << 13
                    out.append((X0, Y0, 8 * L, L, ("flat", 0x030, not f)))
                out.append((X0, Y0, 8 * L, L, (t, f, 0, joins(y, x, SMALL) if t in (0x0F0, 0x0F1, 0x11C) else "", None)))
            elif t in FLAT:
                S[blk] = CLASSES[materials(FLAT[t][0])[0]][1] | L << 13
                if t in RIVERS:
                    S[blk] = L << 13
                out.append((X0, Y0, 8 * L, L, ("flat", t, f)))
            elif t in FALLS:
                b, a = (y, x + 1) if f else (y + 1, x)
                D = int(lev[b, a]) if inside(b, a) else 0
                S[blk] = 0x010 | D << 13
                out.append((X0, Y0, 8 * D, D, ("cascade", f, 8 * max(1, L + 1 - D), "", FALLS[t])))
            elif t == FOAM:
                d = []
                for dx, dy in ((-1, 0), (0, -1)):
                    n = next((i for i in range(1, 4) if inside(y + i * dy, x + i * dx) and int(ids[y + i * dy, x + i * dx]) in FALLS), 9)
                    d.append(n - 1 if n < 9 else 9)
                S[blk] = 0x010 | L << 13
                out.append((X0, Y0, 8 * L, L, ("mist", False, 0, "", tuple(d))))
            elif t in HILLS:
                S[blk] = (0x000 if t < 0x10 else 0x060) | L << 13
                out.append((X0, Y0, 8 * L, L, ("hill", t, f)))
            elif t in (0x05C, 0x05E):           # a quay: planks, its posts on the water side
                S[blk] = 0x05D | L << 13
                n = 2 if t == 0x05C else 0
                S[(Y0 + n, slice(X0, X0 + k)) if f else (slice(Y0, Y0 + k), X0 + n)] = R[y, x]
            elif t in FILL:
                S[blk] = R[y, x]
            elif t in (0x097, 0x09A):           # a fence: one line along its own run
                S[blk] = L << 13
                S[(Y0 + 1, slice(X0, X0 + k)) if (t == 0x097) != f else (slice(Y0, Y0 + k), X0 + 1)] = R[y, x]
            elif t not in DOCKS and np.isin(S[blk] & 0x1FF, DOCKS).any():       # (earth is not a dock)
                S[blk] = under(y, x, dry) | L << 13
            elif t in SINGLE:
                S[blk] = under(y, x, dry + wet) | L << 13
                S[Y0 + 1, X0 + 1] = R[y, x]
    tall = house | np.isin(ids, list(SMALL) + list(FALLS))
    climbs = [v for d in xk_world.SLOPES.values() for v in d.values()]
    for y in range(h):                          # a wall is not a hill: no slope against it
        for x in range(wd):
            if tall[y, x]:
                continue
            blk = S[k * y:k * y + k, k * x:k * x + k]
            for near, sl in ((x and tall[y, x - 1], (slice(None), 0)), (y and tall[y - 1, x], (0, slice(None))),
                             (x and y and tall[y - 1, x - 1], (0, 0))):
                if near and int(ids[y, x]) not in climbs and w.repeat(int(R[y, x])):
                    blk[sl] = blk[1, 1]
    river = np.isin(ids, list(RIVERS))
    for y in range(h):                          # a river that steps down falls there
        for x in range(wd):
            if not river[y, x]:
                continue
            for b, a, f in ((y + 1, x, False), (y, x + 1, True)):
                if not inside(b, a) or lev[b, a] >= lev[y, x] or not (river[b, a] or w.water(int(R[b, a])) > .3):
                    continue
                up = FLAT[int(ids[y, x])][2]
                if up and up[0] == ("u" if f else "v"):
                    continue
                r = F.edge(int(ids[y, x]), bool(fl[y, x]) != f, True)   # (along the turned edge)
                if r:
                    out.append((k * x, k * y, 8 * int(lev[y, x]), int(lev[b, a]),
                                ("step", f, 8 * int(lev[y, x] - lev[b, a]), "", r)))
    return S, out


def world(rom):
    w = xk_world.World(rom)
    w.ab.__class__ = ModelAB
    return w


def sheet(rom, out, ids=None, s=2):
    """original cell x3 | model, with the levels the world uses most"""
    from PIL import Image, ImageDraw
    import render_tiles
    pal = np.array(render_tiles.get_palette(rom, 10), np.uint8)[:, :3]
    ab = GridAB(rom)
    ims = []
    for t in ids or sorted({**HOUSES, **SMALL}):
        a, _ = ab.render([(0, 0, t)])
        r, c = np.flatnonzero((a > 0).any(1)), np.flatnonzero((a > 0).any(0))
        a = a[r[0]:r[-1] + 1, c[0]:c[-1] + 1].repeat(3, 0).repeat(3, 1)
        p = piece(t, k=1 if t in (0x52, 0x53, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0x1EA, 0x1EB, 0x1E3, 0x1E6, 0x1E7, 0x94, 0x9D) else 0)[0]
        im = np.full((118, 236, 3), (70, 40, 80), np.uint8)
        for q, x in ((a, 6), (p, 116)):
            q = q[-114:]
            y = 116 - q.shape[0]
            im[y:y + q.shape[0], x:x + q.shape[1]][q > 0] = pal[q[q > 0]]
        im = Image.fromarray(im)
        ImageDraw.Draw(im).text((2, 0), "%03X" % t, fill=(255, 255, 0))
        ims.append(im)
    n = 4
    o = Image.new("RGB", (n * 240, -(-len(ims) // n) * 122))
    for i, im in enumerate(ims):
        o.paste(im, (i % n * 240, i // n * 122))
    o.resize((o.width * s, o.height * s), 0).save(out)


if __name__ == "__main__":
    from PIL import Image
    import render_tiles
    ROM = (Path(__file__).resolve().parents[1] / "rop-original.gen").read_bytes()
    if sys.argv[1] == "sheet":
        sheet(ROM, sys.argv[2])
    else:
        PAL = np.array(render_tiles.get_palette(ROM, 10), np.uint8)[:, :3]
        CX, CY, N = int(sys.argv[2]), int(sys.argv[3]), 16
        W = world(ROM)
        x0, y0 = max(CX - N, 0), max(CY - N, 0)
        R = W.M[y0:CY + N, x0:CX + N]
        px = []
        for pieces in (False, True):
            M, W.ab.pieces = plan(W, R) if pieces else (W.spread(R, 3, edges=True), ())
            C, (ox, oy) = W.render1(M)
            q = (3 * (CX - x0) + 1, 3 * (CY - y0) + 1)
            X, Y = 16 * (q[0] - q[1]) + 56 - ox, 8 * (q[0] + q[1]) + 96 - oy
            px += [PAL[C[max(Y - 220, 0):Y + 220, max(X - 320, 0):X + 320]], np.zeros((440, 8, 3), np.uint8)]
        Image.fromarray(np.concatenate(px[:-1], 1)).save(sys.argv[4])
