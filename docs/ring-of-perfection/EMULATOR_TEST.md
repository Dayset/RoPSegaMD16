# Emulator test: dirty-cell streaming, original vs Ring of Perfection

Date: 2026-12-11. Local analysis only. Neither ROM was modified.

## Verdict

Yes. The hack's streaming holds without glitches where the original tears.

- Original, overworld: 12 of 12 scroll events torn (100 percent).
- Hack, desert and nearby ground: 0 of 516 scroll events torn (0 percent).

The VBlank-upload mechanism works as the code reading claims. The original uploads map tiles from the main loop at an arbitrary scanline, so when its camera jumps a cell the top half of the screen shows the new scroll position and the bottom half still shows the old one. The hack uploads only inside VBlank, so its frames are always consistent top to bottom.

## Does the hack run

Yes. It boots, reaches free gameplay, and plays. Differences from the original on the way in:

- Title menu has no CONTINUE (START, INTRO, CITIZENS, CREDITS). A selects START.
- Answering the opening guard question starts a scripted auto-battle against two bears. Left alone it plays out and ends with "BATTLE SUCCESSFUL. You earned 6 experience per person. You also captured 20 gold pieces." Gold goes from $1000 to $1020. Mashing A during the battle freezes it, so the battle must be left alone to resolve.
- The hack is silent. No music or sound effects were heard at any point, matching the comparison finding that the Z80 driver region and all songs are wiped.
- The save path is SRAM, not EEPROM. No save/load was tested in this run.
- No crash or hang in either test run. The hack did hit one random encounter (a battle start in loc 21), which is normal gameplay, not a crash.

## Results

Both ROMs ran the identical movement pattern, frame stepped at 60 fps, every frame captured and scored.

### Short run: 1940 frames (about 32 seconds)

| ROM | Area | Scored frames | Scrolling frames | Torn frames | Torn share of scrolling |
|---|---|---|---|---|---|
| Original | Overworld, mode 1 | 153 | 5 | 5 | 100 percent |
| Hack | Desert loc 22 to loc 21 | 1184 | 498 | 0 | 0 percent |

### Long run: 3880 frames (about 65 seconds, movement pattern run twice)

| ROM | Area | Scored frames | Scrolling frames | Torn frames | Torn share of scrolling |
|---|---|---|---|---|---|
| Original | Overworld, mode 1 | 370 | 12 | 12 | 100 percent |
| Hack | Desert loc 22, loc 21, loc 159, overworld | 1244 | 516 | 0 | 0 percent |

The original tore on every single scroll event in both runs (5 of 5, then 12 of 12). The hack tore on none in either run (0 of 498, then 0 of 516).

## What a torn frame looks like here

Every torn original frame has the same signature. One half of the screen shifts by (14, 8) pixels and the other half stays at (0, 0), a deviation of 14 pixels. (14, 8) is one isometric cell step: the isometric tile is 28 by 16, so crossing a cell boundary moves the view 14 pixels across and 8 down. In 11 of the 12 long-run tears the top half had moved and the bottom had not. In 1 (frame 2316) the bottom had moved and the top had not. The upload lands mid-frame, so whichever half the beam has already passed shows the new scroll position and the rest still shows the old one. The residual error is also high on both halves (mean absolute difference about 190 to 350), because the tiles are half redrawn, not cleanly translated.

The hack's scrolling frames all have matching halves: typical shifts are (1, 0), (0, 1), (1, 1), (2, 0), the same in the top and bottom half, deviation 0. A few frames show a 1 pixel disagreement (deviation 1), which is below the tear threshold and comes from the walking sprite, not a scroll seam.

Two frames the detector first flagged on the hack (1746, 1747 in the short run) are not tears. They are the start of a random-encounter battle in loc 21: the screen changes to the battle arena, the pixel change count jumps to about 38000, and the shift estimate becomes meaningless (minus 108, minus 31). The final detector excludes scene changes like that (see Method), and the long run confirms 0 tears even with a battle and location changes in it.

## Method

### Harness

Genesis Plus GX via stable-retro (Python), frame stepped headless, no X display. Runs need `PYTHONPATH=/home/hatch/.local/lib/python3.12/site-packages`. Driver: `emulator/final_test.py` in this directory. It steps the ROM one frame at a time, reads RAM each frame (mode at $FF00AE, location at $FF0E98, camera cell at $FF0E8E/$FF0E90), saves a screenshot every 240 frames, saves every torn frame, and writes `frames.csv` plus `summary.json` per run.

### The overworld is mode 1, not a loading screen

This took the longest to pin down. The original's locations (Academy grounds loc 15, pond loc 13, town loc 30, mountains loc 5) are all small fixed-view maps: the camera never scrolls there, so no scroll tear is possible and a test there is vacuous (0 scrolling frames in every attempt). The scrolling ground is the overworld, and the overworld is mode 1 ($FF00AE == 1, the value logic.md gates the statue summon on), with location 65535. Early runs treated mode 1 as a loading transition and pressed B to skip it, which fast-forwarded Buc straight through the overworld into the next town. The final driver accepts mode 1 and mode 2 as gameplay and only recovers with a B press when the mode is neither. A location transition still needs a button press to complete, and the driver presses B then, but it never compares frames across a mode or location change.

### Torn-frame detector, final version

A frame is scored only if the screen actually changed versus the previous frame (more than 200 differing pixels), the game is in gameplay (mode 1 or 2), and it is not the first frame after a mode or location change. The map area (rows 32 to 176) is split into a top half (rows 32 to 104) and a bottom half (rows 104 to 176). For each half the shift (dx, dy) that best aligns it with the previous frame is found by FFT phase correlation, refined by mean absolute difference in plus or minus 2 pixels around the correlation peak. Phase correlation catches both the hack's smooth 1 pixel scrolls and the original's 14 pixel cell jumps.

A frame is TORN only when both halves report a plausible scroll (each shift within 20 pixels, each half's best mean absolute difference at most 500), at least one half actually scrolled, and the halves' best shifts differ by more than 1 pixel. The two guards matter: a shift over 20 pixels or a best error over 500 means the frame is a scene change (battle starting, location loading), not a scroll, and it is excluded. An earlier version also flagged frames where one half's error was much worse than the other's; that fired on Buc's walking sprite alone and was dropped.

Detector validation, run on saved frames before the final runs: identical frames give (0, 0) in both halves; a clean 1 pixel scroll gives (minus 1, 0) in both; a clean 16 pixel jump gives (minus 16, 0) in both; shifting only the top half by 2 pixels gives top (minus 2, 0), bottom (0, 0), deviation 2, torn; shifting only the top half by 16 pixels gives deviation 16, torn.

### Why the scroll counts differ so much

The two ROMs scroll differently, and that is part of the finding, not a flaw in the test. The original's camera only moves when Buc crosses a cell boundary, jumping a full (14, 8) pixels at once, and it does that about once every 300 frames in the overworld (5 cells in 1940 frames). So its scrolling sample is small (12 events in 3880 frames) but every event tore. The hack's camera scrolls smoothly by 1 pixel per frame, so almost every frame while walking is a scrolling frame (516 in 3880 frames) and none tore.

## Exact input sequences

Route format is one line per segment: `<frames> <pad letters>`, U D L R B C A S, `.` means no input. The same movement pattern ran on both ROMs. The prefixes differ per ROM because the intros differ (the hack has no CONTINUE and opens with a scripted battle); that is expected and recorded, not forced equal.

### Movement pattern, identical on both ROMs (`/tmp/move_test.txt`, 1940 frames)

```
300 U
200 R
80 D
80 R
80 U
80 L
80 D
80 R
80 U
80 L
80 D
80 R
80 U
80 L
80 D
80 R
```

The long run is this pattern twice (3880 frames, `/tmp/move_test2x.txt`).

### Original prefix: reach the overworld (`/tmp/ow_enter.txt`, 3610 frames)

```
1800 .
30 S
300 .
30 D
60 .
30 A
600 .
30 A
400 .
10 R
200 U
120 .
```

This boots, presses START on the title (S then D then A), answers the intro, and walks north out of the Academy into the overworld. After the prefix the state is mode 1, loc 65535, camx 111, camy 123. No settle press was needed.

### Hack prefix: reach the desert (`/tmp/hack_prefix.txt`, 12620 frames)

```
1800 .
30 S
30 A
90 .
30 A
90 .
... (30 A / 90 . repeated, A-mash through the intro and the guard question)
30 A
90 .
30 A
90 .
200 .
30 B
3000 .
30 B
600 .
300 U
1200 .
30 B
600 .
```

The A-mash answers the intro and the guard question, B answers the question, the 3000 frame wait lets the scripted bear battle play out, B dismisses the victory message, and walking U enters a location transition that B completes, landing in the desert loc 22 at frame 11134 (camx 5, camy 6). The battle must be left alone: mashing A during it freezes the game.

## VDP write log

Not available. The libretro core (Genesis Plus GX via stable-retro) exposes no VDP write log or beam-position trace, and no tool in this harness provides one. This is stated plainly, not worked around. The verdict rests on the frame analysis, which is the actual glitch measure: whether the top and bottom of a displayed frame show different scroll positions. The frame result agrees with the code reading (original uploads in the main loop, hack uploads in VBlank at $3CEC20), but the VDP timing itself was not directly logged.

## Other differences observed

- The hack is silent throughout (no music, no effects), matching the wiped audio.
- The hack's opening battle is new: the original asks the guard question and goes to a TALK menu, the hack fights two bears instead.
- The hack's title has no CONTINUE. The original has CONTINUE, START, INTRO, CITIZENS, CREDITS.
- The original's overworld walking is slow in cell terms (about 1 cell per 300 frames); the hack's desert walking scrolls smoothly every frame. This is a rendering difference, not just a speed difference: the original jumps cell by cell, the hack fine-scrolls.
- No crash, hang, wrong tiles, or missing art was seen in either test run. The hack's new art renders correctly in the desert and town areas walked.
- One random encounter happened on the hack (battle start, loc 21, long run). None happened on the original in these runs.

## Caveats and limits

- The two ROMs were tested in different areas because their starts route differently: the original in the overworld outside the Academy, the hack in the desert loc 22 reached from its opening battlefield. The maps are identical between ROMs (comparison finding), but the areas are not the same ground. The mechanism tested (cell-jump upload vs VBlank upload) is the same in both areas, and the tear signature on the original is the isometric cell step, not an area artifact.
- The original's scroll sample is small (12 events) because its camera jumps rarely. The result is 12 of 12, and the signature is identical every time, so the direction is not in doubt, but a longer overworld walk would add events.
- Random encounters can interrupt a run. One did on the hack (excluded as a scene change, not counted as a tear). None did on the original in these runs.
- The detector measures displayed frames, not VDP writes. A tear that lasts less than a frame, or one confined to the HUD rows outside 32 to 176, would not be counted. The HUD and the top/bottom borders are excluded by design.
- The hack was not tested for a full playthrough, saving and loading, or the areas its 6 wiped tilesets served. Those are separate questions.

## Evidence

All under `~/workspace/rop-work/rom-variants/ring-of-perfection-toby-v4/emulator/`:

- `final_test.py`, the driver (detector v6 with the scene-change guards).
- `orig_final/` and `hack_final/`, short runs: `frames.csv`, `summary.json`, `samples/` (one screenshot every 240 frames), `torn/` (torn frames).
- `orig_long/` and `hack_long/`, long runs (pattern twice): same layout.
- Probe directories (`orig_route`, `orig_ow`, `orig_owwalk`, `hack_battle`, and others) hold the earlier runs that pinned down the intro paths, the guard question, the battle freeze, and the mode 1 overworld.
- Total size of the emulator directory is about 49 MB.

## Re-run

```
cd ~/workspace/rop-work/rom-variants/ring-of-perfection-toby-v4/emulator
PYTHONPATH=/home/hatch/.local/lib/python3.12/site-packages python3 final_test.py \
  --rom ~/workspace/rings-of-power/rop-original.gen \
  --prefix /tmp/ow_enter.txt --move /tmp/move_test.txt --out orig_final
PYTHONPATH=/home/hatch/.local/lib/python3.12/site-packages python3 final_test.py \
  --rom ~/workspace/rop-work/rom-variants/ring-of-perfection-toby-v4/ring-of-perfection-toby-v4.gen \
  --prefix /tmp/hack_prefix.txt --move /tmp/move_test.txt --out hack_final
```

Prefix and movement files live in /tmp and are listed verbatim above, so they can be recreated if /tmp is cleared.
