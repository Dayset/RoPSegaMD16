#!/usr/bin/env python3
"""The 9x overworld's buildings, bridges, falls, rocks and plants as models.

The 9x world (tools/x9_land.py) shows a game cell on 3x3 display cells.
Plain ground may repeat there; anything with a shape may not. Here such a
cell is a small 2.5D model, 48 x 48 ground units (u right-down, v left-down)
and z up, 3 times the original cell each way, seen exactly as the game sees
it:

  screen x = u - v,  screen y = (u + v) / 2 - z

Every screen pixel takes one ray, one hit, one palette index: no smoothing,
no blending, no resampling, so edges are clean 2:1 pixel steps and the
texture keeps the grain of the original art. Light comes from the left on
every piece (a mirrored cell is the model turned, not the picture flipped).

  python3 tools/x9_models.py out.png          every model, original x3 beside it
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import GridAB  # noqa: E402

DBLUE, MBLUE, DGREEN, LBLUE, GREEN, MAROON, DGREY, LGREEN, GREY, BROWN, LGREY, RED, BLACK, YELLOW, WHITE = range(1, 16)
B = 48                          # a block: 3 display cells of 16
E = 24                          # a height level: 3 x 8 px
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
FOLIAGE = "floor"               # leaves and fronds never cover a figure; trunks still do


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
        self.lines, self.n = {}, 0
        # per solid, for the figures: the display-cell depth it stands at. 2: the
        # block's middle; "hit": each pixel's own; "near": in front of whoever stands
        # in its cell; "floor": walked on, never in front of anyone at its level
        self.figs, self.fig = {}, 2

    def left(self, u, v):       # how far left on the screen a model point is, from the middle
        return (u - v) * (1 if self.flip else -1)

    def solid(self, inside, colour, box, line=True):
        """inside(u, v, z); colour(u, v, z whole units, face, lit, exact u, v, z);
        box = u0, u1, v0, v1, z0, z1. In model axes: a mirrored cell swaps u, v"""
        self.n += 1
        self.lines[self.n] = line
        self.figs[self.n] = self.fig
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
        self.figs[self.n] = self.fig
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
        fig, up = cell.copy(), (self.z > 1.5).astype(np.uint8)
        for n, f in self.figs.items():
            m = self.id == n
            if f == "floor":
                up[m] = 0
            elif f == "near":
                fig[m] += self.z[m] > 1.5
            elif f != "hit":
                fig[m] = np.where(self.z[m] > 1.5, f, fig[m])
        return (np.where(on, C, 0)[sl], np.where(on, self.w, 0)[sl].astype(np.int16) + 2, fig[sl].astype(np.int16), up[sl],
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
    top = E * (k + 1)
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


def stairs(m, k, _):            # up one level toward v = 0, eight steps
    m.fig = "floor"
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < E - 3 * np.floor(v / 6)),
            lambda u, v, z, f, lit, *_: pick(f == TOPF, pick(v % 6 == 5, WHITE, pick(noise(u // 2, v, 19) < .12, GREY, LGREY)), pick(lit, GREY, DGREY)),
            (0, B, 0, B, 0, E), False)
    m.fig = "hit"
    wood = lambda a, z, f, lit: pick(lit, BROWN, MAROON)        # noqa: E731
    for side, u in (("u-", 0), ("u+", B - 3)):
        if side in m.joins:
            continue
        for v in (1, 16, 31, 44):
            box(m, u, u + 3, v, v + 3, 0, E - v // 2 + 13, wood)
        m.solid(lambda u_, v, z, u=u: (u_ >= u) & (u_ < u + 3) & (v >= 0) & (v < B) & (z >= E + 10 - v / 2) & (z < E + 14 - v / 2),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, BROWN, pick(lit, BROWN, MAROON)), (u, u + 3, 0, B, 8, E + 14))


def pier(m, k, _):              # the long plank bridge, a level above its water
    wood = lambda a, z, f, lit: pick(lit, BROWN, MAROON)        # noqa: E731
    m.fig = "floor"
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 24) & (v < B + 6) & (z >= 0) & (z < .5),
            lambda u, v, z, *_: pick(noise(u, v, 20) < .15, MBLUE, DBLUE), (0, B, 24, B + 6, 0, 1), False)
    for u in (4, 28):
        for v in (5, 40):
            box(m, u, u + 3, v, v + 3, 0, E - 1, wood)
        box(m, u + 1, u + 2, 5, 43, 9, 11, wood)
    box(m, 0, B, 3, 45, E - 3, E, lambda a, z, f, lit: pick(z == E - 3, BLACK, pick((a % 4 == 0) | ~lit, MAROON, BROWN)), lambda u, v: planks(v, u))
    for u in (5, 29):
        for v in (2, 43):
            m.fig = "hit" if v == 2 else "near"
            box(m, u, u + 3, v, v + 3, E, E + 9, lambda a, z, f, lit: pick(lit, GREY, DGREY), lambda u, v: np.full(u.shape, LGREY))
    for v in (3, 44):
        m.fig = "hit" if v == 3 else "near"
        m.solid(lambda u, v_, z, v=v: (v_ >= v) & (v_ < v + 1) & (u >= 0) & (u < B) & (np.abs(z - E - 5.5 - ((u - 18) % 24 - 12) ** 2 / 48) < .9),
                lambda u, v, z, *_: np.full(u.shape, MAROON), (0, B, v, v + 1, E + 3, E + 10), False)


def bridge(m, k, kind):         # a road bridge over a river: boards, kerbs, end posts
    lo, hi = 2, 46              # (Buc's paths are at 8, 24 and 40)
    m.fig = "floor"
    box(m, 0, B, lo, hi, 0, 2, lambda a, z, f, lit: pick(lit, MAROON, BLACK), lambda u, v: planks(v, u), False)
    for v in (lo, hi - 3):
        m.fig = "hit" if v == lo else "near"
        box(m, 0, B, v, v + 3, 2, 4, lambda a, z, f, lit: pick(lit, BROWN, MAROON), lambda u, v: pick(u % 12 == 0, MAROON, BROWN))
        for u in (3, 22, 41):
            box(m, u, u + 4, v, v + 3, 2, 11, lambda a, z, f, lit: pick(lit, LGREY, DGREY), lambda u, v: np.full(u.shape, WHITE))
        box(m, 5, 43, v + 1, v + 2, 8, 10, lambda a, z, f, lit: pick(lit, BROWN, MAROON))


def arch(m, k, kind):           # the stone bridge, two cells long, a level high in the middle
    out = lambda v: v if kind == "near" else B - v      # noqa: E731
    h = lambda v: E * (1 - np.clip(out(v) / B, 0, 1) ** 1.3)     # noqa: E731

    def under(v, z):            # the opening for the river
        x = out(v)
        return (x < 34) & (z < 17 * np.sqrt(np.clip(1 - (x / 34) ** 2, 0, 1)))
    m.fig = "floor"
    m.solid(lambda u, v, z: (u >= 3) & (u < 45) & (v >= 0) & (v < B) & (z >= 0) & (z < 1 + h(v)) & ~under(v, z),
            lambda u, v, z, f, lit, eu, ev, ez: pick((f == TOPF) | (ez > h(ev) - .5) & (f == VF), planks(u, v), stone(v, z, lit)), (3, 45, 0, B, 0, E + 2), False)
    for u0 in (0, 43):
        m.fig = "near" if u0 else "hit"
        m.solid(lambda u, v, z, u0=u0: (u >= u0) & (u < u0 + 5) & (v >= 0) & (v < B) & (z >= 0) & (z < 7 + h(v)) & ~under(v, z),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, pick(v % 12 == 0, DGREY, LGREY), stone(v, z, lit)), (u0, u0 + 5, 0, B, 0, E + 9))
    for u0 in (-1, 42):
        m.fig = "near" if u0 > 0 else "hit"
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
        crag(m, ((14, 12, 26, k + 26, .3, 6), (35, 10, 22, k + 16, .8, 6), (24, 24, 20, k + 4, .2, 5)), True, box_=(0, B, 0, q + 6))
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


def crag(m, peaks, dark=False, base=0, box_=(0, B, 0, B)):
    """rock: many-sided peaks (u, v, foot radius, height, turn, sides), each
    side one flat grey by where it faces, broken by cracks"""
    u0, u1, v0, v1 = box_
    lat = np.array([[noise(i * 7 + 1, j * 5 + 2, 49 + dark) for i in range(12)] for j in range(12)])

    def lump(u, v):             # uneven ground: a lattice 5 units wide, eased between
        x, y = np.clip(np.asarray(u) / 5 + 1, 0, 10.99), np.clip(np.asarray(v) / 5 + 1, 0, 10.99)
        i, j = x.astype(int), y.astype(int)
        x, y = x - i, y - j
        return (lat[j, i] * (1 - x) + lat[j, i + 1] * x) * (1 - y) + (lat[j + 1, i] * (1 - x) + lat[j + 1, i + 1] * x) * y
    ramp = np.array([BLACK, DGREY, DGREY, GREY, GREY, LGREY, LGREY, WHITE] if not dark else
                    [BLACK, BLACK, DGREY, DGREY, DGREY, GREY, GREY, LGREY])
    P = []
    for cu, cv, R, H, turn, n in peaks:
        a = turn + np.arange(n) * 2 * np.pi / n
        P.append((cu, cv, H, np.cos(a) / R, np.sin(a) / R, [noise(i * 5, int(R * 7 + cu), 50) for i in range(n)]))

    def high(u, v):
        best, tone = np.full(np.shape(u), -9.0), np.zeros(np.shape(u))
        for cu, cv, H, nu, nv, ns in P:
            d = np.stack([(u - cu) * a + (v - cv) * b for a, b in zip(nu, nv)])
            i = d.argmax(0)
            h = H * (1 - d.max(0))
            left = np.array([m.left(a, b) / np.hypot(a, b) for a, b in zip(nu, nv)])   # its side's light
            t = (.5 + .36 * left + .3 * (np.array(ns) - .5))[i]
            best, tone = np.where(h > best, h, best), np.where(h > best, t, tone)
        q = lump(u, v)
        dl = (q - lump(np.asarray(u) + (1 if m.flip else -1) * 1.5, np.asarray(v) - (1 if m.flip else -1) * 1.5))
        return best + 16 * (q - .6) * np.clip(best / 14, 0, 1), tone + 1.6 * dl

    def col(u, v, z, f, lit, eu, ev, ez):
        h, t = high(eu, ev)
        t = np.where(f == TOPF, t, np.where(lit, .62, .28))
        g = noise(u // 2 + 3 * (z // 5), z // 3 + v // 3, 51)
        t = t + (g - .5) * .3 - .5 * (noise((u + v) // 2, z // 6, 52) < .07)
        return ramp[np.clip((t * 8).astype(np.int64), 0, 7)]
    m.solid(lambda u, v, z: (u >= u0) & (u < u1) & (v >= v0) & (v < v1) & (z >= base) & (z < high(u, v)[0]),
            col, (u0, u1, v0, v1, base, max(p[3] for p in peaks) + 7))


def boulder(m, cu, cv, r, h, s=0):
    m.fig = int(cu // 16 + cv // 16)
    m.solid(lambda u, v, z: (z >= 0) & (((u - cu) ** 2 + (v - cv) ** 2) / r ** 2 + (z / h) ** 2 < 1),
            lambda u, v, z, f, lit, eu, ev, ez: np.array([BLACK, DGREY, GREY, LGREY, WHITE])[np.clip(
                (2.0 + 1.5 * m.left(eu - cu, ev - cv) / r / 1.41 + 1.3 * ez / h - .9 + (noise(u + s, v + z, 53) - .5) * 1.1).astype(np.int64), 0, 4)],
            (cu - r, cu + r, cv - r, cv + r, 0, h))


def rod(m, a, b, r, colour):    # a round bar between two points
    a, b = np.array(a, float), np.array(b, float)
    d = b - a
    L = (d * d).sum()

    def inside(u, v, z):
        t = np.clip(((u - a[0]) * d[0] + (v - a[1]) * d[1] + (z - a[2]) * d[2]) / L, 0, 1)
        return (u - a[0] - t * d[0]) ** 2 + (v - a[1] - t * d[1]) ** 2 + (z - a[2] - t * d[2]) ** 2 < r * r
    lo, hi = np.minimum(a, b) - r - 1, np.maximum(a, b) + r + 1
    m.solid(inside, colour, (lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))


def bark(m, cu, cv, r):
    return lambda u, v, z, f, lit, eu, ev, ez: pick(m.left(eu - cu, ev - cv) > .5 * r * (2 * noise(u + v, z // 3, 54) - 1), BROWN,
                                                    pick(noise(u, z // 2, 55) < .3, BLACK, MAROON))


def conifer(m, cu, cv, R, H, pine=False):
    m.fig = int(cu // 16 + cv // 16)
    n = 5 if pine else 4
    m.solid(lambda u, v, z: (z >= 0) & (z < 9) & ((u - cu) ** 2 + (v - cv) ** 2 < 5), bark(m, cu, cv, 2), (cu - 3, cu + 3, cv - 3, cv + 3, 0, 9))

    def wide(z):
        t = (z - 5) / (H - 5)
        return R * (1 - t) * (.62 + .55 * (1 - t * n % 1)) + .4

    def leaf(u, v, z, f, lit, eu, ev, ez):
        t = (ez - 5) / (H - 5)
        s = m.left(eu - cu, ev - cv) / 1.41 / wide(ez)
        k = noise(u - v + 24, z // 2, 56 + int(cu))
        c = np.select([s + .9 * (k - .5) > .3, s + .9 * (k - .5) > -.45], [LGREEN, GREEN], DGREEN)
        if pine:                    # darker, its red trunk showing between the boughs
            c = np.select([s + .8 * (k - .5) > .45, s + .8 * (k - .5) > -.2], [GREEN, DGREEN], pick(k < .4, BLACK, DGREEN))
            c = pick((np.abs(s) < .17) & (t * n % 1 > .45), BROWN, c)
        return pick(t * n % 1 < .16, pick(k < .5, BLACK, DGREEN), c)
    m.fig = FOLIAGE                 # (Dayset: Buc stays in sight among the trees)
    m.solid(lambda u, v, z: (z >= 5) & (z < H) & ((u - cu) ** 2 + (v - cv) ** 2 < wide(z) ** 2), leaf, (cu - R - 2, cu + R + 2, cv - R - 2, cv + R + 2, 5, H))


def grove(m, k, kind):          # three trees, as on the game's cell
    if kind == "bush":
        conifer(m, 22, 26, 13, 30)
    elif kind == "one":
        conifer(m, 21, 24, 13, 50)
    elif kind[0] == "pine":
        for a in (((12, 32, 11, 56), (30, 12, 11, 60), (34, 36, 12, 50)), ((14, 14, 11, 58), (14, 36, 11, 50), (36, 28, 12, 60)))[kind[1]]:
            conifer(m, *a, pine=True)
    else:
        for a in (((12, 32, 11, 44), (32, 11, 11, 46), (34, 35, 12, 54)), ((13, 15, 11, 48), (12, 36, 11, 42), (36, 26, 12, 52)))[kind[1]]:
            conifer(m, *a)


def palm(m, cu, cv, H, R, lean=5):
    m.fig = int(cu // 16 + cv // 16)
    N = 5
    p = [(cu + lean * (i / N) ** 2, cv - lean * (i / N) ** 2, H * i / N) for i in range(N + 1)]
    for a, b in zip(p, p[1:]):
        rod(m, a, b, 2.1, lambda u, v, z, f, lit, eu, ev, ez, a=a: pick(z % 4 == 0, BLACK, pick(m.left(eu - a[0], ev - a[1]) > -.6, BROWN, MAROON)))
    tu, tv = p[-1][:2]
    m.fig = FOLIAGE
    for i in range(8):          # its fronds, arching out and down
        an = .35 + i * np.pi / 4
        du, dv = np.cos(an), np.sin(an)
        top = lambda t: H + 9 * t - 21 * t * t + 1      # noqa: E731
        width = lambda t: 4.3 * np.sqrt(np.clip(np.sin(np.pi * np.clip(t * .93 + .05, 0, 1)), 0, 1))     # noqa: E731

        def frond(u, v, z, du=du, dv=dv):
            t = ((u - tu) * du + (v - tv) * dv) / R
            q = np.abs((u - tu) * -dv + (v - tv) * du)
            return (t > 0) & (t < 1) & (q < width(t)) & (np.abs(z - top(t) + q * .45) < 1.3)

        def green(u, v, z, f, lit, eu, ev, ez, du=du, dv=dv):
            t = ((eu - tu) * du + (ev - tv) * dv) / R
            q = (eu - tu) * -dv + (ev - tv) * du
            rib = np.floor((t * R - np.abs(q)) / 2).astype(np.int64)
            c = pick(m.left(du, dv) + .5 * np.sign(q) > .1, LGREEN, GREEN)
            return pick(np.abs(q) < .6, DGREEN, pick(rib % 3 == 0, pick(m.left(du, dv) > .5, DGREEN, BLACK), c))
        m.solid(frond, green, (tu - R - 1, tu + R + 1, tv - R - 1, tv + R + 1, H - 16, H + 5))


def palms(m, k, kind):
    if kind == "two":
        palm(m, 13, 20, 38, 15)
        palm(m, 33, 32, 30, 14, -4)
    elif kind == "pond":
        m.fig = "floor"
        m.solid(lambda u, v, z: (z >= 0) & (z < .5) & ((u - 30) ** 2 / 15 ** 2 + (v - 28) ** 2 / 17 ** 2 < 1),
                lambda u, v, z, f, lit, eu, ev, ez: pick((eu - 30) ** 2 / 15 ** 2 + (ev - 28) ** 2 / 17 ** 2 > .84, WHITE, pick(noise(u, v, 22) < .5, LBLUE, MBLUE)),
                (14, 46, 10, 46, 0, 1), False)
        palm(m, 10, 16, 36, 15)
        palm(m, 13, 38, 28, 13, -4)
    else:
        palm(m, 21, 25, 44, 22)


def cacti(m, k, kind):
    def cactus(cu, cv, H, r):
        m.fig = int(cu // 16 + cv // 16)

        def skin(ca, cb, rr):
            def c(u, v, z, f, lit, eu, ev, ez):
                s = m.left(eu - ca, ev - cb) / 1.41 / rr
                rib = np.floor(s * 3.2 + 9).astype(np.int64)
                return np.select([(rib % 2 == 0) & (s < .5), s > .35, s > -.25], [pick(noise(rib, z // 3, 57) < .2, WHITE, DGREEN), LGREEN, GREEN], DGREEN)
            return c
        rod(m, (cu, cv, 0), (cu, cv, H), r, skin(cu, cv, r))
        for sg, z0, z1, d in ((1, H * .34, H * .72, r + 5), (-1, H * .46, H * .9, r + 4.5)):
            a = (cu + sg * d, cv - sg * d)
            rod(m, (cu, cv, z0), (*a, z0 + 1), r * .62, skin(cu, cv, r))
            rod(m, (*a, z0), (*a, z1), r * .68, skin(*a, r * .7))
    if kind == "two":
        cactus(13, 35, 30, 3.4)
        cactus(35, 13, 25, 3)
    else:
        cactus(23, 25, 42, 4.6)


def big_tree(m, k, _):          # the broad old tree: a level of trunk under a wide crown
    H = E * k
    for a, r in (((14, 32), 3), ((34, 33), 3.2), ((33, 14), 3), ((24, 38), 2.6)):
        rod(m, (*a, 0), (24, 24, 13), r, bark(m, 24, 24, 5))
    m.solid(lambda u, v, z: (z >= 0) & (z < H + 14) & ((u - 24) ** 2 + (v - 24) ** 2 < (6 + 4 * np.clip(1 - z / 14, 0, 1)) ** 2), bark(m, 24, 24, 6), (13, 35, 13, 35, 0, H + 14))
    m.fig = FOLIAGE
    for i, (cu, cv, z, r, h) in enumerate(((24, 24, 18, 20, 9), (10, 33, 13, 12, 8), (35, 12, 14, 12, 8), (36, 30, 11, 12, 8), (24, 38, 11, 12, 8), (13, 14, 17, 12, 8), (21, 22, 24, 11, 7))):
        def leaf(u, v, z_, f, lit, eu, ev, ez, cu=cu, cv=cv, z=z, r=r, h=h):
            s = .55 * m.left(eu - cu, ev - cv) / 1.41 / r + .75 * (ez - H - z) / h
            g = noise(u // 2 + z_ // 3, v // 2, 58) * .65 + noise(u, v + z_, 59) * .35
            c = np.select([s + 1.1 * (g - .5) > .42, s + 1.1 * (g - .5) > -.12, s + 1.1 * (g - .5) > -.5], [LGREEN, GREEN, DGREEN], BLACK)
            return pick((g < .1) & (s > -.2), pick(g < .05, BROWN, MAROON), c)
        m.solid(lambda u, v, z_, cu=cu, cv=cv, z=z, r=r, h=h: ((u - cu) ** 2 + (v - cv) ** 2) / r ** 2 + ((z_ - H - z) / h) ** 2 < 1, leaf,
                (cu - r, cu + r, cv - r, cv + r, H + z - h, H + z + h), i < 2)


def dead_tree(m, k, _):         # bare, in the reeds
    m.fig = 2
    limb = lambda *a: rod(m, *a, bark(m, 22, 24, 3))     # noqa: E731
    limb((22, 24, 0), (22, 23, 22), 3)
    for a, b, r in (((22, 23, 18), (12, 30, 34), 1.7), ((22, 23, 21), (32, 15, 38), 1.7), ((22, 23, 22), (20, 20, 44), 1.5), ((14, 29, 30), (7, 28, 40), 1),
                    ((16, 27, 27), (13, 36, 36), 1), ((29, 17, 34), (36, 18, 42), 1), ((27, 19, 30), (29, 9, 40), 1), ((21, 21, 34), (27, 23, 46), 1), ((22, 24, 12), (30, 31, 20), 1.2)):
        limb(a, b, r)
    reeds(m, ((8, 40), (40, 8), (38, 38), (44, 26), (28, 44), (12, 10), (30, 34), (6, 26), (42, 42), (20, 40)))


def reeds(m, at):
    for i, (u, v) in enumerate(at):
        m.fig = u // 16 + v // 16
        h = 7 + (i * 5) % 6
        m.dot(u, v, 0, ["r" if j < 3 and i % 2 else "g" if (j + i) % 3 else "d" for j in range(h)], {"g": LGREEN, "d": GREEN, "r": BROWN})


def burnt(m, k, kind):          # charred posts around a patch of grass
    pts = [(4, 4), (17, 3), (31, 4), (43, 4), (4, 18), (3, 32), (4, 43), (18, 44), (32, 43), (44, 18), (44, 31), (43, 43)]
    for i, (u, v) in enumerate(pts):
        m.fig = u // 16 + v // 16
        h = (19, 12, 23, 15, 9, 21, 14)[i % 7] - (4 if u > 30 and v > 30 else 0)
        wood = lambda a, z, f, lit, h=h: pick(z > h - 8, BLACK, pick(lit, BROWN, pick(a % 2 == 0, MAROON, BLACK)))        # noqa: E731
        box(m, u - 2, u + 3, v - 2, v + 3, 0, h, wood, lambda u, v: np.full(u.shape, BLACK))
    if kind == "wall":
        for r in ((2, 5, 0, B), (0, B, 2, 5)):
            box(m, *r, 0, 7, mat(stone))


def arcade(m, k, _):            # old stone arches in the grass
    for i, v in enumerate((14, 25, 36)):
        m.fig = 1 + v // 16
        m.solid(lambda u, v_, z, v=v: (v_ >= v - 3) & (v_ < v + 3) & (u >= 8) & (u < 42) & (z >= 0) & (z < 26) & ((u < 14) | (u >= 36) | (z > 13 + 7 * np.sqrt(np.clip(1 - ((u - 25) / 11) ** 2, 0, 1)))),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, LGREY, stone(np.where(f == VF, u, v), z, lit)), (8, 42, v - 3, v + 3, 0, 26))


def leaning(m, k, _):           # two stone slabs leaning together
    for s in (-1, 1):
        m.solid(lambda u, v, z, s=s: (v >= 15) & (v < 33) & (z >= 0) & (z < 26) & (np.abs(u - 24 - s * (14 - z * .55)) < 3),
                lambda u, v, z, f, lit, *_: pick(f == TOPF, LGREY, stone(np.where(f == VF, u, v), z, lit)), (4, 44, 15, 33, 0, 26))


def head(m, k, _):              # the stone face
    m.fig = 2
    m.solid(lambda u, v, z: (z >= 0) & (z < 6) & (np.maximum(np.abs(u - 24), np.abs(v - 24)) < 15), lambda u, v, z, f, lit, *_: pick(f == TOPF, GREY, stone(u + v, z, lit)), (8, 40, 8, 40, 0, 6))

    def face(u, v, z):
        f = v - 24              # it looks toward v+
        r = 11 + 1.5 * np.sin(z / 7)
        nose = (np.abs(u - 24) < 2.6) & (f > 0) & (f < 14.5 - .2 * np.abs(z - 30)) & (z > 24) & (z < 40)
        brow = (np.abs(u - 24) < 10) & (f > 0) & (f < 12.5) & (z > 39) & (z < 44)
        eye = (np.abs(np.abs(u - 24) - 5.5) < 3) & (f > 6.5) & (z > 34) & (z < 39)
        mouth = (np.abs(u - 24) < 6) & (f > 8.5) & (z > 16) & (z < 19)
        return ((u - 24) ** 2 / 100 + f ** 2 / 110 < 1) & (z < 54) & (r > 0) & ~eye & ~mouth | nose | brow
    m.solid(lambda u, v, z: (z >= 5) & face(u, v, z),
            lambda u, v, z, f, lit, eu, ev, ez: pick(m.left(eu - 24, ev - 24) + 9 * (noise(u // 2, z // 2, 60) - .5) > 1, LGREY, pick(noise(v, z, 61) < .2, BLACK, pick(m.left(eu - 24, ev - 24) > -9, GREY, DGREY))),
            (10, 38, 10, 40, 5, 54))


def gnome(m, k, kind):          # the red-capped spring keeper among wet stones
    for a in ((10, 26, 7, 9), (38, 24, 7, 8), (26, 10, 8, 10), (24, 39, 7, 7), (36, 37, 6, 6)):
        boulder(m, *a)
    m.fig = 2
    beard = lambda u, v, z, f, lit, eu, ev, ez: pick(m.left(eu - 24, ev - 24) + 9 * (noise((u - v) // 2, z // 5, 62) - .5) > 0, WHITE, pick(noise(v, z, 63) < .15, GREY, LGREY))      # noqa: E731
    m.solid(lambda u, v, z: (z >= 0) & (z < 24) & ((u - 24) ** 2 + (v - 24) ** 2 < (15 - z * .3) ** 2), beard, (8, 40, 8, 40, 0, 24))
    m.solid(lambda u, v, z: (z >= 22) & (z < 34) & ((u - 24) ** 2 + (v - 24) ** 2 < 52),
            lambda u, v, z, f, lit, eu, ev, ez: pick((np.abs(z - 28) < 2) & (np.abs(np.abs(m.left(eu - 24, ev - 24)) - 4) < 1.6), BLACK, YELLOW), (16, 32, 16, 32, 22, 34))
    m.solid(lambda u, v, z: (z >= 32) & (((u - 24) ** 2 + (v - 24) ** 2) / 121 + ((z - 32) / 9) ** 2 < 1),     # a broad red cap
            lambda u, v, z, f, lit, eu, ev, ez: pick(ez < 33, BLACK, pick(m.left(eu - 24, ev - 24) < -7, MAROON, pick(noise(u // 3, v // 3, 64) < .12, WHITE, RED))), (12, 36, 12, 36, 32, 42))
    if kind == "wet":
        for i in range(10):
            a = i * np.pi / 5
            m.dot(24 + 13 * np.cos(a), 24 + 13 * np.sin(a), 6 + (i * 7 + 5 * m.phase) % 11, ["#", "#"], {"#": WHITE if i % 3 else LBLUE})


def grave(m, k, _):
    m.fig = "floor"
    m.solid(lambda u, v, z: (z >= 0) & (z < 3) & (np.abs(u - 28) < 13) & (np.abs(v - 24) < 9), lambda u, v, z, f, lit, *_: pick(noise(u // 2, v, 65) < .3, MAROON, pick(f == TOPF, BROWN, MAROON)), (15, 41, 15, 33, 0, 3), False)
    m.fig = 1
    m.solid(lambda u, v, z: (u >= 9) & (u < 14) & (np.abs(v - 24) < 10) & (z >= 0) & (z < 14 + np.sqrt(np.clip(100 - (v - 24) ** 2, 0, None))),
            lambda u, v, z, f, lit, *_: pick(f == UF, pick((np.abs(v - 24) < 6) & (z % 4 == 1) & (z > 6) & (z < 20), BLACK, GREY), pick(lit, LGREY, WHITE)), (9, 14, 14, 34, 0, 24))


def pit(m, k, _):
    m.fig = "floor"
    m.solid(lambda u, v, z: (u >= 4) & (u < 44) & (v >= 4) & (v < 44) & (z >= 0) & (z < .5), lambda u, v, z, *_: pick((u < 9) | (u >= 39) | (v < 9) | (v >= 39), pick((u + v) % 6 == 0, MAROON, BROWN), pick((u < 13) | (v < 13), MAROON, BLACK)), (4, 44, 4, 44, 0, 1), False)


def fence(m, k, _):             # palings along u
    m.fig = "hit"
    for u in range(1, B, 6):
        h = 17 + (u * 7 % 5)
        box(m, u, u + 4, 22, 25, 0, h, lambda a, z, f, lit: pick(a % 2 == 0, pick(lit, BROWN, MAROON), pick(lit, MAROON, BLACK)))
    for z in (6, 13):
        box(m, 0, B, 25, 26, z, z + 2, lambda a, z, f, lit: np.full(np.shape(a), MAROON), line=False)


def sign(m, k, _):
    m.fig = 2
    post = lambda a, z, f, lit: pick(lit, BROWN, MAROON)        # noqa: E731
    box(m, 22, 26, 22, 26, 0, 20, post)
    box(m, 22, 27, 9, 39, 14, 31, lambda a, z, f, lit: pick((f == UF) & (z % 5 == 0) & (a > 13) & (a < 35) & (noise(a // 3, z, 66) < .7), BLACK, pick((z == 14) | (z == 30), MAROON, pick(lit, BROWN, pick(noise(a // 6, z // 3, 67) < .3, MAROON, BROWN)))))
    boulder(m, 34, 20, 5, 5)


def slab(m, k, kind):           # grey stone ramps
    h = (lambda u, v: E * (1 - v / B)) if kind == "up" else (lambda u, v: E * v / B)
    m.fig = "floor"
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < h(u, v)), lambda u, v, z, f, lit, *_: pick(
        f == TOPF, pick(noise(u, v, 17) < .06, DGREY, GREY), pick(lit, LGREY, DGREY)), (0, B, 0, B, 0, E), False)


def dungeon(m, k, _):           # the barred cave mouth, its chains and plank
    box(m, 0, B, 0, 20, 0, 40, mat(stone, on(VF, lambda c, a, z, lit: opening(c, a, z, 11, 37, 0, 33, pick(a % 6 == 0, BLACK, DGREY), BLACK, True)),
                                   on(VF, lambda c, a, z, lit: pick(((a // 5 + z // 4) % 5 == 0) & (z > 34), YELLOW, c))), lambda u, v: np.full(u.shape, LGREY))
    m.fig = "floor"
    box(m, 12, 36, 20, B, 0, 2, lambda a, z, f, lit: pick(lit, BROWN, MAROON), lambda u, v: planks(v, u))
    m.fig = "hit"
    for u in (12, 35):
        rod(m, (u, 20, 30), (u, 46, 3), .8, lambda u, v, z, *_: pick(z % 3 == 0, GREY, BLACK))


def stones(m, k, kind):
    for a in {"big": ((20, 20, 11, 13), (36, 33, 5, 5), (18, 38, 5, 4), (38, 14, 3, 3)), "few": ((12, 30, 5, 5), (32, 14, 5, 6), (34, 36, 6, 6), (19, 13, 3, 3)),
              "sand": ((21, 18, 9, 10), (33, 34, 6, 6), (13, 34, 4, 3)),
              "wet": ((9, 24, 7, 8), (24, 9, 7, 9), (25, 26, 8, 9), (39, 22, 6, 6), (22, 40, 6, 7), (39, 39, 5, 5), (9, 9, 5, 6), (9, 39, 4, 4), (40, 8, 5, 5)),
              "stream": ((13, 22, 11, 14), (27, 12, 9, 12), (33, 30, 9, 9), (20, 37, 6, 6))}[kind]:
        boulder(m, *a)
    if kind in ("wet", "stream"):       # white water around them
        m.fig = "floor"
        m.solid(lambda u, v, z: (u >= 2) & (u < 46) & (v >= 2) & (v < 46) & (z >= 0) & (z < .4), lambda u, v, z, *_: pick(noise(u // 2, v // 2, 68) * .6 + noise(u, v, 69) * .4 < .22, WHITE, 0), (2, 46, 2, 46, 0, 1), False)


def mountain(m, k, kind):
    crag(m, {"dark": ((22, 21, 27, 60, .3, 7), (36, 33, 17, 38, 1.1, 6), (11, 36, 15, 33, .7, 6), (35, 11, 14, 36, .2, 5)),
             "tall": ((20, 24, 29, 66, .9, 7), (36, 15, 17, 45, .2, 6), (34, 36, 16, 30, 1.4, 6), (9, 10, 14, 34, .5, 5)),
             "low": ((15, 18, 22, 46, .1, 6), (34, 22, 20, 52, .8, 7), (22, 37, 17, 34, .4, 6), (39, 39, 12, 24, 1.2, 5)),
             "small": ((23, 22, 22, 40, .5, 6), (35, 33, 14, 26, 1.0, 5), (11, 33, 12, 22, .2, 6))}[kind], kind in ("dark", "low"))


def iceberg(m, k, kind):
    P = ((21, 22, 20, 46, .3, 6), (33, 32, 14, 28, .9, 5), (12, 34, 12, 25, .2, 5)) if kind == "a" else ((26, 20, 19, 42, 1.2, 6), (15, 31, 15, 33, .5, 5), (36, 34, 11, 20, .1, 5))

    def high(u, v):
        best, tone = np.full(np.shape(u), -9.0), np.zeros(np.shape(u))
        for cu, cv, R, H, turn, n in P:
            a = turn + np.arange(n) * 2 * np.pi / n
            d = np.stack([((u - cu) * np.cos(b) + (v - cv) * np.sin(b)) / R for b in a])
            h, i = H * (1 - d.max(0)), d.argmax(0)
            t = np.array([m.left(np.cos(b), np.sin(b)) / 1.41 for b in a])[i]
            best, tone = np.where(h > best, h, best), np.where(h > best, t, tone)
        return best, tone

    def ice(u, v, z, f, lit, eu, ev, ez):
        t = high(eu, ev)[1]
        n = noise(u, z + v, 70)
        return pick(ez < 3, LBLUE, pick(t > -.1, pick(n < .05, LBLUE, WHITE), pick(n < .3 - .3 * t, pick(n < .1, MBLUE, LBLUE), WHITE)))
    m.solid(lambda u, v, z: (u >= 0) & (u < B) & (v >= 0) & (v < B) & (z >= 0) & (z < high(u, v)[0]), ice, (0, B, 0, B, 0, 48), False)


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
NATURE = {                      # rocks and plants -> (builder, kind)
    0x054: (grove, ("tree", 0)), 0x055: (grove, ("tree", 1)), 0x056: (grove, ("pine", 0)), 0x057: (grove, ("pine", 1)), 0x059: (grove, "one"), 0x05A: (grove, "bush"),
    0x058: (palms, "two"), 0x0B5: (palms, "one"), 0x08B: (palms, "pond"), 0x06C: (cacti, "two"), 0x06D: (cacti, "one"), 0x0B2: (big_tree, 0), 0x05B: (dead_tree, 0),
    0x0B3: (burnt, "wall"), 0x0B4: (burnt, "posts"), 0x07E: (arcade, 0), 0x07F: (arcade, 0), 0x08E: (leaning, 0), 0x08F: (leaning, 0),
    0x00E: (stones, "big"), 0x00F: (stones, "few"), 0x0C7: (stones, "sand"), 0x040: (stones, "stream"), 0x041: (stones, "stream"), 0x042: (stones, "wet"), 0x043: (stones, "wet"),
    0x02F: (mountain, "dark"), 0x050: (mountain, "tall"), 0x051: (mountain, "low"), 0x048: (mountain, "small"), 0x0B0: (iceberg, "a"), 0x0B1: (iceberg, "b"),
    0x09B: (head, 0), 0x0AA: (gnome, "dry"), 0x0AB: (gnome, "wet"), 0x0CE: (grave, 0), 0x0BC: (pit, 0), 0x097: (fence, 0), 0x09A: (fence, 0), 0x0AD: (sign, 0),
    0x1EC: (slab, "up"), 0x1ED: (slab, "down"), 0x1E5: (dungeon, 0),
}
WATERWORKS = {"cascade": cascade, "step": step_fall, "mist": mist}
_made = {}


def piece(t, flip=False, k=0, phase=0, joins="", arg=None):
    """-> index image, nearness (u + v of what the pixel hits), the figures' depth,
    stands-up flag, x, y of its top-left from the block's top corner"""
    key = (t, flip, k, phase, joins, arg)
    if key not in _made:
        fn, kind = (WATERWORKS[t], arg) if t in WATERWORKS else HOUSES.get(t) or SMALL.get(t) or NATURE[t]
        m = Model(flip, phase, joins)
        fn(m, k, kind)
        _made[key] = m.done()
    return _made[key]


def sheet(rom, out, ids=None, s=2):
    """original cell x3 | model"""
    from PIL import Image, ImageDraw
    import render_tiles
    pal = np.array(render_tiles.get_palette(rom, 10), np.uint8)[:, :3]
    ab = GridAB(rom)
    ims = []
    for t in ids or sorted({**HOUSES, **SMALL, **NATURE}):
        a, _ = ab.render([(0, 0, t)])
        r, c = np.flatnonzero((a > 0).any(1)), np.flatnonzero((a > 0).any(0))
        a = a[r[0]:r[-1] + 1, c[0]:c[-1] + 1].repeat(3, 0).repeat(3, 1)
        p = piece(t, k=1 if t in (0x52, 0x53, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8, 0xA9, 0x1EA, 0x1EB, 0x1E3, 0x1E6, 0x1E7, 0x94, 0x9D, 0xB2) else 0)[0]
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
    sheet((Path(__file__).resolve().parents[1] / "rop-original.gen").read_bytes(), sys.argv[1])
