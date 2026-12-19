# #037 frame test — why the smooth-move patch teleports (2026-12-14)

## Plain verdict

**The patch never moves the map.** The scroll registers step 1 px/frame
exactly as the 2026-11-09 register trace showed, but in the overworld
layout those registers do not control the map. The isometric map diamond
is drawn on the **window plane**, which has no scroll. What the patch
actually slides is the frame/border and the GOLD/TIME text (plane B)
around a perfectly static map; when the delayed DMA finally runs, the
map jumps a whole cell at once. That is exactly what Dayset reported on
2026-11-10: "the map was not scrolled — more like teleported, no
sub-cell movement at all." She was right; the register trace was
measuring the wrong thing.

## Method

stable-retro (Genesis Plus GX) via `tools/md_run.py`, consecutive
rendered frames, patched vs unpatched, same input route (boot prefix
from `tools/playtest_route_walk.txt`, then held directions). Patched ROM
built in `/tmp` by applying `patches/smooth-move/
rings-of-power-smooth-move.ips` to the original (result MD5
`3676f49a4a2dfcf7ff70a323a5bef298`, matching the patch README; original
MD5 `30c18fdbe2183f64702ae9f1a45d63f9` unchanged; no ROM committed).
On-screen translation measured by exhaustive shift search (mean abs
diff over a crop, shifts −10..+10 px) on three regions: map centre
(x 90–200, y 70–140), GOLD/TIME HUD text (x 25–105, y 175–205),
portrait (x 245–305, y 165–215).

## Evidence

### Horizontal step (west, camera 110→109, interp total 8 px)

Base frame 3967 (step 0) vs interp frames, patched ROM:

| frame | patch step | map centre best shift (err) | HUD text best shift | portrait |
|---|---|---|---|---|
| 3968 | 1 | (0,0) err 0.0 | dx +1 | static |
| 3970 | 3 | (0,0) err 0.0 | dx +3 | static |
| 3972 | 3 | (0,0) err 0.0 | dx +3 | static |
| 3974 | 5 | (0,0) err 0.0 | dx +5 | static |
| 3976 | 7 | (0,0) err 0.0 | dx +7 | static |
| 3977 | finish | (0,0) err 0.0 | back to 0 | static |

Map-centre error **0.0** at shift (0,0) on every interp frame: the map
pixels are literally identical while the HUD text translates by exactly
the patch's step counter. 15,581 px differ between base and step-7
frames, all of them outside the map diamond (border, pink surround,
HUD text) — see `docs/037-evidence/frame-interp-diffmask.png`
(magenta = changed vs base).

### Which plane is which (A-only / B-only variants)

Two byte-edited variants of the patched ROM (trampoline pushes zeroed
for one plane's H-scroll at both X-step sites, `/tmp` only):

- **Plane A scroll only:** 0 pixels differ from base at interp peak.
  Plane A is invisible in this layout (window covers it).
- **Plane B scroll only:** identical to the full patch (15,581 px,
  HUD dx +7, map static). Everything that moves is plane B.

So in layout G (docs/graphics.md §5: A `$0000`, Window `$1000`,
B `$0000`, H-scroll `$2000`, R11 `$00`, R17 `$80`, R18 `$00`): the map
diamond is on the **window plane** (unscrollable), border/pink/GOLD/
TIME are plane B, plane A is hidden behind the window, portrait/pad
are sprites. `$DC16` scrolls A and B; neither is the map.

### Vertical step (south, camera Y 125→126, interp total 8 px)

Same result on the other axis (route: L 240, idle, D 400):

| frame | patch step | map centre | HUD text |
|---|---|---|---|
| 4347 | 1 | (0,0) err 0.0 | dy +1 |
| 4349 | 2 | (0,0) err 0.0 | dy +2 |
| 4351 | 4 | (0,0) err 0.0 | dy +4 |
| 4354 | 7 | (0,0) err 0.0 | dy +7 |

Vertical movement is not "unpatched" — it is patched the same way and
fails the same way: V-scroll moves plane B, the window-plane map stays.

### Second defect: step pacing collapses under the patch

Unpatched, camera steps commit every ~24–25 frames (render-bound tick,
cf. docs/subcell.md). Under the patch, suppressing the `$1B918`
rebuild/DMA removes that pacing: on the D leg the camera committed
126, 127, 128 at frames 4346, 4348, 4349 (unpatched: 4351, 4376,
4400). Steps can commit on consecutive frames while an interp is still
running, so even the frame/HUD slide does not pace the walk.

### Register-swap fix tested and rejected

Idea: hide the window (R17 `$9180`→`$9100` at `$11EA8`/`$12CC6`) and
point plane B at the map table (R4 `$8400`→`$8404` at `$11E3C`/
`$12C9A`), then scroll B. Result (checksums re-fixed, `/tmp` ROM):
composition breaks — the map area renders as garbage stripes (the
window name table at `$1000` is not laid out with plane stride), the
GOLD/TIME text vanishes (it was plane B, now overwritten by the map
table), portrait frame empties. The layout is too intertwined for a
register swap; a real fix needs the map rendered onto a scroll plane
with correct stride/priority, or software-shifting the rendered buffer
— i.e. the big rework already scoped in the sub-cell/smooth-view
issues, not a trampoline tweak.

## Conclusion

- The 2026-11-09 measurement (H-scroll −1..−15 then 0) was accurate
  about the registers and wrong about the screen. Scroll-register
  interpolation **cannot** smooth this view; the map is window-plane.
- `patches/smooth-move/` should be treated as a documented dead end,
  not a working smooth-motion patch. Its README now says so.
- #037 stays open. The viable directions remain the ones in
  docs/subcell.md (software-rendered sub-cell offsets / fractional
  camera rework); the small-ROM smooth view remains parked per
  Dayset's decision, so no fix is built here.
