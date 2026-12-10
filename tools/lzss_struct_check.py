#!/usr/bin/env python3
"""lzss_struct_check.py — verify the structured LZSS source (#307 phase 2).

The LZSS graphics streams in disasm/src/rop.s are emitted by
tools/gen_src.py as labelled dc.b tokens (`; lzss $addr` markers). This
check is independent of the generator and of the assembler: it parses
those lines back and proves

  1. the marker addresses tile exactly the 148 graphics-stream spans of
     the $96120 (58) and $B86AE (90) record tables — no gaps, no
     overlaps — with the four text records (32, 55, 59, 61) as the only
     gaps, and those four spans are still incbin slices in the source;
  2. the dc.b bytes reproduce the ROM bytes at those addresses exactly;
  3. the token structure matches the $DD5C reader semantics: walking
     each stream from its record (u32 LE length, then mask bytes
     LSB-first, bit=1 literal / bit=0 2-byte back-reference) visits
     exactly the emitted line boundaries — one line per mask byte, one
     line per literal, one line per match — and ends at the next
     record's start;
  4. each stream decodes (tools/extract_text.py dd5c_decompress) to
     exactly its table-declared decompressed length.

Read only; writes nothing. Exit 0 on PASS.
Usage: python3 tools/lzss_struct_check.py [disasm/src/rop.s]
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
# (record table, record count, data base, data end exclusive, text record indices)
TABLES = [
    (0x096120, 62, 0x09638C, 0x0B86AE, (32, 55, 59, 61)),
    (0x0B86AE, 90, 0x0B8A32, 0x0CC9D8, ()),
]
LINE = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*lzss\s+\$([0-9A-Fa-f]+)\b')
INC = re.compile(r'incbin\s+"rop-original\.gen",\s*(\$[0-9A-Fa-f]+|\d+),\s*(\$[0-9A-Fa-f]+|\d+)')


def num(tok):
    return int(tok[1:], 16) if tok.startswith('$') else int(tok)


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
        sys.exit('FAIL: no lzss lines found')
    by_addr = dict(emitted)
    # Record spans from the two tables.
    spans = []  # (table, k, start, end, declen, is_text)
    for table, count, base, dend, text_idx in TABLES:
        offs = [struct.unpack_from('>I', rom, table + 10 * k)[0]
                for k in range(count)]
        declens = [struct.unpack_from('>I', rom, table + 10 * k + 4)[0]
                   for k in range(count)]
        for k in range(count):
            s = base + offs[k]
            e = base + offs[k + 1] if k + 1 < count else dend
            spans.append((table, k, s, e, declens[k], k in text_idx))
    # 1: tiling — emitted bytes cover exactly the graphics spans, in order.
    # The spans are not contiguous: the four text records are gaps between
    # them (their bytes are incbin, not struct), so tile span by span.
    gfx = [(s, e) for _, _, s, e, _, is_text in spans if not is_text]
    total = 0
    idx = 0
    for s, e in gfx:
        pos = s
        while pos < e:
            assert idx < len(emitted), f'ran out of lzss lines inside span ${s:06X}-${e:06X}'
            addr, vals = emitted[idx]
            idx += 1
            assert addr == pos, f'gap/overlap: line at ${addr:06X}, expected ${pos:06X}'
            assert bytes(vals) == rom[addr:addr + len(vals)], f'bytes differ at ${addr:06X}'
            pos += len(vals)
            total += len(vals)
        assert pos == e, f'span ${s:06X} tiled to ${pos:06X}, expected ${e:06X}'
    assert idx == len(emitted), f'{len(emitted) - idx} lzss lines past the last graphics span'
    assert total == sum(e - s for s, e in gfx), 'struct byte total != graphics span total'
    # The four text spans must still be incbin, not struct.
    inc_spans = []
    for line in lines:
        m = INC.search(line)
        if m:
            inc_spans.append((num(m.group(1)), num(m.group(1)) + num(m.group(2))))
    for _, k, s, e, _, is_text in spans:
        if is_text:
            assert any(a <= s and e <= b for a, b in inc_spans), \
                f'text record {k} at ${s:06X} is not covered by an incbin slice'
    # 3+4: token walk + decode per graphics stream.
    nstreams = ntokens = 0
    for table, k, s, e, declen, is_text in spans:
        if is_text:
            continue
        assert int.from_bytes(rom[s:s + 4], 'little') == declen, \
            f'stream {table:06X}/{k}: length prefix != table length'
        assert (s, [rom[s + j] for j in range(4)]) == (s, by_addr[s]), \
            f'stream {table:06X}/{k}: prefix line is not the 4 length bytes'
        i = s + 4
        out = 0
        while out < declen:
            assert i in by_addr, f'stream {table:06X}/{k}: no mask line at ${i:06X}'
            mask = by_addr[i]
            assert len(mask) == 1 and mask[0] == rom[i], \
                f'stream {table:06X}/{k}: mask line at ${i:06X} is not the mask byte'
            i += 1
            for bit in range(8):
                if out >= declen:
                    break
                if mask[0] & (1 << bit):
                    assert i in by_addr and by_addr[i] == [rom[i]], \
                        f'stream {table:06X}/{k}: no literal line at ${i:06X}'
                    i += 1
                    out += 1
                    ntokens += 1
                else:
                    b1, b2 = rom[i], rom[i + 1]
                    n = (b2 & 0x0F) + 3
                    assert i in by_addr and by_addr[i] == [b1, b2], \
                        f'stream {table:06X}/{k}: no match line at ${i:06X}'
                    i += 2
                    out += n
                    ntokens += 1
        assert i == e, f'stream {table:06X}/{k}: walk ended ${i:06X}, span ends ${e:06X}'
        res = dd5c_decompress(rom, s)
        assert res is not None, f'stream {table:06X}/{k}: decoder rejected it'
        dec, consumed = res
        assert len(dec) == declen and consumed == e - s, \
            f'stream {table:06X}/{k}: decoded {len(dec)} (want {declen}), consumed {consumed} (want {e - s})'
        nstreams += 1
    print(f'PASS lzss struct: {nstreams} streams, {ntokens} tokens, '
          f'{total} bytes tile the graphics spans and match the ROM, '
          f'the $DD5C token walk, and the declared lengths; 4 text records left as incbin')
    return 0


if __name__ == '__main__':
    sys.exit(main())
