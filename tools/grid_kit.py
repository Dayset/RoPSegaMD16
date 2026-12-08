#!/usr/bin/env python3
"""From-scratch art kit for a 1 MB smooth iso view (#336).

One image per terrain piece (stream, path) on the 16/8 grid: every lift
variant the world uses is merged into it, so each piece is stored once and
a height stack is the same piece 8 px higher per level (a tile row).

  grid_kit.py           kit size, composer cost model, match against the grid render
  grid_kit.py build     build/grid_kit.bin (what the 68000 composer reads) + the 1 MB budget

Kit file (big endian): 'GKIT', nk.w, np.w; piece index 2 x 589 words (stream * 2 +
path -> record offset / 2, 0 none); records: n.w, n x (kit id.w, row.b, col.b);
kit: nk x 32 bytes (4 bpp; a pixel is opaque when it is not 0).
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grid_atlas import FH, NW, Grid, areas, pieces_of  # noqa: E402
from e358_atlas import overworld_cells  # noqa: E402

ROM = Path(__file__).resolve().parent.parent / 'rop-original.gen'


def variants(g):
    """{(stream, path): set of lift tuples} over every area, and the cells"""
    v = {}
    for _n, cells in areas(g.ab):
        for key, *_ in pieces_of(g, cells):
            v.setdefault(key[:2], set()).add(key[2])
    return v


def merged(g, s, d3, offs):
    i0, m0 = g.call(s, d3)
    img = np.zeros_like(i0)
    for d in sorted(offs):
        sh, sm = np.roll(i0, -d, 0), np.roll(m0, -d, 0)
        img[sm] = sh[sm]
    return img


def kit(g, v, pad=(0, 0)):
    """-> (kit tiles, {piece: [(row, col, kit id)]}); pad = (rows above, columns
    left) added to the frame before it is cut into tiles: the game's plane grid
    sits 1 row / 6 columns off the frame (P_x = 16 u - 42 + fx, P_y = 8 v - 87 + fy)"""
    ids, tiles, pieces = {}, [], {}
    for (s, d3), offs in sorted(v.items()):
        t = merged(g, s, d3, set().union(*offs))
        t = np.pad(t, ((pad[0], -(FH + pad[0]) % 8), (pad[1], -(NW + pad[1]) % 8)))
        nr, nc = t.shape[0] // 8, t.shape[1] // 8
        t = t.reshape(nr, 8, nc, 8).transpose(0, 2, 1, 3)
        ents = []
        for r in range(nr):
            for c in range(nc):
                tt = t[r, c].reshape(64)
                if tt.any():
                    b = tt.tobytes()
                    if b not in ids:
                        ids[b] = len(tiles)
                        tiles.append(tt)
                    ents.append((r, c, ids[b]))
        pieces[(s, d3)] = ents
    return np.array(tiles), pieces


def compose(g, K, pieces, cells):
    """the CPU composer, in numpy: every layer of every cell once, at 8 px a
    level, tile by tile in painter order (dst = dst & ~mask | pixels)"""
    cl = g.cells(cells)
    xs = [16 * (wx - wy) for wx, wy, *_ in cl]
    ys = [8 * (wx + wy) for wx, wy, *_ in cl]
    ox, oy = min(xs), min(ys) - 64
    W = (max(xs) - ox + NW + 15) // 8 * 8
    H = (max(ys) - oy + FH + 15) // 8 * 8
    C = np.zeros((H, W), np.uint8)
    for wx, wy, h, parts in cl:
        X, Y = 16 * (wx - wy) - ox, 8 * (wx + wy) - oy
        for s, d3, lev in parts:
            for r, c, k in pieces[(s, d3)]:
                y, x = Y + 8 * r - 8 * lev, X + 8 * c
                t = K[k].reshape(8, 8)
                sub = C[y:y + 8, x:x + 8]
                sub[t > 0] = t[t > 0]
    return C, (ox, oy)


def match(g, K, pieces, cells):
    ref, o1 = g.render(cells)
    got, o2 = compose(g, K, pieces, cells)
    assert o1 == o2
    H, W = min(ref.shape[0], got.shape[0]), min(ref.shape[1], got.shape[1])
    a, b = ref[:H, :W], got[:H, :W]
    m = (a > 0) | (b > 0)
    return (a == b)[m].mean(), int(m.sum())


def main():
    g = Grid(ROM.read_bytes())
    v = variants(g)
    K, pieces = kit(g, v)
    nt = sum(len(e) for e in pieces.values())
    print('pieces %d (stream, path), %d lift sets, kit %d tiles = %d KB (4 bpp), %d tile uses'
          % (len(pieces), sum(len(o) for o in v.values()), len(K), len(K) * 32 // 1024, nt))
    pix = (K[:, 0::2] << 4 | K[:, 1::2]).astype(np.uint8).tobytes()
    from dd5c import dd5c_compress
    for blk in (32, 64):
        n = blk * 32
        print('  $DD5C in %d-tile blocks: %d B' % (blk, sum(len(dd5c_compress(pix[i:i + n])) + 2 for i in range(0, len(pix), n))))
    fl = {}
    for t in K:
        t = t.reshape(8, 8)
        fl[min(x.tobytes() for x in (t, t[:, ::-1], t[::-1], t[::-1, ::-1]))] = 1
    print('  distinct under flips: %d' % len(fl))
    cost(g, pieces)
    for name, cells in areas(g.ab):
        if name == 'overworld' or name == 'big':
            f, n = match(g, K, pieces, cells)
            print('  %-9s pixels equal to the grid render: %.2f%% of %d' % (name, 100 * f, n))
            if name == 'big':
                break


def cost(g, pieces):
    """tile blits to compose a 42x28-tile window and to step it by one tile
    column / row, around the overworld spawn (counts, the model of the CPU
    composer: one blit = one kit tile laid on its screen tile)"""
    cells = overworld_cells(g.ab)
    cl = g.cells(cells)
    ox = min(16 * (wx - wy) for wx, wy, *_ in cl)
    oy = min(8 * (wx + wy) for wx, wy, *_ in cl) - 64
    cx, cy = 56 + 16 * (125 - 111) - ox, 96 + 8 * (125 + 111) - oy
    tx0, ty0 = (cx - 168) // 8, (cy - 112) // 8
    n = np.zeros((28 + 40, 42 + 40), int)
    for wx, wy, h, parts in cl:
        if abs(wx - 125) > 24 or abs(wy - 111) > 24:
            continue
        X, Y = 16 * (wx - wy) - ox, 8 * (wx + wy) - oy
        for ps, d3, lev in parts:
            for r, c, k in pieces[(ps, d3)]:
                ty, tx = (Y - 8 * lev) // 8 + r - ty0, X // 8 + c - tx0
                if 0 <= ty < n.shape[0] and 0 <= tx < n.shape[1]:
                    n[ty, tx] += 1
    w = n[:28, :42]
    print('window 42x28: %d blits (%.2f a tile, max %d), column %d, row %d'
          % (w.sum(), w.mean(), w.max(), w[:, 20].sum(), w[14].sum()))


def build(g, v):
    import struct
    import zlib
    from build_assets import TABLES, read_table
    from dd5c import dd5c_compress
    from extract_text import dd5c_decompress
    K, pieces = kit(g, v)
    idx = [0] * (2 * 589)
    recs = bytearray(2)                     # offset 0 = none
    for (s, d3), ents in sorted(pieces.items()):
        idx[2 * s + d3] = len(recs) // 2
        recs += struct.pack('>H', len(ents)) + b''.join(struct.pack('>HBB', k, r, c) for r, c, k in ents)
    pix = (K[:, 0::2] << 4 | K[:, 1::2]).astype(np.uint8).tobytes()
    out = b'GKIT' + struct.pack('>HH', len(K), len(pieces)) + struct.pack('>%dH' % len(idx), *idx) + bytes(recs) + pix
    path = Path(__file__).resolve().parent.parent / 'build' / 'grid_kit.bin'
    path.write_bytes(out)
    # read it back the way the 68000 does and compare with the in-memory kit
    nk, npc = struct.unpack_from('>HH', out, 4)
    base = 8 + 2 * len(idx)
    for (s, d3), ents in pieces.items():
        o = base + 2 * idx[2 * s + d3]
        n, = struct.unpack_from('>H', out, o)
        assert [(r, c, k) for k, r, c in struct.iter_unpack('>HBB', out[o + 2:o + 2 + 4 * n])] == ents
    assert out[base + len(recs):] == pix
    rom = ROM.read_bytes()
    from e358 import E358
    e = E358(rom)
    freed = sum(len(e.stream_bytes(s)) for s in {s for s, _ in pieces})
    old = new = 0
    for tb, b0, n in TABLES.values():
        for o, _, used in read_table(rom, tb, b0, n).values():
            old += used
            new += len(zlib.compress(dd5c_decompress(rom, b0 + o, max_out=200000)[0], 9))
    pad = 12083 - 11870                     # the 1 MB build's blob (v1) sits in the padding
    packed = sum(len(dd5c_compress(pix[i:i + 2048])) + 2 for i in range(0, len(pix), 2048))
    print('kit file %d B: index %d, records %d, tiles %d' % (len(out), 2 * len(idx), len(recs), len(pix)))
    print('1 MB budget (bytes):  world streams freed %d, padding left %d, graphics recoded (zlib/record) %d' % (freed, pad, old - new))
    for name, add in (('raw kit', len(out)), ('kit in $DD5C blocks of 64 tiles', len(out) - len(pix) + packed)):
        print('  %-33s adds %7d: slack %+d without the recode, %+d with it (68000 code ~4 KB not counted)'
              % (name, add, freed + pad - add, freed + pad + old - new - add))


if __name__ == '__main__':
    if sys.argv[1:] == ['build']:
        g = Grid(ROM.read_bytes())
        build(g, variants(g))
    else:
        main()
