#!/usr/bin/env python3
"""Fast terrain streams for the original (tiled) view.

$E358 (map_terrain_tile_lookup) draws a terrain stream into the tiled
$FF1EC0 decode buffer one line at a time, looking up a mask for every
byte (46 cycles a byte). The smooth view's fast form (ISOFAST,
tools/iso_fast_streams.py) already holds every stream's bytes split
into runs (h masked, m opaque, t masked bytes), but for a linear
buffer. This block adds what the tiled buffer needs on top of that
data: per stream and path a run list that names each run's line and
column, a column table, and run stubs that step over the 8x8 tile
boundaries. Opaque bytes then cost 12 cycles (move.b (a0)+,(a5)+).

Exact only where $E358's own tables are regular, so the 68k side
(feature.s tf_e358) takes this form only when, for the call's x and
line, every original record starts in columns 0-143, every run starts
in columns 0-143 and the last line drawn is <= 183; otherwise it runs
the original. It also leaves the same words below the stack as the
original (its saved registers and the last handler address it pushed).

Block layout (at TFAST, $1A0000 of the 2/8 MB ROM):
  +0      'TFST'
  +XL     144 x (dest.l = $FF1EC0 + tile offset of column B,
                 stub.w = (B & 3) * 64 - $4800, 0.w)
  +LENS   144 bytes: data bytes of run pattern P (skipped lines)
  +STUBS  144 x 4 stubs of 64 bytes, P * 256 + alignment * 64
          (h masked bytes, then jmp into a tail; a3 = STUBS + $4800)
  +TAILS  3 x 4 tails: 15 opaque bytes, t masked bytes, jmp (a6)
  +EMPTY  944 bytes: 1 where the stream draws nothing (most calls: the
          original view asks for stream 495, which is empty, for about
          94% of its cells)
  +HDR    1888 x 32 bytes, entry = stream * 2 + (d3 != 0):
          x lo.w, x hi.w (valid x & $FFFE, inclusive), line hi.w,
          8 * base.w, runs.l, data.l (into ISOFAST), records.w (the
          original's), kh.b, kl.b (last record's dispatch index:
          kh | ((x + kl) & 6)), 0 x 8
  +RUNS   per entry: words; low byte >= $80: a new line, $80 + 2 *
          line ($FF ends), else 8 * column (from base), high byte P
          (as ISOFAST: P = (h * 3 + t) * 16 + m)

  tile_fast_streams.py verify [--rom R]
"""
import argparse, os, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e358 import (BUF_BASE, E358, N_STREAMS, STREAM_BASE, TABLE_MASK,
                  TABLE_Y, TABLE_DISPATCH, s16)
import iso_fast_streams as iso

TFAST = 0x1A0000
ISOFAST = 0x100000
XL, LENS, STUBS, TAILS, EMPTY, HDR, RUNS = (0x10, 0x490, 0x600, 0x9600, 0x9A00,
                                           0x9E00, 0x18A00)
STUB_BIAS = 0x4800
NCOL, NLINE = 144, 184
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def coloff(b):
    return (b >> 2) * 32 + (b & 3)


def orig_records(e, s):
    """The original stream's dispatch bytes, in order."""
    rom, a = e.rom, STREAM_BASE + e.stream_offs[s]
    out = []
    while rom[a]:
        out.append(rom[a])
        a += 1 + (rom[a] >> 4)
    return out


def entry(e, s, path):
    """(header fields, run words) of one stream and path."""
    recs, _ = iso.records(iso.footprint(e, s, path))
    orec = orig_records(e, s)
    lo2, hi2 = -0x8000, 0x7FFF          # valid x / 2
    for b in orec:                      # original record start columns
        lo = b & 15
        if path == 0:
            lo2, hi2 = max(lo2, 32 - lo), min(hi2, 175 - lo)
        else:
            lo2, hi2 = max(lo2, 19 + lo), min(hi2, 162 + lo)
    words = []
    if recs:
        base = min(c for l, c, h, m, t in recs)
        cmax = max(c for l, c, h, m, t in recs) - base
        lo2, hi2 = max(lo2, -base), min(hi2, NCOL - 1 - base - cmax)
        maxl = max(l for l, c, h, m, t in recs)
        cur = None
        for l, c, h, m, t in recs:
            if l != cur:
                assert 0 <= l < 0x3F
                words.append(0x80 + 2 * l)
                cur = l
            P = (h * 3 + t) * 16 + m
            assert 8 * (c - base) < 0x80 and P < 144
            words.append(P << 8 | 8 * (c - base))
    else:
        base, maxl = 0, 0
    words.append(0xFF)
    lo2, hi2 = max(lo2, -0x4000), min(hi2, 0x3FFF)
    if lo2 > hi2:                       # never fast: x lo > x hi
        lo2, hi2 = 1, 0
    last = orec[-1] if orec else 0
    if path == 0:
        kh, kl = last & 0xF0, (2 * (last & 15) - 0x40) & 6
    else:
        kh, kl = (last & 0xF0) | 1, (-2 * (last & 15) - 0x26) & 6
    hdr = dict(xlo=2 * lo2, xhi=2 * hi2, d1hi=NLINE - 1 - maxl,
               base8=8 * base, nrec=len(orec), kh=kh, kl=kl)
    return hdr, words


def assemble(src):
    vasm = os.path.join(REPO, "tools", "vasm", "vasmm68k_mot")
    with tempfile.TemporaryDirectory() as d:
        s, o = os.path.join(d, "t.s"), os.path.join(d, "t.bin")
        open(s, "w").write(src)
        subprocess.run([vasm, "-Fbin", "-m68000", "-no-opt", "-quiet",
                        "-o", o, s], check=True, stdout=subprocess.DEVNULL)
        return open(o, "rb").read()


MASKED = ["move.b (a0)+,d2", "move.b (a2,d2.w),d1", "and.b d1,(a5)",
          "or.b d2,(a5)+"]
CROSS = "lea 28(a5),a5"


def tail_lines(t, e):
    """Tail t for runs whose masked tail starts at column alignment e:
    15 opaque bytes, t masked bytes; returns (lines, entry labels)."""
    out = []
    for j in range(-15, 0):
        out.append("tt%d%d_%d:" % (t, e, -j))
        out.append("move.b (a0)+,(a5)+")
        if (e + j) & 3 == 3 and (j < -1 or t):
            out.append(CROSS)
    out.append("tt%d%d_0:" % (t, e))
    for i in range(t):
        out += MASKED
        if (e + i) & 3 == 3 and i < t - 1:
            out.append(CROSS)
    out.append("jmp (a6)")
    return out


def code():
    src = [" org %d" % (TFAST + STUBS)]
    for P in range(144):
        ht, m = divmod(P, 16)
        h, t = divmod(ht, 3)
        for al in range(4):
            src.append(" org %d" % (TFAST + STUBS + P * 256 + al * 64))
            for i in range(h):
                src += [" " + x for x in MASKED]
                if (al + i) & 3 == 3 and (i < h - 1 or m or t):
                    src.append(" " + CROSS)
            if m or t:
                src.append(" jmp tt%d%d_%d" % (t, (al + h + m) & 3, m))
            else:
                src.append(" jmp (a6)")
    src.append(" org %d" % (TFAST + TAILS))
    for t in range(3):
        for e in range(4):
            src += [(x if x.endswith(":") else " " + x)
                    for x in tail_lines(t, e)]
    blob = assemble("\n".join(src) + "\n")
    assert len(blob) <= HDR - STUBS, hex(len(blob))
    return blob


def build(rom):
    e = E358(rom)
    isob = iso.build(rom)
    out = bytearray(RUNS)
    out[0:4] = b"TFST"
    for b in range(NCOL):
        struct.pack_into(">IhH", out, XL + 8 * b, BUF_BASE + coloff(b),
                         (b & 3) * 64 - STUB_BIAS, 0)
    for P in range(144):
        ht, m = divmod(P, 16)
        h, t = divmod(ht, 3)
        out[LENS + P] = h + m + t
    c = code()
    out[STUBS:STUBS + len(c)] = c
    for st in range(N_STREAMS):
        out[EMPTY + st] = 0 if orig_records(e, st) else 1
    runs = bytearray()
    for s in range(N_STREAMS):
        for path in (0, 1):
            i = s * 2 + path
            hdr, words = entry(e, s, path)
            dat = struct.unpack_from(">I", isob, 12 + 8 * i)[0]
            struct.pack_into(">hhhhIIHBB", out, HDR + 32 * i, hdr["xlo"],
                             hdr["xhi"], hdr["d1hi"], hdr["base8"],
                             TFAST + RUNS + len(runs), ISOFAST + dat,
                             hdr["nrec"], hdr["kh"], hdr["kl"])
            runs += b"".join(struct.pack(">H", w) for w in words)
    return bytes(out + runs)


# -- Python model of tf_e358 (feature.s), for verification --
def model_call(blob, isob, rom, stream, x, d1, d3, ram, stack=None):
    """Returns False where tf_e358 would run the original instead."""
    rd = lambda f, o: struct.unpack_from(f, blob, o)
    if not 0 <= stream < N_STREAMS:
        return False
    if blob[EMPTY + stream]:
        return True
    d1 = s16(d1)
    if d1 < -21:
        return True
    i = stream * 2 + (1 if d3 & 0xFFFF else 0)
    xlo, xhi, d1hi, base8, rp, dp, nrec, kh, kl = rd(">hhhhIIHBB", HDR + 32 * i)
    x = s16(x & 0xFFFE)
    if not (xlo <= x <= xhi and d1 <= d1hi):
        return False
    rp -= TFAST
    dp -= ISOFAST
    a4 = XL + base8 + 4 * x            # XL + 8 * column
    if d1 < 0:                          # skip lines above the top
        while True:
            w = rd(">H", rp)[0]
            if (w & 0xFF) >= 0x80 + 2 * -d1:
                break
            rp += 2
            while True:
                w = rd(">H", rp)[0]
                if w & 0x80:
                    break
                rp += 2
                dp += blob[LENS + (w >> 8)]
    row = None
    while True:
        w = rd(">H", rp)[0]
        rp += 2
        lo = w & 0xFF
        if lo & 0x80:
            if lo == 0xFF:
                break
            row = s16(struct.unpack_from(">H", rom, TABLE_Y + 2 * d1 + lo - 0x80)[0])
            continue
        P = w >> 8
        dest, sa = struct.unpack_from(">Ih", blob, a4 + lo)
        assert sa == ((a4 + lo - XL) // 8 & 3) * 64 - STUB_BIAS
        al = (a4 + lo - XL) // 8 & 3
        ht, m = divmod(P, 16)
        h, t = divmod(ht, 3)
        a = dest + row
        for k in range(h + m + t):
            v = isob[dp]
            dp += 1
            mask = rom[TABLE_MASK + v] if k < h or k >= h + m else 0
            o = a - 0xFF0000
            ram[o] = (ram[o] & mask) | v
            a += 1
            if (al + k) & 3 == 3:
                a += 28
    if stack is not None and nrec > max(0, -d1):
        idx = kh | ((x + kl) & 6)
        stack[:] = rom[TABLE_DISPATCH + 4 * idx:TABLE_DISPATCH + 4 * idx + 4]
    return True


def last_push(e, stream, x, d1, d3):
    """The handler address the original leaves below its saved
    registers (None: it pushes none)."""
    d1 = s16(d1)
    if d1 < -21:
        return None
    orec = orig_records(e, stream)
    if len(orec) <= max(0, -d1):
        return None
    b = orec[-1]
    x &= 0xFFFE
    if d3 & 0xFFFF:
        idx = (b & 0xF0) | (((-2 * (b & 15) + x - 0x26) & 6) | 1)
    else:
        idx = (b & 0xF0) | ((2 * (b & 15) + x - 0x40) & 6)
    return e.rom[TABLE_DISPATCH + 4 * idx:TABLE_DISPATCH + 4 * idx + 4]


def verify(rom):
    e = E358(rom)
    blob = build(rom)
    isob = iso.build(rom)
    print("block bytes", len(blob))
    n = fast = bad = 0
    for s in range(N_STREAMS):
        for path in (0, 1):
            i = s * 2 + path
            xlo, xhi, d1hi = struct.unpack_from(">hhh", blob, HDR + 32 * i)
            if xlo > xhi:
                continue
            xs = sorted({x for a in range(0, 8, 2)
                         for x in (xlo + a, xhi - a, (xlo + xhi) // 2 // 8 * 8 + a)
                         if xlo <= x <= xhi})
            d1s = sorted(set(list(range(-22, 9)) + [d1hi, d1hi - 1, d1hi + 1]))
            for x in xs:
                for d1 in (d1s if x in (xs[0], xs[-1]) else range(0, 8)):
                    for x2 in (x, x + 1):
                        r1, r2 = bytearray(65536), bytearray(65536)
                        st = bytearray(4)
                        if not model_call(blob, isob, rom, s, x2, d1 & 0xFFFF,
                                          path, r2, st):
                            continue
                        e.call(s, x2, d1 & 0xFFFF, path, r1)
                        lp = last_push(e, s, x2, d1, path)
                        n += 1
                        fast += 1
                        if r1 != r2 or (lp is not None and bytes(st) != lp):
                            bad += 1
                            if bad < 10:
                                print("mismatch", s, path, hex(x2), d1)
    print("calls", n, "mismatches", bad)
    return bad == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "verify"])
    ap.add_argument("--rom", default=os.path.join(REPO, "build", "rop-rebuilt.gen"))
    ap.add_argument("--out", default="build/tile_fast.bin")
    a = ap.parse_args()
    rom = open(a.rom, "rb").read()
    if a.cmd == "build":
        blob = build(rom)
        open(a.out, "wb").write(blob)
        print("wrote %s: %d bytes" % (a.out, len(blob)))
    else:
        sys.exit(0 if verify(rom) else 1)


if __name__ == "__main__":
    main()
