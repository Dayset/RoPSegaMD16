#!/usr/bin/env python3
"""Pre-drawn world for the big-ROM build (full-screen iso view, #307).

Renders the overworld and every room once with the $E358 port (both
terrain phases, tools/e358_atlas.py), cuts them into 8x8 tiles on the
iso view's global 8-px grid and writes one payload for $210000 (bank 4,
past the save RAM window):

  $210000  'OWA8', u16 areas (1 + 175)
  $210006  u32 per area: its header (bank 5), 0 = none. Area 0 is the
           overworld, area 1 + n is location n (chunk 77 + n).
  header   u16 tile rows R, cols C, block rows BR, block cols BC,
           s16 dy, dx (canvas tile = plane row + dy, global column +
           dx), u32 tile base, u32 blank tile id, then u32 per block
           (BR x BC, row-major): its record, 0 = all blank
  header   +16: the area's filler pattern (after the block table): u16
           TH, TW (0: the pattern), u16 pr, pc, then 2 x pr*pc u32
           ids (phase 0, 1; index (row % pr) pc + column % pc; the
           pointer is to the ids): the overworld's 2 x 7 tiles, a
           location's 7 x 13 (the arena's starfield); drawn past the canvas and in blocks not stored
  record   16x16 u8 pair index (row-major), u16 m, u16 pairs, per pair
           a u16 front id, then m u24 phase-1 ids, then a u24 phase-0
           id per pair. Pairs 0..m-1 differ between the phases; pair
           k >= m shows its phase-0 tile in both. Even address, never crosses a 512 KB bank; identical
           records are stored once.
  fronts   what of a tile can hide a figure (#405), by front id (0:
           nothing), address at MBASE, one bank (front_store): 1-8 parts
           (depth - atlas row + DREL, level, 8-byte pixel mask).
           A figure at depth S (its cell's x + y), level L (its cell's)
           is behind the pixels with depth > S and level > L.
  tiles    32 bytes per id at the tile base + 32 * id (one store).
           Near twins (<= 3 pixels apart) are one tile: the one used
           most stands for the rest.
  HUD      records 16-17 (pad picture, gauges) and 6 (frame art) at
           the end of the ROM (put back when the view goes off)

Records and tiles are read at run time through the Sega mapper (slots
6 and 7). Cached in build/ per ROM md5 (a full render takes minutes).
"""
import hashlib
import struct
import sys
from pathlib import Path

import collections
import os

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e358_atlas import (AtlasBuilder, overworld_cells, room_cells,  # noqa: E402
                        EAST, SOUTH)
from grid_atlas import GridAB, OWN0  # noqa: E402

FIRE = os.environ.get("ROP_FIRE", "1") == "1"   # fire, flags, fountains: the game's 2nd phase on the grid (#330)
GRID = os.environ.get("ROP_GRID", "1") == "1"   # the 16-px lattice (#320):
CW = 16 if GRID else 14     # cells 16 px across, 8 down, 8 px a level
PW = np.lcm(2 * CW, 8)      # the filler's period in whole tiles: 4 x 8 px

OFFSET = 0x210000            # past the save RAM window
BS = 16                     # block edge, tiles
BANK = 0x80000
NLOC = 175                  # locations 0-174: chunks 77-251
X2 = os.environ.get("ROP_X2", "0") == "1"     # 4x overworld test (tools/grid_atlas2.py)
X3 = os.environ.get("ROP_X3", "0") == "1"     # 9x overworld test (tools/x9_land.py)
SIZE = 0xA00000 if X3 else 0x800000     # 8 MB ROM (the grid data ends near $680000); 10 with the whole 9x world
HUD = SIZE - 0x10000        # records 16-17: VRAM 1834-2037, lent to the
                            # tile slots and restored from here
# measured on the live iso picture (overworld, origin (-2992, 88)):
# canvas x = global x + 3124, y = plane line; i.e. 132 - ox0, 88 - oy0
KX0, KY0 = (42, 88) if GRID else (132, 88)


def owners(ab, cells, ox0, oy0, w, h):
    """-> per pixel: depth (wx + wy) + OWN0 of the cell that painted it
    last (the game's paint order), -1 where none did; its level"""
    if GRID:
        return ab.own, ab.lvl
    own = np.full((h, w), -1, np.int16)
    for wx, wy, tile in sorted(cells):
        fp = ab.footprint(tile, 0)
        if not fp:
            continue
        ox = wx * EAST[0] + wy * SOUTH[0] - ox0
        oy = wx * EAST[1] + wy * SOUTH[1] - oy0
        k = np.array([(px + ox, py + oy, m) for (px, py), (m, v)
                      in fp.items()], np.int64)
        k = k[(k[:, 0] >= 0) & (k[:, 0] < w - 1) & (k[:, 1] >= 0)
              & (k[:, 1] < h)]
        hi = (k[:, 2] & 0xF0) == 0
        lo = (k[:, 2] & 0x0F) == 0
        own[k[hi, 1], k[hi, 0]] = wx + wy + OWN0
        own[k[lo, 1], k[lo, 0] + 1] = wx + wy + OWN0
    return own, np.full(own.shape, 15, np.uint8)


DREL = 64                   # a mask's depth byte: depth - atlas row + DREL


def lowest(ab, cells, ox, oy, R, C, row0=0):
    """-> (R, C, 2 DREL) u8: the lowest level a figure can stand at that
    reaches the tile from a cell of depth - atlas row + DREL < k (255:
    none); a step's half cell and the overlay's 8-px grid allowed for.
    row0: the atlas row the R x C tiles start at"""
    lift = getattr(ab, "LIFT", 8)
    c = np.array(getattr(ab, "lowest_cells", lambda c: c)(cells), np.int64)
    S, X = c[:, 0] + c[:, 1], c[:, 0] - c[:, 1]
    pr = np.array([ab.props(t) for t in range(512)])
    L = (c[:, 2] >> 13 & 7) + (pr[c[:, 2] & 511] >> 7 & 1)
    r0 = (8 * S + 73 - lift * L - oy) // 8 - 1  # box top - 8
    c0 = (16 * X + 40 - ox) // 8 - 1
    low = np.full((R, C, 2 * DREL), 255, np.uint8)
    for dr in range(8):
        for dc in range(7):
            r, q = r0 + dr, c0 + dc
            k = S - r + DREL + 1
            r = r - row0
            ok = (r >= 0) & (r < R) & (q >= 0) & (q < C) & (k > 0) & (k < 2 * DREL)
            np.minimum.at(low, (r[ok], q[ok], k[ok]), L[ok])
    return np.minimum.accumulate(low, axis=2)


def fronts(own, lvl, low, row0=0):
    """per 8x8 tile of an owner grid (+ OWN0, -1 none) and its levels ->
    (R, C, 64) u16: per pixel (depth - atlas row + DREL) << 4 | level; 0:
    never in front of anyone (nothing painted, or no cell behind it is
    lower)"""
    h, w = own.shape
    r = np.arange(h)[:, None] // 8
    rel = own.astype(np.int32) - OWN0 - r - row0 + DREL
    on = own >= 0
    assert rel[on].min() > 0 and rel[on].max() < 2 * DREL
    on &= lvl > low[r, np.arange(w)[None, :] // 8, np.where(on, rel, 0)]
    v = np.where(on, rel << 4 | lvl, 0).astype(np.uint16)
    return v.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(h // 8, w // 8, 64)


def filler(ab, cells):
    """the cell repeated past the area's edge (no pink void): the one
    most common within 2 cells of the painted area's border"""
    paint = {(x, y): t for x, y, t in cells if ab.footprint(t, 0)}
    near = set()
    for (x, y) in paint:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y + dy) not in paint:
                near.update((x + i, y + j) for i in range(-2, 3)
                            for j in range(-2, 3))
                break
    cnt = collections.Counter(paint[p] for p in near if p in paint)
    return cnt.most_common(1)[0][0] if cnt else None


def lattice(ab, tile, p):
    """-> period image F (16 x 2 CW px) of the cell repeated everywhere, and
    its global origin: pixel (gx, gy) = F[(gy - y0) % 16, (gx - x0) % 2 CW]"""
    cv, (ox, oy), w, h = ab.render_canvas(
        [(x, y, tile) for x in range(9) for y in range(9)], p)
    b = np.frombuffer(bytes(cv), np.uint8).reshape(h, w // 2)
    px = np.stack([b >> 4, b & 15], axis=2).reshape(h, w)
    x0, y0 = ox + w // 2 - CW, oy + h // 2 - 8   # mid-lattice: covered
    return px[y0 - oy:y0 - oy + 16, x0 - ox:x0 - ox + 2 * CW], x0, y0


PR, PC = 7, 13              # filler pattern past a building's canvas:
                            # PR x PC tiles (row % PR, column % PC)
# the arena's starfield (map rec 35, tileset rec 34, palette 30) in the
# world palette (line 0, measured in the academy): star palette index ->
# world index (0 is transparent, so black is 13)
STAR_MAP = {1: 13, 2: 13, 4: 13, 5: 1, 6: 1, 7: 9, 8: 11, 11: 2, 14: 7, 15: 15}
BLACK = os.environ.get("ROP_BLACK", "0") == "1"   # past a building's walls: solid black, one tile
BLUE = 0.12                 # share of the sky's dark blue (no such colour
                            # in the world palette) drawn as its blue


def stars(rom):
    """-> (PR * 8, PC * 8) world-palette pixels: the combat arena's
    backdrop (dark blue haze, stars), tiles cut from the map's sky
    (no planet, nebula or floor colours), seeded so a build repeats"""
    if BLACK:
        return np.full((PR * 8, PC * 8), 13, np.uint8)     # world pal 0 colour 13 = black
    import decode_map
    import render_tiles
    words = decode_map.map_words(rom, 35)
    tiles = decode_map.record_bytes(rom, 34)
    px = [np.array(render_tiles.decode_tile_packed(
        tiles, (w & 0x7FF) * 32)).reshape(8, 8) for w in words]
    pool = [i for i, t in enumerate(px)
            if not np.isin(t, [0, 3, 13, 9, 10, 11]).any()
            and np.isin(t, [7, 8, 14, 2]).sum() <= 4
            and np.isin(t, [5, 6]).sum() <= 2]
    lut = np.zeros(16, np.uint8)
    for k, v in STAR_MAP.items():
        lut[k] = v
    rng = np.random.RandomState(35)
    img = np.zeros((PR * 8, PC * 8), np.uint8)
    for r in range(PR):
        for c in range(PC):
            i = pool[rng.randint(len(pool))]
            t, w = px[i], words[i]
            if w & 0x800:
                t = t[:, ::-1]
            if w & 0x1000:
                t = t[::-1]
            haze = (t == 4) & (rng.rand(8, 8) < BLUE)
            t = np.where(haze, 1, lut[t])
            img[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = t
    return img


def star_pattern(img):
    """-> (PR * PC, 32) packed tiles of the star image (row-major)"""
    t = img.reshape(PR, 8, PC, 8).transpose(0, 2, 1, 3)
    return (t[..., 0::2] << 4 | t[..., 1::2]).reshape(PR * PC, 32)


def render(ab, cells, sky=None):
    """-> (u0, t0, u1, t1, (dx, dy) in tiles, fronts(),
    (pattern tiles phase 0, phase 1): 2 x 7 tiles, row r % 2, col c % 7,
    (rows, cols) of the picture's period past the canvas, 0 = pattern)
    Pixels no cell paints show the filler cell's lattice, as does all
    past the canvas (the runtime repeats the pattern tiles there).
    sky: star image (stars()): what a building shows past its walls and
    wherever no cell paints, instead of the filler cell's lattice"""
    ph = []
    dep = None
    fill = filler(ab, cells)
    for p in ((0, 1) if FIRE or not GRID else (0,)):  # (grid: tile pieces only)
        canvas, (ox, oy), w, h = ab.render_canvas(cells, p)
        kx, ky = KX0 - ox, KY0 - oy
        pad = -kx % 8               # left pad: tiles on the global grid
        rpad = 8 - pad
        if p == 0:
            own, lvl = (np.pad(a, ((0, 0), (pad, rpad)), constant_values=-k)
                        for k, a in zip((1, 0), owners(ab, cells, ox, oy, w, h)))
            dep = fronts(own, lvl, lowest(ab, cells, ox - pad, oy,
                                          own.shape[0] // 8, own.shape[1] // 8))
        b = np.frombuffer(bytes(canvas), np.uint8).reshape(h, w // 2)
        px = np.stack([b >> 4, b & 15], axis=2).reshape(h, w)
        px = np.pad(px, ((0, 0), (pad, rpad)))
        H, Wp = px.shape
        if sky is not None:
            S = np.tile(sky, (H // sky.shape[0] + 1, Wp // sky.shape[1] + 1))
            px = np.where(own < 0, S[:H, :Wp], px)
            pat = star_pattern(sky)
        elif fill is not None:
            F, x0, y0 = lattice(ab, fill, 0 if GRID else p)
            gy = (np.arange(H)[:, None] + oy - y0) % 16
            gx = (np.arange(Wp)[None, :] - pad + ox - x0) % (2 * CW)
            px = np.where(own < 0, F[gy, gx], px)
            ys = (np.arange(16)[:, None] + oy - y0) % 16
            xs = (np.arange(PW)[None, :] - pad + ox - x0) % (2 * CW)
            pc = PW // 8
            pat = F[ys, xs].reshape(2, 8, pc, 8).transpose(0, 2, 1, 3)
            pat = (pat[..., 0::2] << 4 | pat[..., 1::2]).reshape(2 * pc, 32)
        else:
            pat = np.zeros((2 * (PW // 8), 32), np.uint8)
        rows = (px[:, 0::2] << 4 | px[:, 1::2]).astype(np.uint8)
        uniq, tmap, _ = ab.cut_tiles(bytearray(rows.tobytes()), w + pad + rpad, h)
        assert ky % 8 == 0
        ph.append((uniq, tmap, ((kx + pad) // 8, ky // 8), pat.astype(np.uint8)))
    if GRID and not FIRE:
        ph.append(ph[0])
    (u0, t0, k0, p0), (u1, t1, k1, p1) = ph
    assert k0 == k1 and t0.shape == t1.shape
    return (u0, t0, u1, t1, k0, dep, (p0, p1), (0, 0),
            (PR, PC) if sky is not None else (2, PW // 8))


def render_world(rom, band=32):
    """the 9x overworld (tools/x9_land.py) as render() gives an area, made
    in bands of `band` tile rows; its fronts come as (ids, fronts)"""
    import x9_land
    land = x9_land.Land(rom)
    g = land.ab
    W, H, K = 3 * x9_land.W, 3 * x9_land.H, 3
    m = 3                               # display cells past an edge (wrapped())
    x0 = (16 * (-H - m) + 56 - 42) // 8 * 8 + 42    # on the global tile grid
    y0 = 8 * (-2 * m) + 88 - 24 * 9 - 64
    y0 = y0 // 8 * 8
    C = (16 * (W + H + 2 * m) + 96) // 8
    R = (8 * (W + H + 2 * m) + 88 - y0) // 8 + 2
    F, fx, fy = lattice(g, 0x1C, 0)
    pc = PW // 8
    cells = [(K * (x % x9_land.W + dx * x9_land.W) + i, K * (y % x9_land.H + dy * x9_land.H) + j, land.at(x, y) if t in x9_land.CORNERS or t in x9_land.CUBES
              or land.base(x, y) == t_ >> 13 else land.base(x, y) << 13)
             for dy in (-1, 0, 1) for dx in (-1, 0, 1)
             for y in range(x9_land.H) for x in range(x9_land.W)
             if -2 < x + dx * x9_land.W <= x9_land.W and -2 < y + dy * x9_land.H <= x9_land.H
             for t_ in (land.at(x, y),) for t in (t_ & 0x1FF,)
             for j in range(K) for i in range(K)]
    cells = np.array(cells, np.int64)
    depth = cells[:, 0] + cells[:, 1]

    class Low:                          # what lowest() asks of an atlas builder
        LIFT = x9_land.LAND
        props = staticmethod(lambda t: (t in x9_land.CUBES or t in (0x049, 0x04A)) << 7)
    tid, fid = [{}, {}], {bytes(128): 0}
    maps, ids = [np.empty((R, C), np.int32) for _ in tid], np.empty((R, C), np.int32)

    def number(rows, seen):             # rows of bytes -> their numbers in `seen`
        u, inv = np.unique(np.ascontiguousarray(rows).view(np.dtype((np.void, rows.shape[1] * rows.itemsize))).ravel(), return_inverse=True)
        return np.array([seen.setdefault(b.tobytes(), len(seen)) for b in u], np.int64)[inv.ravel()]
    for r in range(0, R, band):
        n = min(band, R - r)
        yy, xx = np.arange(r * 8, (r + n) * 8)[:, None] + y0, np.arange(C * 8)[None, :] + x0
        F0 = F[(yy - fy) % 16, (xx - fx) % (2 * CW)]
        for p in (0, 1):
            px, own, lvl = land.band(x0, y0 + 8 * r, C * 8, n * 8, p)
            px = np.where(own < 0, F0, px)
            t = px.reshape(n, 8, C, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
            maps[p][r:r + n] = number((t[..., 0::2] << 4 | t[..., 1::2]).astype(np.uint8).reshape(-1, 32), tid[p]).reshape(n, C)
            if p == 0:
                k = (depth > r - 80) & (depth < r + n + 60)
                low = lowest(Low, cells[k], x0, y0, n, C, r)
                ids[r:r + n] = number(fronts(own, lvl, low, r).reshape(-1, 64), fid).reshape(n, C)
    ys, xs = np.arange(16)[:, None] + y0 - fy, np.arange(PW)[None, :] + x0 - fx
    pat = F[ys % 16, xs % (2 * CW)].reshape(2, 8, pc, 8).transpose(0, 2, 1, 3)
    pat = (pat[..., 0::2] << 4 | pat[..., 1::2]).reshape(2 * pc, 32).astype(np.uint8)
    un = [np.frombuffer(b"".join(d), np.uint8).reshape(-1, 32) for d in tid]
    print("9x world: %d x %d tiles, %d distinct (+ %d in phase 1), %d fronts" % (C, R, len(un[0]), len(set(tid[1]) - set(tid[0])), len(fid)))
    return (un[0], maps[0], un[1], maps[1], ((KX0 - x0) // 8, (KY0 - y0) // 8),
            (ids, np.frombuffer(b"".join(fid), np.uint16).reshape(-1, 64)), (pat, pat), (0, 0), (2, pc))


def front_ids(deps):
    """[(R, C, 64)] -> ([id grids], the distinct fronts; id 0: nothing)"""
    # (a (grid of ids, fronts) pair, render_world's: its fronts, then its grid of what became of them)
    flat = np.concatenate([np.zeros((1, 64), np.uint16)] + [(d[1] if isinstance(d, tuple) else d).reshape(-1, 64) for d in deps])
    key = flat.view(np.dtype((np.void, 128))).ravel()
    u, first, inv = np.unique(key, return_index=True, return_inverse=True)
    inv = (inv.ravel() - inv.ravel()[0]) % len(u)   # the empty one: 0
    uniq = np.empty((len(u), 64), np.uint16)
    uniq[inv[first]] = flat[first]
    out, at = [], 1
    for d in deps:
        n = len((d[1] if isinstance(d, tuple) else d).reshape(-1, 64))
        out.append(inv[at:at + n][d[0]] if isinstance(d, tuple) else inv[at:at + n].reshape(d.shape[:-1]))
        at += n
    return out, uniq


def front_store(fset):
    """-> the fronts as the engine reads them (ta_front), and the order
    their ids go in (by number of parts): u32 offset of the masks, per
    count 1-8 of parts (u16 id past its last, u16 0, s32 offset of its
    parts - first id * 4 count), the parts (u8 depth, u8 level, u16
    mask), the masks (8 bytes)"""
    parts = [np.unique(f[f > 0]) for f in fset]
    order = np.argsort([len(p) for p in parts], kind="stable")
    assert len(parts[order[0]]) == 0 and len(parts[order[-1]]) <= 8 and len(fset) < 1 << 16
    masks, head, body = {}, b"", bytearray()
    i = 1
    for n in range(1, 9):
        first, at = i, len(body)
        while i < len(order) and len(parts[order[i]]) == n:
            f = fset[order[i]]
            for v in parts[order[i]]:
                m = masks.setdefault(np.packbits(f == v).tobytes(), len(masks))
                body += struct.pack(">BBH", v >> 4, v & 15, m)
            i += 1
        head += struct.pack(">HHi", i, 0, 68 + at - 4 * n * first)
    assert i == len(order)
    return struct.pack(">I", 68 + len(body)) + head + body + b"".join(masks), order


def quads(q, put):
    """a 4 x 4 piece of u24 tile ids (48 B) or u16 front ids (32 B) -> the u24
    addresses of its four 2 x 2 quadrants, each stored once (ta_quad)"""
    a = np.frombuffer(q, np.uint8).reshape(2, 2, 2, 2, len(q) // 16).transpose(0, 2, 1, 3, 4)
    return b"".join(put(v.tobytes()).to_bytes(3, "big") for v in a.reshape(4, -1))


def world_blocks(g0, g1, blank, fid, pid):
    """the 9x world's blocks (ta_look0, X9): a block is 16 u24 addresses of
    4 x 4 tiles, a piece the u24 addresses of its tile ids and of its front
    ids (quads(); 0: nothing in front). One tile
    id for both phases (fire_ids). -> as pairs_blocks, a block a tuple of
    its 16 pieces"""
    assert (g0 == g1).all() and fid.max() < 1 << 16
    R, C = g0.shape
    BR, BC = (R + BS - 1) // BS, (C + BS - 1) // BS
    pr, pc = pid[0].shape
    pat = pid[0][np.arange(BR * BS)[:, None] % pr, np.arange(BC * BS)[None, :] % pc]
    g, f = pat.astype(np.int64), np.zeros_like(pat, np.int64)
    g[:R, :C], f[:R, :C] = g0, fid
    empty = ((g == pat) & (f == 0)).reshape(BR, BS, BC, BS).all((1, 3))
    cut = lambda a: a.reshape(BR * 4, 4, BC * 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    t = cut(g)
    rec = np.concatenate([cut(f).astype(">u2").view(np.uint8).reshape(-1, 32),
                          np.stack([t >> 16, t >> 8 & 255, t & 255], 2).astype(np.uint8).reshape(-1, 48)], 1)
    rec = rec.reshape(BR * 4, BC * 4, 80)
    return R, C, BR, BC, [None if empty[r, c] else tuple((p[32:].tobytes(), p[:32].tobytes()) for p in rec[4 * r:4 * r + 4, 4 * c:4 * c + 4].reshape(16, 80))
                          for r in range(BR) for c in range(BC)]


def pairs_blocks(g0, g1, blank, fid, pid):
    """fid: front id grid; pid: 2 pattern id grids (phase 0, 1; row % pr, col % pc); a block all
    pattern is not stored (the runtime draws the pattern there)"""
    R, C = g0.shape
    BR, BC = (R + BS - 1) // BS, (C + BS - 1) // BS
    pad = lambda g: np.pad(g, ((0, BR * BS - R), (0, BC * BS - C)),
                           constant_values=blank)
    g0, g1 = pad(g0), pad(g1)
    pr, pc = pid[0].shape
    rr = np.arange(BR * BS)[:, None] % pr     # past R / C: the pattern
    cc = np.arange(BC * BS)[None, :] % pc     # (never read there)
    out_ = np.ones_like(g0, bool)
    out_[:R, :C] = False
    g0 = np.where(out_, pid[0][rr, cc], g0)
    g1 = np.where(out_, pid[1][rr, cc], g1)
    fid = np.pad(fid, ((0, BR * BS - R), (0, BC * BS - C)))
    assert fid.max() < 1 << 16
    blocks = []
    for br in range(BR):
        for bc in range(BC):
            a = g0[br * BS:(br + 1) * BS, bc * BS:(bc + 1) * BS].ravel()
            b = g1[br * BS:(br + 1) * BS, bc * BS:(bc + 1) * BS].ravel()
            f = fid[br * BS:(br + 1) * BS, bc * BS:(bc + 1) * BS].ravel()
            rr = (br * BS + np.arange(BS))[:, None] % pr
            cc = (bc * BS + np.arange(BS))[None, :] % pc
            if (a == pid[0][rr, cc].ravel()).all() and \
                    (b == pid[1][rr, cc].ravel()).all() and not f.any():
                blocks.append(None)
                continue
            key = (a.astype(np.int64) << 20 | b) << 16 | f
            pairs = np.unique(key)
            same = (pairs >> 36) == (pairs >> 16 & 0xFFFFF)
            pairs = np.concatenate([pairs[~same], pairs[same]])
            m = int((~same).sum())
            assert len(pairs) <= 256
            at = {int(k): i for i, k in enumerate(pairs)}
            idx = np.array([at[int(k)] for k in key])
            u24 = lambda v: struct.pack(">I", int(v))[1:]
            blocks.append(idx.astype(np.uint8).tobytes()
                          + struct.pack(">HH", m, len(pairs))
                          + (pairs & 0xFFFF).astype(">u2").tobytes()
                          + b"".join(u24(p >> 16 & 0xFFFFF) for p in pairs[:m])
                          + b"".join(u24(p >> 36) for p in pairs))
    return R, C, BR, BC, blocks


TWIN = int(os.environ.get("ROP_TWIN", "3"))     # near-twin merge (px)
HALF = int(os.environ.get("ROP_HALF", "-1"))    # half-width tiles: those
# whose pixel pairs differ in at most HALF places (32 = all, -1 = none)


def halfx(t):
    """32-byte tiles -> as the runtime shows them stored half-width: the
    left pixel of each pair kept (pixels 0, 2, 4, 6), shown p p q q on
    even rows and p q p q on odd ones (a dither where they change)"""
    px = np.stack([t >> 4, t & 15], axis=2).reshape(-1, 8, 8)
    h = px[:, :, 0::2]                            # p0 q0 p1 q1
    out = np.repeat(h, 2, axis=2)                 # p p q q per byte
    odd = out[:, 1::2]
    odd[:, :, 0::4], odd[:, :, 1::4] = h[:, 1::2, 0::2], h[:, 1::2, 1::2]
    odd[:, :, 2::4], odd[:, :, 3::4] = h[:, 1::2, 0::2], h[:, 1::2, 1::2]
    out[:, 1::2] = odd
    out = out.reshape(-1, 64)
    return (out[:, 0::2] << 4 | out[:, 1::2]).astype(t.dtype)


def twins(allu, uses, blank, maxd=TWIN):
    """-> id map: each tile to the most used tile <= maxd pixels from it
    (any two such tiles agree on one of 3 pixel groups: bucket on each)"""
    n = len(allu)
    pix = np.stack([allu >> 4, allu & 15], axis=2).reshape(n, 64)
    cand = [[] for _ in range(n)]
    for g in range(3):
        cols = pix[:, g::3]
        key = np.unique(cols, axis=0, return_inverse=True)[1].ravel()
        order = np.argsort(key, kind="stable")
        ks = key[order]
        cut = np.flatnonzero(np.diff(ks)) + 1
        for grp in np.split(order, cut):
            if len(grp) < 2 or len(grp) > 4000:
                continue
            p = pix[grp]
            for i in range(len(grp) - 1):
                d = (p[i + 1:] != p[i]).sum(axis=1)
                for j in np.flatnonzero(d <= maxd):
                    a, b = int(grp[i]), int(grp[i + 1 + j])
                    cand[a].append(b)
                    cand[b].append(a)
    to = np.arange(n)
    done = np.zeros(n, bool)
    for t in np.argsort(-uses, kind="stable"):
        if done[t]:
            continue
        done[t] = True
        for o in cand[t]:
            if not done[o] and o != blank:
                done[o] = True
                to[o] = t
    return to


SHIMMER = os.environ.get("ROP_SHIMMER", "1") == "1"   # shallow water tiles last (#330)
SHAL = [0]                  # first shallow tile id (written at MBASE + 36)


def shallow(allu):
    """-> per tile: blue water that shimmers by swapping colours 2 and 4:
    any blue (1, 2, 4), at least one 4, no more 1s than 4s (deep sea is
    mostly 1 and stays still; docs claude/water-palette-cycling)"""
    px = np.stack([allu >> 4, allu & 15], axis=2).reshape(len(allu), 64)
    c = [(px == k).sum(axis=1) for k in (1, 4)]
    return (c[1] >= 1) & (c[1] >= c[0])


def store(tile_sets, gen=None):
    """[(u0, t0, u1, t1)] -> (tiles, [(g0, g1)], blank id)"""
    allu, inv = np.unique(np.concatenate(
        [u for s in tile_sets for u in (s[0], s[2])]), axis=0,
        return_inverse=True)
    inv = inv.ravel()
    maps, off = [], 0
    for u0, t0, u1, t1 in tile_sets:
        g0 = inv[off:off + len(u0)][t0]
        off += len(u0)
        g1 = inv[off:off + len(u1)][t1]
        off += len(u1)
        maps.append((g0, g1))
    z = np.where(~allu.any(axis=1))[0]
    blank = int(z[0]) if len(z) else -1
    uses = np.zeros(len(allu), np.int64)
    for g0, g1 in maps:
        np.add.at(uses, g0.ravel(), 1)
        np.add.at(uses, g1.ravel(), 1)
    to = twins(allu, uses, blank)
    keep = np.unique(to)
    new = np.zeros(len(allu), np.int64)
    new[keep] = np.arange(len(keep))
    to = new[to]
    allu, maps = allu[keep], [(to[g0], to[g1]) for g0, g1 in maps]
    blank = int(to[blank]) if blank >= 0 else -1
    # half-width tiles next (stored as 16 bytes, pixels doubled at load),
    # material noise last (made at load from the shared field, not stored)
    err = ((allu >> 4) != (allu & 15)).sum(axis=1)
    gid = np.array([gen.get(x.tobytes(), -1) if gen else -1 for x in allu],
                   np.int64)
    isg = gid >= 0
    half = (err <= HALF) & ~isg
    full = ~half & ~isg
    nf, nh = int(full.sum()), int(half.sum())
    ng = NVAR * (max(gen.values()) // NVAR + 1) if gen else 0
    new = np.empty(len(allu), np.int64)
    new[full] = np.arange(nf)
    new[half] = nf + np.arange(nh)
    new[isg] = nf + nh + gid[isg]
    out = np.zeros((nf + nh + ng, 32), allu.dtype)
    out[new] = allu
    if gen:
        for b, k in gen.items():
            out[nf + nh + k] = np.frombuffer(b, np.uint8)
    out[nf:nf + nh] = halfx(out[nf:nf + nh])
    maps = [(new[g0], new[g1]) for g0, g1 in maps]
    blank = int(new[blank]) if blank >= 0 else -1
    SHAL[0] = nf
    if SHIMMER and not nh and not isg.any():
        sh = shallow(out)           # the shallow tiles last: id >= SHAL
        perm = np.concatenate([np.flatnonzero(~sh), np.flatnonzero(sh)])
        inv = np.empty(len(perm), np.int64)
        inv[perm] = np.arange(len(perm))
        out, SHAL[0] = out[perm], int((~sh).sum())
        maps = [(inv[g0], inv[g1]) for g0, g1 in maps]
        blank = int(inv[blank]) if blank >= 0 else -1
    return out, maps, blank, (nf, nh)


def wrapped(cells, m=3, w=352, h=224):
    """the world wraps both ways (#308): a margin of m cells from the
    other sides, so the edge tiles show the neighbours, not the filler
    (ta_look then reads a tile past an edge a lap back)"""
    at = dict(((x, y), t) for x, y, t in cells)
    return [(x, y, at[(x % w, y % h)])
            for y in range(-m, h + m) for x in range(-m, w + m)]


CHESTS = os.environ.get("ROP_CHESTS", "1") == "1"   # chests and doors show open or closed as the game has them (#330)
PAIRS = ((0x107, 0x108),    # map tile types: chest closed, open
         (0x112, 0x113))    # door closed, open (a key toggles it, $02A7B8)


def chest_alt(ab, cells, sky, base):
    """-> None, or (chests [(x, y, closed tile << 4 | rom open)], rows, cols,
    chest index, tiles (n, 32), fronts (n, 64)): where the area changes
    if each chest or door is the other way round (one at a time, rendered
    whole)"""
    pair = dict((c, p) for p in PAIRS for c in p)
    ch = [(x, y, t) for x, y, t in cells if (t & 0x1FF) in pair]
    if not ch:
        return None
    u0, t0 = base[0], base[1]
    a = u0[t0]
    rows, cols, idx, data, dep = [], [], [], [], []
    for k, (x, y, t) in enumerate(ch):
        p = pair[t & 0x1FF]
        flip = (t & ~0x1FF) | p[(t & 0x1FF) == p[0]]
        r2 = render(ab, [(cx, cy, flip if (cx, cy) == (x, y) else ct)
                         for cx, cy, ct in cells], sky)
        assert r2[1].shape == t0.shape and r2[4] == base[4], "chest canvas moved"
        b = r2[0][r2[1]]
        d = np.argwhere((a != b).any(-1) | (base[5] != r2[5]).any(-1))
        rows += d[:, 0].tolist()
        cols += d[:, 1].tolist()
        idx += [k] * len(d)
        data.append(b[d[:, 0], d[:, 1]])
        dep.append(r2[5][d[:, 0], d[:, 1]])
    return ([(x, y, pair[t & 0x1FF][0] << 4 | int((t & 0x1FF) == pair[t & 0x1FF][1]))
             for x, y, t in ch],
            np.array(rows), np.array(cols), np.array(idx),
            np.concatenate(data), np.concatenate(dep))


def chest_block(c, ids, fids):
    """one area's chest block: u16 chests, u16 entries, per chest (x, y,
    closed tile << 4 | rom open) as u16, per entry (atlas row << 16 | column, chest << 24 | tile
    id of the other way round) sorted by place, then their u16 front ids"""
    ch, rows, cols, idx, _t, _f = c
    assert len(ch) <= 80 and int(ids.max(initial=0)) < 1 << 24
    key = rows.astype(np.int64) << 16 | cols
    o = np.argsort(key, kind="stable")
    b = struct.pack(">HH", len(ch), len(o))
    b += b"".join(struct.pack(">HHH", *x) for x in ch)
    b += b"".join(struct.pack(">II", int(key[i]), int(idx[i]) << 24 | int(ids[i]))
                  for i in o)
    return b + fids[o].astype(">u2").tobytes()


def areas(rom):
    """every location shows the arena's stars past its walls (#308's
    repeated zones and floor lattices are gone); the overworld keeps
    its filler lattice"""
    ab = (GridAB if GRID else AtlasBuilder)(rom)
    if X3:                      # every cell at its own size, 3x3 display cells
        ow = render_world(rom)  # block (tools/x9_land.py)
    elif X2:
        from grid_atlas2 import GridAB2
        x0, y0, x1, y1 = (int(v) for v in os.environ.get("ROP_X2BOX", "37,61,197,165").split(","))
        ow = render(GridAB2(rom), [c if x0 <= c[0] < x1 and y0 <= c[1] < y1 else (c[0], c[1], 0x1C)
                                   for c in wrapped(overworld_cells(ab))])  # (the whole world
                                   # at 2x: > 8 MB; deep sea past the box, the filler: not stored)
    else:
        ow = render(ab, wrapped(overworld_cells(ab)))
    sky = stars(rom)
    rooms = {}
    for n in range(NLOC):
        ch = 77 + n
        try:
            words = ab.chunk_words(ch)
        except Exception:
            continue
        edge = {121: 11, 1024: 32}.get(len(words))
        if edge:
            cells = room_cells(ab, ch, edge)
            r = render(ab, cells, sky)
            if CHESTS and GRID:
                r = r + (chest_alt(ab, cells, sky, r),)
            rooms[n] = r
    return ow, rooms


NVAR = 8                    # noise variants per material and phase
SOLID = os.environ.get("ROP_SOLID", "0") == "1"  # materials one colour
NOISE = os.environ.get("ROP_NOISE", "0") == "1"  # materials as noise (off:
# the original textures; solid grass looked bad, #308)
NMIN = 24                   # uses before a tile counts as a texture


def textures(sets):
    """-> {tile bytes: material key}: tiles that are a material's dither
    (sand, grass, water, carpet...): used often, 2-4 colours, none 0, the
    minority colours only in specks (runs <= 2 across and down: brick
    and plank lines stay), one colour at least 45 %. Key: the colours
    and the dominant colour's share in eighths."""
    cnt = collections.Counter()
    for u0, t0, u1, t1 in sets:
        for u, t in ((u0, t0), (u1, t1)):
            n = np.bincount(t.ravel(), minlength=len(u))
            for k in np.flatnonzero(n):
                cnt[u[k].tobytes()] += int(n[k])
    out = {}
    for b, n in cnt.items():
        k = tex_key(b, n)
        if k is not None:
            out[b] = k
    return out


def tex_key(b, n=NMIN):
    """a tile's material key, or None: 2-4 colours (0 too: carpets),
    one at least 45 %, the others only in specks (runs <= 2 across and
    down: brick and plank lines stay); used seldom (< n) it counts only
    when nearly one colour (the dotted carpets and floors)"""
    a = np.frombuffer(b, np.uint8)
    px = np.stack([a >> 4, a & 15], axis=1).reshape(8, 8)
    cols, num = np.unique(px, return_counts=True)
    if not 2 <= len(cols) <= 4:
        return None
    dom = cols[num.argmax()]
    if num.max() < 29 or (n < NMIN and num.max() < (36 if SOLID else 56)):
        return None
    for c in cols:
        if c == dom:
            continue
        m = px == c
        if SOLID:                   # runs of 4 or more: a line, keep it
            if (m[:, :-3] & m[:, 1:-2] & m[:, 2:-1] & m[:, 3:]).any() or \
                    (m[:-3] & m[1:-2] & m[2:-1] & m[3:]).any():
                return None
        elif (m[:, :-2] & m[:, 1:-1] & m[:, 2:]).any() or \
                (m[:-2] & m[1:-1] & m[2:]).any():
            return None
    return (tuple(int(c) for c in cols),
            tuple(int(round(8 * k / 64)) for k in num))


SOLIDC = {}                 # colour set -> the colour all its tiles get


def solidc(key):
    """a solid material's colour: the colour its colour set has most of
    over all its tiles (one colour for all of a sea's tiles, whichever
    of its two colours each tile has more of: no patchwork)"""
    cols, share = key
    return SOLIDC.get(cols, cols[int(np.argmax(share))])


NFIELD = np.random.default_rng(308).integers(0, 256, (NVAR, 64)).astype(np.uint8)


def thresholds(key):
    """a material's 3 thresholds on the shared noise (255 = unused)"""
    cols, share = key
    cum = np.cumsum(share)[:-1] / sum(share)
    t = [min(255, int(round(256 * c))) for c in cum] + [255] * (4 - len(cols))
    return t[:3]


def variants(key, seed):
    """NVAR noise tiles of a material: ONE noise field shared by every
    material (#308), cut at its shares into its colours; seed 1 (water's
    other phase) takes the variants shifted by half"""
    cols, share = key
    if SOLID:                       # one colour: the material's main one
        c = np.full(4, solidc(key), np.uint8)
    else:
        c = np.array(list(cols) + [cols[-1]] * (4 - len(cols)), np.uint8)
    t = np.array(thresholds(key))
    f = np.roll(NFIELD, NVAR // 2 * seed, axis=0)
    v = c[(f[..., None] >= t).sum(axis=2)]
    return (v[:, 0::2] << 4 | v[:, 1::2]).astype(np.uint8)


def noise(r, tex, bank):
    """textures drawn as noise (#308): a texture tile becomes one of its
    material's NVAR variants, picked by a hash of the tile's place in
    its 16x16 block; the same variant in both phases where the tile does not
    animate (water's phases get their own)"""
    u0, t0, u1, t1, (kx, ky) = r[:5]
    R, C = t0.shape
    gr = np.arange(R)[:, None] % BS      # by the place in its block:
    gc = np.arange(C)[None, :] % BS      # alike blocks stay one record
    h = ((gr * 73856093) ^ (gc * 19349663)) & 0x7FFFFFFF
    h = (h * 2654435761 >> 13) % NVAR
    k0 = [tex.get(x.tobytes()) for x in u0]
    k1 = [tex.get(x.tobytes()) for x in u1]
    add0, add1 = {}, {}
    n0, n1 = t0.copy(), t1.copy()
    nu0, nu1 = [u0], [u1]

    def vid(add, nu, base, key, seed):
        if (key, seed) not in add:
            if (key, seed) not in bank:
                bank[key, seed] = variants(key, seed)
            add[key, seed] = base + sum(len(x) for x in nu[1:])
            nu.append(bank[key, seed])
        return add[key, seed]
    for y in range(R):
        for x in range(C):
            a, b = t0[y, x], t1[y, x]
            ka, kb = k0[a], k1[b]
            if ka is None or kb is None:
                continue
            same = u0[a].tobytes() == u1[b].tobytes()
            n0[y, x] = vid(add0, nu0, len(u0), ka, 0) + h[y, x]
            n1[y, x] = vid(add1, nu1, len(u1), kb, 0 if same else 1) + h[y, x]
    pats = []                           # the filler pattern too (#308)
    for ph, pt in enumerate(r[6]):
        pt = np.array(pt).copy()
        for k in range(len(pt) if r[8] == (2, 7) else 0):   # not the stars
            key = tex.get(pt[k].tobytes()) or tex_key(pt[k].tobytes())
            if key is not None:
                if (key, 0) not in bank:
                    bank[key, 0] = variants(key, 0)
                pt[k] = bank[key, 0][k % NVAR]
        pats.append(pt)
    return ((np.concatenate(nu0), n0, np.concatenate(nu1), n1) + tuple(r[4:6])
            + (tuple(pats),) + tuple(r[7:]))


NCM = 128                   # materials a composite tile can stand on
COMPOSE = os.environ.get("ROP_COMPOSE", "0") == "1"   # off: see claude/tile-composition-plan.md


def compose(allu, nf, mats, tex):
    """whole tiles -> ground material + object overlay (#308): where a
    tile's pixels equal a material texture tile (the lattice dither it
    was drawn on), those pixels are that material's ground, made at load
    from its noise; the other pixels (the object) are the overlay. Only
    pixels that were the texture itself become noise. Overlays dedupe
    across grounds and lattice phases and are stored sparse.
    -> (keep ids, old id -> new id or -(1 + composite), overlays)"""
    px = np.stack([allu[:nf] >> 4, allu[:nf] & 15], axis=2).reshape(nf, 64)
    mi = {}
    for m, (key, seed) in enumerate(mats[:NCM]):
        if seed == 0:
            mi.setdefault(key, m)
    tb = [(np.frombuffer(b, np.uint8), mi[k]) for b, k in tex.items() if k in mi]
    tp = np.array([np.stack([t >> 4, t & 15], axis=1).reshape(64) for t, _ in tb])
    tm = np.array([m for _, m in tb])
    best = np.full(nf, -1)
    bcnt = np.zeros(nf, np.int64)
    for a in range(0, nf, 2048):                 # equal pixels per texture
        eq = (px[a:a + 2048, None, :] == tp[None, :, :]).sum(axis=2)
        k = eq.argmax(axis=1)
        best[a:a + 2048] = k
        bcnt[a:a + 2048] = eq[np.arange(len(k)), k]
    ok = (bcnt >= 24) & (px == 0).sum(axis=1).__eq__(0)
    keep = np.flatnonzero(~ok)
    new = np.empty(nf, np.int64)
    new[keep] = np.arange(len(keep))
    ov = {}
    for t in np.flatnonzero(ok):
        k = best[t]
        o = np.where(px[t] == tp[k], 0, px[t]).astype(np.uint8)
        b = o.tobytes()
        if b not in ov:
            ov[b] = len(ov)
        new[t] = -(1 + (ov[b] * NCM + int(tm[k])))
    olist = [np.frombuffer(b, np.uint8) for b in ov]
    return keep, new, olist


def sparse(olist):
    """overlays -> (u32 offset per 8 overlays, bytes): each a 64-bit
    mask of its pixels (bit 63 = pixel 0), then those pixels, 2 a byte"""
    offs, out = [], bytearray()
    for i, o in enumerate(olist):
        if i % 8 == 0:
            offs.append(len(out))
        bits = 0
        for k in range(64):
            if o[k]:
                bits |= 1 << (63 - k)
        out += bits.to_bytes(8, "big")
        v = [int(x) for x in o if x]
        if len(v) % 2:
            v.append(0)
        out += bytes(v[i] << 4 | v[i + 1] for i in range(0, len(v), 2))
    return offs, bytes(out)


STATIC = os.environ.get("ROP_STATIC", "1") == "1"   # no tile animation:


def still(r):                       # phase 1 drawn as phase 0 (#308)
    if GRID and FIRE:               # (but the fire frames: anim ids, #330)
        return (r[0], r[1], r[2], r[3]) + tuple(r[4:6]) + ((r[6][0], r[6][0]),) + tuple(r[7:])
    return (r[0], r[1], r[0], r[1]) + tuple(r[4:6]) + ((r[6][0], r[6][0]),) + tuple(r[7:])


def fire_ids(allu, maps, n):
    """#330: a position whose tile differs between the phases (fire, flags,
    fountains, braziers) gets an id of its own after all the others: frame
    0's pixels, and a partner (frame 1's tile id) the engine swaps in
    place. -> allu, maps (both phases the new id), (first id, partners)"""
    base = len(allu)
    pairs = {}
    out = []
    for g0, g1 in maps[:n]:
        d = g0 != g1
        n0 = g0.copy()
        if d.any():
            pr = np.stack([g0[d], g1[d]], 1)
            u, inv = np.unique(pr, axis=0, return_inverse=True)
            ids = np.array([pairs.setdefault((int(a), int(b)), base + len(pairs))
                            for a, b in u], np.int64)
            n0[d] = ids[inv.ravel()]
        out.append((n0, n0))
    k = sorted(pairs.items(), key=lambda kv: kv[1])
    allu = np.concatenate([allu, allu[[a for (a, _b), _i in k]]])
    print("fire frames: %d tiles with a second phase" % len(k))
    return allu, out + list(maps[n:]), (base, np.array([b for (_a, b), _i in k], ">u4"))


def layout(ow, rooms):
    if STATIC:
        ow = still(ow)
        rooms = {n: still(r) for n, r in rooms.items()}
    tex = textures([r[:4] for r in [ow] + list(rooms.values())]) if NOISE else {}
    tot = collections.defaultdict(collections.Counter)
    for cols, share in tex.values():
        for c, sh in zip(cols, share):
            tot[cols][c] += sh
    SOLIDC.clear()
    SOLIDC.update({cols: cn.most_common(1)[0][0] for cols, cn in tot.items()})
    bank = {}
    print("textures: %d tiles drawn as noise" % len(tex))
    ow = noise(ow, tex, bank)
    rooms = {n: noise(r, tex, bank) for n, r in rooms.items()}
    mats = list(bank)                       # (material, seed) -> index
    gen = {}
    for m, ks in enumerate(mats):
        for v, t in enumerate(bank[ks]):
            gen.setdefault(t.tobytes(), m * NVAR + v)
    print("materials: %d (noise made at load, one shared field)" % len(mats))
    out = bytearray(b"OWA8" + struct.pack(">H", 1 + NLOC)
                    + bytes(4 * (1 + NLOC)) + bytes(56))
    MBASE = 6 + 4 * (1 + NLOC)  # u32: the fronts' addresses
    groups = [([ow] + list(rooms.values()), [0] + [1 + n for n in rooms])]
    pending = []                # (header offset, area blocks, store index)
    stores = []
    fires = []
    for gi, (rs, ids) in enumerate(groups):
        kp = [np.arange(r[8][0] * r[8][1]).reshape(r[8]) for r in rs]
        sets = [r[:4] for r in rs] + [(r[6][0], k, r[6][1], k)
                                      for r, k in zip(rs, kp)]
        calt = [r[9] if len(r) > 9 and r[9] else None for r in rs]
        for c in calt:                  # chests: the other way round's tiles
            if c is not None:
                sets.append((c[4], np.arange(len(c[4])),
                             c[4], np.arange(len(c[4]))))
        allu, maps, blank, nf = store(sets, gen)
        fire = None
        if FIRE and GRID and SHIMMER and not nf[1] and not gen:
            allu, maps, fire = fire_ids(allu, maps, len(rs))
            nf = (len(allu), 0)
        deps = [r[5] for r in rs] + [c[5] for c in calt if c is not None]
        fids, fset = [], []             # (the 9x world: a store of its own, a store
        for part in ((deps[:1], deps[1:]) if X3 else (deps,)):      # is one bank at most)
            f, u = front_ids(part)
            u, order = front_store(u)
            fids += [np.argsort(order)[i] for i in f]
            fset.append(u)
        cinfo = None
        if COMPOSE:
            nfu, nh = nf
            keep, new, olist = compose(allu, nfu, mats, tex)
            nk = len(keep)
            ng = len(allu) - nfu - nh
            cb = nk + nh + ng
            to = np.empty(len(allu), np.int64)
            to[:nfu] = np.where(new >= 0, new, cb + (-new - 1))
            to[nfu:] = nk + np.arange(nh + ng)
            maps = [(to[g0], to[g1]) for g0, g1 in maps]
            blank = int(to[blank]) if blank >= 0 else -1
            allu = np.concatenate([allu[keep], allu[nfu:]])
            nf = (nk, nh)
            cinfo = (cb, olist)
            print("composed: %d tiles kept, %d overlays (from %d tiles)"
                  % (nk, len(olist), nfu - nk))
        cmaps = iter(maps[2 * len(rs):])    # (after the composites' ids)
        cfids = iter(fids[len(rs):])
        chest_blocks = [chest_block(c, next(cmaps)[0], next(cfids)) if c is not None else None
                        for c in calt]
        maps = maps[:2 * len(rs)]
        pats, maps = maps[len(rs):], maps[:len(rs)]
        stores.append((allu, fset, nf, cinfo))
        fires.append(fire)
        for r, (g0, g1), pid, aid, fid in zip(rs, maps, pats, ids, fids):
            R, C, BR, BC, blocks = (world_blocks if X3 and aid == 0 else pairs_blocks)(g0, g1, blank, fid, pid)
            dx, dy = r[4]
            hdr = len(out)
            struct.pack_into(">I", out, 6 + 4 * aid, OFFSET + hdr)
            ptab = OFFSET + hdr + 28 + 4 * BR * BC
            out += struct.pack(">HHHHhhII", R, C, BR, BC, dy, dx, 0, ptab)
            out += bytes(4 * BR * BC)
            out += struct.pack(">HHHH", *r[7], *r[8])
            out += b"".join(struct.pack(">I", int(v))
                            for v in np.concatenate([pid[0].ravel(), pid[1].ravel()]))
            pending.append((hdr, blocks, gi))
    out += bytes(-len(out) % 2)     # materials (first bank, read direct):
    struct.pack_into(">I", out, MBASE + 16, OFFSET + len(out))
    for (cols, share), seed in mats:    # 4 colours, 3 thresholds, shift
        c = list(cols) + [cols[-1]] * (4 - len(cols))
        if SOLID:                       # solid, not animated
            c = [solidc((cols, share))] * 4
        out += bytes(c + thresholds((cols, share)) + [NVAR // 2 * seed])
    struct.pack_into(">I", out, MBASE + 20, OFFSET + len(out))
    out += NFIELD.tobytes()             # the noise field all of them share
    assert len(fires) == 1              # fire frames: first id, partner ids
    struct.pack_into(">I", out, MBASE + 40, fires[0][0] if fires[0] else 0x7FFFFFFF)
    if fires[0]:
        out += bytes(-len(out) % 4)
        struct.pack_into(">I", out, MBASE + 44, OFFSET + len(out))
        out += fires[0][1].tobytes()
    if any(b for b in chest_blocks):    # chests: per area a block, by area id
        out += bytes(-len(out) % 4)
        struct.pack_into(">I", out, MBASE + 48, OFFSET + len(out))
        d = len(out)
        out += bytes(4 * (1 + NLOC))
        for b, aid in zip(chest_blocks, groups[0][1]):
            if b:
                struct.pack_into(">I", out, d + 4 * aid, OFFSET + len(out))
                out += b + bytes(len(b) & 1)
        print("chests: %d areas, %d bytes" % (sum(1 for b in chest_blocks if b),
                                             len(out) - d))
    assert len(out) <= BANK - (OFFSET % BANK), "headers past the first bank"
    seen = {}

    early = [x for _a, fset, _n, _c in stores for x in zip((MBASE + 52, MBASE)[-len(fset):], fset)] if X3 else []
    def put(rec):                   # -> its address (once, never across a bank)
        if rec not in seen:
            out.extend(bytes(len(out) & 1))
            pos = OFFSET + len(out)
            while pos // BANK != (pos + len(rec) - 1) // BANK:
                out.extend(bytes(BANK - pos % BANK))
                if early:           # a front store starts this bank: no hole
                    at, f = early.pop(0)    # left in front of it later
                    struct.pack_into(">I", out, at, OFFSET + len(out))
                    out.extend(f + bytes(len(f) & 1))
                pos = OFFSET + len(out)
            seen[rec] = OFFSET + len(out)
            out.extend(rec)
        return seen[rec]
    for hdr, blocks, gi in pending:
        for i, rec in enumerate(blocks):
            if isinstance(rec, tuple):
                rec = b"".join((put(b"".join((put(quads(q, put)) if any(q) else 0).to_bytes(3, "big") for q in p))).to_bytes(3, "big") for p in rec)
            if rec is not None:
                struct.pack_into(">I", out, hdr + 20 + 4 * i, put(rec))
    assert not early
    print("records end: $%X (%d unique)" % (OFFSET + len(out), len(seen)))
    bases = []
    for allu, fset, (nf, nh), cinfo in stores:
        out += bytes(-len(out) % 32)
        bases.append(OFFSET + len(out))
        out += allu[:nf].astype(np.uint8).tobytes()
        print("tiles: %d (%d KB), end $%X" % (nf, nf * 32 >> 10, OFFSET + len(out)))
        struct.pack_into(">III", out, MBASE + 4, nf, OFFSET + len(out),
                         nf + nh)
        h = allu[nf:nf + nh].reshape(-1, 8, 4)   # 2 bytes a row: pixels
        h = (h[..., 0::2] & 0xF0) | (h[..., 1::2] >> 4)  # 0, 2, 4, 6
        out += h.astype(np.uint8).tobytes()
        out += bytes(-len(out) % 4)
        for at, f in [] if X3 else zip((MBASE + 52, MBASE)[-len(fset):], fset):
            print("fronts: %d KB" % (len(f) >> 10))
            if (OFFSET + len(out)) // BANK != (OFFSET + len(out) + len(f) - 1) // BANK:
                out += bytes(BANK - (OFFSET + len(out)) % BANK)     # (one bank, read via one slot)
            assert (OFFSET + len(out)) // BANK == (OFFSET + len(out) + len(f) - 1) // BANK
            struct.pack_into(">I", out, at, OFFSET + len(out))
            out += f
            out += bytes(-len(out) % 4)
        struct.pack_into(">I", out, MBASE + 36, SHAL[0] if SHIMMER else nf)
        if cinfo:                       # composites: their base id, the
            cb, olist = cinfo           # overlays' offsets, data
            struct.pack_into(">I", out, MBASE + 24, cb)
            offs, data = sparse(olist)
            out += bytes(-len(out) % 4)
            otab = len(out)
            struct.pack_into(">I", out, MBASE + 28, OFFSET + otab)
            out += bytes(4 * len(offs))
            # groups of 8 never cross a 512 KB bank (read via one slot)
            ends = offs[1:] + [len(data)]
            for i, (a, b) in enumerate(zip(offs, ends)):
                pos = OFFSET + len(out)
                if pos // BANK != (pos + (b - a) - 1) // BANK:
                    out += bytes(BANK - pos % BANK)
                    pos = OFFSET + len(out)
                struct.pack_into(">I", out, otab + 4 * i, pos)
                out += data[a:b]
        else:
            struct.pack_into(">I", out, MBASE + 24, 0xFFFFFF)
    for hdr, _blocks, gi in pending:
        struct.pack_into(">I", out, hdr + 12, bases[gi])
    return bytes(out)


def hud_copy(rom):
    import decode_map
    b = decode_map.record_bytes(rom, 16) + decode_map.record_bytes(rom, 17)
    assert len(b) == 204 * 32, len(b)
    r6 = decode_map.record_bytes(rom, 6)  # frame art, VRAM 436-873
    assert len(r6) == 438 * 32, len(r6)
    return b + r6


def build(rom: bytes) -> bytes:
    cache = (Path(__file__).resolve().parent.parent / "build" /
             ("ow-atlas34-%s-t%d-h%d-c%d-s%d-a%d-n%d-k%d-g%d-z%X-w%d-f%d-x%d%s.bin" % (hashlib.md5(rom).hexdigest()[:12], TWIN, HALF, COMPOSE, SOLID, STATIC, NOISE, BLACK, GRID, SIZE >> 16, SHIMMER, FIRE, CHESTS, "-x2" if X2 else "-x3" if X3 else "")))
    if cache.is_file():
        return cache.read_bytes()
    acache = cache.with_name("ow-areas18-%s-k%d-g%d-f%d-x%d%s.npz" % (hashlib.md5(rom).hexdigest()[:12], BLACK, GRID, FIRE, CHESTS, "-x2" if X2 else "-x3" if X3 else ""))
    import pickle
    if acache.is_file():
        ar = pickle.loads(acache.read_bytes())
    else:
        ar = areas(rom)
        acache.write_bytes(pickle.dumps(ar))
    data = layout(*ar)
    assert OFFSET + len(data) <= HUD, "%X" % (OFFSET + len(data))
    data += bytes(HUD - OFFSET - len(data)) + hud_copy(rom)
    cache.parent.mkdir(exist_ok=True)
    cache.write_bytes(data)
    return data


FIG = 0x960000 if X3 else SIZE - 0x100000   # every $E358 image pre-drawn as td_extract
                            # would (#308): 944 streams x 2 variants x
                            # 16 tiles, column by column, 512 bytes each


def figs(rom):
    cache = (Path(__file__).resolve().parent.parent / "build" /
             ("ow-figs1-%s.bin" % hashlib.md5(rom).hexdigest()[:12]))
    if cache.is_file():
        return cache.read_bytes()
    from e358 import E358, N_STREAMS, BUF_BASE, RAM_BASE
    e = E358(rom)
    out = bytearray()
    for st in range(N_STREAMS):
        for v in (0, 1):
            ram = bytearray(65536)
            e.call(st, 192, 16, v, ram)
            buf = ram[BUF_BASE - RAM_BASE:]
            for c in range(4):
                for r in range(4):
                    o = ((2 + r) * 36 + 16 + c) * 32
                    out += buf[o:o + 32]
    cache.write_bytes(bytes(out))
    return bytes(out)


def build_all(rom):
    data = bytearray(build(rom))
    f = figs(rom)
    if X3:                      # 10 MB: each 8x8 tile stored once, an image
        u, i = np.unique(np.frombuffer(f, np.dtype((np.void, 32))), return_inverse=True)
        f = i.astype(">u2").tobytes() + u.tobytes()     # = 16 u16 numbers
    o = FIG - OFFSET
    assert not any(data[o:o + len(f)]) and FIG + len(f) <= HUD
    data[o:o + len(f)] = f
    return bytes(data)


if __name__ == "__main__":
    rom = Path(sys.argv[1] if len(sys.argv) > 1 else "rop-original.gen")
    d = build(rom.read_bytes())
    print("%d bytes, $%06X-$%06X" % (len(d), OFFSET, OFFSET + len(d) - 1))
