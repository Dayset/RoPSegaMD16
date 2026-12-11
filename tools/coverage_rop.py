#!/usr/bin/env python3
"""coverage_rop.py — how much of the ROM is real source in disasm/src/rop.s (issue #6).

Reads the single generated file and classifies every byte of the ROM:

  code     bytes covered by instruction lines (computed as the remainder)
  raw      .dc.b / .dc.w / .dc.l / .fill written inline (instruction fallbacks, issue #7)
  incbin   bytes pulled verbatim from rop-original.gen (data, issue #15/#13)
             split: known data (inside a classified row of disasm/regions.csv)
                    vs unclassified (class unknown or no row)
  struct   bytes of structured dc data lines (issue #6; song streams
           marked `; song $addr`, issue #307)
  struct   bytes of structured dc data lines (issue #6; map-chunk streams
           marked `; chunk $addr`, issue #307)
  struct   bytes of structured dc data lines (issue #6; LZSS streams
           marked `; lzss $addr`, issue #307)
  struct   bytes of structured dc data lines (issue #6; terrain streams
           marked `; terrain $addr`, issue #307)
  struct   bytes of structured dc data lines (text data marked
           `; text $addr`, sound data marked `; sound $addr`, both #307
           text/sound phases; structured tables `; table $addr` (#14),
           vector pointers `; $addr vector` (#16), all-$FF padding
           `dcb.b` (#13) and the header checksum word are labelled dc
           source, not verbatim slices, so they count as struct too)

The ROM size is taken from rop-original.gen when present, else 1048576.
Usage: python3 tools/coverage_rop.py [disasm/src/rop.s] [--md]
M8 is done when raw == 0 in code ranges and every incbin range is classified.
"""
import re
import sys
from pathlib import Path

ROM_SIZE = 1048576
INC = re.compile(r'incbin\s+"rop-original\.gen",\s*(\$[0-9A-Fa-f]+|\d+),\s*(\$[0-9A-Fa-f]+|\d+)')
DCB = re.compile(r'dcb\.b\s+(\$[0-9A-Fa-f]+|\d+),\s*\$FF\s*;\s*\$([0-9A-Fa-f]+)')
SNG = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*song\s+\$([0-9A-Fa-f]+)\b')
CHK = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*chunk\s+\$([0-9A-Fa-f]+)\b')
TBL = re.compile(r'^\tdc\.([wb])\s+(\S.*?)\s*;\s*table\s+\$([0-9A-Fa-f]+)\s*$')
LZS = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*lzss\s+\$([0-9A-Fa-f]+)\b')
TER = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*terrain\s+\$([0-9A-Fa-f]+)\b')
TXT = re.compile(r'^\tdc\.([bw])\s+(\S.*?)\s*;\s*text\s+\$([0-9A-Fa-f]+)\b')
SND = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*sound\s+\$([0-9A-Fa-f]+)\b')
HDR = re.compile(r'^\tdc\.w HEADER_SUM\b')
VEC = re.compile(r'^\tdc\.l \S+\t; \$([0-9A-Fa-f]+) vector$')
W = re.compile(r'^\tdc\.([wb])\s+\S+\s*;\s*\$([0-9A-Fa-f]+)$')
RAW = re.compile(r'^\s*\.?(dc|fill|ds)\.[bwl]\b|^\s*\.fill\b')
INSN = re.compile(r'^\s+[a-z]\S*\s.*;\s*\$[0-9A-Fa-f]{6}')


def num(tok):
    return int(tok[1:], 16) if tok.startswith('$') else int(tok)


def load_regions(path=Path('disasm/regions.csv')):
    """Sorted (start, end_inclusive, class) rows; empty if the file is missing."""
    rows = []
    if path.exists():
        for line in path.read_text().splitlines()[1:]:
            parts = line.split(',')
            if len(parts) >= 3 and parts[0].startswith('0x'):
                rows.append((int(parts[0], 16), int(parts[1], 16), parts[2]))
    return sorted(rows)


def known_bytes(start, length, regions):
    """Bytes of [start, start+length) covered by a row whose class is not 'unknown'."""
    end = start + length - 1
    total = 0
    for rs, re_, cls in regions:
        if cls == 'unknown' or re_ < start or rs > end:
            continue
        total += min(end, re_) - max(start, rs) + 1
    return total


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    src = Path(args[0] if args else 'disasm/src/rop.s')
    rom = Path('rop-original.gen')
    size = rom.stat().st_size if rom.exists() else ROM_SIZE
    incbin = raw = insns = known = struct = 0
    regions = load_regions()
    for line in src.read_text(errors='replace').splitlines():
        m = INC.search(line)
        if m:
            start, length = num(m.group(1)), num(m.group(2))
            incbin += length
            known += known_bytes(start, length, regions)
            continue
        sm = next((x for x in (SNG.match(line), CHK.match(line), LZS.match(line), TER.match(line)) if x), None)
        if sm:  # structured stream record (#307): dc.b bytes, not incbin
            struct += len(re.findall(r'\$[0-9A-Fa-f]+', sm.group(1)))
            continue
        tx = TXT.match(line)
        if tx:  # structured text record (#307 text phase): dc.b/dc.w bytes, not incbin
            unit = 2 if tx.group(1) == 'w' else 1
            struct += unit * len(re.findall(r'\$[0-9A-Fa-f]+', tx.group(2)))
            continue
        sn = SND.match(line)
        if sn:  # structured sound record (#307 sound phase): dc.b bytes, not incbin
            struct += len(re.findall(r'\$[0-9A-Fa-f]+', sn.group(1)))
            continue
        t = TBL.match(line)
        if t:  # structured table record (#14): labelled dc data, counts as struct, not incbin
            unit = 2 if t.group(1) == 'w' else 1
            struct += unit * len(re.findall(r'\$[0-9A-Fa-f]+', t.group(2)))
            continue
        d = DCB.search(line)
        if d:  # all-$FF padding (#13): generated fill, not a verbatim slice, counts as struct
            struct += num(d.group(1))
            continue
        v = VEC.match(line)
        if v:  # vector-table / jump-table pointer (dc.l label, #16 item 1): labelled pointer, counts as struct
            struct += 4
            continue
        h = HDR.match(line)
        if h:  # header checksum word: build-time computed symbol, counts as struct
            struct += 2
            continue
        w = W.match(line)
        if w:  # bare dc.w/dc.b data word: data, not a fallback
            unit = 2 if w.group(1) == 'w' else 1
            start = num('$' + w.group(2))
            incbin += unit
            known += known_bytes(start, unit, regions)
            continue
        tr = TER.match(line)
        if tr:  # structured terrain record (#307): dc.b bytes, not incbin
            struct += len(re.findall(r'\$[0-9A-Fa-f]+', tr.group(1)))
            continue
        if RAW.match(line):
            raw += 1
            continue
        if INSN.match(line):
            insns += 1
    code = size - incbin - struct
    rows = [
        ('ROM bytes', size, '—'),
        ('code (instructions, remainder)', code, f'{insns} mnemonic lines'),
        ('incbin (data verbatim)', incbin, f'{sum(1 for l in src.read_text(errors="replace").splitlines() if INC.search(l))} incbin lines'),
        ('  incbin known data', known, 'inside a classified row of disasm/regions.csv'),
        ('  incbin unclassified', incbin - known, 'class unknown or no row (M8 target: 0)'),
        ('struct (labelled dc data)', struct, 'structured data bytes (#6/#307)'),
        ('raw .dc/.fill lines', raw, 'instruction fallbacks — must reach 0 (#7)'),
    ]
    if '--rows' in sys.argv:
        for line in src.read_text(errors='replace').splitlines():
            m = INC.search(line)
            if m:
                start, length = num(m.group(1)), num(m.group(2))
                cls = next((c for rs, re_, c in regions if rs <= start <= re_), 'unclassified')
                print(f'0x{start:06X} {length:>7} {cls}')
        return
    if '--by-class' in sys.argv:
        per = {}
        for line in src.read_text(errors='replace').splitlines():
            m = INC.search(line)
            if not m:
                continue
            start, length = num(m.group(1)), num(m.group(2))
            end = start + length - 1
            cls = 'unclassified (no row)'
            for rs, re_, c in regions:
                if rs <= start <= re_:
                    cls = c
                    break
            per[cls] = per.get(cls, 0) + length
        print('| Region class | Bytes |')
        print('|---|---:|')
        for cls, n in sorted(per.items(), key=lambda kv: -kv[1]):
            print(f'| {cls} | {n:,} |')
        return
    if '--md' in sys.argv:
        print('| Measure | Bytes | Notes |')
        print('|---|---:|---|')
        for name, n, note in rows:
            print(f'| {name} | {n:,} | {note} |')
        pct = 100.0 * code / size
        print(f'| TOTAL code coverage | {pct:.2f}% | raw={raw}, incbin={incbin:,} |')
    else:
        for name, n, note in rows:
            print(f'{name:34} {n:>10,}  {note}')
        print(f'code coverage: {100.0 * code / size:.2f}%  raw={raw}')


if __name__ == '__main__':
    main()
