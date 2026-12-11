# ROM space: what takes the room (measured 2026-12-11)

Source: public repo Dayset/RoPSegaMD16, main 5dfeb7d. Original ROM MD5
`30c18fdbe2183f64702ae9f1a45d63f9`, verified. Measured by joining all
ROM bytes to `disasm/regions.csv` classes on main (267 region rows,
834,252 bytes, 0 overlaps). The uncovered 214,324 bytes are 68000
code; the code total of 219,818 includes the 5,494-byte Z80 driver
blob, which exactly explains the difference.

## What takes the most space

| Category | Bytes | Share |
| --- | --- | --- |
| Terrain streams | 220,476 | 21.03% |
| Code | 219,818 | 20.96% |
| LZSS graphics streams | 217,510 | 20.74% |
| Map chunks and map data | 126,005 | 12.02% |
| Text | 111,624 | 10.65% |
| Sound | 100,014 | 9.54% |
| Everything else | 15,831 | 1.51% |
| Binary tables | 14,126 | 1.35% |
| Padding `$FF` tail | 12,084 | 1.15% |
| Entity templates | 11,088 | 1.06% |

The top three are 62.7 percent of the cartridge. Map chunks and map
data split as map-chunk streams 109,468 plus map tables 16,537. Text
covers all text, word, string, dictionary, and ascii classes. Sound
splits as songs 76,726 plus SFX 23,288.

## Empty space: almost none

The ROM is exactly 1,048,576 bytes and packed to within about 12 KB of
full. The only real empty space is `$FF` padding at `$0FD0CC` to the
end of the ROM, 12,084 bytes, about 1.15 percent. `0xFF` bytes total
52,250 (4.98 percent) but scattered as data values; the longest `0xFF`
run is that 12,084-byte tail. The longest `0x00` run is 362 bytes at
`$01B0D8`. See also `docs/hardware-limits.md`, which records the same
free tail for mod planning.

## Text storage: why repetitive text takes so much space

Measured by running `tools/extract_text.py` against the ROM: 1,184
dialogue records (1,181 real, 2 placeholders 1181-1182, 1 malformed
1183), 23,369 rendered word tokens, about 100,430 rendered dialogue
characters, average record about 20 words and 85 characters.

Stored form: word arrays 44,378 bytes (22,189 u16 entries; the
`$136FC` expander reads one entry past each record, which is why
rendered tokens exceed stored entries), record headers 11,840 (1,184
times 10), dictionary blob 20,998, dictionary offset table 6,934.
Dialogue system total is about 84 KB stored for about 100 KB rendered
text. The scheme dedups at word level only, never phrase or sentence
level; every word occurrence costs 2 bytes. Dictionary: 3,466 words,
blob `0x0D6EBA`-`0x0DC0C0`, offset table `0x0DC0C2`, indices 1-based,
entry low 14 bits word index, top 2 bits separator selector (space,
comma, period, question mark).

It can be better. Token entropy measured 8.47 bits per token against
16 stored; top token index 4 appears 3,569 of 23,373 entries (about 15
percent, inflated by the read-past quirk). A Huffman-coded token stream
would be about 24,746 bytes versus 46,746 now (saves about 22 KB).
Gzip of the rendered dialogue is 38,940 bytes versus about 84 KB
currently stored. The 4 books (Nexus 2,105, Buc 1,810, credits 1,590,
bestiary 1,188 decompressed) are separate `$DD5C` LZSS streams, 4,386
bytes compressed, duplicating dictionary words because they are
continuous prose. Precedent: the 2012 Russian fan translation replaced
the dictionary system with compressed blocks (per the
`tools/extract_text.py` docstring and
`docs/research/russian-translation-2012.md`). Better is proven; it
costs random access and decoder complexity the 1992 original did not
need, and the space pressure was real: a 45 KB saving is nearly four
times the entire empty space, about 20 percent of the game's code, and
roughly the whole dialogue corpus again.

## Chunks and tiles: combining buys nothing

Measured by decompressing all streams from the ROM with the repo's
`dd5c_decompress` and recompressing with gzip and LZMA. Chunks
decompressed 239,778, stored 109,468, gzip 79,575, LZMA 64,264.
Tiles and maps (62 `$96120` streams plus 90 `$B86AE` streams)
decompressed 363,679, stored 221,896, gzip 177,382, LZMA 147,068.
Combined stored 331,364, decompressed 603,457, combined gzip 257,051,
combined LZMA 211,348, separate LZMA sum 211,332. Saving combined LZMA
versus now is about 120,016 bytes; saving combined versus separate LZMA
is -16 bytes. Combining buys nothing, the two datasets share no
cross-redundancy. The win is the codec (LZMA versus the game's simple
`$DD5C` LZSS), not the combining. Constraints: different access
patterns (chunk 4-slot cache versus tileset VRAM upload), LZMA decoder
cost on a 68000 with 64 KB RAM (range decoder, probability models,
dictionary), and 603 KB decompressed does not fit RAM. The realistic
ROM form is per-record blocks with a better codec, same split. For the
PC tribute remake, one modern container is unproblematic. See also
`docs/compression-audit.md` for the per-block codec numbers.
