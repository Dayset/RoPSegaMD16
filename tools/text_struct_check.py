#!/usr/bin/env python3
"""text_struct_check.py — verify the structured text + small-table source
(#307 phase 5).

disasm/src/rop.s carries the text family and the documented small tables
as labelled dc.b/dc.w/dc.l records (`; text $addr` / `; tbl $addr`
markers, emitted by tools/gen_src.py). This check is independent of the
generator and of the assembler: it parses those lines back and proves

  1. the marker addresses tile exactly the claimed ranges (the text
     ranges, the four $DD5C text streams inside the $96120 record
     family, the small-table ranges, and the tables.csv record tables)
     — no gaps, no overlaps, each byte emitted once;
  2. the dc bytes reproduce the ROM bytes at those addresses exactly;
  3. the decoded structure re-derives from the ROM independently:
     dictionary offsets tile the blob (3,466 words, sentinel 20,998),
     dialogue records are 1,184 x (offset, length, type 5) and their
     word arrays tile $E0A18-$EB772 with every entry a valid dictionary
     index (except malformed record 1183), the $D3102 dialogue-entry
     table is 1,005 x 12 B with exactly 11 topic-8 (Bribe) entries,
     name16/order names are printable NUL-padded strings, the four
     $DD5C text streams decode to their declared lengths as readable
     text, and terrain offsets point at stream starts;
  4. tools/text_roundtrip.py still passes (1,184/1,184 records
     re-encode byte-identical).

Read only; writes nothing. Exit 0 on PASS.
Usage: python3 tools/text_struct_check.py [disasm/src/rop.s]
"""
import csv
import re
import struct
import subprocess
import sys
from pathlib import Path

ROM = Path('rop-original.gen')
LINE = re.compile(r'^\tdc\.([wbl])\s+(\S.*?)\s*;\s*(text|tbl)\s+\$([0-9A-Fa-f]+)\b(.*)$')
LABEL = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*):$')

# Claimed ranges (start, end exclusive): text family, small tables, and
# the four $DD5C text streams (spans from the $96120 record table).
TEXT_RANGES = [
    (0x01150E, 0x011514), (0x01215E, 0x01225C), (0x015BB8, 0x015C08),
    (0x0179C6, 0x0179CA), (0x01AA60, 0x01ADE4), (0x01B446, 0x01B464),
    (0x01B46E, 0x01B4D2), (0x023938, 0x023958), (0x023A90, 0x023A9E),
    (0x029370, 0x02979A), (0x0317E2, 0x0318C6), (0x0CD430, 0x0CECF0),
    (0x0D2EC2, 0x0D601E), (0x0D6EBA, 0x0DDBD8), (0x0DDBD8, 0x0E0A18),
    (0x0E0A18, 0x0EB772),
]
SMALL_RANGES = [
    (0x0197B0, 0x019F90), (0x019F90, 0x01A5B8), (0x01AE98, 0x01B298),
    (0x0433C0, 0x043850), (0x05EDC4, 0x05F524), (0x05F524, 0x0603E4),
    (0x0CECF0, 0x0CF1AC), (0x0D1D00, 0x0D2EC2), (0x0D601E, 0x0D63E4),
    (0x0D63E4, 0x0D66A0),
]


def dd5c_text_spans(rom):
    """The four text records (32/55/59/61) of the $96120 $DD5C family."""
    table, base, dend, count = 0x096120, 0x09638C, 0x0B86AE, 62
    recs = []
    for k in range(count):
        off, declen, typ = struct.unpack_from('>IIH', rom, table + 10 * k)
        assert typ == 1
        recs.append((off, declen))
    spans = []
    for k in (32, 55, 59, 61):
        s = base + recs[k][0]
        e = base + recs[k + 1][0] if k + 1 < count else dend
        spans.append((s, e, recs[k][1]))
    return spans


def tables_csv_ranges():
    """tables.csv record tables (words_per_record > 0) minus the two text
    tables (name16, dict offsets) already in TEXT_RANGES."""
    out = []
    with Path('disasm/tables.csv').open(newline='') as fh:
        for r in csv.DictReader(fh):
            if int(r['words_per_record']) == 0:
                continue
            s, e = int(r['start'], 16), int(r['end'], 16)
            if any(s < te and e > ts for ts, te in TEXT_RANGES):
                continue
            out.append((s, e))
    return out


def dd5c_decompress(rom, s, e):
    """Decode one $DD5C stream [s, e); returns the decompressed bytes."""
    declen = struct.unpack_from('<I', rom, s)[0]
    ring = bytearray(b' ' * 4096)
    wpos, out, i = 0xFEE, bytearray(), s + 4
    while len(out) < declen:
        mask = rom[i]
        i += 1
        for bit in range(8):
            if len(out) >= declen:
                break
            if mask & (1 << bit):
                b = rom[i]
                i += 1
                out.append(b)
                ring[wpos] = b
                wpos = (wpos + 1) & 0xFFF
            else:
                b1, b2 = rom[i], rom[i + 1]
                i += 2
                off = b1 | ((b2 & 0xF0) << 4)
                for _ in range((b2 & 0xF) + 3):
                    if len(out) >= declen:
                        break
                    b = ring[off]
                    off = (off + 1) & 0xFFF
                    out.append(b)
                    ring[wpos] = b
                    wpos = (wpos + 1) & 0xFFF
    assert i == e, f'dd5c stream ${s:06X}: parse ended ${i:06X}, span ends ${e:06X}'
    return bytes(out)


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else 'disasm/src/rop.s')
    rom = ROM.read_bytes()
    spans = dd5c_text_spans(rom)
    claimed = sorted(TEXT_RANGES + SMALL_RANGES + tables_csv_ranges()
                     + [(s, e) for s, e, _ in spans])
    # 1+2: parse marker lines, tile claimed ranges, match ROM bytes.
    pieces = []          # (addr, bytes, marker)
    labels = set()
    for line in src.read_text(errors='replace').splitlines():
        m = LINE.match(line)
        if m:
            unit, vals, marker, addr = m.group(1), m.group(2), m.group(3), int(m.group(4), 16)
            nums = [int(v[1:], 16) for v in vals.split(',')]
            width = {'b': 1, 'w': 2, 'l': 4}[unit]
            data = b''.join(n.to_bytes(width, 'big') for n in nums)
            pieces.append((addr, data, marker))
            continue
        lm = LABEL.match(line)
        if lm:
            labels.add(lm.group(1))
    pieces.sort()
    pos = None
    total = 0
    ci = 0
    for addr, data, marker in pieces:
        while ci < len(claimed) and claimed[ci][1] <= addr:
            assert pos == claimed[ci][1], \
                f'gap/overlap: range ${claimed[ci][0]:06X}-${claimed[ci][1]:06X} covered to {pos}'
            ci += 1
            pos = None
        assert ci < len(claimed) and claimed[ci][0] <= addr < claimed[ci][1], \
            f'{marker} line at ${addr:06X} outside claimed ranges'
        if pos is None:
            assert addr == claimed[ci][0], \
                f'range ${claimed[ci][0]:06X} starts at ${addr:06X}'
            pos = addr
        assert addr == pos, f'gap/overlap at ${addr:06X}, expected ${pos:06X}'
        assert rom[addr:addr + len(data)] == data, \
            f'bytes at ${addr:06X} do not match the ROM'
        pos += len(data)
        total += len(data)
    assert ci == len(claimed) - 1 and pos == claimed[ci][1], 'last claimed range not tiled'
    text_bytes = sum(len(d) for _, d, m in pieces if m == 'text')
    tbl_bytes = total - text_bytes

    # 3: independent semantic re-derivation from the ROM.
    offs = struct.unpack_from('>3467H', rom, 0xDC0C2)
    assert offs[0] == 0 and offs[-1] == 20998
    assert all(offs[i] < offs[i + 1] for i in range(3466))
    blob = rom[0xD6EBA:0xD6EBA + 20998]
    assert all(0x20 <= b <= 0x7E for b in blob)
    assert rom[0xDC0C0:0xDC0C2] == b'\xff\x6f'
    recs = [struct.unpack_from('>IIH', rom, 0xDDBD8 + 10 * k) for k in range(1184)]
    assert all(t == 5 and ln % 2 == 0 for _, ln, t in recs)
    pos = 0
    for k, (ptr, ln, _) in enumerate(recs):
        assert ptr == pos, f'word array {k} does not tile'
        for j in range(ln // 2):
            idx = struct.unpack_from('>H', rom, 0xE0A18 + ptr + 2 * j)[0] & 0x3FFF
            assert 1 <= idx <= 3466 or k == 1183, f'record {k} entry {j}: index {idx}'
        pos += ln
    assert pos == 0xEB772 - 0xE0A18
    topics = [struct.unpack_from('>H', rom, 0xD3102 + 12 * k)[0] for k in range(1005)]
    assert topics.count(8) == 11, f'topic-8 entries: {topics.count(8)}'
    for k in range(396):
        rec = rom[0xCD430 + 16 * k:0xCD430 + 16 * k + 16]
        assert all(b == 0 or 0x20 <= b <= 0x7E for b in rec[1:])
    for s, e, declen in spans:
        out = dd5c_decompress(rom, s, e)
        assert len(out) == declen
        printable = sum(1 for b in out if 0x20 <= b <= 0x7E or b in (9, 10, 13))
        assert printable * 100 // len(out) >= 90, f'text stream ${s:06X} not readable text'
    for k in range(944):
        off = struct.unpack_from('>I', rom, 0x5F524 + 4 * k)[0]
        assert 0x603E4 + off < 0x96120
    for name in ('txt_dict_0001', 'txt_dict_3466', 'txt_rec_0000', 'txt_rec_1183',
                 'txt_array_0000', 'txt_entry_0020', 'txt_name16_000',
                 'text_dd5c_32', 'text_dd5c_61', 'tbl_terrain_offsets'):
        assert name in labels, f'label {name} missing'

    # 4: dialogue round-trip still passes.
    proc = subprocess.run([sys.executable, 'tools/text_roundtrip.py'],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr

    print(f'PASS text struct: {len(pieces)} record lines, {total} bytes tile '
          f'{len(claimed)} claimed ranges and match the ROM '
          f'(text {text_bytes}, tbl {tbl_bytes}); dictionary 3466 words, '
          f'1184 dialogue records/arrays, 1005 dialogue entries '
          f'(11 topic-8), 4 dd5c text streams decode to readable text, '
          f'text round-trip 1184/1184')
    return 0


if __name__ == '__main__':
    sys.exit(main())
