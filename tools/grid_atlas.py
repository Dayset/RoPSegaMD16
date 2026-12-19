#!/usr/bin/env python3
"""Ground-up grid: the game's own cell art on a tile-aligned lattice (2026-12-08).

Old geometry: cell step East (14,8), South (-14,8), one height level 7 px.
Grid geometry: East (16,8), South (-16,8), one level 8 px, so every cell lands
on the 8x8 tile grid and the same cell image always cuts into the same tiles.

Each $E358 call (stack layer or top stream) is rendered once with the port at
window (4,4), then resampled horizontally by nearest neighbour: grid frame
column c <- old column 97 + floor(c*7/8), one row up. Old lattice points 14k
map exactly to 16k, so flat ground is the original picture with every 7th
column doubled. Height: stack layers below the top are drawn at lift 8l and
8l+1, a raised top once more at 8h-1, and a top with its own one-level side
($5EDC4 bit 7) at 8h and 8h+1. Phase 0 only (water shimmer by palette).

Usage (from the repo root, rop-original.gen present):
  python3 tools/grid_atlas.py measure            world and per-screen tile counts
  python3 tools/grid_atlas.py scene WX WY a.png  one overworld screen, old | grid
  python3 tools/grid_atlas.py kit                CPU-composition kit size and cost
  python3 tools/grid_atlas.py pack               both ROM packs -> build/grid_pack_{a,b}.bin
  python3 tools/grid_atlas.py anim               world animation budget

Pack A ("huge ROM"): every distinct grid tile stored once (u16 ids: the
whole world needs 50,894, the old geometry 135,636 and u24), each area a
table of 4x4-tile blocks (smallest maps of 4/8/16), identical blocks stored once. The view streams
tiles straight from ROM, as the pre-drawn view does now.

Pack B ("small ROM"): a kit of the cell pieces cut into tiles (pixels and
a nibble mask each) and one record per piece; the game's own cell map says
which pieces cover a screen tile, and the CPU lays them in painter order
(dst = dst & ~mask | pixels) while walking.
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e358 import BUF_BASE, RAM_LEN  # noqa: E402
from e358_atlas import (AtlasBuilder, buf_offset_to_px,  # noqa: E402
                        overworld_cells, room_cells)
import render_tiles  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
X0, FW, FH = 98, 96, 128            # old call frame: x 98..193, rows 0..127
NW = 120                            # grid frame width
OWN0 = 4096                         # owner depth offset (cells at negative depth)
TOP = np.array([88 + abs(2 * c - 111) // 4 if 40 <= c < 72 else 88 for c in range(NW)])
#   first row of a top's diamond, per column (one level up with props bit 7)
SRC = np.array([min(max(97 + (c * 7) // 8 - X0, 0), FW - 1) for c in range(NW)])


class Grid:
    def __init__(self, rom):
        self.ab = AtlasBuilder(rom)
        self._p = {}

    def call(self, s, d3):
        """grid-frame (image, written) of one $E358 call at height 0"""
        if (s, d3) not in self._p:
            ram = bytearray(RAM_LEN)
            tr = []
            self.ab.e.call(s, 196, 82, d3, ram, trace=tr)
            img = np.zeros((FH, FW), np.uint8)
            wr = np.zeros((FH, FW), bool)
            for addr, m, v in tr:
                px, py = buf_offset_to_px(addr - BUF_BASE)
                for k, sh, mm in ((0, 4, 0xF0), (1, 0, 0x0F)):
                    if not m & mm:          # nibble written (never with 0)
                        img[py, px - X0 + k] = (v >> sh) & 15
                        wr[py, px - X0 + k] = True
            ni = np.zeros((FH, NW), np.uint8)
            nm = np.zeros((FH, NW), bool)
            ni[:-1] = img[1:, SRC]
            nm[:-1] = wr[1:, SRC]
            self._p[(s, d3)] = (ni, nm)
        return self._p[(s, d3)]

    def lifts(self, s, lev, top, h):
        if not top:
            return [8 * lev] if lev == h - 1 else [8 * lev, 8 * lev + 1]
        out = [8 * lev]
        if (self.ab.props(s) >> 7) & 1:
            out.append(8 * lev + 1)
        if lev >= 1:
            out.insert(0, 8 * lev - 1)
        return out

    def cells(self, cells, phase=0):
        """phase 1: only the 'tile' pieces (fire, flags, fountains, braziers,
        creatures) take the game's second phase; water keeps the palette
        swap and shore foam stays still"""
        out = []
        for wx, wy, t in sorted(cells):
            calls = self.ab.cell_calls(t, 4, 4, 0, complete=True)
            if phase:
                c1 = self.ab.cell_calls(t, 4, 4, 1, complete=True)
                calls = [b if a[0] != b[0] and anim_kind(self, a[0], a[3]) == 'tile'
                         else a for a, b in zip(calls, c1)]
            parts = [(s, d3, (82 - d1) // 7) for s, d0, d1, d3 in calls]
            out.append((wx, wy, (t >> 13) & 7, parts))
        return out

    def render(self, cells, phase=0, own=False, dy0=0):
        """-> (index image, (ox, oy)); cell (wx,wy) frame origin at
        (16(wx-wy) - ox, 8(wx+wy) - oy + dy0), diamond centre +(56, 96).
        own: self.own = per pixel the depth wx + wy of the cell that
        painted it last (the game's paint order) + OWN0, -1 where none did;
        self.lvl = the level it rises to: its cell's height (+ 1 with props
        bit 7), 15 for what stands above the cell's top (a figure on a
        cell as high is never behind a floor, #405)"""
        cl = self.cells(cells, phase)
        xs = [16 * (wx - wy) for wx, wy, *_ in cl]
        ys = [8 * (wx + wy) for wx, wy, *_ in cl]
        ox, oy = min(xs), min(ys) - 64
        W = (max(xs) - ox + NW + 15) // 8 * 8
        H = (max(ys) - oy + FH + 15) // 8 * 8
        C = np.zeros((H, W), np.uint8)
        O = np.full((H, W), -1, np.int16) if own else None
        L = np.zeros((H, W), np.uint8) if own else None
        for wx, wy, h, parts in cl:
            X, Y = 16 * (wx - wy) - ox, 8 * (wx + wy) - oy + dy0
            side = (self.ab.props(parts[-1][0]) >> 7) & 1
            for i, (s, d3, lev) in enumerate(parts):
                img, m = self.call(s, d3)
                top = i == len(parts) - 1
                lv = np.full((FH, NW), h + side, np.uint8)
                if own and top:
                    lv[np.arange(FH)[:, None] < TOP - 8 * side - 1] = 15
                for dy in self.lifts(s, lev, top, h):
                    sl = (slice(Y - dy, Y - dy + FH), slice(X, X + NW))
                    C[sl][m] = img[m]
                    if own:
                        O[sl][m] = wx + wy + OWN0
                        L[sl][m] = lv[m]
        self.own, self.lvl = O, L
        return C, (ox, oy)


class GridAB(Grid, AtlasBuilder):
    """AtlasBuilder's interface on the 16-px lattice (tools/ow_atlas.py):
    canvases are drawn one pixel lower, so a cell's diamond centre is at
    8 (wx + wy) + 97 in cell space, as in the old geometry (+ 9 below
    the cell origin at global y = Y - 88)"""

    def __init__(self, rom):
        AtlasBuilder.__init__(self, rom)
        self._p = {}
        self._crop = {}
        self.ab = self

    def render_canvas(self, cells, phase=0):
        C, (ox, oy) = self.render(cells, phase, own=True, dy0=1)
        key = hash(tuple(cells))
        if phase:                   # the same tiles as phase 0 (a fire frame
            y0, y1, x0, x1 = self._crop[key]    # may paint other pixels)
        else:
            r, c = np.flatnonzero((self.own >= 0).any(1)), np.flatnonzero((self.own >= 0).any(0))
            y0, y1 = r[0] // 8 * 8, (r[-1] + 8) // 8 * 8    # the painted tiles
            x0, x1 = c[0] // 8 * 8, (c[-1] + 8) // 8 * 8
            self._crop[key] = (y0, y1, x0, x1)
        C, self.own, self.lvl = (a[y0:y1, x0:x1] for a in (C, self.own, self.lvl))
        return (bytearray((C[:, 0::2] << 4 | C[:, 1::2]).tobytes()),
                (ox + x0, oy + y0), x1 - x0, y1 - y0)


def old_render(ab, cells):
    canvas, org, w, h = ab.render_canvas(cells, 0)
    b = np.frombuffer(bytes(canvas), np.uint8).reshape(h, w // 2)
    return np.stack([b >> 4, b & 15], 2).reshape(h, w), org


def tiles(img):
    H, W = img.shape
    t = img.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
    return t[t.any(1)]


def nd(img):
    return len(np.unique(tiles(img), axis=0))


def window(img, cx, cy, w=320, h=224):
    x0, y0 = (cx - w // 2) // 8 * 8, (cy - h // 2) // 8 * 8
    return img[y0:y0 + h, x0:x0 + w]


def areas(ab):
    yield 'overworld', overworld_cells(ab)
    for ch in range(230, 252):
        yield 'big', room_cells(ab, ch, 32)
    for ch in range(77, 230):
        try:
            yield 'small', room_cells(ab, ch, 11)
        except AssertionError:
            pass


def measure(rom):
    g = Grid(rom)
    ab = g.ab
    old_u, new_u = [], []
    for name, cells in areas(ab):
        o, _ = old_render(ab, cells)
        n, _ = g.render(cells)
        old_u.append(np.unique(tiles(o), axis=0))
        new_u.append(np.unique(tiles(n), axis=0))
        if name == 'overworld':
            print('overworld distinct: old %d grid %d' % (len(old_u[-1]), len(new_u[-1])))
    print('world (global union): old %d grid %d' % (
        len(np.unique(np.concatenate(old_u), axis=0)),
        len(np.unique(np.concatenate(new_u), axis=0))))
    cells = overworld_cells(ab)
    ow_new, (nox, noy) = g.render(cells)
    ow_old, (oox, ooy) = old_render(ab, cells)
    rng = np.random.default_rng(1)
    res = {'old': [], 'grid': []}
    for _ in range(2000):
        wx, wy = rng.integers(14, 338), rng.integers(14, 210)
        res['old'].append(nd(window(ow_old, 145 + 14 * (wx - wy) - oox, 96 + 8 * (wx + wy) - ooy)))
        res['grid'].append(nd(window(ow_new, 56 + 16 * (wx - wy) - nox, 96 + 8 * (wx + wy) - noy)))
    for k, v in res.items():
        v = np.array(v)
        print('%-5s per screen: mean %d p99 %d max %d, over 800: %.1f%%' % (
            k, v.mean(), np.percentile(v, 99), v.max(), 100 * (v > 800).mean()))


def scene(rom, wx, wy, out):
    from PIL import Image
    g = Grid(rom)
    cells = [c for c in overworld_cells(g.ab) if abs(c[0] - wx) <= 16 and abs(c[1] - wy) <= 16]
    o, (oox, ooy) = old_render(g.ab, cells)
    n, (nox, noy) = g.render(cells)
    a = window(o, 145 + 14 * (wx - wy) - oox, 96 + 8 * (wx + wy) - ooy)
    b = window(n, 56 + 16 * (wx - wy) - nox, 96 + 8 * (wx + wy) - noy)
    pal = np.array(render_tiles.get_palette(rom, 10), np.uint8)[:, :3]
    Image.fromarray(np.concatenate([pal[a], np.zeros((224, 6, 3), np.uint8), pal[b]], 1)).save(out)
    print('%s: old %d tiles, grid %d tiles' % (out, nd(a), nd(b)))


def kit(rom):
    g = Grid(rom)
    pieces = set()
    for _name, cells in areas(g.ab):
        for wx, wy, h, parts in g.cells(cells):
            for i, (s, d3, lev) in enumerate(parts):
                offs = tuple(d - 8 * lev for d in g.lifts(s, lev, i == len(parts) - 1, h))
                pieces.add((s, d3, offs))
    kt = []
    for s, d3, offs in pieces:
        i0, m0 = g.call(s, d3)
        img = np.zeros_like(i0)
        for d in offs:
            sh, sm = np.roll(i0, -d, 0), np.roll(m0, -d, 0)
            img[sm] = sh[sm]
        kt.append(tiles(img))
    K = np.unique(np.concatenate(kt), axis=0)
    print('kit: %d pieces, %d distinct tiles, %d KB of pixels' % (len(pieces), len(K), len(K) * 32 // 1024))


def pieces_of(g, cells):
    """(piece key, frame X, frame Y) in painter order; key = (stream, d3, lifts rel. to 8*lev)"""
    for wx, wy, h, parts in g.cells(cells):
        for i, (s, d3, lev) in enumerate(parts):
            offs = tuple(d - 8 * lev for d in g.lifts(s, lev, i == len(parts) - 1, h))
            yield (s, d3, offs), wx, wy, lev


def piece_image(g, key):
    s, d3, offs = key
    i0, m0 = g.call(s, d3)
    img = np.zeros_like(i0)
    for d in offs:
        sh, sm = np.roll(i0, -d, 0), np.roll(m0, -d, 0)
        img[sm] = sh[sm]
    return img


def pack(rom):
    g = Grid(rom)
    out = REPO / 'build'
    out.mkdir(exist_ok=True)
    # ---- pack A: stored tiles + 16x16 block maps
    tile_ids = {bytes(64): 0}
    tiles_a = [np.zeros(64, np.uint8)]
    BS = 4                              # block edge in tiles (4: 1.0 MB maps, 16: 1.4 MB)
    blocks = {bytes(2 * BS * BS): 0}
    nblk_ref = 0
    area_hdr = bytearray()
    for _name, cells in areas(g.ab):
        img, _org = g.render(cells)
        H, W = img.shape
        H16, W16 = (H + 8 * BS - 1) // (8 * BS) * 8 * BS, (W + 8 * BS - 1) // (8 * BS) * 8 * BS
        pad = np.zeros((H16, W16), np.uint8)
        pad[:H, :W] = img
        t = pad.reshape(H16 // 8, 8, W16 // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
        ids = np.empty(len(t), np.uint16)
        for k, row in enumerate(t):
            b = row.tobytes()
            if b not in tile_ids:
                tile_ids[b] = len(tiles_a)
                tiles_a.append(row)
            ids[k] = tile_ids[b]
        ids = ids.reshape(H16 // 8, W16 // 8)
        br, bc = H16 // (8 * BS), W16 // (8 * BS)
        area_hdr += struct.pack('>HH', br, bc)
        for r in range(br):
            for c in range(bc):
                blk = ids[r * BS:(r + 1) * BS, c * BS:(c + 1) * BS].astype('>u2').tobytes()
                blocks.setdefault(blk, len(blocks))
                area_hdr += struct.pack('>H', blocks[blk])
                nblk_ref += 1
    assert len(tiles_a) < 65536 and len(blocks) < 65536
    ta = np.array(tiles_a)
    tile_bytes = (ta[:, 0::2] << 4 | ta[:, 1::2]).astype(np.uint8).tobytes()
    blk_bytes = b''.join(blocks)
    a = b'GRDA' + struct.pack('>HHH', 176, len(tiles_a), len(blocks)) + area_hdr + blk_bytes + tile_bytes
    (out / 'grid_pack_a.bin').write_bytes(a)
    print('pack A (huge ROM): %d tiles (%d KB), %d distinct 4x4 blocks of %d (%d KB), headers %d KB: %.2f MB'
          % (len(tiles_a), len(tile_bytes) // 1024, len(blocks), nblk_ref, len(blk_bytes) // 1024,
             len(area_hdr) // 1024, len(a) / 2 ** 20))
    # ---- pack B: kit + piece records
    keys = {}
    for _name, cells in areas(g.ab):
        for key, *_ in pieces_of(g, cells):
            keys.setdefault(key, len(keys))
    kit_ids = {}
    kit = []
    recs = bytearray()
    index = bytearray()
    for key in keys:
        img = piece_image(g, key)
        t = img.reshape(FH // 8, 8, NW // 8, 8).transpose(0, 2, 1, 3)
        ents = []
        for r in range(FH // 8):
            for c in range(NW // 8):
                tt = t[r, c].reshape(64)
                if not tt.any():
                    continue
                b = tt.tobytes()
                if b not in kit_ids:
                    kit_ids[b] = len(kit)
                    kit.append(tt)
                ents.append(struct.pack('>BBH', r, c, kit_ids[b]))
        lm = sum(1 << (d + 1) for d in key[2])      # lifts -1/0/+1 px -> bits 0/1/2
        index += struct.pack('>HBBI', key[0], key[1], lm, len(recs))
        recs += bytes([len(ents)]) + b''.join(ents)
        if len(recs) & 1:
            recs += b'\0'
    K = np.array(kit)
    pix = (K[:, 0::2] << 4 | K[:, 1::2]).astype(np.uint8)
    m = np.where(K > 0, 15, 0).astype(np.uint8)
    msk = (m[:, 0::2] << 4 | m[:, 1::2]).astype(np.uint8)
    kitb = np.concatenate([pix, msk], 1).tobytes()
    b = b'GRDB' + struct.pack('>HH', len(keys), len(kit)) + index + recs + kitb
    (out / 'grid_pack_b.bin').write_bytes(b)
    verify_packs(g, a, b)
    print('pack B (small ROM): %d pieces, %d kit tiles x 64 B (pixels + mask) = %d KB, piece records %d KB, index %d KB: %.2f MB'
          % (len(keys), len(kit), len(kitb) // 1024, len(recs) // 1024, len(index) // 1024, len(b) / 2 ** 20))


def verify_packs(g, a, b):
    """Decode area 0 (overworld) from pack A, and compose a 40x28-tile window
    at the spawn from pack B's kit in painter order; both must equal the render."""
    cells = overworld_cells(g.ab)
    ref, (ox, oy) = g.render(cells)
    na, nt, nb = struct.unpack_from('>HHH', a, 4)
    br, bc = struct.unpack_from('>HH', a, 10)
    BS = 4
    p = 10
    for _ in range(na):
        r_, c_ = struct.unpack_from('>HH', a, p)
        p += 4 + 2 * r_ * c_
    blk0 = p
    tile0 = blk0 + nb * 2 * BS * BS
    tb = np.frombuffer(a, np.uint8, nt * 32, tile0).reshape(nt, 32)
    tpx = np.stack([tb >> 4, tb & 15], 2).reshape(nt, 8, 8)
    refs = np.frombuffer(a, '>u2', br * bc, 14).reshape(br, bc)
    blk = np.frombuffer(a, '>u2', nb * BS * BS, blk0).reshape(nb, BS, BS)
    ids = blk[refs].transpose(0, 2, 1, 3).reshape(br * BS, bc * BS)
    dec = tpx[ids].transpose(0, 2, 1, 3).reshape(br * BS * 8, bc * BS * 8)
    H, W = ref.shape
    assert (dec[:H, :W] == ref).all(), 'pack A does not decode to the render'
    # pack B: model the CPU composer on one screen at the spawn (125,111)
    npc, nk = struct.unpack_from('>HH', b, 4)
    idx = {}
    p = 8
    for _ in range(npc):
        st, d3, lm, off = struct.unpack_from('>HBBI', b, p)
        idx[(st, d3, lm)] = off
        p += 8
    rec0 = p
    kit0 = len(b) - nk * 64
    kb = np.frombuffer(b, np.uint8, nk * 64, kit0).reshape(nk, 64)
    kpx = np.stack([kb[:, :32] >> 4, kb[:, :32] & 15], 2).reshape(nk, 8, 8)
    kmk = np.stack([kb[:, 32:] >> 4, kb[:, 32:] & 15], 2).reshape(nk, 8, 8) > 0
    wx0, wy0 = 125, 111
    cx, cy = 56 + 16 * (wx0 - wy0) - ox, 96 + 8 * (wx0 + wy0) - oy
    x0, y0 = (cx - 160) // 8 * 8, (cy - 112) // 8 * 8
    win = np.zeros((224 + 256, 320 + 256), np.uint8)
    near = [c for c in cells if abs(c[0] - wx0) <= 20 and abs(c[1] - wy0) <= 20]
    for key, wx, wy, lev in pieces_of(g, near):
        o = rec0 + idx[(key[0], key[1], sum(1 << (d + 1) for d in key[2]))]
        n = b[o]
        X = 16 * (wx - wy) - ox - x0 + 128
        Y = 8 * (wx + wy) - oy - y0 + 128 - 8 * lev
        for e in range(n):
            r, c, kid = struct.unpack_from('>BBH', b, o + 1 + 4 * e)
            yy, xx = Y + 8 * r, X + 8 * c
            if 0 <= yy and yy + 8 <= win.shape[0] and 0 <= xx and xx + 8 <= win.shape[1]:
                sub = win[yy:yy + 8, xx:xx + 8]
                sub[kmk[kid]] = kpx[kid][kmk[kid]]
    got = win[128:128 + 224, 128:128 + 320]
    assert (got == ref[y0:y0 + 224, x0:x0 + 320]).all(), 'pack B does not compose to the render'
    print('verified: pack A decodes the overworld exactly; pack B composes the spawn screen exactly')


def anim_kind(g, s, d3):
    """None (still), 'water' (phase change only among the blues: the palette swap
    covers it), 'shore' (foam/edges on mostly-blue pieces) or 'tile' (fire, flags,
    fountains, braziers, creatures: needs tile frames)"""
    pr = g.ab.props(s)
    if not ((pr >> 9) & 1 or (pr >> 6) & 1):
        return None
    a, ma = g.call(s, d3)
    b, mb = g.call(s + 1 if (pr >> 9) & 1 else s - 1, d3)
    diff = (a != b) & (ma | mb)
    if set(np.unique(np.concatenate([a[diff], b[diff]])).tolist()) <= {0, 1, 2, 4}:
        return 'water'
    return 'shore' if np.isin(a[ma], [1, 2, 4]).mean() >= 0.35 else 'tile'


def anim(rom, want=('tile',)):
    """Per screen: distinct tiles that hold pixels of animated pieces, and the VRAM
    total if F frames of them stay resident."""
    g = Grid(rom)
    kinds = {}

    def render_mask(cells):
        cl = g.cells(cells)
        xs = [16 * (wx - wy) for wx, wy, *_ in cl]
        ys = [8 * (wx + wy) for wx, wy, *_ in cl]
        ox, oy = min(xs), min(ys) - 64
        W = (max(xs) - ox + NW + 15) // 8 * 8
        H = (max(ys) - oy + FH + 15) // 8 * 8
        C = np.zeros((H, W), np.uint8)
        A = np.zeros((H, W), bool)
        for wx, wy, h, parts in cl:
            X, Y = 16 * (wx - wy) - ox, 8 * (wx + wy) - oy
            for i, (s, d3, lev) in enumerate(parts):
                img, m = g.call(s, d3)
                k = kinds.setdefault((s, d3), anim_kind(g, s, d3))
                for dy in g.lifts(s, lev, i == len(parts) - 1, h):
                    sl = (slice(Y - dy, Y - dy + FH), slice(X, X + NW))
                    C[sl][m] = img[m]
                    A[sl][m] = k in want
        return C, A, (ox, oy)

    def na(C, A):
        H, W = C.shape
        t = C.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64)
        a = A.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64).any(1)
        return len(np.unique(t[a], axis=0)) if a.any() else 0

    C, A, (ox, oy) = render_mask(overworld_cells(g.ab))
    rng = np.random.default_rng(1)
    r, tot = [], []
    for _ in range(2000):
        wx, wy = rng.integers(14, 338), rng.integers(14, 210)
        x0 = (56 + 16 * (wx - wy) - ox - 160) // 8 * 8
        y0 = (96 + 8 * (wx + wy) - oy - 112) // 8 * 8
        w = (slice(y0, y0 + 224), slice(x0, x0 + 320))
        r.append(na(C[w], A[w]))
        tot.append(nd(C[w]))
    r, tot = np.array(r), np.array(tot)
    print('animated (%s) tiles per screen: mean %.1f p99 %d max %d; DMA per frame change max %d bytes'
          % ('+'.join(want), r.mean(), np.percentile(r, 99), r.max(), 32 * r.max()))
    for F in (2, 4, 8):
        t = tot + (F - 1) * r
        print('  %d frames resident: mean %d p99 %d max %d; over 800 %.1f%%, over 1,150 %.1f%%'
              % (F, t.mean(), np.percentile(t, 99), t.max(), 100 * (t > 800).mean(), 100 * (t > 1150).mean()))
    for name in ('big', 'small'):
        a = [na(*render_mask(c)[:2]) for n, c in areas(g.ab) if n == name]
        print('  %s rooms: animated tiles mean %.1f max %d' % (name, np.mean(a), max(a)))
    tk = sorted({s for (s, d3), k in kinds.items() if k in want})
    print('  animated streams (%d): %s' % (len(tk), ' '.join('$%X' % s for s in tk)))


def main():
    rom = (REPO / 'rop-original.gen').read_bytes()
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'measure'
    if cmd == 'measure':
        measure(rom)
    elif cmd == 'scene':
        scene(rom, int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    elif cmd == 'kit':
        kit(rom)
    elif cmd == 'pack':
        pack(rom)
    elif cmd == 'anim':
        anim(rom, tuple(sys.argv[2].split(',')) if len(sys.argv) > 2 else ('tile',))
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
