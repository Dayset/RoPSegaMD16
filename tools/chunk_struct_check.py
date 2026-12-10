#!/usr/bin/env python3
"""chunk_struct_check.py — verify the structured map-chunk source (#307 phase 3).

The 252 chunk tilemap streams in disasm/src/rop.s are emitted by
tools/gen_src.py as labelled dc.b tokens (`; chunk $addr` markers). This
check is independent of the generator and of the assembler: it parses
those lines back and proves

  1. the marker addresses tile exactly the 252 stream spans of the
     $43850 record table (data base $44228, end $5EDC4) — no gaps, no
     overlaps;
  2. the dc.b bytes reproduce the ROM bytes at those addresses exactly;
  3. the token structure matches the $DD5C reader semantics: walking
     each stream from its record (u32 LE length, then mask bytes
     LSB-first, bit=1 literal / bit=0 2-byte back-reference) visits
     exactly the emitted line boundaries — one line per mask byte, one
     line per literal, one line per match — and ends at the next
     record's start;
  4. each stream decodes (tools/extract_text.py dd5c_decompress) to
     exactly its table-declared decompressed length (99 x 2048 B
     32x32 chunks, 153 x 242 B 11x11 chunks).

Read only; writes nothing. Exit 0 on PASS.
Usage: python3 tools/chunk_struct_check.py [disasm/src/rop.s]
"""
import re
import struct
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
if str(_here) not in sys.path:
    sys.path.insert(0, str(_here))
# extract_text binds ROM/OUT from argv at import; shield it (as dd5c.py does).
_argv = sys.argv
sys.argv = ["extract_text.py"]
try:
    from extract_text import dd5c_decompress  # noqa: E402  (canonical decoder)
finally:
    sys.argv = _argv

ROM = Path('rop-original.gen')
TABLE, COUNT, BASE, DEND = 0x043850, 252, 0x044228, 0x05EDC4
LINE = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*chunk\s+\$([0-9A-Fa-f]+)\b')


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else 'disasm/src/rop.s')
    rom = ROM.read_bytes()
    lines = src.read_text(errors='replace').splitlines()
    # Parse the emitted tokens: (addr, bytes) in file order.
    emitted = []
    for line in lines:
        m = LINE.match(line)
        if m:
            vals = [int(t[1:], 16) for t in re.findall(r'\$[0-9A-Fa-f]+', m.group(1))]
            emitted.append((int(m.group(2), 16), vals))
    if not emitted:
        sys.exit('FAIL: no chunk lines found')
    by_addr = dict(emitted)
    assert len(by_addr) == len(emitted), 'duplicate chunk line addresses'
    # Record spans from the $43850 table.
    recs = []
    for k in range(COUNT):
        off, declen, typ = struct.unpack_from('>IIH', rom, TABLE + 10 * k)
        assert typ == 1, f'record {k}: type {typ}, not $DD5C'
        recs.append((off, declen))
    spans = [(BASE + recs[k][0],
              BASE + recs[k + 1][0] if k + 1 < COUNT else DEND,
              recs[k][1]) for k in range(COUNT)]
    # 1+2: tiling — emitted bytes cover exactly the spans, in order,
    # and match the ROM byte for byte.
    total = 0
    idx = 0
    for s, e, _declen in spans:
        pos = s
        while pos < e:
            assert idx < len(emitted), f'ran out of chunk lines inside span ${s:06X}-${e:06X}'
            addr, vals = emitted[idx]
            idx += 1
            assert addr == pos, f'gap/overlap: line at ${addr:06X}, expected ${pos:06X}'
            assert bytes(vals) == rom[addr:addr + len(vals)], f'bytes differ at ${addr:06X}'
            pos += len(vals)
            total += len(vals)
        assert pos == e, f'span ${s:06X} tiled to ${pos:06X}, expected ${e:06X}'
    assert idx == len(emitted), f'{len(emitted) - idx} chunk lines past the last span'
    assert total == DEND - BASE, 'struct byte total != chunk region total'
    # Labels: one map_chunk_NNN per record, at the record's start.
    labels = {}
    for n, line in enumerate(lines):
        m = re.match(r'^map_chunk_(\d{3}):$', line)
        if m:
            labels[int(m.group(1))] = n
    assert sorted(labels) == list(range(COUNT)), 'map_chunk labels are not 0..251'
    # 3+4: token walk + decode per stream.
    ntokens = 0
    sizes = {}
    for k, (s, e, declen) in enumerate(spans):
        sizes[declen] = sizes.get(declen, 0) + 1
        assert int.from_bytes(rom[s:s + 4], 'little') == declen, \
            f'stream {k}: length prefix != table length'
        assert by_addr[s] == [rom[s + j] for j in range(4)], \
            f'stream {k}: prefix line is not the 4 length bytes'
        i = s + 4
        out = 0
        while out < declen:
            assert i in by_addr, f'stream {k}: no mask line at ${i:06X}'
            mask = by_addr[i]
            assert len(mask) == 1 and mask[0] == rom[i], \
                f'stream {k}: mask line at ${i:06X} is not the mask byte'
            i += 1
            for bit in range(8):
                if out >= declen:
                    break
                if mask[0] & (1 << bit):
                    assert i in by_addr and by_addr[i] == [rom[i]], \
                        f'stream {k}: no literal line at ${i:06X}'
                    i += 1
                    out += 1
                    ntokens += 1
                else:
                    b1, b2 = rom[i], rom[i + 1]
                    n = (b2 & 0x0F) + 3
                    assert i in by_addr and by_addr[i] == [b1, b2], \
                        f'stream {k}: no match line at ${i:06X}'
                    i += 2
                    out += n
                    ntokens += 1
        assert i == e, f'stream {k}: walk ended ${i:06X}, span ends ${e:06X}'
        res = dd5c_decompress(rom, s)
        assert res is not None, f'stream {k}: decoder rejected it'
        dec, consumed = res
        assert len(dec) == declen and consumed == e - s, \
            f'stream {k}: decoded {len(dec)} (want {declen}), consumed {consumed} (want {e - s})'
    assert sizes == {2048: 99, 242: 153}, f'unexpected chunk size census {sizes}'
    print(f'PASS chunk struct: {COUNT} streams (99 x 2048 B 32x32, 153 x 242 B 11x11), '
          f'{ntokens} tokens, {total} bytes tile ${BASE:06X}-${DEND - 1:06X} and match '
          f'the ROM, the $DD5C token walk, and the declared lengths')
    return 0


if __name__ == '__main__':
    sys.exit(main())
