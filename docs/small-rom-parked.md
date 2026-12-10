# Small ROM (1 MB class): parked (2026-12-10)

Dayset's call after comparing the builds: the smooth view looks poor in
1 MB while 4 MB and 8 MB look right, and more effort on 1 MB is not buying
closeness. All smooth-view work goes to the big (8 MB grid) ROM.

## Why

- The limit in 1 MB is 68000 compute, not tile count. Building tiles at run
  time (kit composer, block cache, pool) costs more cycles than a walking
  frame has; the last rounds of tuning (two-tier slots, fixed diamond hole,
  slower steadier walk) moved it very little.
- The ground-up grid (16/8 lattice, the game's own art) cut the world data
  a lot, but not the per-frame composition cost, so the 1 MB picture stayed
  short of the pre-drawn one.

## What stays

- Branch `gh-336-1mb-grid-engine` (KIT1M and ORIGV builds, composer, DEFLATE
  graphics) and its PR #342 stay open and unmerged. Nothing on it is lost;
  `ROP_DEFINES="KIT1M=1 ORIGV=1" ... --size 1m` rebuilds the ROMs from it.
- `main` keeps the byte-identical 1 MB original build (`make check`).
- Issues #329, #333, #336, #337, #338, #339 are parked: no work unless Dayset
  assigns one by name.

## What moves on

- Fire, flags, fountains, braziers, waterfalls, chests and character walk
  poses are done on the big ROM only (#330, #345); see `docs/ground-up-grid.md`.
- Open big-ROM work is tracked in GitHub only: #330 (terrain-class check in
  play, idle-phase sprites, chests in repeated zones), #328 (4 MB cart),
  #289 (jitter), #284 (hardware / BlastEm run).

## To reopen

Only with a way to build the picture without the per-frame composer (for
example a block format the 68000 can copy, not compose) that a 1 MB budget
can hold. Measure the walking-frame cost first.
