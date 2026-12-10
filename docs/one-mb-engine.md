# Smooth iso view in the original 1 MB: a from-scratch design (#336)

Branch `gh-336-1mb-grid-engine`; measured 2026-12-08 with `tools/grid_kit.py`
(data) and `tools/grid_atlas.py` (the grid render it is checked against).
The engine runs as a stand-alone demo ROM (below); the game's 1 MB build with it is cards #337-#339.

## Idea

The original draws 100 cells with a threaded decoder every tick (26 frames).
Here nothing is decoded while walking. Art is cut once on the 16/8 grid
(`docs/ground-up-grid.md`), every cell image starts on a tile boundary, so a
cell piece is a short list of 8x8 tiles. A height stack is the same piece 8 px
(one tile row) higher per level. The CPU lays kit tiles on the screen tiles that
enter the window, in painter order (`dst = dst & ~mask | pixels`), and the
existing pool (hash a tile, reuse its VRAM slot, upload new ones) does the rest.

## Data (`grid_kit.py build` -> `build/grid_kit.bin`, 185,560 B)

- 589 pieces: the (stream, path) pairs of the 342 terrain streams the world
  uses (overworld + 175 rooms). Every lift variant `Grid.lifts` draws is merged
  into one image; a layer is drawn once at `Y - 8 * level`.
- Kit: 4,957 distinct tiles x 32 B (4 bpp; a pixel is opaque when it is not 0:
  true for all 414,080 pixels of the old pack B, so no mask is stored). Flip
  merging saves 19 tiles; a lossy 4-pixel merge saves ~19% (not used).
- Records: 5,848 tile uses x 4 B (kit id, row, column) + index (stream * 2 +
  path) = 26.9 KB. Format in the `grid_kit.py` header.
- Check (`grid_kit.py`, numpy model of the composer): overworld **99.46%** of
  20,222,377 painted pixels equal the grid render, big rooms 98.81%. What
  differs is the 1-px lift rows of tops with a side (`$5EDC4` bit 7).

## CPU (model: one blit = one kit tile laid on a screen tile)

- Around the overworld spawn a 42x28-tile window takes 3,513 blits (2.99 a
  tile, at most 10); one new column 74, one new row 104.
- At ~560 cycles a blit (8 longs, mask from the pixels) that is 0.33 frame a
  column, 0.46 a row, ~15 for a whole window (a scene change), against 26
  frames a picture for the game's decoder. An estimate from counts, not a
  run: cards #338 and #339 measure it.

## 1 MB budget (`grid_kit.py build`)

| | bytes |
|---|---|
| World terrain streams the kit replaces | -65,912 |
| Padding left after the 1 MB build's blob | 213 |
| Graphics re-coded per record with a zlib-class codec (`$96120`, `$B86AE`, `$43850`: 331,364 -> 260,057) | -71,307 |
| Kit file, raw | +185,560 |
| Kit file, tiles in `$DD5C` blocks of 64 tiles (the game's own decoder) | +119,356 |

- Raw kit: 119,435 short, 48,128 short even with the re-code. Does not fit.
- Packed kit + re-code: **+18,076 slack**, minus the 68000 code (composer,
  inflate, block cache; ~4-6 KB, not measured).
- Without the re-code the packed kit is 53,231 short. Dropping rare screens
  gives tens of KB, not 53: the whole portrait set is 82 KB.
- The 154 KB of other streams (figures such as Buc) stay; so does the game's
  own `$E358` for combat arenas and anything the world kit does not cover.

## What has to exist (cards)

1. #337 re-code the graphics tables: inflate in 68000, `$DD5C` hook (type flag
   in the length), table repack in `tools/build_assets.py`. -71 KB.
2. #338 composer: kit blocks in a RAM cache, tile blit, hash pool; run in the
   emulator, count frames.
3. #339 wire it into the pre-drawn view engine (`ta_*`: `ta_look` / `ta_tget`
   become "compose this tile") and a `SIZE=1m` build with the data layout.

## Open

- Occlusion in front of figures (the pre-drawn view stores 0.2-0.7 MB of depth
  tables): the composer knows each piece's cell and level, so depth can come
  from them; not designed yet.
- Tile animation frames and the shallow-water swap (#330) on composed tiles.
- Kit block order for cache locality (ids are in first-use order now).
- A 2 MB board needs none of the re-code: raw kit, 185 KB, fits at once.

## Demo ROM: the engine running (`tools/kit_demo.py build`, `tools/kit_demo.s`)

`build/kit-demo.rom`, 218,568 B (kit 158,624, records 33,996, cell table 4,958,
map 8,192, Buc 8,192, code ~3 KB). Not the game: a 64x64-cell region of the
overworld, a scripted walk (Buc through the harbour town, 24 frames a cell,
camera glide 1 px a frame), Buc as a 4x4 sprite without occlusion. Everything
else is the design: a 44 x 31-tile ring on Plane A, one VRAM tile per ring cell,
a new column or row composed from the kit in painter order (`dst & ~mask |
pixels`, mask from the pixels) and sent to VRAM when the camera crosses a tile.
Records are sorted by column with a 16-byte column index, so a column job reads
only the entries of its column.

Measured in the emulator (Genesis Plus GX, `tools/md_run.py`), 240 frames of the walk:

- Terrain **pixel-exact** against the numpy composer on 240 of 240 frames
  (Buc's sprite box excluded); the screen changes on 239 of 239 frame pairs;
  the camera moves at most 1 px a frame on either axis.
- 28 jobs in 240 frames (one column or row each), longest 9 frames, 141 frames
  of the 240 spent composing (59% of the CPU). The model above (0.3-0.5 frame a
  job) was too low by ~10x: the scan over cells and entries, not the blits,
  costs the time (the rows scan every entry of every piece in their band). The
  ring's margin (1-2 tiles = 12-24 frames of walking) absorbs it; at the path's
  closing jump (cell (122,111) back to the start) 20 frames are stale, which
  is the demo's loop, not the engine.
- Frame budget left for game logic: about 40%. The game's own decoder keeps the
  render busy 233 of 240 frames (97%) on the 1 MB build.
- The column index costs 9.4 KB: the 1 MB budget with the packed kit and the
  graphics re-code drops from +18 KB to about +8 KB slack.
- Not done in the demo: occlusion of Buc by terrain in front, tile sharing
  (a hash pool), animation frames, the game's own cell lookup (the demo
  reads a flat map), the graphics re-code, the packed kit.

## In-game integration (#339): what is settled, what is not

Settled (measured against the 8 MB atlas engine as oracle, `tools/kit_oracle.py`, `tools/kit_data.py`):

- Plane-grid geometry: with the scroll registers moved by 6 px (H: `-IGX + 6`) and 1 px (V: `IGY - 7`),
  the kit needs no padding. A piece tile (r, c) of a layer at level `lev` of cell (wx, wy) is ring tile
  column `2(wx-wy) - 6 + c`, row `(wx+wy) - 11 - lev + r`. Kit stays 4,957 tiles / 5,848 uses.
  Kit composition vs the atlas picture: 98.0% equal pixels (kit vs the grid render 98.5% in a house-heavy
  window; the atlas itself is lossy).
- `feature.s`: `TAENG` is now the flag for the pre-drawn engine (`ta_*`), set by `SIZE8M` or `KIT`; the 1 MB
  build is byte-identical (md5 588b87e4...). `FIGIMG` stays 8 MB only.
- Cell word -> parts needs no table: `cell_calls` is a pure function of the word and `DESC2[stream]`.
- Map reads: `CELLREAD` costs ~2.5 kcycles (4 divides + chunk lookup). The composer needs its own reader:
  geometry at `ram_map_grid_base` (+0 W, +2 H, +4 chunk edge, +6 chunks per row), chunk pointers at
  `$FFA896 + 4*id` (`map_chunk_load_buf` loads on a miss), cell = `ptr[(y%CS)*CS + x%CS]`.

Not done (needs the composer in 68000 inside `ta_*`, then the 1 MB squeeze):

1. Swap `ta_fcol`/`ta_frow`/`ta_fill` for composer jobs (tiles hashed into the existing slot pool, 32-bit pixel
   hash as id), `ta_want` without the atlas header, `ta_occ`/`ta_vstream`/`ta_shim` off, walk pace 24 frames.
2. Scroll/window shift (6, 1) in `td_iso_scroll`, `ta_stream`, `ta_clamp`.
3. Ring wider/taller than the screen (jobs take 2-7 frames, no margin at TA_H = 28).
4. 1 MB layout: #337 recode, packed kit with a block cache (RAM for the cache is the open problem), `ta_*` code
   is ~13 KB against the ~8 KB slack in the budget above.

## 1 MB build (KIT1M)

`ROP_DEFINES=KIT1M=1 python3 tools/build_rom.py FEATURES=topdown --size 1m`

The room for the kit comes from three places:

| Source | Bytes |
|---|---|
| Graphics records as raw DEFLATE, with a 68000 inflate (#337) | 72,758 |
| 341 world terrain streams removed, only the pre-drawn view uses the kit (`tools/stream_trim.py`, ti_e358 skips them) | 65,910 |
| Padding regions | about 11,700 |

The kit itself takes 119,820 bytes.

How the kit is stored (`tools/kit_blob.py` `kit1m`):

- Tiles that differ by 8 pixels or fewer are merged, and the more-used tile is kept.
- Tiles with 4 colours or fewer are stored as 2 planes plus a palette, 18 bytes each.
- Masks are computed rather than stored.

The composer keeps 62 decoded tiles in the LZSS ring buffer. The buffer is cleared after each graphics decode.

The A+B+C view switch is off, because the other views need the removed streams.

Measured on a 1,450-frame walk, same route length:

| Build | Still while walking | Lag of 2 px or more | Longest stall |
|---|---|---|---|
| 1 MB | 597 frames | 163 frames | 23 frames |
| 2 MB | 417 frames | 209 frames | 32 frames |

Known costs of the 1 MB build:

- Loads are about 2.2 times slower.
- A full refill on area entry takes about 160 frames.
- The tile merge is lossy.
- Water does not animate.

## Original look (ORIGV): fixed diamond hole

`ROP_DEFINES="KIT1M=1 ORIGV=1" python3 tools/build_rom.py FEATURES=topdown --size 1m`

What it does:

- The world is composed as in KIT1M, on Plane B (table `$0000`), in a 38 x 22 window. The game's frame (record 9 words, record 6 tiles at 436) fills the full-screen window plane. The world shows only through the frame's fixed diamond hole. The HUD, pad, gauges and compass stay as the game draws them.
- `kc_mtab` (built by `tools/kit1m.py` from the ROM) gives the hole's span per screen row. `kc_mrng` turns it into plane-column ranges per window row (`KMR`), with a 3 px margin (8 px on the dragon) for the camera's next move. Cells outside the ranges show the blank tile.
- Two-tier slots: cells in the hole use their slot (`TA_RC`). Cells outside only keep it (`TA_UC`, generation in `TA_CG`/`TA_GN`). A new tile takes an unused slot first, else one only kept tiles hold. A kept tile that was taken is composed again when its cell enters the hole (`kc_need`, `$FFFE`).
- The mask follows the camera in VBlank (`kc_vmask`). It does not run while the main thread holds the slot tables (`TA_LOCK`). Composition runs unlocked (`kc_runu`), and new strips are filled before old ones are dropped. While the tables are locked, `ta_clamp` keeps the camera within the margin.
- Cells that leave the window are blanked, so no terrain is left under the HUD text.

Measured (explore route, frames 3400-5400, every 10th frame; patchwork build → this build):

| Artifact | Before | Now |
|---|---|---|
| Blank (pink) cells in the hole | 745 in 105 frames | 15 in 10 frames |
| Wrong tiles in the hole | 1733 in 149 frames | 69 in 14 frames |
| Camera stops mid-motion | 108 | 112 |

Free slots ran out in 774 of 5600 frames before (the window's distinct tiles reach 640-660, with 636 slots). With only the hole's cells using slots, about 500 are used.

Second pass (walk, VRAM, figures):

- 679 slots: the H-scroll table's unread tiles 273-287 and the window table's unshown column 48-63 tile in each row (`131 + 4r`) join the bank (`ta_vt`). Two more figure images (Buc's walk frames stay cached) sit in the H-scroll table's 257-272 and the window table's unshown rows 240-255 (`td_slot`, `TD_NFCV` 10). Neither region is written while the view is on (checked every 2nd frame on both routes).
- The walk is slower: 18 frames a step outdoors and 12 in rooms (it was 10 and 8). The camera's glide lasts as long as the game's ticks really take (`TD_GLD`), so steps run into each other. Outdoors the camera follows the leader (`ta_rub`). In a location it keeps the game's window, so the view stays put as in the original.
- Prefetch picks the strip the window needs first, using ORIGV's own window edges. `kc_blit` copies fully opaque kit tiles straight (flag in the cache key) and has no divide.
- A step not yet taken by the game stops 96/256 of a cell in (64 from rest). Before it was 192, so Buc went 3/4 of the way into walls and lakes before sliding back.

| Measure (explore route) | Previous demo | Now |
|---|---|---|
| Blank / wrong cells in the hole (3400-5400, every 10th frame) | 745 / 1733 | 0 / 0 |
| Walk steadiness (spread of the camera's 8-frame travel) | 0.67 | 0.50 |
| Furthest into a refused cell | 185/256 | 87/256 |
| Frames with no free slot | 774 of 5600 | 0 |

Left: after a message closes, the game leaves blank words where its box was until it redraws the frame. Terrain at the hole's bottom edge can show through them for a few frames.
