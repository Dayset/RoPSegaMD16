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
import decode_map  # noqa: E402
import kit_blob  # noqa: E402
import stream_trim  # noqa: E402
from gfx_recode import recode  # noqa: E402



def frame(base):
    """ORIGV: the game's frame, rec 9 (28 x 40, tileset rec 6 at VRAM tile
    436, palette 1), as window words with the priority bit (over the
    figures; not under the game's own scroll and gauge sprites, which sit
    under its words there), and for each screen row the first and last
    column of the hole (a rec 6 tile with a transparent pixel)."""
    words = decode_map.map_words(base, 9)
    tiles = decode_map.record_bytes(base, 6)

    def clear(t):
        b = tiles[t * 32:t * 32 + 32]
        return any((x >> 4) == 0 or (x & 15) == 0 for x in b)
    see = [[clear(words[r * 40 + c] & 0x7FF) for c in range(40)] for r in range(28)]
    def low(r, c):                      # under the game's own sprites
        return (r >= 18 and c >= 29) or (r >= 22 and c >= 23) or r >= 23
    ofr = b''.join(((w + 0x2000 + 436) | (0 if low(i // 40, i % 40) else 0x8000))
                   .to_bytes(2, 'big') for i, w in enumerate(words))
    mtab = bytearray()                  # per screen row: the hole's span
    for r in range(28):
        cs = [c for c in range(40) if see[r][c]]
        mtab += bytes([min(cs), max(cs)] if cs else [127, 0x81])
    return ofr, bytes(mtab)


def transform(base):
    ofr, mtab = frame(base)
    (REPO / 'build' / 'ofr.bin').write_bytes(ofr)
    (REPO / 'build' / 'ofrm.bin').write_bytes(mtab)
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
