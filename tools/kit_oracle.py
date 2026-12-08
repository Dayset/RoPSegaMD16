#!/usr/bin/env python3
"""Plane B of a running ROM as an index image in global pixels (the 8 MB atlas
engine is the oracle for the kit composer, #339).

  oracle(rom, route_frames) -> dict(img, gx, gy, ram, vdp): img[y, x] palette index of the
  picture at global px (gx + x, gy + y), x < 320, y < 224 (plane B only)
"""
import sys
import json
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import md_run  # noqa: E402
import md_vram  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def planeb(vdp):
    vram = bytes(vdp['vram'])
    regs = vdp['regs']
    nt = (int(regs[4]) & 7) << 13
    w = (32, 64, 32, 128)[int(regs[16]) & 3]
    h = (32, 64, 32, 128)[(int(regs[16]) >> 4) & 3]
    names = np.frombuffer(vram[nt:nt + 2 * w * h], '>u2').reshape(h, w)
    t = np.frombuffer(vram, np.uint8)
    pix = np.zeros((h * 8, w * 8), np.uint8)
    for r in range(h):
        for c in range(w):
            n = int(names[r, c])
            i = n & 0x7FF
            b = t[i * 32:i * 32 + 32]
            px = np.stack([b >> 4, b & 15], axis=1).reshape(8, 8)
            if n & 0x800:
                px = px[:, ::-1]
            if n & 0x1000:
                px = px[::-1]
            pix[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = px
    return pix, names


def screen_index(vdp):
    """plane B as seen on screen: (224, 320), scroll applied"""
    pix, _ = planeb(vdp)
    regs = vdp['regs']
    hs_base = (int(regs[13]) & 0x3F) << 10
    vram = bytes(vdp['vram'])
    hs = int.from_bytes(vram[hs_base + 2:hs_base + 4], 'big') & 0x3FF
    vs = int(vdp['vsram'][1]) & 0x3FF
    H, W = pix.shape
    ys = (np.arange(224) + vs) % H
    xs = (np.arange(320) - hs) % W
    return pix[np.ix_(ys, xs)], hs, vs


def run(rom, route, frames):
    m = md_run.MD(rom)
    seq = []
    for n, pad in md_run.parse_route(route):
        seq += [pad] * n
    for i in range(frames):
        m.step(seq[i] if i < len(seq) else "")
    return m


def snap(m):
    st = m.em.get_state()
    return md_vram.vdp_from_state(st), m.ram()


def symbols(lst=REPO / 'build/.build-rom/topdown/feature.lst'):
    import re
    out = {}
    for ln in open(lst):
        m = re.match(r'^([0-9A-F]{8}) (\w+)$', ln.strip())
        if m:
            out[m.group(2)] = int(m.group(1), 16)
    return out
