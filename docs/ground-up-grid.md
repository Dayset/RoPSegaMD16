# Ground-up grid: the game's own art on a tile-aligned lattice (#320)

Measured 2026-12-08 with `tools/grid_atlas.py` (renders with the `$E358`
port, `tools/e358_atlas.py`; phase 0). Video: `tools/grid_video.py`.
Comparison page with ten scenes: claude.ai artifact "Ground-up grid
comparison" (Dayset's account).

## Short answers

- **What blocks the pre-drawn view is the 14-px step.** Cells step
  (14,8)/(-14,8) and one height level is 7 px, so the same cell image
  lands at 4 horizontal and 8 vertical tile phases and every overlap
  makes new 8x8 tiles. On a 16-px step with 8-px levels every cell
  starts on a tile boundary.
- **Nothing is redrawn.** Each `$E358` call is rendered once at window
  (4,4) and resampled: grid column c <- old column 97 + floor(c*7/8),
  one row up (old lattice point 14k -> 16k exactly; x0 = 97 is the best
  of the 8 phases). Flat ground is the original picture with every 7th
  column doubled. Stack layers below the top are drawn at lift 8l and
  8l+1, a raised top again at 8h-1, a top with its own one-level side
  (`$5EDC4` bit 7) at 8h and 8h+1; drawing every layer twice upward
  left 1-px seams instead (124 seam pixels in one desert window -> 5).
- **Two ROMs from the same data** (`grid_atlas.py pack`, both checked
  against the render):

| | Pack A: every tile stored | Pack B: CPU builds tiles |
|---|---|---|
| Data | 50,894 tiles (1,590 KB) + 28,071 distinct 4x4-tile blocks (877 KB) + 169 KB tables = **2.58 MB** | 6,470 kit tiles x 64 B (pixels + nibble mask, 404 KB) + 990 piece records (40 KB) + index (7 KB) = **0.44 MB** |
| ROM | ~3.6 MB: a 4 MB cart | ~1.45 MB: the 2 MB board |
| Runtime | streams tiles from ROM as the pre-drawn view does now | lays each new tile from its pieces (2.85 on average, 20 at most; ~520 cycles each), ~1 frame per cell walked, ~6 frames for a new screen |
| Tile ids | u16 (the old geometry needs u24: 135,636) | kit ids u16 |

  Map blocks: 4x4 tiles give the smallest maps (1,045 KB with tables;
  8x8: 1,167 KB; 16x16: 1,449 KB).

## Numbers

| | Old geometry (pre-drawn view) | Grid |
|---|---|---|
| Overworld distinct tiles | 75,309 | 29,767 |
| Big rooms (22) | 33,014 (per room 1,753 mean / 2,833 max) | 13,404 (836 / 1,625) |
| Small rooms (153) | 38,830 (384 / 639) | 15,859 (212 / 424) |
| Whole world, global union (with blank) | 135,636 | 50,894 |
| Per overworld screen, 2,000 random: mean / p99 / max | 727 / 1,076 / 1,092 | 462 / 815 / 868 |
| Screens over 800 | 48.4% | 1.6% (368-px window, same world area: 8.6%) |

Match after undoing the stretch: 86.2% of all overworld pixels
identical; per scene, letting each 16x16 block shift for height: forest
95.7%, lake 94.7%, mountains 89.0%, desert 88.3%, opening road 86.1%,
swamp 79.7%, town 75.1% (tall stacks shift 1 px per level).

## World animation budget (`grid_atlas.py anim`)

- 172 animated top streams. Those whose phase change is only among the
  blues (0, 1, 2, 4) are covered by the decided palette swap. Shore foam
  (`shore`, mostly-blue pieces) and the rest (`tile`: fire, flags,
  fountains, braziers, sea creatures; 37 streams) need tile frames.
- `tile` pieces touch 10.8 tiles on a mean overworld screen, 105 at p99,
  176 at most (34% of screens have any). Big rooms 85 mean / 461 max,
  small rooms 13 / 183.
- Frames swapped in place (one VRAM copy, the next frame uploaded when it
  changes): no extra VRAM, at most 176 x 32 = 5.6 KB of DMA per change,
  inside one VBlank.
- Frames kept resident: 4 frames -> screens 494 mean / 1,025 p99 / 1,238
  max (8.3% over 800, 0.1% over 1,150); 8 frames -> 537 / 1,443 / 1,838.
- With shore foam as tile frames too: 115 mean / 345 p99 / 419 max per
  screen; 13.4 KB of DMA at most per change (two VBlanks).
- ROM: Pack B adds about 10 kit tiles (640 B) per animated piece per
  extra frame; Pack A adds every stored tile that holds an animated piece.
- The art for frames 3+ does not exist: the game has two phases.
- Done (#330, fire/flags/fountains/waterfalls): a position whose tile differs
  between the game's two phases gets an id of its own after the shallow
  tiles (`ow_atlas.fire_ids`; frame 0's pixels, partner = frame 1's tile id
  in a table at `ATL+754`, first id at `ATL+750`). `ta_shim` swaps the
  resident slots every 20 frames with the shallow water (20 uploads and up
  to 240 slots scanned a frame, so a big lake plus fire finishes in
  ~14 frames); `ta_tget` returns the partner tile while `TA_SW` is 1. World
  data: 4,204 such tiles (+150 KB), figure images moved to `$6D0000`. Only
  streams `anim_kind` calls `tile` take phase 1 (`grid_atlas.Grid.cells`).
  Checked in the emulator at the Fire Mountains (216,84): the flames change
  between frames; VRAM holds frame 0 or frame 1 of every resident fire tile.
- Done (#330, chests): map tile 0x107 is a closed chest, 0x108 an open one (177 cells in 34 rooms, none in the overworld). For each chest `tools/ow_atlas.py` renders its room with that one chest the other way round and keeps the tile ids that differ (about 12 a chest) in a per-area block, header `MBASE+48` -> table by area -> block (u16 chests, u16 entries, per chest x, y, open in the picture, per entry atlas row << 16 | column and chest << 24 | alt id, sorted by place). In play `ta_chest` reads 4 chests a frame with the game's own `CELLREAD`; when one is not the way the atlas shows it, `TA_CHS` / `TA_CHD` say so, `ta_look` returns the alt id (a tile of several chests: the last one that differs) and `ta_chdraw` refills the window cells. A room with no differing chest pays one `tst.w` per tile. Not handled: the 4 chests in repeated (torus) zones, and two neighbours both flipped (a shared tile shows one flip). Checked live by forcing the room (`$FF0E98`, grid struct `$FFB09C`) and flipping cell words: 4 chests open and closed again, picture identical to the start.
- Done (#345, character frames): in the pre-drawn view every character, not only the leader, now steps through its facing's 4 walk poses while it slides between cells (`td_figure`: the `TA_ON` hold on walk poses is gone); standing ones still hold the first frame of the pose (`TA_ON` phase hold kept: sprite fires and fountains: see #347). The figure image cache (12 slots, LRU, one extraction an update) copes: 8 cloned figures shuffling at once in town all drew as figures, no blobs. Checked with a cloned char struct moved cell by cell (leader route end state); the leader/pre-drawn checks are unchanged.
- Done (#347, idle phase): characters other than the leader follow the game's animation phase too (`td_figure`), so sprite fires, fountains and wings animate; the 12-slot image cache holds (8 moving figures, no blobs).

## Tried and rejected

- Ground and objects on two planes (B terrain, A the object pixels of
  each top stream over its best-matching flat ground stream; later
  terrain clears A): exact, but A+B per screen 568 mean / 1,215 p99
  against 462 / 815 on one plane. The streams have no layers inside a
  cell (215 top streams in the overworld, one image each).
- Re-cutting cells to exact 2:1 diamonds with resampled textures:
  32,345 overworld tiles, 30% of pixels changed.
- Pixel-exact occlusion layer on Plane A: +212 tiles per screen mean,
  p99 696; 36% of screens over 800. Per-tile priority is free.

## Costs

- 10 cells across a 320-px screen instead of 11.4.
- Cliffs and walls +1 px per level.
- Figures (Buc is streams `$180`-`$18F`, the base `world_vessel_grid_value`
  returns on foot; walk templates 36-39) were drawn for the 14-px grid;
  the video doubles their columns too.
- Done (#324): the pre-drawn view (SIZE 8m/10m builds) runs on the grid.
  `ow_atlas.py` builds with `GridAB` (`tools/grid_atlas.py`, `ROP_GRID=0`
  gives the old 14-px atlas); `feature.s` takes its geometry from
  `TI_CU` (128 on big builds, 112 otherwise): camera, figure x, lifts
  (`TI_CU/16` px a level) and the world-wrap lap in `ta_look`. Same
  routes on the old and new ROM: updates per second 35.8 -> 36.1
  (leader walk), 10.9 -> 11.3 (explore); room 156 and the overworld
  screens match the old picture. World data (static, no noise) 7.05 MB
  -> 4.61 MB in the existing record format; pack A's 4x4-block format
  (2.6 MB) is not wired in.
- Big build now 8 MB (#326): figure images at `$6D0000` (moved up for the fire frames, #330), HUD copy at
  `$7F0000`; `make rom FEATURES=topdown SIZE=8m` boots to the same
  picture as the 10 MB one. A 4 MB cart needs pack A's block format and
  fewer figure images (data 4.61 MB: tiles 1.70, records 2.91; figures
  0.97).
- Water shimmer (#330): shallow-water tiles (any blue, at least one 4, no more 1s than 4s) are the last tile ids (`SHAL`, header `MBASE+36`); every 20 frames `ta_shim` flips `TA_SW` and re-uploads the slots in use with colours 2/4 swapped (`ta_shal` in `ta_tget`), up to 6 a frame, so it ripples in. No palette line is free (line 0 world, 1 frame/HUD, 2 menus, 3 portraits), so the tile data changes, not the palette; no extra VRAM. Deep sea stays still. Checked: a static screen differs between phases only in 2,140 lake pixels, colours (0,100,200) <-> (0,168,232), period 40 frames. `ROP_SHIMMER=0` turns it off.
- Lead: the camera's signed word compares in `td_iso_cam` wrap at 32768
  units: cell 256 now (292 before).

## Contradiction kept

The stream images show terrain class 19 as cactus desert (`$6C`/`$6D`),
class 4 as rocky peaks (`$2F`) and class 8 as conifers (`$54`/`$55`);
`docs/logic.md` names 19 mountains, 4 forest, 8 swamp (from walkability
and cost). Not checked in play.
