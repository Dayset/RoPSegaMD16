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
