#!/usr/bin/env python3
"""KIT 1 MB builds (#339): the world's terrain streams leave the ROM (the
kit draws the world). The other streams are packed from $603E4 again and
the $5F524 offset table rewritten; a removed stream's offset is 0 and
ti_e358 skips it (STRIM, a bit per stream in strim_bits). Stream 495 (a
combat arena's floor) stays.

  trim(rom) -> (new rom, [(start, end) freed], removed ids)
"""
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'tools'))
from e358 import TABLE_STREAM, STREAM_BASE, N_STREAMS  # noqa: E402

KEEP = {495}
END = 0x96120


def world_streams():
    import kit_data
    _, pieces = kit_data.data()
    return {s for s, d in pieces} - KEEP


def trim(rom):
    offs = list(struct.unpack_from('>%dI' % N_STREAMS, rom, TABLE_STREAM))
    order = sorted(range(N_STREAMS), key=lambda i: offs[i])
    ends = {}
    for k, i in enumerate(order):
        nxt = offs[order[k + 1]] if k + 1 < len(order) else END - STREAM_BASE
        ends[i] = nxt
    gone = world_streams()
    out = bytearray(rom)
    data = bytearray()
    new = [0] * N_STREAMS
    for i in order:
        if i in gone:
            continue
        new[i] = len(data)
        data += rom[STREAM_BASE + offs[i]:STREAM_BASE + ends[i]]
    out[STREAM_BASE:STREAM_BASE + len(data)] = data
    end = STREAM_BASE + len(data)
    end += end & 1
    out[STREAM_BASE + len(data):END] = b'\xff' * (END - STREAM_BASE - len(data))
    struct.pack_into('>%dI' % N_STREAMS, out, TABLE_STREAM, *new)
    return bytes(out), [(end, END)], gone


def bits(gone):
    b = bytearray(N_STREAMS // 8 + 2)
    for i in gone:
        b[i >> 3] |= 0x80 >> (i & 7)
    return bytes(b)


if __name__ == '__main__':
    rom = (REPO / 'rop-original.gen').read_bytes()
    new, freed, gone = trim(rom)
    print('removed', len(gone), 'streams; freed', [(hex(a), hex(b), b - a) for a, b in freed])
