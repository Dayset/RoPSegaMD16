#!/usr/bin/env python3
"""KIT1M base transform (#339): the 1 MB smooth view. Graphics tables
re-coded as DEFLATE (gfx_recode, #337), the world's terrain streams out
(stream_trim), the kit put in the freed bytes (kit_blob.place1m). Sets
KITA (the kit's header) and GFXZ / STRIM / KIT for the assembler and
writes build/strim.bin (a bit per removed stream for ti_e358).

  ROP_DEFINES=KIT1M=1 python3 tools/build_rom.py FEATURES=topdown --size 1m
"""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
import kit_blob  # noqa: E402
import stream_trim  # noqa: E402
from gfx_recode import recode  # noqa: E402


def transform(base):
    rom, f1 = recode(base)
    rom, f2, gone = stream_trim.trim(rom)
    (REPO / 'build' / 'strim.bin').write_bytes(stream_trim.bits(gone))
    import build_rom
    pad = [(r['start'], r['end']) for r in build_rom.parse_regions(REPO)]
    rom, left, hdr = kit_blob.place1m(rom, f1 + f2 + pad)
    defs = os.environ.get('ROP_DEFINES', '').split()
    defs = [d for d in defs if not d.startswith('KITA=')]
    defs += ['KIT=1', 'GFXZ=1', 'STRIM=1', 'KITA=$%X' % hdr]
    os.environ['ROP_DEFINES'] = ' '.join(dict.fromkeys(defs))
    print('free for the code:', [(hex(a), b - a) for a, b in left])
    return rom, left
