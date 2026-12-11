# Ring of Perfection hack (toby v4), analysis

## What it is

A fan hack of Rings of Power by toby, version 4. The ROM is 4,194,304
bytes, MD5 `7ae0e32e32760f35d23255945c5d20fd`, header name
`RINGS OF POWER: THE RING OF PERFECTION`, serial `GM ROPREMIX-01`.
The original ROM it derives from is the verified dump, 1,048,576
bytes, MD5 `30c18fdbe2183f64702ae9f1a45d63f9`.

## The ROM is NOT in this repo

No `.gen` file is committed here, neither the hack nor the original.
The local copy kept for analysis lives outside the repo at
`~/workspace/rop-work/rom-variants/ring-of-perfection-toby-v4/`.
Anything in these docs about the hack must be re-checked against
that file or the original ROM, never against a copy in the repo,
because there is none.

## What is in this folder

- `COMPARISON.md`: byte-level comparison of the hack against the
  original, mapped onto the region table. Headlines: 32.91% of the
  first 1 MB changed, the 68k code only 3.76%; audio wiped (Z80
  driver, songs, SFX all `0xFF`, the hack is silent); art redrawn
  and repointed into the extra 3 MB (all 80 sprite records, 7
  tilesets, 419 terrain streams); maps and dialogue byte-identical;
  save path changed from EEPROM to SRAM; level 4 and VBlank vectors
  redirected into the extra 3 MB.
- `STREAMING.md`: why the hack's cell streaming holds without
  glitches. The original uploads map tiles from the main loop at an
  arbitrary scanline; the hack NOPed that upload out and uploads
  only inside a new VBlank handler at `$3CEC20`, with DMA setup
  masked and DMA busy polled. The redrawn terrain programs are not
  cheaper (+1.7% bytes, same profile), so cheaper terrain is not
  the reason. The docs do not use the term "dirty cell"; the
  mechanism is the redraw-flag system, `ram_redraw_map_chunk`
  (`$FF0098`) plus the 32x32 grids.

## What is still open

- Emulator test: run both ROMs on the same movement path,
  frame-stepped, and count torn frames. Pending, not yet run.
  Different startup intro scenes (Dayset, 2026-12-11): the
  Perfection ROM's intro scenes differ from the original's. This
  matters for emulator work, since the boot-to-gameplay sequence
  differs between the two ROMs, so a shared input script must
  account for it.
- Disassemble the extra 3 MB code: VBlank handler `$3CEC20`,
  level 4 handler `$1B217E`, the DMA hooks, the `$3CFxxx` staging
  helpers, the RAM code at `$FFF46` and `$FF584`, and the `$111A50`
  alt renderer.
- The 6 dead tilesets (`$96120` records 18, 20, 27, 28, 29, 30,
  41,632 decompressed bytes gone, no replacement): unused by the
  hack's game flow, or breaking scenes that load them.
- The `$96120` length-field wrinkle on records 37-40: the table
  carries the compressed size instead of the decompressed size the
  original table always held. Whether the loader trusts the table
  length or the stream header was not traced.
- Which words changed in the 3 touched dialogue records, and what
  the entity template word `0x0002` to `0x1603` means.
- Why three location song bytes changed from 13 to 1 when every
  song is wiped.
