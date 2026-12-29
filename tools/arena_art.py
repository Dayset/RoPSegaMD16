#!/usr/bin/env python3
"""The combat arena's picture with more colours (8 MB topdown build).

The game draws the arena (map record 35, tileset record 34) in palette
line 2 alone, 14 colours shared with the pad picture. Line 3 holds the
portrait, which starts at screen line 160, so above it the line is idle:
the VBlank hook loads 15 stone colours there and the H interrupt puts the
portrait's back (patches/topdown/feature.s, ar_*). Six entries of line 2
that no sprite uses go to the sky, and two of them change with the line.

The drawing is the game's own: same outlines, same grain, same stars. Only
the shade of each pixel is new (light on the floor, round planets, haze).

  arena_art.py ROM OUT.png     before / after preview

blob(rom) layout (all words big-endian):
  +0     words: tiles, map rows
  +4     line 3 above the text box, 16 words
  +36    the same for line 2: 16 words, first band
  +68    parents: 32 bytes, for each entry of lines 2 and 3 the entry of the
         game's own line 2 it stands in for (white flash and the like)
  +100   bands: 4 x (2 words: entries 4 and 5 of line 2)
  +116   map: rows x 40 words (tile, palette, flips; tile base not added)
  +...   tiles, 32 bytes each
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

W, H, ROWS = 320, 224, 28
MAXT = 438                      # VRAM: record 6's room ($1B4-$369), the
                                # world view loads it again after a fight
P3ROWS = 19                     # rows that may use line 3 (lines 0-151)
LOWROW = 18                     # the last of them: entries 8-15 only (0-7
                                # go back to the portrait during it)
SKYV = (4, 5)                   # line 2 entries that change with the line
BANDS = (0, 40, 80, 120)        # first screen line of each band
PAL2 = 0x0CC9D8 + 30 * 32

# (r, g, b), 0-7 each. Line 3: entries 8-15 also draw row 18
STONE = [(0, 0, 0), (2, 2, 2), (3, 2, 3), (3, 3, 4), (4, 4, 5), (5, 4, 4),
         (6, 5, 5), (6, 6, 6),
         (0, 0, 0), (1, 0, 2), (2, 2, 3), (3, 3, 3), (4, 3, 3), (4, 4, 4),
         (5, 5, 5), (3, 2, 2)]
SKY = {6: (0, 0, 1), 9: (3, 0, 0), 10: (7, 4, 2), 12: (3, 2, 1)}
HAZE = [((0, 0, 2), (1, 0, 3)), ((0, 0, 2), (1, 1, 4)),
        ((0, 0, 3), (2, 1, 3)), ((1, 0, 2), (2, 1, 4))]
# the entry of the game's line 2 each new shade stands in for
PARENT2 = {4: 4, 5: 4, 6: 1, 9: 3, 10: 3, 12: 14}
PARENT3 = [0, 14, 9, 7, 8, 10, 8, 8, 1, 4, 14, 7, 10, 8, 8, 9]
BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9],
                   [15, 7, 13, 5]]) + .5) / 16 - .5
EYE = np.array([1.0, 1.3, 0.8])


def rgb_word(c):
    return int(c[0]) << 1 | int(c[1]) << 5 | int(c[2]) << 9


def word_rgb(w):
    return (w >> 1 & 7, w >> 5 & 7, w >> 9 & 7)


def original(rom):
    """-> (224, 320) palette entries of the game's own picture"""
    import decode_map
    import render_tiles
    words = decode_map.map_words(rom, 35)
    tiles = decode_map.record_bytes(rom, 34)
    img = np.zeros((H, W), np.uint8)
    for i, w in enumerate(words[:ROWS * 40]):
        t = np.array(render_tiles.decode_tile_packed(
            tiles, (w & 0x7FF) * 32), np.uint8).reshape(8, 8)
        t = t[:, ::-1] if w & 0x800 else t
        t = t[::-1] if w & 0x1000 else t
        r, c = divmod(i, 40)
        img[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = t
    return img


def cells(a):
    """(H, W, ...) -> (ROWS, 40, 8, 8, ...)"""
    return a.reshape((ROWS, 8, 40, 8) + a.shape[2:]).swapaxes(1, 2)


def spread(c):
    return np.kron(c, np.ones((8, 8), c.dtype))


def blur(a, n=17):
    k = np.ones(n) / n
    for ax in (0, 1, 0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(
            np.pad(v, n // 2, "edge"), k, "valid"), ax, a)
    return a


def nearest(t, pal, amp):
    """-> index into pal of each pixel's shade, ordered dither of amp"""
    y, x = np.mgrid[0:H, 0:W]
    t = t + (amp * BAYER[y & 3, x & 3])[..., None]
    return (((t[..., None, :] - np.array(pal, float)) * EYE) ** 2
            ).sum(-1).argmin(-1)


def variants(t):
    return [t, t[:, ::-1], t[::-1], t[::-1, ::-1]]


def paint(rom):
    """-> (entries (224, 320), line 3 used (28, 40), game's line 2)"""
    o = original(rom)
    pal = np.array([word_rgb(struct.unpack_from(">H", rom, PAL2 + 2 * i)[0])
                    for i in range(16)], float)
    base = pal[o]
    rng = np.random.RandomState(35)
    y, x = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = (x - 161.5) / 143, (y - 103) / 81
    d = np.abs(dx) + np.abs(dy)                     # 1 at the floor's edge
    grey = np.isin(o, [2, 7, 8, 14])
    floor = (d <= 1.005) & np.isin(o, [7, 8, 9, 10])
    side = (np.abs(dx) + (dy - 17 / 81) <= 1) & (np.abs(dx) <= 1.02)
    wall = (d > 1.005) & side & (dy > -.02) & grey & (y < 160)
    rim = (d > 1.005) & ~wall & (d < 1.07) & (dy < .01) & grey
    stone = floor | wall | rim
    left = (dx < 0)[..., None]

    # stone: the light falls on the middle of the floor; red from the planet
    # on the left, blue from the one on the right
    r = np.sqrt(dx ** 2 + dy ** 2)
    light = 1.42 - .85 * np.clip(r, 0, 1) ** 1.4
    tint = np.stack([.4 - .85 * r + 1.3 * np.clip(-dx - .35, 0, 1),
                     .2 - .7 * r,
                     .15 + 1.5 * np.clip(dx - .3, 0, 1)], -1)
    down = np.clip((y - 103 - (1 - np.abs(dx)) * 81) / 17, 0, 1)
    t = base.copy()
    t[floor] = (base * light[..., None] + tint)[floor]
    t[wall] = ((1.45 - .75 * down)[..., None] * base
               + np.where(left, [.55, .15, -.1], [-.25, .05, .7]))[wall]
    t[rim] = (base * 1.45 + np.where(left, [.6, .2, 0], [0, .2, .7]))[rim]
    t = np.clip(t, 0, 7)

    # sky: haze where the picture has most of its dark blue. The grain is
    # the same in every cell, so cells that were equal mostly stay equal
    out = o.copy()
    open_ = d > 1.07
    blue = blur((o == 4) * 1. * open_)
    room = blur(np.isin(o, [1, 4]) * 1. * open_)
    dens = np.where(room > .02, blue / np.maximum(room, .02), 0)
    lvl = spread(np.digitize(cells(dens).mean((2, 3)), [.17, .27, .36]))
    grain = np.tile(rng.rand(8, 8), (ROWS, 40))
    sky = (d > 1.02) & ~wall
    out[sky & (o == 1) & (grain < np.array([0, .16, .3, .4])[lvl])] = 6
    out[sky & (o == 4) & (grain < np.array([0, 0, .28, .6])[lvl])] = 5

    def ball(cx, cy, rad, sel, ramp):
        nx, ny = (x - cx) / (rad + .8), (y - cy) / (rad + .8)
        q = nx * nx + ny * ny
        m = (q <= 1) & np.isin(o, sel)
        nz = np.sqrt(np.clip(1 - q, 0, 1))
        lum = np.clip(-.55 * nx - .6 * ny + .6 * nz, 0, 1)
        lum += np.where(o == sel[0], .1, -.1)
        lum += np.tile(np.array([[-.08, .03], [.08, -.03]]), (H // 2, W // 2))
        k = np.clip(lum * len(ramp), 0, len(ramp) - 1).astype(int)
        out[m] = np.array(ramp)[k][m]

    ball(48.5, 30.5, 11, [3, 13], [1, 9, 13, 3, 3, 10])
    ball(320.5, 160.5, 11, [3, 13], [1, 9, 13, 3, 3, 10])
    ball(268, 28, 11, [5, 6], [1, 4, 4, 11, 11, 11])
    ball(55.3, 64, 6.5, [7, 2, 14, 8], [1, 2, 14, 7, 8, 15])
    ball(231, -.5, 6.5, [7, 2, 14, 8], [1, 2, 14, 7, 8, 15])
    rock = (y < 42 - .42 * x) & (x < 100)
    out[rock & (o == 14) & (rng.rand(H, W) < .6)] = 12
    out[np.isin(out, [9, 10]) & ~np.isin(o, [3, 13])] = 14   # the blue
                                        # planet's moon, behind the pad

    # cells with stone take line 3
    use3 = cells(stone).any((2, 3))
    use3[P3ROWS:] = False
    m3 = spread(use3)
    t[m3 & (o == 1)] = 0
    t[m3 & (o == 4)] = STONE[9]
    amp = np.where(stone, .6, 0)
    q = nearest(t, STONE[1:], amp) + 1
    low = nearest(t, STONE[8:], amp) + 8
    q[LOWROW * 8:] = low[LOWROW * 8:]
    q[(q == 8) & (y < LOWROW * 8)] = 8
    out[m3] = q[m3]
    g2 = [1, 2, 14, 7, 8, 15]                       # row 19, line 2 again
    q = np.array(g2)[nearest(t, pal[g2], np.full((H, W), .6))]
    m = stone & ~m3
    out[m] = q[m]
    return out, use3, cells(floor).all((2, 3)), cells(t).mean((2, 3)), pal


def tiles(out, use3, inner, shade):
    """-> (tile list, map words); equal cells (flips too) share a tile, and
    plain floor cells of about the same shade share theirs until all fit"""
    c = cells(out)
    ids, tl, words = {}, [], np.zeros((ROWS, 40), int)

    def put(t):
        for f, v in enumerate(variants(t)):
            if v.tobytes() in ids:
                return ids[v.tobytes()] | (f & 1) << 11 | (f >> 1) << 12
        ids[t.tobytes()] = len(tl)
        tl.append(t)
        return len(tl) - 1

    inner = inner & use3
    for r, k in np.argwhere(~inner):
        words[r, k] = put(c[r, k])
    free = MAXT - len(tl)
    for sel, n in ((np.arange(ROWS) == LOWROW, None),
                   (np.arange(ROWS) != LOWROW, None)):
        at = np.argwhere(inner & sel[:, None])
        n = max(1, round(free * len(at) / inner.sum()) - 1)
        p = shade[at[:, 0], at[:, 1]] * EYE
        g = p[np.random.RandomState(1).choice(len(p), n, False)]
        for _ in range(40):
            a = ((p[:, None] - g) ** 2).sum(2).argmin(1)
            g = np.array([p[a == j].mean(0) if (a == j).any() else g[j]
                          for j in range(n)])
        for j in range(n):
            m = np.flatnonzero(a == j)
            if len(m):
                b = m[((p[m] - g[j]) ** 2).sum(1).argmin()]
                w = put(c[tuple(at[b])])
                for r, k in at[m]:
                    words[r, k] = w
    assert len(tl) <= MAXT, len(tl)
    words |= np.where(use3, 0x6000, 0x4000)
    return tl, words


def pack(t):
    return bytes((t[:, 0::2] << 4 | t[:, 1::2]).astype(np.uint8).reshape(-1))


def blob(rom, preview=None):
    out, use3, inner, shade, pal = paint(rom)
    tl, words = tiles(out.astype(np.uint8), use3, inner, shade)
    new2 = pal.copy()
    for k, v in SKY.items():
        new2[k] = v
    for j, e in enumerate(SKYV):
        new2[e] = HAZE[0][j]
    b = struct.pack(">HH", len(tl), ROWS)
    b += b"".join(struct.pack(">H", rgb_word(c)) for c in STONE)
    b += b"".join(struct.pack(">H", rgb_word(c)) for c in new2)
    b += bytes(PARENT2.get(i, i) for i in range(16)) + bytes(PARENT3)
    for band in HAZE:
        b += b"".join(struct.pack(">H", rgb_word(c)) for c in band)
    b += words.astype(">u2").tobytes()
    assert len(b) == HEAD
    b += b"".join(pack(t) for t in tl)
    if preview:
        from PIL import Image
        img = np.zeros((H, W, 3))
        for r in range(ROWS):
            for k in range(40):
                w = words[r, k]
                t = variants(tl[w & 0x7FF])[w >> 11 & 3]
                p = np.array(STONE, float) if use3[r, k] else new2
                img[r * 8:r * 8 + 8, k * 8:k * 8 + 8] = p[t]
                if not use3[r, k]:
                    for y in range(8):
                        n = sum(r * 8 + y >= s for s in BANDS) - 1
                        for j, e in enumerate(SKYV):
                            img[r * 8 + y, k * 8:k * 8 + 8][t[y] == e] = \
                                HAZE[n][j]
        both = np.concatenate([np.where((original(rom) > 0)[..., None],
                                        pal[original(rom)], 0), img], 1)
        Image.fromarray((both * 36.4).astype(np.uint8)).save(preview)
    return b


HEAD = 116 + ROWS * 80

if __name__ == "__main__":
    data = blob(Path(sys.argv[1]).read_bytes(),
                sys.argv[2] if len(sys.argv) > 2 else None)
    print("%d tiles, %d bytes" % (struct.unpack_from(">H", data)[0], len(data)))
