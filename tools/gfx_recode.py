#!/usr/bin/env python3
"""#337: the three $DD5C graphics tables re-coded as raw DEFLATE (record
type 2, patches/gfxz/inflate.s via gz_disp in the topdown feature).
Identical records share their bytes. Each table's records are packed from
its data base; the bytes freed at the end of each are 0xFF.

  recode(rom) -> (new rom bytes, [(start, end) freed])
  python3 tools/gfx_recode.py     (sizes; writes build/rop-gfxz-base.gen)
"""
import struct
import sys
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from build_assets import TABLES, read_table  # noqa: E402
from extract_text import dd5c_decompress  # noqa: E402


def deflate(data):
    best = None
    for mem in (9, 8):
        for strat in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
            c = zlib.compressobj(9, zlib.DEFLATED, -15, mem, strat)
            z = c.compress(data) + c.flush()
            if best is None or len(z) < len(best):
                best = z
    return best


def recode(rom):
    out = bytearray(rom)
    freed = []
    for name, (tb, b0, n) in TABLES.items():
        recs = read_table(rom, tb, b0, n)
        old_end = max(b0 + o + used for o, ln, used in recs.values())
        data = bytearray()
        seen = {}
        for i in range(n):
            o, ln, used = recs[i]
            d, _ = dd5c_decompress(rom, b0 + o, max_out=200000)
            assert len(d) == ln
            if d in seen:
                off, typ = seen[d]
            else:
                z = deflate(d)
                if len(z) < used - 4:
                    body, typ = struct.pack('<L', len(d)) + z, 2
                    assert zlib.decompress(z, -15) == d
                else:
                    body, typ = rom[b0 + o:b0 + o + used], 1
                off = len(data)
                data += body
                seen[d] = (off, typ)
            struct.pack_into('>IIH', out, tb + 10 * i, off, ln, typ)
        assert b0 + len(data) <= old_end
        out[b0:b0 + len(data)] = data
        end = (b0 + len(data) + 1) & ~1
        out[b0 + len(data):old_end] = b'\xff' * (old_end - b0 - len(data))
        freed.append((end, old_end & ~1))
        print('table $%X: %d B -> %d B, freed $%X-$%X (%d B)' % (tb, old_end - b0, len(data), end, old_end, old_end - end))
    return bytes(out), freed


if __name__ == '__main__':
    rom = (REPO / 'rop-original.gen').read_bytes()
    new, freed = recode(rom)
    (REPO / 'build' / 'rop-gfxz-base.gen').write_bytes(new)
    print('freed in all', sum(e - s for s, e in freed))
