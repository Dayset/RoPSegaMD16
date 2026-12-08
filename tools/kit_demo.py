#!/usr/bin/env python3
"""Stand-alone ROM of the from-scratch iso engine (#336): kit tiles + piece
records + the overworld cell map of a 64x64-cell region, a 68000 composer
(tools/kit_demo.s) and a scripted walk. Not the game: it shows the engine's
cost and smoothness in a ROM far under 1 MB.

  kit_demo.py build        -> build/kit-demo.rom (+ build/kitdemo/*.bin)
  kit_demo.py ref CX CY    -> build/kitdemo/ref.npy, the 320x224 index window at
                              camera (CX, CY) from the numpy composer
Cell coordinates are relative to the region (X0, Y0); u = wx - wy + 64,
v = wx + wy; a piece tile (r, c) of a layer at level lev sits at tile
column 2u + c, row v + 8 - lev + r.
"""
import pickle
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e358_atlas import overworld_cells  # noqa: E402
from grid_atlas import FH, NW, Grid  # noqa: E402
from grid_kit import kit, variants  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / 'build' / 'kitdemo'
X0, Y0, RW = 96, 80, 64
START = (125 - X0, 111 - Y0)
# W x6, N x3, E x3, S x3 (as tools/grid_video.py), 24 frames a cell
STEPS = [(-1, 0)] * 6 + [(0, -1)] * 3 + [(1, 0)] * 3 + [(0, 1)] * 3
FPC = 24


def data():
    cache = OUT / 'kit.pkl'
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    g = Grid((REPO / 'rop-original.gen').read_bytes())
    K, pieces = kit(g, variants(g))
    buc = b''
    for base, mir in ((8, 0), (0, 1), (0, 0), (8, 1)):      # N E S W (tools/grid_video.py TPL)
        for pose in (0, 6, 1, 7):
            img = g.call(0x180 + base + pose, mir)[0][80:112, 40:72]
            for tx in range(4):                                # a 4x4 sprite, column-major tiles
                for ty in range(4):
                    t = img[8 * ty:8 * ty + 8, 8 * tx:8 * tx + 8]
                    buc += (t[:, 0::2] << 4 | t[:, 1::2]).astype(np.uint8).tobytes()
    cells = [(wx - X0, wy - Y0, t) for wx, wy, t in overworld_cells(g.ab)
             if 0 <= wx - X0 < RW and 0 <= wy - Y0 < RW]
    parts = {}
    for t in {t for *_, t in cells}:
        parts[t] = [(s, d3, lev) for s, d3, lev in g.cells([(0, 0, t)])[0][3]]
    r = (K, pieces, cells, parts, buc)
    cache.write_bytes(pickle.dumps(r))
    return r


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    K, pieces, cells, parts, buc = data()
    recs = bytearray(2)
    off = {}
    for key, ents in sorted(pieces.items()):
        off[key] = len(recs)
        ents = sorted(ents, key=lambda e: (e[1], e[0]))        # by column, then row
        cidx = bytes(next((j for j, e in enumerate(ents) if e[1] >= c), len(ents)) for c in range(16))
        recs += struct.pack('>H', len(ents)) + cidx + b''.join(struct.pack('>HBB', k, r, c) for r, c, k in ents)
    assert len(recs) < 65536
    ct = {}
    ctdata = bytearray()
    ctoff = [0]
    for t in sorted(parts):
        if not parts[t]:
            continue
        ct[t] = len(ct) + 1
        ctoff.append(len(ctdata))
        ctdata += struct.pack('>H', len(parts[t])) + b''.join(struct.pack('>HH', off[(s, d3)], lev) for s, d3, lev in parts[t])
    assert len(ctdata) < 32768
    m = np.zeros((RW, RW), '>u2')
    for wx, wy, t in cells:
        m[wy, wx] = ct.get(t, 0)
    pix = (K[:, 0::2] << 4 | K[:, 1::2]).astype(np.uint8).tobytes()
    rom = (REPO / 'rop-original.gen').read_bytes()
    pal = rom[0xCC9D8 + 10 * 32:0xCC9D8 + 11 * 32]
    # camera top-left per frame (px): the diamond centre of the cell is (16u + 56, 8(v + 8) + 96)
    h = {(wx, wy): (t >> 13) & 7 for wx, wy, t in cells}
    x, y = START
    path = []
    for dx, dy in STEPS:
        d = {(0, -1): 0, (1, 0): 1, (0, 1): 2, (-1, 0): 3}[(dx, dy)]
        for t in range(FPC):
            f = t / FPC
            fx, fy = x + dx * f, y + dy * f
            lift = 8 * (h.get((x, y), 0) + (h.get((x + dx, y + dy), 0) - h.get((x, y), 0)) * f)
            u, v = fx - fy + 64, fx + fy
            path.append((int(round(16 * u + 56 - 160)), int(round(8 * (v + 8) + 96 - 112 - lift)), 1380 + (d * 4 + int(f * 4)) * 16))
        x, y = x + dx, y + dy
    files = {'kit.bin': pix, 'recs.bin': bytes(recs), 'ctoff.bin': struct.pack('>%dH' % len(ctoff), *ctoff),
             'ctdata.bin': bytes(ctdata), 'map.bin': m.tobytes(), 'pal.bin': pal,
             'path.bin': b''.join(struct.pack('>hhH', *p) for p in path), 'buc.bin': buc}
    for n, b in files.items():
        (OUT / n).write_bytes(b)
    (OUT / 'nfr.inc').write_text('NFR\tequ %d\n' % len(path))
    r = subprocess.run([str(REPO / 'tools/vasm/vasmm68k_mot'), '-Fbin', '-m68000', '-no-opt', '-I', str(OUT), '-L', str(OUT / 'kit.lst'),
                        '-o', str(REPO / 'build/kit-demo.rom'), str(REPO / 'tools/kit_demo.s')], capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-1500:])
    r.check_returncode()
    b = (REPO / 'build/kit-demo.rom').read_bytes()
    (REPO / 'build/kit-demo.rom').write_bytes(b + bytes(-len(b) % 131072))
    print('ROM %d bytes; kit %d tiles, recs %d, celltab %d+%d, map %d, path %d frames' % (
        len(b), len(K), len(recs), len(ctoff) * 2, len(ctdata), m.size * 2, len(path)))
    print({n: len(b) for n, b in files.items()})


def ref(cx, cy):
    K, pieces, cells, parts, buc = data()
    H, W = (126 + 8 + 20) * 8, (2 * 128 + 16) * 8
    C = np.zeros((H, W), np.uint8)
    for wx, wy, t in sorted(cells):
        u, v = wx - wy + 64, wx + wy
        for s, d3, lev in parts[t]:
            for r, c, k in pieces[(s, d3)]:
                y, x = 8 * (v + 8 - lev + r), 8 * (2 * u + c)
                tt = K[k].reshape(8, 8)
                sub = C[y:y + 8, x:x + 8]
                sub[tt > 0] = tt[tt > 0]
    w = C[cy:cy + 224, cx:cx + 320]
    np.save(OUT / 'ref.npy', w)
    return w


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build()
    else:
        ref(int(sys.argv[2]), int(sys.argv[3]))
