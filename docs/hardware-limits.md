# Hardware limits checklist (issue #014)

Every build and every mod ticks this list before it lands. Values come
from `docs/overview.md` (hardware facts) and the ROM itself.

## Checklist

- [ ] **ROM size** ≤ 1,048,576 bytes (1 MB, `0x000000–0x0FFFFF`). Free space
      today: `0x0FD0CC–0x0FFFFF` (12,084 bytes of `0xFF`). Growing past 1 MB
      needs a new header end address and new checksums.
- [ ] **Header checksum** at `0x18E` recomputed after any byte change
      (`tools/checksum.py fix-all`; runtime checksum at `0xFD098` first).
- [ ] **Work RAM** ≤ 64 KB (`0xFF0000–0xFFFFFF`). Stack starts at `0x00FFEC1E`.
      New variables must not collide with the save buffer (`$DCE2`, `$42FC8`).
- [ ] **VRAM** ≤ 64 KB. Tile/pattern writes fit the layout in #015.
- [ ] **CRAM** ≤ 128 bytes (64 colours, 4 palettes × 16). Colour 0 of each
      palette is transparent.
- [ ] **Sprites**: ≤ 80 per frame and ≤ 20 per scanline.
- [ ] **Display** 320×224 or 256×224; planes A/B + window only.
- [ ] **VDP writes** only through `$C00000` (data) / `$C00004` (control);
      VRAM bulk writes happen in blanking (VBlank handler), not mid-frame.
- [ ] **Z80 bus**: the 68000 requests and releases the bus (`$A11100`)
      around any access to Z80 RAM.
- [ ] **CPU budget**: per-frame work fits in one frame of a 68000 at
      7.67 MHz after the VBlank sound tick (`$EB772`).
- [ ] **DMA**: VRAM DMA lengths fit blanking time or they tear.
- [ ] **No fault tolerance**: an out-of-range write has no recovery path, so
      every new table index is bounds-checked.

## Known emulator-vs-hardware gaps

These are the places an emulator run can pass where real hardware would not.
Not yet tested against a real console; listed so mods are not signed off on
emulator results alone.

- Timing: emulators do not model VDP access-slot blocking exactly; a VRAM
  write that fits the emulator's blanking window can tear on hardware.
- Bus contention: Z80/68000 bus handoff timing is approximate in most
  emulators; a missing bus request is hard to see in emulation.
- Unmapped reads: emulators often return the last bus value or open-bus
  data; real hardware differs by region and console revision.
- Save hardware: the game's EEPROM save (`$42FC8`, `$43012`, `$430F4`) is
  modelled from the code, not from a real EEPROM chip's timing.

## Harness status

- Boot-test harness (`tools/test_harness.sh`, BlastEm headless) is **not yet
  present in this repository**. BlastEm is not installed in the current
  environment and no apt package was found, so the harness step cannot be
  run here. The #014 acceptance item for the harness is therefore **blocked**
  until the harness script and BlastEm are in place.

---

## Supplement — agent/all-open-issues line version (2026-11-09, retained verbatim by the 2026-12-01 reconciliation)

The version below is the branch line's original checklist. Its harness-status note ('cannot run in this VM: no ROM, no assembler, no BlastEm') was environment-scoped to that session; the harness script is present in the merged tree (main-line version). Checklist items unique to this version (TMSS, exception-vector detail, pacing delay) are retained — see `docs/reconciliation-2026-12-01.md`.

# Hardware-limits checklist (issue #014)

Every build and every mod ticks this list before it lands. Source of
the budgets: `docs/overview.md` (hardware facts) + `docs/architecture.md`
(verified game behaviour). Written 2026-11-09 (agent session); the
harness half is scaffolded in `tools/test_harness.sh` and is blocked
on #013 + BlastEm on the owner's machine.

## Budgets — tick each one

- [ ] **ROM size:** output is exactly 1,048,576 bytes (1 MB flat,
      `0x000000–0x0FFFFF`, no bank switching in the header). Any growth
      needs a new header end address + both checksums — a new issue,
      not a silent change.
- [ ] **Free ROM space:** only the `0xFF` padding `0x0FD0CC–0x0FFFFF`
      (12,084 bytes) is free inside the 1 MB image. Hooks/trampolines
      must fit there (music-off uses 104 bytes of it) or free space
      elsewhere with evidence.
- [ ] **Checksums:** `tools/checksum.py fix-all` run — header word at
      `0x18E` AND runtime immediate at `0xFD098` (expected original
      sum `0x8F33608C`, routine at `0xFD07C` hangs at `0xFD0CA` on
      mismatch). Header-only fixing = blank screen at boot.
- [ ] **Work RAM:** 64 KB `0xFF0000–0xFFFFFF`; stack starts at
      `0x00FFEC1E`. No new persistent state outside a proven-free RAM
      gap (harnesses used `$FFD000+` after a gap analysis — copy that
      method, don't guess).
- [ ] **VDP:** 64 KB VRAM, 128 B CRAM (64 colours, 4×16), 4 bpp tiles,
      planes A/B + window, **80 sprites max, 20 per scanline**,
      320×224. All access via `$C00000`/`$C00004`.
- [ ] **DMA/blanking:** VRAM writes fit in blanking or are DMA'd via
      the control port; no mid-frame VRAM flooding (tearing).
- [ ] **CPU:** 68000 @ 7.67 MHz. Per-frame additions must fit the
      VBlank + frame budget; the `$D28E` loop already runs a
      10,000-iteration pacing delay — measure, don't assume.
- [ ] **Z80 bus discipline:** request/release `$A11100` around any
      Z80 RAM touch (the VBlank handler and `$EB92A` show the pattern).
- [ ] **No fault handlers exist:** every exception vector except
      reset/HBlank/VBlank is `0x00000000`. Any new divide, bad pointer
      or illegal instruction = jump to 0 = hang. New code must be
      divide-by-zero-safe by construction (see the `$FF0E18[2]`
      hazard, `docs/logic.md` §2.7).
- [ ] **TMSS:** the `"SEGA"` write to `$A14000` and the boot order
      (TMSS → VDP table `0x28E` → clears → checksum → save check)
      stay byte-compatible.

## Emulator-vs-hardware gaps (what BlastEm forgives)

- BlastEm auto-detects the serial EEPROM from the `$200000` access
  pattern and creates a 128-byte `save.eeprom`; real carts vary —
  a mod must not depend on emulator EEPROM timing/size.
- BlastEm headless (Xvfb + dummy audio) proves boot + address-log
  reachability, **not** audible output, raster timing, or DMA
  contention behaviour. The music-off patch's SFX audibility is
  explicitly "not proven" for this reason (`patches/music-off/README.md`).
- Emulators tolerate some illegal/edge instruction timings and
  open-bus reads that hardware does not; the zero exception vectors
  mean hardware will hang where an emulator log might warn.
- The vsync modal dialog in headless BlastEm can make a healthy ROM
  look hung (see `docs/spells.md` §8.3) — a harness failure is not a
  ROM failure until the dialog is ruled out.

## Harness (acceptance item 2) — status

`tools/test_harness.sh` implements the intended flow
(build → verify gate → fix-all → BlastEm headless → grep the address
log for `0x4323C` + main-loop addresses) but **cannot run in this VM**:
no ROM, no assembler, no BlastEm. First run belongs on the owner's
machine after #013.
