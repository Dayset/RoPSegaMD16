#!/usr/bin/env python3
"""The art kit in the game's plane grid (#339): cache + numpy composer + check
against the 8 MB atlas engine (tools/kit_oracle.py).

Plane px of frame pixel (fx, fy) of cell (wx, wy) at lift dy: P_x = 16 u - 42 + fx,
P_y = 8 v - 87 - dy + fy, u = wx - wy, v = wx + wy. The kit cuts the frame after
padding 1 row / 6 columns, so piece tile (r, c) of a layer at level lev is plane
tile column 2 u - 6 + c, row v - 11 - lev + r.
"""
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import Grid  # noqa: E402
from grid_kit import kit, variants  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / 'build' / 'kit2.pkl'
PAD = (1, 6)
COL0, ROW0 = -6, -11


def data():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    g = Grid((REPO / 'rop-original.gen').read_bytes())
    K, pieces = kit(g, variants(g), PAD)
    CACHE.write_bytes(pickle.dumps((K, pieces)))
    return K, pieces


def compose(K, pieces, parts_cells, r0, r1, c0, c1):
    """plane tiles rows r0..r1-1, columns c0..c1-1 (index image) from
    [(wx, wy, [(stream, d3, lev)])] in painter order"""
    C = np.zeros(((r1 - r0) * 8, (c1 - c0) * 8), np.uint8)
    for wx, wy, parts in sorted(parts_cells, key=lambda e: (e[0], e[1])):
        u, v = wx - wy, wx + wy
        for s, d3, lev in parts:
            for r, c, k in pieces[(s, d3)]:
                tr, tc = v + ROW0 - lev + r - r0, 2 * u + COL0 + c - c0
                if 0 <= tr < r1 - r0 and 0 <= tc < c1 - c0:
                    t = K[k].reshape(8, 8)
                    sub = C[8 * tr:8 * tr + 8, 8 * tc:8 * tc + 8]
                    sub[t > 0] = t[t > 0]
    return C


if __name__ == '__main__':
    import time
    t = time.time()
    K, pieces = data()
    print(len(K), 'kit tiles', sum(len(e) for e in pieces.values()), 'uses', len(pieces), 'pieces', round(time.time() - t), 's')
