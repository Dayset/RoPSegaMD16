#!/usr/bin/env python3
"""The 4x overworld for the pre-drawn view (ROP_X2=1, test, #4x-world).

GridAB2 draws game cells on a display grid twice as fine each way: display
cell (2x+i, 2y+j), i, j in 0..1, is a quarter of game cell (x, y), on the
same 16 x 8 lattice as now. A plain field cell (tools/xk_world.py) fills its
four display cells with the original cell; any other cell is the original
pixel-doubled, its middle on the four's middle. Heights: 16 px a level.
Owner depth is the display depth (X + Y); a doubled cell owns 2(x + y) + 1,
the depth of a figure standing on it (the runtime maps a game position P,
1/16 cell, to 2P + 8). Levels stay game levels.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import FH, NW, OWN0, TOP, GridAB  # noqa: E402

LIFT = 16                       # px a level on the display grid


class GridAB2(GridAB):
    LIFT = LIFT

    def __init__(self, rom):
        GridAB.__init__(self, rom)
        import xk_world
        self.w = xk_world.World(rom)

    def lowest_cells(self, cells):
        return [(2 * x + i, 2 * y + j, t) for x, y, t in cells for j in range(2) for i in range(2)]

    def doubled(self, t, phase):
        """-> the cell pixel-doubled, its levels, and the offset of its
        cropped top-left from the doubled frame origin (cached per cell)"""
        if not hasattr(self, "_dbl"):
            self._dbl = {}
        if (t, phase) not in self._dbl:
            C, (ox, oy) = GridAB.render(self, [(0, 0, t)], phase, own=True, dy0=0)
            L = self.lvl
            r, c = np.flatnonzero((C > 0).any(1)), np.flatnonzero((C > 0).any(0))
            C, L = C[r[0]:r[-1] + 1, c[0]:c[-1] + 1], L[r[0]:r[-1] + 1, c[0]:c[-1] + 1]
            self._dbl[(t, phase)] = (C.repeat(2, 0).repeat(2, 1), L.repeat(2, 0).repeat(2, 1),
                                     2 * (ox + c[0]), 2 * (oy + r[0]))
        return self._dbl[(t, phase)]

    def render(self, cells, phase=0, own=False, dy0=0):
        items = []
        for wx, wy, t in cells:
            h = (t >> 13) & 7
            if self.w.repeat(t):
                parts = self.cells([(0, 0, t)], phase)[0][3]
                side = (self.props(parts[-1][0]) >> 7) & 1
                for j in range(2):
                    for i in range(2):
                        X, Y = 2 * wx + i, 2 * wy + j
                        items.append((X + Y, X, 'c', (X, Y, h, side, parts)))
            else:
                C2, L2, ox2, oy2 = self.doubled(t, phase)
                d = 2 * (wx + wy) + 1
                fx = 16 * (2 * wx - 2 * wy) + 56 - 112 + ox2
                fy = 8 * (2 * wx + 2 * wy + 1) + 96 - 192 + oy2
                items.append((d, 2 * wx, 'd', (fx, fy, C2, d, L2)))
        xs, ys, xe, ye = [], [], [], []
        for _, _, k, v in items:
            if k == 'c':
                X, Y = v[0], v[1]
                xs.append(16 * (X - Y))
                ys.append(8 * (X + Y) - LIFT * 8)
                xe.append(16 * (X - Y) + NW)
                ye.append(8 * (X + Y) + FH)
            else:
                xs.append(v[0])
                ys.append(v[1])
                xe.append(v[0] + v[2].shape[1])
                ye.append(v[1] + v[2].shape[0])
        ox, oy = min(xs), min(ys)
        W = (max(xe) - ox + 15) // 8 * 8
        H = (max(ye) - oy + 15 + dy0) // 8 * 8
        C = np.zeros((H, W), np.uint8)
        O = np.full((H, W), -1, np.int16) if own else None
        L = np.zeros((H, W), np.uint8) if own else None
        for _, _, k, v in sorted(items, key=lambda a: (a[0], a[1])):
            if k == 'd':
                fx, fy, C2, d, L2 = v
                sl = (slice(fy - oy + dy0, fy - oy + dy0 + C2.shape[0]), slice(fx - ox, fx - ox + C2.shape[1]))
                m = C2 > 0
                C[sl][m] = C2[m]
                if own:
                    O[sl][m] = d + OWN0
                    L[sl][m] = L2[m]
                continue
            X, Y, h, side, parts = v
            X0, Y0 = 16 * (X - Y) - ox, 8 * (X + Y) - oy + dy0
            for n, (s, d3, lev) in enumerate(parts):
                img, m = self.call(s, d3)
                top = n == len(parts) - 1
                lv = np.full((FH, NW), h + side, np.uint8)
                if own and top:
                    lv[np.arange(FH)[:, None] < TOP - 8 * side - 1] = 15
                if top:
                    lifts = [LIFT * lev + d for d in (-1, 0, 1)] if lev else [0]
                    if side:
                        lifts += [LIFT * lev + 8, LIFT * lev + 9]
                else:               # a stack layer: both halves of its doubled level
                    lifts = [LIFT * lev + d for d in (0, 1, 8, 9)]
                for dy in lifts:
                    sl = (slice(Y0 - dy, Y0 - dy + FH), slice(X0, X0 + NW))
                    C[sl][m] = img[m]
                    if own:
                        O[sl][m] = X + Y + OWN0
                        L[sl][m] = lv[m]
        self.own, self.lvl = O, L
        return C, (ox, oy)
