#!/usr/bin/env python3
"""Leader walk frames: Dayset's 8-frame walk sheet -> Mega Drive figure images.

  leader_walk_art.py [SHEET] [OUT]
      SHEET  assets/gfx/leader-walk/source-sheet.png (1308x393, 8 cells)
      OUT    assets/gfx/leader-walk/leader_walk.png (indexed, 8 x 32x32)

Each frame is cut out of its grid cell (background and grid lines off,
drop shadow off), its thin black outline lines are filled with the colour
next to them, it is scaled to the original leader's height (30 px for the
tallest frame, one scale for all eight, columns x1.35 to match the game's
chunky figures), reduced to the leader's colours of palette line 0 (the
majority colour of each block, CIELAB nearest, sheet brightened x1.25),
its legs and boots widened (the user asked for thicker ones), given a
black outline again (and black lines between the sheet's parts), put in a 32x32 cell with its feet on
line 29 and its hips on column 12, like the game's own east-facing images
(stream $180 variant 1), and given the original leader's thick hood,
grey belt and grey boots (oldstyle). The sheet faces south-east on screen, which is
the leader's E facing; ow_atlas.leader_walk() mirrors it for S.

Needs numpy, scipy, Pillow. Not part of the ROM build: the build reads
OUT (tools/ow_atlas.py leader_walk).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

REPO = Path(__file__).resolve().parent.parent
DIR = REPO / "assets" / "gfx" / "leader-walk"
# palette line 0 by day (R, G, B, 0-7 each), read from CRAM in play
PAL3 = [(0, 0, 0), (0, 0, 5), (0, 3, 6), (0, 4, 0), (0, 5, 7), (1, 6, 1),
        (2, 0, 0), (2, 2, 2), (2, 7, 2), (3, 3, 3), (4, 1, 0), (5, 5, 5),
        (7, 2, 2), (0, 0, 0), (7, 7, 2), (7, 7, 7)]
USE = [3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]    # the leader's colours
CELLS = [(9, 167), (171, 329), (332, 490), (494, 652), (655, 813),
         (817, 975), (978, 1136), (1140, 1298)]
H, XS, GAIN, FLAT = 30, 1.35, 1.25, 11
PART = 0.01               # a part: 1 % of the figure or more
LEGS = (0.56, 0.84)      # legs from 56 % of the height widened 1 px a side,
                         # boots (from 84 %) 1 px more


def tolab(rgb):
    c = np.clip(rgb / 255.0, 0, 1)
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722],
                  [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])], -1)


PALRGB = np.array(PAL3, float) * 36
PL = tolab(PALRGB[USE])


def quant(px):
    d = (((tolab(px)[..., None, :] - PL) ** 2) * np.array([1.0, 1.3, 1.3])).sum(-1)
    return np.array(USE)[d.argmin(-1)]


def frames(sheet):
    a = np.array(Image.open(sheet).convert("RGB")).astype(float)
    ai = a.astype(int)
    grid = np.abs(ai - np.array([55, 60, 75])).sum(2) < 45
    fg = (np.abs(ai - np.array([25, 29, 38])).sum(2) > 40) & ~grid
    fg = ndimage.binary_opening(fg, np.ones((3, 3)))
    masks = []
    for x0, x1 in CELLS:
        m = fg[0:332, x0:x1 + 1]
        lab, n = ndimage.label(m)
        sizes = ndimage.sum(m, lab, range(1, n + 1))
        keep = np.isin(lab, [k + 1 for k in range(n) if sizes[k] > 0.02 * sizes.max()])
        masks.append(ndimage.binary_fill_holes(keep))
    s = H / max(np.ptp(np.nonzero(m)[0]) + 1 for m in masks)
    out = []
    for (x0, x1), m in zip(CELLS, masks):
        ys, xs = np.nonzero(m)
        sub = a[ys.min():ys.max() + 1, x0 + xs.min():x0 + xs.max() + 1].copy()
        mm = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        lum = sub @ np.array([0.30, 0.59, 0.11])
        dark = (lum < 40) & mm
        thin = dark & ~ndimage.binary_opening(dark, np.ones((FLAT, FLAT)))
        _, (iy, ix) = ndimage.distance_transform_edt(~(mm & ~dark), return_indices=True)
        sub[thin] = sub[iy[thin], ix[thin]]
        qs = quant(np.clip(sub * GAIN, 0, 255))
        qs[~mm] = 0
        pl, n = ndimage.label(mm & ~dark)         # parts the sheet's black
        big = ndimage.sum(mm, pl, range(1, n + 1)) > PART * mm.sum()   # lines
        pl[~np.isin(pl, 1 + np.nonzero(big)[0])] = 0                   # part
        h, w = qs.shape
        th, tw = round(h * s), round(w * s * XS)
        q = np.zeros((th, tw), np.uint8)
        L = np.zeros((th, tw), int)
        for ty in range(th):
            for tx in range(tw):
                y0, x0b = int(ty * h / th), int(tx * w / tw)
                sl = (slice(y0, max(y0 + 1, int((ty + 1) * h / th))),
                      slice(x0b, max(x0b + 1, int((tx + 1) * w / tw))))
                blk = qs[sl].ravel()
                cnt = np.bincount(blk, minlength=16)
                if cnt[0] >= 0.5 * blk.size:
                    continue
                cnt[0] = 0
                q[ty, tx] = cnt.argmax()
                lb = pl[sl].ravel()
                if lb.any():
                    L[ty, tx] = np.bincount(lb[lb > 0]).argmax()
        q = np.pad(q, ((0, 0), (2, 2)))           # legs and boots wider
        L = np.pad(L, ((0, 0), (2, 2)))
        for leg in LEGS:                          # each side (skin not)
            src = (q > 0) & (q != 12)
            src[:int(th * leg)] = False
            grow = ndimage.binary_dilation(src, np.ones((1, 3), bool)) & (q == 0)
            ys, xs = np.nonzero(grow)
            left = np.where(src[ys, xs - 1], q[ys, xs - 1], 0)
            right = np.where(src[ys, np.minimum(xs + 1, q.shape[1] - 1)],
                             q[ys, np.minimum(xs + 1, q.shape[1] - 1)], 0)
            q[ys, xs] = np.where(left > 0, left, right)
            L[ys, xs] = np.where(left > 0, L[ys, xs - 1],
                                 L[ys, np.minimum(xs + 1, q.shape[1] - 1)])
        keep = q.any(0)
        q, L = q[:, keep], L[:, keep]
        op = q > 0
        edge = op & ~ndimage.binary_erosion(op, np.ones((3, 3)))
        q[edge & (q != 12)] = 13
        cut = np.zeros_like(op)                   # a black line between the
        cut[:, :-1] |= (L[:, :-1] != L[:, 1:]) & (L[:, 1:] > 0) & (L[:, :-1] > 0)
        cut[:-1] |= (L[:-1] != L[1:]) & (L[1:] > 0) & (L[:-1] > 0)
        q[cut & op & (q != 12)] = 13              # parts (legs, arms, hood)
        face(q)
        out.append(oldstyle(place(q)))
    return out


def face(q):
    """The face (the skin under the hood) gets eyes and a mouth again,
    like the game's own sprites: black eyes on its 2nd row (2 apart, on the
    side he faces), a dark red mouth 2 rows below. At 30 px the sheet's
    eyes are smaller than a pixel and the colour vote drops them."""
    skin = q == 12
    skin[int(q.shape[0] * 0.4):] = False
    lab, n = ndimage.label(skin)
    if not n:
        return
    k = 1 + int(np.argmax(ndimage.sum(skin, lab, range(1, n + 1))))
    ys, xs = np.nonzero(lab == k)
    y0, x1 = ys.min(), xs.max()
    for y, x, c in ((y0 + 1, x1 - 1, 13), (y0 + 1, x1 - 3, 13), (y0 + 3, x1 - 2, 6)):
        if y < q.shape[0] and x >= 0 and q[y, x] == 12:
            q[y, x] = c


def oldstyle(o):
    """The original leader's look (the user asked for it): hood 1 px
    thicker, the back leg dark grey and the front one light, grey boots
    under a black line, a grey belt between two black lines."""
    o = o.copy()
    rows = np.arange(32)[:, None]
    tt = int(np.argmax((o == 10).sum(1) >= 4))          # torso top
    by = [y for y in range(32) if (o[y] == 15).any()][0]   # belt
    feet = max(y for y in range(32) if o[y].any())
    hood = np.isin(o, (3, 5, 7, 8, 9, 11)) & (rows < tt)
    o[ndimage.binary_dilation(hood, np.ones((3, 3))) & np.isin(o, (0, 13)) &
      (rows < tt) & ~ndimage.binary_dilation(o == 12, np.ones((3, 3)))] = 3
    lo = (rows > by + 1) & (o > 0) & (o != 13) & (o != 12)
    dark = lo & np.isin(o, (3, 5, 6, 7, 9, 10))
    o[lo] = 11
    o[dark] = 7
    for x in set(np.nonzero(lo)[1]):
        b = np.nonzero(lo[:, x])[0].max()
        if b >= feet - 3:
            o[b - 1:b + 1, x][o[b - 1:b + 1, x] == 7] = 9
            if b - 2 > by + 1 and lo[b - 2, x]:
                o[b - 2, x] = 13
    for y, c in ((by - 1, 13), (by, 9), (by + 1, 13)):
        r = o[y]
        r[(r > 0) & ~np.isin(r, (12, 13, 15))] = c
    op = o > 0
    o[op & ~ndimage.binary_erosion(op, np.ones((3, 3))) & (o != 12)] = 13
    return o


def place(f, cx=12, base=29):
    h, w = f.shape
    xs = np.nonzero(f[h * 2 // 3:].any(0))[0]
    x0 = int(round(cx - (xs.min() + xs.max()) / 2))
    o = np.zeros((32, 32), np.uint8)
    o[base + 1 - h:base + 1, x0:x0 + w] = f
    return o


def main():
    sheet = Path(sys.argv[1]) if len(sys.argv) > 1 else DIR / "source-sheet.png"
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else DIR / "leader_walk.png"
    im = Image.fromarray(np.concatenate(frames(sheet), 1), "P")
    im.putpalette([v for c in PALRGB.astype(int) for v in c])
    im.save(dst)
    print("wrote", dst)


if __name__ == "__main__":
    main()
