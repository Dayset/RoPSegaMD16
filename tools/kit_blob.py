#!/usr/bin/env python3
"""The art kit as the 68000 reads it (KIT builds, #339), and a model of the
strip composer in patches/topdown/feature.s (kc_strip) to check it against.

Blob (big endian, offsets from its start):
  +0  'GKIT'   +4 long: pixels   +8 long: masks   +12 word: NT (kit ids < NT
  have a mask: keep = $F where the pixel is 0)   +14 word: NC (piece columns)
  +16 word: NR (piece rows)   +32: index, 2 x 600 words: piece (stream, d3) ->
  byte offset of its record, 0 none.
  Record: r0, nr, c0, nc (bytes: its box of tiles), then nr x nc words, row
  by row: kit id + 1, 0 none.
"""
import struct
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_data  # noqa: E402

NS = 600
PROPS = 0x5EDC4


def blob():
    K, pieces = kit_data.data()
    tr = [i for i in range(len(K)) if not (K[i] > 0).all()]
    op = [i for i in range(len(K)) if (K[i] > 0).all()]
    new = {o: n for n, o in enumerate(tr + op)}
    K2 = K[tr + op]
    nc = max(c for e in pieces.values() for r, c, k in e) + 1
    nr = max(r for e in pieces.values() for r, c, k in e) + 1
    idx = [0] * (2 * NS)
    out = bytearray(32 + 4 * NS)
    for (s, d3), ents in sorted(pieces.items()):
        if not ents:
            continue
        r0, c0 = min(r for r, c, k in ents), min(c for r, c, k in ents)
        pr = max(r for r, c, k in ents) - r0 + 1
        ncl = max(c for r, c, k in ents) - c0 + 1
        grid = [0] * (pr * ncl)
        for r, c, k in ents:
            grid[(r - r0) * ncl + c - c0] = new[k] + 1
        idx[2 * s + d3] = len(out)
        out += bytes([r0, pr, c0, ncl]) + struct.pack('>%dH' % len(grid), *grid)
    assert len(out) < 65536
    struct.pack_into('>%dH' % (2 * NS), out, 32, *idx)
    out += b'\0' * (-len(out) % 4)
    pix = (K2[:, 0::2] << 4 | K2[:, 1::2]).astype(np.uint8)
    keep = ((K2[:, 0::2] == 0) * 0xF0 | (K2[:, 1::2] == 0) * 0x0F).astype(np.uint8)
    o_msk = len(out)
    out += keep[:len(tr)].tobytes()
    o_pix = len(out)
    out += pix.tobytes()
    struct.pack_into('>4sLLHHH', out, 0, b'GKIT', o_pix, o_msk, len(tr), nc, nr)
    return bytes(out)


class Model:
    """kc_strip in Python, from the blob and the cell words"""

    def __init__(self, b, rom):
        self.b, self.rom = b, rom
        _, self.pix, self.msk, self.nt, self.nc, self.nr = struct.unpack_from('>4sLLHHH', b, 0)

    def props(self, s):
        return struct.unpack_from('>H', self.rom, PROPS + 2 * s)[0]

    def layers(self, t):
        s = t & 0x1FF
        pr = self.props(s)
        h = (t >> 13) & 7
        b12 = (t >> 12) & 1
        out = []
        if h:
            if pr & 0x20:
                a4, ee, d3h = s, h - (pr & 31), b12
            else:
                a4 = 0x22F + (pr & 31)
                p2 = self.props(a4)
                ee, d3h = h - (p2 & 31), ((p2 >> 5) & 1) & b12
            for d6 in range(h):
                out.append((0x230, 0, d6) if d6 < ee else (a4, d3h, d6))
        out.append((s, b12, h))
        return out

    def strip(self, cell, R0, C0, nh, nw):
        b = self.b
        buf = np.zeros((nh * nw, 32), np.uint8)
        A = C0 + 7 - self.nc
        ulo, uhi = (A + 1) >> 1, (C0 + nw + 5) >> 1
        vlo, vhi = R0 + 12 - self.nr, R0 + nh + 17
        for wx in range((ulo + vlo + 1) >> 1, ((uhi + vhi) >> 1) + 1):
            for wy in range(max(wx - uhi, vlo - wx), min(wx - ulo, vhi - wx) + 1):
                t = cell(wx, wy)
                if t is None:
                    continue
                u, v = wx - wy, wx + wy
                for s, d3, lev in self.layers(t):
                    o, = struct.unpack_from('>H', b, 32 + 2 * (2 * s + d3))
                    if not o:
                        continue
                    r0, nr, c0, ncl = b[o:o + 4]
                    Rp, Cp = v - 11 - lev, 2 * u - 6
                    for r in range(r0, r0 + nr):
                        for c in range(c0, c0 + ncl):
                            k, = struct.unpack_from('>H', b, o + 4 + 2 * ((r - r0) * ncl + c - c0))
                            tr, tc = Rp + r - R0, Cp + c - C0
                            if not k or not (0 <= tr < nh and 0 <= tc < nw):
                                continue
                            k -= 1
                            d = tr * nw + tc
                            p = np.frombuffer(b, np.uint8, 32, self.pix + 32 * k)
                            if k < self.nt:
                                m = np.frombuffer(b, np.uint8, 32, self.msk + 32 * k)
                                buf[d] = buf[d] & m | p
                            else:
                                buf[d] = p
        return buf


if __name__ == '__main__':
    b = blob()
    print('kit blob', len(b), 'B')
    (kit_data.REPO / 'build' / 'kit_blob.bin').write_bytes(b)


# ---------------------------------------------------------------------------
# KIT1M (1 MB builds): near-identical tiles merged (same opaque pixels, at
# most TWIN pixels different, the more used one kept), tiles of up to 4
# colours as 2 bit planes + palette (18 B: c0 c1, c2 c3 nibbles, plane 0
# rows, plane 1 rows; c0 = 0 when the tile has see-through pixels), the
# rest 4 bpp (32 B, the mask made from the pixels). Everything is placed by
# the caller, piece by piece, wherever there is room:
#   header (KITA): 'GKI1', +4 NC.w NR.w, +8 N2.w (2-plane tiles first),
#   +10 NSEG.w, +12 NSEG x (first id.w, pad.w, address.l), +60: index,
#   2 x 600 longs: piece -> record address (0 none)
TWIN = 8


def kit1m():
    K, pieces = kit_data.data()
    n = len(K)
    op = K > 0
    uses = np.zeros(n, int)
    for e in pieces.values():
        for r, c, k in e:
            uses[k] += 1
    rep = np.arange(n)
    groups = {}
    for i in np.argsort(-uses, kind='stable'):
        cand = groups.setdefault(op[i].tobytes(), [])
        if cand:
            diff = (K[cand] != K[i]).sum(1)
            j = int(np.argmin(diff))
            if diff[j] <= TWIN:
                rep[i] = cand[j]
                continue
        cand.append(i)
    keep = sorted(set(rep.tolist()))
    ncol = {i: len(set(K[i].tolist())) for i in keep}
    two = [i for i in keep if ncol[i] <= 4]
    four = [i for i in keep if ncol[i] > 4]
    new = {o: k for k, o in enumerate(two + four)}
    tiles = []
    for i in two:
        t = K[i].reshape(8, 8)
        cols = sorted(set(t.ravel().tolist()))
        if 0 not in cols:
            cols = cols
        cols = ([0] if 0 in cols else []) + [c for c in cols if c != 0]
        cols += [cols[-1]] * (4 - len(cols))
        idx = np.vectorize(cols.index)(t)
        p0 = bytes(int(''.join(str(b & 1) for b in row), 2) for row in idx)
        p1 = bytes(int(''.join(str(b >> 1) for b in row), 2) for row in idx)
        tiles.append(bytes([cols[0] << 4 | cols[1], cols[2] << 4 | cols[3]]) + p0 + p1)
    for i in four:
        tiles.append((K[i][0::2] << 4 | K[i][1::2]).astype(np.uint8).tobytes())
    recs = {}
    nc = nr = 0
    for (s, d3), ents in sorted(pieces.items()):
        if not ents:
            continue
        r0, c0 = min(r for r, c, k in ents), min(c for r, c, k in ents)
        pr = max(r for r, c, k in ents) - r0 + 1
        ncl = max(c for r, c, k in ents) - c0 + 1
        nc, nr = max(nc, c0 + ncl), max(nr, r0 + pr)
        grid = [0] * (pr * ncl)
        for r, c, k in ents:
            grid[(r - r0) * ncl + c - c0] = new[int(rep[k])] + 1
        recs[(s, d3)] = bytes([r0, pr, c0, ncl]) + struct.pack('>%dH' % len(grid), *grid)
    return tiles, len(two), recs, nc, nr


def place1m(rom, regions, code=26624):
    """Put the KIT1M kit into the free regions [(start, end)]: -> (rom,
    remaining regions, header address). `code` bytes at the start of the
    largest region stay free for the code (the caller's allocator)."""
    tiles, n2, recs, nc, nr = kit1m()
    rom = bytearray(rom)
    regs = sorted([list(r) for r in regions], key=lambda r: r[1] - r[0])
    big = regs.pop()
    code = (big[0], big[0] + code)
    regs.append([code[1], big[1]])
    regs.sort(key=lambda r: r[1] - r[0])

    def take(size, align=2):
        for r in regs:
            a = (r[0] + align - 1) & -align
            if a + size <= r[1]:
                r[0] = a + size
                return a
        raise RuntimeError('KIT1M: no room for %d B' % size)
    hdr = take(60 + 8 * NS)
    idx = [0] * (2 * NS)
    for key, b in sorted(recs.items(), key=lambda kv: -len(kv[1])):
        a = take(len(b))
        rom[a:a + len(b)] = b
        idx[2 * key[0] + key[1]] = a
    segs = []
    k = 0
    while k < len(tiles):                   # tiles in runs, a run per room
        size = 18 if k < n2 else 32
        lim = n2 if k < n2 else len(tiles)
        best = max(regs, key=lambda r: r[1] - r[0])
        a = (best[0] + 1) & -2
        m = min(lim - k, (best[1] - a) // size)
        if m <= 0:
            raise RuntimeError('KIT1M: no room for the tiles')
        rom[a:a + m * size] = b''.join(tiles[k:k + m])
        best[0] = a + m * size
        segs.append((k, a))
        k += m
    assert len(segs) <= 6, segs
    h = bytearray(b'GKI1' + struct.pack('>HHHH', nc, nr, n2, len(segs)))
    for first, a in segs:
        h += struct.pack('>HHL', first, 0, a)
    h += b'\0' * (60 - len(h))
    h += struct.pack('>%dL' % (2 * NS), *idx)
    rom[hdr:hdr + len(h)] = h
    left = [(code[0], code[1])] + [(r[0] + (r[0] & 1), r[1]) for r in regs if r[1] - r[0] > 16]
    used = sum(len(b) for b in recs.values()) + sum(len(t) for t in tiles) + len(h)
    print('KIT1M: %d tiles (%d 2-plane), %d pieces, %d B placed in %d tile runs, header $%X'
          % (len(tiles), n2, len(recs), used, len(segs), hdr))
    return bytes(rom), left, hdr
