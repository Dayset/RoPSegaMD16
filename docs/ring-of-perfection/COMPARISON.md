# Ring of Perfection (toby v4) vs the original ROM

Compared 2026-12-11. Original: `rop-original.gen`, 1,048,576 bytes, MD5 `30c18fdbe2183f64702ae9f1a45d63f9`.
Hack: `ring-of-perfection-toby-v4.gen`, 4,194,304 bytes, MD5 `7ae0e32e32760f35d23255945c5d20fd`.
Local analysis only, neither ROM was modified. Region classes are from `disasm/regions.csv` on origin/main.
A changed byte count is not a changed meaning count, so sample offsets are given.

## Headline numbers

- First 1 MB: 345,109 of 1,048,576 bytes changed, 32.91%. Identical: 703,467
  bytes, 67.09%. The 68k code barely changed: 8,056 of 214,324 uncovered
  bytes, 3.76%. 321 of 466 code routines have zero changed bytes.
- The hack's first 1 MB is 34.8% `0xFF` bytes, against 5.0% in the original.
  A third of the first megabyte is empty.
- The extra 3 MB is half new content, half filler: 28.5% `0xFF`, 21.2% `0x00`,
  50.3% other bytes. Audio is gone, not moved: the Z80 driver, all songs, and
  the SFX payload are `0xFF` in the hack. Text and maps are untouched. Art
  moved and was redrawn in the extra 3 MB, see the art section below.

## Header

- Name: `RINGS OF POWER` became `RINGS OF POWER: THE RING OF PERFECTION`.
  Serial: `GM T-50176 -00` became `GM ROPREMIX-01`. ROM end: `0x000FFFFF`
  became `0x003FFFFF`. Checksum field: original `0x8B9F`, hack `0xF484`.
  Both match a recomputed sum of the ROM words from `0x200` on, so the hack
  author fixed it.
- Extra memory: blank in the original, now `52 41 F8 20 00 20 00 01 00 20
  3F FF`, an `RA` backup RAM declaration the original lacks. The stored start
  and end bytes do not parse as a clean SRAM window. Region code `U` and
  device support `J` are unchanged.
- Vectors: stack pointer and reset PC unchanged, so the hack boots the
  original code. Two interrupt vectors were redirected into the extra 3 MB:
  level 4 at `$0070` (`$1270` to `$1B217E`) and level 6 VBlank at `$0078`
  (`$1272` to `$3CEC20`).

## What changed by region (first 1 MB)

| Changed | Size | Share | Region |
|---:|---:|---:|---|
| 110,452 | 187,854 | 58.8% | terrain_streams_2, `$068352` |
| 75,107 | 81,830 | 91.8% | gfx_lzss_b86ae, `$0B8A32` |
| 28,773 | 66,394 | 43.3% | gfx_lzss_96120 first block, `$09638C` |
| 16,992 | 21,910 | 77.6% | snd_sfx_payload, `$001394` |
| 12,788 | 12,800 | 99.9% | snd_song_11, `$00692E` |
| 11,251 | 12,084 | 93.1% | padding-ff, `$0FD0CC` |
| 9,907 | 14,126 | 70.1% | binary_table_009b2e, `$009B2E` |
| 5,384 | 5,494 | 98.0% | z80-driver-blob, `$0EBB6E` |

By class: terrain streams 50.1% changed, LZSS graphics 47.8%, songs 100%,
SFX payload 77.6%, song 11 99.9%, Z80 driver 98.0%. The hack bytes in those
regions are mostly `0xFF`: SFX payload, song 11, all songs, Z80 driver, and
binary_table_009b2e are 100% `0xFF`, gfx_lzss_b86ae 98.0%, terrain_streams_2
60.9%. The hack deleted this data, it did not replace it. Sample:
terrain_streams_2 first change at `$06D9B6`, `47 DD DD DD D0` became
`FF FF FF FF FF`. The original `$FF` padding region now holds new code,
starting with a jump to `$000FED12` at `$0FD0E0`.

Unchanged, 0% changed: map chunks (109,468 bytes), terrain family 1 (32,622),
dictionary blob, dictionary offset table, word arrays, dialogue record table,
price table, world location table, SFX record table, spawn table, enemy records,
map terrain grid.

Tiny changes: dialogue records 15 bytes in 3 records (a few word indices each, at `$0DDFFD`, `$0DFC6D`, `$0E084D`);
location song table 3 bytes, song 13 became song 1 in three records; entity template table 2 bytes, one word
`0x0002` became `0x1603` at `$0CFA2A`.

## What the extra 3 MB is

Offsets `$100000` to `$3FFFFF`, 3,145,728 bytes, starting with `PAD6` at `$100000`.
Composition: 28.5% `0xFF`, 21.2% `0x00`, 50.3% other bytes. The longest `0xFF` run
is 194,026 bytes at `$3D0A16`, a tail filler. Of 768 4 KB blocks, 183 are copies
of the original's `$FF` padding block and only one other block repeats, so the rest
is new content, not copies of original data. No byte-identical copy of any original
graphics, song, or SFX stream was found there: 32 byte probes of the original stream
starts found nothing, except the starts of blocks unchanged in the first 1 MB. Only
11 `DD 5C` LZSS markers appear, against 7 in the original, consistent with chance,
not relocated streams. It does hold new code: the DMA hooks and the two redirected
interrupt vectors all point into it. It also holds the relocated art: new sprite
and tileset streams at `$310000`-`$339C48` and new terrain programs at
`$340000`-`$35BE01`, see the art section below.

## Game art: how much changed

Dayset says they changed a lot of game art. The bytes agree, with one
correction: the new art lives in the extra 3 MB, not in the first 1 MB.
In the first 1 MB, art only lost bytes. Per bank, split into identical,
wiped to `0xFF`, and replaced with new bytes in place:

- Sprites (`$B86AE`, 90 records, 81,830 bytes compressed): 8.2%
  identical, 91.8% wiped, 0.0% replaced in place. But the record table
  was rewritten: 80 of 90 entries now point past 1 MB, to `$320000`-
  `$339C48`, where all 80 streams decompress to 1,184 bytes each of new
  art, 94,720 bytes total. Median similarity to the original is 13%,
  67 of 80 records are under 25% identical, and no record kept its
  original palette. The 10 untouched records are all-zero empty slots.
- Tilesets (`$96120`, 62 records, 140,066 bytes): 79.5% identical,
  20.5% wiped, 0.0% replaced in place. 53 records intact. 7 records
  (2, 3, 7, 37, 38, 39, 40) were repointed to `$310000`-`$31980E` and
  redrawn, 43,776 decompressed bytes of new art. 6 records (18, 20, 27,
  28, 29, 30) were wiped with no replacement, 41,632 decompressed
  bytes of tilesets gone.
- Terrain: family 1 is 100% intact. Family 2: 419 of 768 streams
  repointed to `$340000`-`$35BE01` and redrawn (416 of 419 differ in
  their first 64 bytes), 349 intact. No dead terrain streams: every
  wiped family-2 stream was repointed.
- Maps: 100% identical (109,468 bytes). Palettes: 7 of 31 changed.

Concrete examples: `$96120` rec 37, the largest tileset (586 tiles),
now at `$316000`, decompresses to 18,752 bytes only 5% identical to the
original. `$B86AE` rec 0, the face portrait, is new art 37% identical
with a new palette. `$96120` rec 20 (399 tiles, 12,768 bytes) is gone
entirely, no replacement. Untouched: rec 0, the font and UI set, and
rec 6, the terrain tiles.

One wrinkle: the four repointed `$96120` entries 37-40 carry the
compressed size in the length field (12,458 for rec 37) instead of the
decompressed size the original table always held (18,752). The streams
themselves are valid and decompress whole, but whether the game loads
them whole depends on which length the loader trusts, which was not
traced.

Total new art: about 138,500 decompressed bytes of sprites and
tilesets, plus 419 redrawn terrain programs. Total art deleted with
no replacement: 6 tilesets, 41,632 decompressed bytes.

## String changes

Raw string counts are mostly noise, binary data reads as random printable runs:
original 14,133 occurrences and 10,431 distinct strings, hack 32,489 and 23,707,
with 2,623 gone and 15,899 new. Gone: the title and serial strings, and strings
inside the wiped song and SFX data. New: the `RING OF PERFECTION` title and `GM
ROPREMIX-01` serial, the full ASCII set in order (a font or glyph pattern), and long
punctuation runs from tile data. Dialogue is unchanged: the dictionary blob, offset
table, and word arrays are byte-identical, except the 3 records noted above.

## Spot checks

- Z80 sound driver blob (`$0EBB6E` to `$0ED0E4`): not identical, all 5,494
  bytes are `0xFF` in the hack. The `SHayes1991` signature occurs nowhere
  in the hack. There is no audio driver.
- Songs: 63,924 of 63,926 bytes changed, 99.8% `0xFF`. SFX payload 100%
  `0xFF`. The SFX record table itself is unchanged, but the payload it
  points to is gone.
- Code: 96.24% identical. Per-routine numbers mislead, because data sits between
  code symbols: `joypad_queue_pop` shows 39,691 changed bytes in its span, but the
  routine itself is byte-identical, the changes are the wiped SFX payload right after
  it. Same for `snd_sfx_muted`, whose span covers the wiped driver and songs.
- Small routines rewritten: `eeprom_write_byte` (319 of 328 bytes) and
  `eeprom_read_block` (205 of 218), `gfx_set_tile_vram_addr` (197 of 208),
  whose hack version references the VDP data port directly, and
  `map_grid_dump` (318 of 326), whose format string was overwritten with
  binary data. The EEPROM rewrite plus the header `RA` declaration say the
  save path changed to SRAM.

## Sprite stability: does the bigger ROM help?

Dayset's idea was that the bigger ROM may improve sprite stability, but the
bytes do not support it.

- The sprite write routines are byte-identical: `vdp_sprite_entry_write`, `clear_sprite_attr`,
  `sprite_write`, `sprite_set_link`, `sprite_grid_write`, `sprite_write_block`, and the
  decompressor `vdp_lzss_decompress`, all zero changes.
- The DMA and VDP upload routines were hooked: `vdp_ctrl_write`, `dma_upload`,
  `vdp_dma_copy`, `vdp_dma_fill`, `vdp_write_block`, and `vdp_set_scroll` now
  start with jump or call stubs to new code in the extra 3 MB (targets
  `$1B1FF8`, `$1B2004`, `$1F6E98`), which is not disassembled, so its effect
  is unknown.
- The VBlank vector at `$0078` now points to `$003CEC20` in the extra 3 MB,
  and the level 4 vector to `$001B217E`. VBlank is where sprite updates
  happen, so this could plausibly touch sprite timing, but the handler code
  is undisassembled.
- `world_sprites_setup` has 132 changed bytes, but the first sits 893 bytes
  into its span in a repeating 5 byte table pattern (`B9 00 01 1B D8` became
  `71 4E 71 4E 71`), which reads as table data inside the span, not the setup
  code.
- The sprite art IS new, but it does not help stability. All 80 `$B86AE`
  sprite records were redrawn and moved to `$320000`-`$339C48` (see the art
  section): median 13% identical to the original, no identical palettes. The
  format is unchanged, 36 tiles per record, same 48x48 layout, same loader,
  same sprite code, so the per-frame sprite load is structurally identical.
  New pixels cannot change stability. Map chunks and terrain family 1 are
  identical, and the changed graphics blocks in the first 1 MB were wiped
  to `0xFF`, not replaced in place.
- The 4 MB size alone cannot improve sprite stability: the Genesis limits of 80 sprites
  and 20 per scanline are hardware, and the data driving them is the same or less than the
  original. What would settle it is running both ROMs in an emulator on the same scene
  and counting flicker or dropped sprites.

## What is still unknown

- What the extra 3 MB code does (DMA hooks, VBlank and level 4 handlers, new
  code in the old padding area). Needs disassembly.
- What the new non-filler content in the extra 3 MB is. It is half the extra
  area and matches no original data.
- Whether the hack runs, and what it looks and sounds like. Needs an emulator
  run. With no driver and no songs, it is silent at best.
- Which words changed in the 3 touched dialogue records, and what the entity
  template word `0x0002` to `0x1603` means.
- Why three location song bytes changed from 13 to 1 when every song is wiped.
