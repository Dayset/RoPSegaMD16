# Camera and frame-path audit

Reviewed main at 70b7981, primarily patches/topdown/feature.s. The target
is the 10 MB pre-drawn view. The shared routines also affect smaller builds.
This review covers motion, sprite positioning, and the handoff to the VBlank
writer. It does not certify the entire disassembly or cartridge timing.

## Findings and changes

* **A stationary figure can replay a step.** td_slidepos used a word age
  with a permanent origin. At age 65536 it became zero again. A figure
  that remained in its slot could move back to the previous cell and
  repeat the lift and walk cycle. The fallback camera had the same issue.
  Refresh old origins to 64 frames ago when the high bit of age is set.
  All current periods are at most 26. This assumes the routine runs at
  least once in the high half of the age cycle. A completely suspended
  scene for a whole word cycle cannot be distinguished by a word clock.
* **Fallback iso could steer the wrong way near the east side.** At
  112 units/cell, picture cell 292 is 32704. Its high bound 32816 is
  negative as a signed word. Even a centred camera could step +8.
  Compare the local displacement against +/- one cell, then restore
  the absolute coordinate. This is the non-pre-drawn camera path.
* **Dragon cap depended on assembler handling.** MOVEQ encodes a signed
  byte. Encoding 128 as $80 produces -128, which behaves as a very
  large unsigned cap. An assembler may also reject or rewrite it.
  The explicit +128 limit is provisional. Removing it did not resolve
  the Intro regression in #394.
* **Dragon flight and walking control.** ta_ctl clears offsets on moves
  larger than one cell. With TA_CTL set, td_chars then replaces the
  interpolated position with that cell plus zero offset. Dragon steps
  span 4–6 cells. During TD_TF, disable walking control and its pending
  handoff so td_slidepos and the slide animation use the full 22 frames.
  ta_rub follows the drawn leader when available. This conflict predates
  the audit. Its role in the reported regression needs an 8 MB playtest.
  Check Intro continuity, manual steering and walking after landing.
* **Unnecessary frame work.** ta_rub returned before its spring code.
  Remove that dead block, its direction calculations, and the unused
  elapsed-time work on the pre-drawn path. Keep its RAM offsets reserved.
  ta_clamp still owns the easing. Replace projection division by 16 with
  a logical shift only for TI_CU=128. Finished slides, finished fallback
  glides and flat or finished lifts bypass interpolation. No new buffers,
  gameplay tick changes, queue changes or new easing constants.

## Arithmetic checks

A scratch instruction model compared the changed arithmetic against integer
reference values. These are synthetic samples, not captured gameplay frames.
It modeled word truncation, signed division toward zero, unsigned branches,
and signed-byte MOVEQ. It did not assemble code or model VDP or CPU timing.

| Check | Samples | Baseline mismatches | Patched mismatches |
| --- | ---: | ---: | ---: |
| Slide position and elapsed | 30,822 | 93 | 0 |
| Fallback camera axis | 40,800 | 142 | 0 |
| Easing cap assuming literal MOVEQ encoding | 12,402 | 2,032 | 0 |

To reproduce in a debugger, run each routine to its return with the following
inputs. Test the clamp helper directly, before window clipping.

1. td_slidepos with target (20,30), start (304,496) pixels, t0=65530.
   Run for each T in 2,10,16,17,22,26. Advance age i from 0 through 65568
   by 1 while i < 40 or i > 65500, otherwise by 13. Preserve the slide
   record. Expect d4=min(i,T), d5=304+floor(16*d4/T), d6=496-floor(16*d4/T).
   In particular a settled figure stays at (320,480) at i=65536.
2. td_iso_cam .ax with picture cells 1..400, offsets -1,0,1 cells,
   elapsed 0..16 and T=16. Reset the start and current camera to the
   picture centre for each sample. For unit sizes 112 and 128, expect
   centre + offset * min(8, elapsed * units / 16).
3. ta_clamp .lim with target 0 and starting fixed-point values -3100..3100.
   For T=16 and 22, respectively, snap at 64 and 192 pixels. Otherwise
   move toward zero by min((abs(start)+8)>>4, cap) with caps 48 and 128
   in sixteenths. Check d3 is preserved.
4. Additional patched checks passed for 649,539 lift samples (both endpoints
   0..80, all elapsed frames in the six periods), 2,048 controller/fallback
   selections and every possible sum of two unsigned words for projection.

## Release checks still needed

The original ROM MD5 matched the builder. Twenty pure build tests passed.
Eleven integration cases skipped without a runnable vasm. The runner prints
PASS even for those skips. On a Linux build host with the original ROM,
run python3 tools/tests/test_build_rom.py and check for SKIP lines.
Build topdown with make rom FEATURES=topdown SIZE=10m and repeat with
1m, 2m, 8m and 12m. Check branch displacements, free space and the listing.
The smaller builds have less headroom and do not benefit from the removal
of the SIZE8M-only spring.

For a visual comparison, replay the same inputs on both builds. Include
reversals at the Academy, an idle NPC across a full frame-counter cycle,
eastward scrolling, dragon travel, a room change, and a dialogue during
movement. Compare displayed scroll and sprite positions on each VBlank.
Log TA_RGX/RGY (target), TA_CX/CY (eased), TA_HELD (streaming clamp),
TP_PF and TP_NI (staged picture). A repeated screen position with TA_HELD
set can be a window wait. A smooth target with late sprite or scroll writes
calls for measuring tp_flush and the window queue before changing easing.
In td_frame_go the staged picture is flushed before ta_iframe prepares
the next one. Preserve that pairing when profiling. No FPS or hardware
smoothness claim follows from the arithmetic tests.
