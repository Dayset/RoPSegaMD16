#!/usr/bin/env python3
"""song_struct_check.py — verify the structured song source (#307 phase 4).

The 19 physical song rows in disasm/src/rop.s are emitted by
tools/gen_src.py as labelled dc.b events (`; song $addr` markers). This
check is independent of the generator and of the assembler: it parses
those lines back and proves

  1. the marker addresses tile exactly the 19 `snd-songs` /
     `snd-song-11` rows of disasm/regions.csv (76,726 B) — no gaps, no
     overlaps, each row emitted once (logical song spans overlap each
     other and the end-pointer prefixes; physical rows do not);
  2. the dc.b bytes reproduce the ROM bytes at those addresses exactly;
  3. line boundaries match the docs/sound.md section 6 event grammar
     parsed from each row's own song (tools/song_roundtrip.py SONGS):
     one line per lead byte / $8X-$9X note / $CX channel event / $FC
     end (cut only at a label address inside the event — 13 end-pointer
     targets land mid-note), $FC $80 skip and $FC-end tail segments
     verbatim in <=16-byte lines cut only at 16 bytes or at a label
     address, and the
     final segment a row cuts off (17 of 19 rows; songs 11 and 20 end
     on a boundary) as one verbatim line documented as truncated;
  4. every L label inside a song row (end-pointer targets, song starts)
     is still present, immediately before the song line at its address;
  5. tools/song_roundtrip.py still passes (19/19 songs, byte-identical
     re-serialization over their full logical spans).

Read only; writes nothing. Exit 0 on PASS.
Usage: python3 tools/song_struct_check.py [disasm/src/rop.s]
"""
import csv
import re
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
if str(_here) not in sys.path:
    sys.path.insert(0, str(_here))
from song_roundtrip import SONGS, check as roundtrip_check  # noqa: E402

ROM = Path('rop-original.gen')
REGIONS = Path('disasm/regions.csv')
LINE = re.compile(r'^\tdc\.b\s+(\S.*?)\s*;\s*song\s+\$([0-9A-Fa-f]+)\b(.*)$')


def segments(rom, idx, start, length):
    """(kind, seg_start, seg_end) per the section 6 grammar."""
    end = start + length
    i = start
    segs = []
    if rom[i] < 0x80:
        segs.append(('lead', i, i + 1))
        i += 1
    while i < end:
        b = rom[i]
        hi = b & 0xF0
        if hi in (0x80, 0x90):
            segs.append(('note', i, i + 4))
            i += 4
        elif hi == 0xC0:
            segs.append(('chan', i, i + 3))
            i += 3
        elif b == 0xFC:
            assert i + 1 < end, f'song {idx}: truncated $FC at ${i:06X}'
            if rom[i + 1] == 0x80:
                rel = i + 2 - start
                boundary = min(start + ((rel + 255) // 256) * 256, end)
                segs.append(('skip', i, boundary))
                i = boundary
            else:
                segs.append(('end', i, i + 2))
                if i + 2 < end:
                    segs.append(('tail', i + 2, end))
                i = end
        else:
            raise AssertionError(
                f'song {idx}: invalid event byte ${b:02X} at ${i:06X}')
    assert i == end, f'song {idx}: parse ended ${i:06X}, span ends ${end:06X}'
    return segs


def main():
    src = Path(sys.argv[1] if len(sys.argv) > 1 else 'disasm/src/rop.s')
    rom = ROM.read_bytes()
    lines = src.read_text(errors='replace').splitlines()

    # Physical rows from regions.csv; logical songs from song_roundtrip.
    rows = {}
    with REGIONS.open(newline='') as fh:
        for r in csv.DictReader(fh):
            if r['class'] in ('snd-songs', 'snd-song-11'):
                rows[int(r['start'], 16)] = int(r['end'], 16) + 1
    assert sorted(rows) == sorted(s for _, s, _, _ in SONGS), \
        'regions.csv song rows do not match the song starts'
    assert sum(e - s for s, e in rows.items()) == 76726, \
        'song rows do not total 76,726 bytes'

    # Parse the emitted lines: (addr, bytes, annotation) in file order,
    # plus every label line and what follows it.
    emitted = []
    labels = {}          # snd_song_NN -> line number
    l_labels = {}        # Lxxxxxx -> line number
    for n, line in enumerate(lines):
        m = LINE.match(line)
        if m:
            vals = [int(t[1:], 16)
                    for t in re.findall(r'\$[0-9A-Fa-f]+', m.group(1))]
            emitted.append((int(m.group(2), 16), vals, m.group(3)))
        m = re.match(r'^snd_song_(\d\d):$', line)
        if m:
            labels[int(m.group(1))] = n
        m = re.match(r'^(L[0-9A-F]{6}):$', line)
        if m:
            l_labels[int(m.group(1)[1:], 16)] = n
    assert emitted, 'no song lines found'
    by_addr = {addr: (vals, note) for addr, vals, note in emitted}
    assert len(by_addr) == len(emitted), 'duplicate song line addresses'
    assert sorted(labels) == sorted(idx for idx, _, _, _ in SONGS), \
        'snd_song labels do not match the song indices'

    # 1+2: tiling — emitted bytes cover exactly the physical rows, in
    # address order, and match the ROM byte for byte. (File order is
    # address order except song 11, whose row sits in the low ROM.)
    total = 0
    seen = []
    for start in sorted(rows):
        pos = start
        while pos < rows[start]:
            assert pos in by_addr, f'gap: no song line at ${pos:06X}'
            vals, _note = by_addr[pos]
            assert bytes(vals) == rom[pos:pos + len(vals)], \
                f'bytes differ at ${pos:06X}'
            seen.append(pos)
            pos += len(vals)
            total += len(vals)
        assert pos == rows[start], \
            f'row ${start:06X} tiled to ${pos:06X}, expected ${rows[start]:06X}'
    assert sorted(seen) == sorted(by_addr), \
        'song lines outside the physical rows'
    assert total == 76726, f'struct byte total {total} != 76,726'

    # 3: line boundaries vs the event grammar, per row.
    events = verbatim = truncated_rows = 0
    for idx, start, length, _ends in SONGS:
        row_end = rows[start]
        row_truncated = False
        for kind, s, e in segments(rom, idx, start, length):
            if s >= row_end:
                break
            piece_end = min(e, row_end)
            if e > row_end:
                # Final partial segment: verbatim, documented truncated,
                # cut only at a label address inside it.
                assert s in by_addr and 'truncated' in by_addr[s][1], \
                    f'song {idx}: truncated {kind} at ${s:06X} not documented'
                pos = s
                while pos < piece_end:
                    assert pos in by_addr, \
                        f'song {idx}: no truncated line at ${pos:06X}'
                    pos += len(by_addr[pos][0])
                    assert pos == piece_end or pos in l_labels, \
                        f'song {idx}: truncated cut at ${pos:06X} not at a label'
                assert pos == piece_end
                row_truncated = True
                verbatim += 1
            elif kind in ('skip', 'tail'):
                # Verbatim segment: <=16-byte lines, each ending at the
                # segment end, at 16 bytes, or at a label address.
                pos = s
                while pos < e:
                    assert pos in by_addr, \
                        f'song {idx}: no verbatim line at ${pos:06X}'
                    n = len(by_addr[pos][0])
                    assert 1 <= n <= 16, \
                        f'song {idx}: verbatim line at ${pos:06X} is {n} B'
                    nxt = pos + n
                    assert nxt == e or n == 16 or nxt in l_labels, \
                        f'song {idx}: verbatim cut at ${nxt:06X} is neither 16 B nor a label'
                    pos = nxt
                assert pos == e, f'song {idx}: verbatim {kind} overruns'
                verbatim += 1
            else:
                # One line per event, cut only at a label inside it.
                pos = s
                while pos < e:
                    assert pos in by_addr, \
                        f'song {idx}: no {kind} line at ${pos:06X}'
                    pos += len(by_addr[pos][0])
                    assert pos == e or pos in l_labels, \
                        f'song {idx}: {kind} cut at ${pos:06X} not at a label'
                assert pos == e, f'song {idx}: {kind} at ${s:06X} overruns'
                events += 1
        truncated_rows += row_truncated
    assert truncated_rows == 17, \
        f'{truncated_rows} rows end truncated, expected 17 (not 11/20)'

    # 4: L labels inside song rows survive, before their song line.
    inner = 0
    for addr, n in l_labels.items():
        if any(s <= addr < e for s, e in rows.items()):
            inner += 1
            # Next non-label line must be the song line at this address
            # (the snd_song_NN label may sit between at a row start).
            j = n + 1
            while re.match(r'^[A-Za-z_][\w]*:$', lines[j]):
                j += 1
            m = LINE.match(lines[j])
            assert m and int(m.group(2), 16) == addr, \
                f'label L{addr:06X} not followed by its song line'
    assert inner == 37, f'{inner} L labels inside song rows, expected 37'

    # 5: logical-span round-trip still passes.
    summary = roundtrip_check(str(ROM))

    print(f'PASS song struct: 19 rows (songs 0-17, 20), {events} event lines, '
          f'{verbatim} verbatim skip/tail segments (17 rows truncated at '
          f'the next region), {total} bytes tile the physical rows and '
          f'match the ROM and the section 6 grammar; {summary}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
