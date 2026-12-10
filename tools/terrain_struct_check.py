#!/usr/bin/env python3
"""terrain_struct_check.py — verify the structured terrain source (#307 phase 1).

The terrain streams in disasm/src/rop.s are emitted by tools/gen_src.py as
labelled dc.b records (`; terrain $addr` markers). This check is independent
of the generator and of the assembler: it parses those lines back and proves

  1. the marker addresses tile $603E4-$9611F exactly (no gaps, no overlaps),
  2. the dc.b bytes reproduce the ROM bytes at those addresses exactly,
  3. the record structure matches the $E358 reader semantics: walking each
     stream from its offset-table entry (skip-walk: opcode byte + hi(opcode)
     payload bytes) visits exactly the emitted record boundaries and ends on
     the emitted $00 terminator, at exactly the next stream's start.

Read only; writes nothing. Exit 0 on PASS.
Usage: python3 tools/terrain_struct_check.py [disasm/src/rop.s]
"""
import re
import struct
import sys
from pathlib import Path

ROM = Path('rop-original.gen')
BASE = 0x603E4
FAMILIES = [(0x5F524, 176, 0x603E4, 0x68352), (0x5F7E4, 768, 0x68352, 0x96120)]
LINE = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*terrain\s+\$([0-9A-Fa-f]+)\b')


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else 'disasm/src/rop.s')
    rom = ROM.read_bytes()
    # Parse the emitted records: (addr, bytes) in file order.
    emitted = []
    for line in src.read_text(errors='replace').splitlines():
        m = LINE.match(line)
        if m:
            vals = [int(t[1:], 16) for t in re.findall(r'\$[0-9A-Fa-f]+', m.group(1))]
            emitted.append((int(m.group(2), 16), vals))
    if not emitted:
        sys.exit('FAIL: no terrain lines found')
    # 1+2: tiling and byte identity against the ROM.
    pos = BASE
    for addr, vals in emitted:
        assert addr == pos, f'gap/overlap: line at ${addr:06X}, expected ${pos:06X}'
        assert bytes(vals) == rom[addr:addr + len(vals)], f'bytes differ at ${addr:06X}'
        pos += len(vals)
    assert pos == 0x96120, f'terrain ends at ${pos:06X}, expected $096120'
    by_addr = dict(emitted)
    # 3: skip-walk each stream per the offset tables; emitted record
    # boundaries must match the walker's record boundaries exactly.
    nstreams = nrecords = 0
    for table, count, fam_start, fam_end in FAMILIES:
        offs = [struct.unpack('>I', rom[table + 4 * k: table + 4 * k + 4])[0] for k in range(count)]
        for k, o in enumerate(offs):
            start = BASE + o
            end = BASE + offs[k + 1] if k + 1 < count else fam_end
            i = start
            while True:
                assert i in by_addr, f'stream at ${start:06X}: no emitted record at ${i:06X}'
                rec = by_addr[i]
                b = rom[i]
                if b == 0:
                    assert rec == [0], f'stream at ${start:06X}: terminator line is not a lone $00'
                    i += 1
                    break
                assert rec[0] == b and len(rec) == 1 + (b >> 4), \
                    f'stream at ${start:06X}: record at ${i:06X} is {len(rec)} bytes, walker wants {1 + (b >> 4)}'
                assert bytes(rec) == rom[i:i + len(rec)], f'record bytes differ at ${i:06X}'
                i += len(rec)
                nrecords += 1
            assert i == end, f'stream at ${start:06X}: walk ended ${i:06X}, next stream at ${end:06X}'
            nstreams += 1
    print(f'PASS terrain struct: {nstreams} streams, {nrecords} records, '
          f'{pos - BASE} bytes tile $0603E4-$09611F and match the ROM and the $E358 skip-walk')
    return 0


if __name__ == '__main__':
    sys.exit(main())
