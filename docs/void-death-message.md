# Void death message (verified 2026-12-11)

Source: public repo Dayset/RoPSegaMD16, main 5dfeb7d. Original ROM MD5
`30c18fdbe2183f64702ae9f1a45d63f9`, verified. See also
`docs/error-codes.md` (the full 36-site code table) and
`docs/logic-audit.md` sections 7 and 13.1(g).

## The message

Two NUL-terminated strings in ROM, joined at runtime with a decimal
number between them:

- `0x1215E`: "By a cruel twist of fate, Void has found your party and
  exterminated you in a mere "
- `0x121B2`: " seconds. There was nothing you could do. Please try again
  with a saved game."

Full rendered text: "By a cruel twist of fate, Void has found your party
and exterminated you in a mere N seconds. There was nothing you could do.
Please try again with a saved game."

## The display routine and call chain

`text_blit` (`$12072`) builds and shows the screen:

1. Clears `ram_world_field_0114`, runs `menu_format`, draws the tilemap
   and fill, loads tile record `$26`.
2. Copies the first string (`pea.l L01215E` at `$120F2`) into a local
   buffer at `-$F0(a6)` with `strcpy`.
3. Converts the argument at `8(a6)` to decimal with `num_to_str`
   (divide by 10, add `$30`, `str_reverse` at the end) into a buffer at
   `-$28(a6)`, then `strcat` appends it to the message.
4. Appends the second string (`pea.l L0121B2`) with `strcat`.
5. Draws the text box with `text_box`, then `jsr sys_wait_button_press`.
6. Then `jsr soft_reset` (`$179B6`: restores the stack pointer from
   `ram_sys_ffec1e` and jumps to `reset_entry`). The game does not resume.
   The `unlk a6; rts` after the reset call is unreachable in practice.

`text_blit` has exactly one caller: `error_show` (`$12FA0`, call at
`$12FA8`). `error_show` is a pass-through: it pushes its own argument
at `8(a6)` and calls `text_blit`. There are no other `jsr text_blit`
sites in the ROM and no jumps to `$12072`.

`error_show` has exactly 36 call sites, all `jsr error_show.l`, each
pushing one immediate constant first (`move.w #$XX,-(a7)`). Verified
programmatically on main 5dfeb7d: all 36 sites push immediates, none
passes a RAM value. The printed number N is therefore always the error
code constant from the call site. It can only ever be one of 26 values:
21, 22, 24, 25, 26, 27, 28, 29, 30, 50, 60, 70, 109, 110, 111, 112,
113, 200, 230, 231, 232, 233, 234, 400, 401, 402.

## Found live (2026-12-29): 113, 111 and 232

The unpatched original shows three of the codes in ordinary play. Details
and counts in `docs/error-codes.md`; all are fixed in the topdown build.

- **113 and 111:** walking into the people of a group met on grassland.
  Some of them stand on tree stumps; one that is pushed cannot step back
  (`td_aside`). By far the most likely one: in such a meeting one in
  five tries of random walking.
- **232:** a wandering boat passes under a bridge right at the edge of
  the view (`td_step2`). The party does nothing for it; three times in
  4.8 game hours of standing near bridges.

## The trigger: no single trigger exists

The Void screen is the generic fatal-error display, not a death
mechanic. It is reachable only through `error_show`, and only from the
36 guard sites. Every site is a deterministic internal-consistency
check. None is a random roll, a countdown, or a designed death. The
sites fall into families (full guard table in `docs/error-codes.md`):

- Grid and map-draw records (`$15`, `$16`, `$18`, `$19`, `$E6` to
  `$EA`): cell already occupied, record table exhausted, record with
  no grid cell, writing onto an occupied cell, stale or double-removed
  record.
- Merchant records (`$1A` to `$1E`, `$32`): table full, record value
  out of range, empty or wrong-nibble slot.
- Combat effect record (`$3C`): field out of range.
- Text event dispatch (`$46`): event-kind byte 6 or higher. Cannot
  happen: all 13 callers push a constant kind, 1 to 5.
- Combat movement (`$6D` to `$71`): `combat_move_unit` returned an
  unexpected value. See below.
- Save size (`$C8`): save bit offset over 1008 bits. Provably
  unreachable, static total 997 bits, live verified in BlastEm.
- Vessel dispatch (`$190` to `$192`): jump-table index 4 or higher.
  Open, needs a bound on the vessel word high byte.

So the trigger is unpinnable to a single cause by construction. There
is no one fault path that feeds the Void screen. Any of the 36 guards
can fire whenever runtime state goes inconsistent, which is why the
crash looks random to a player even though every path is deterministic
given the state.

### The combat movement family

The `$6D` to `$71` sites sit in `npc_place_char` (`$0337EE`, places a
character, called from `combat_turn_run`) and `npc_move_leader`
(`$034B50`, called from `$034754`). They wrap `combat_move_unit`
(`$024984`) calls and fire when its return exceeds a threshold.

`combat_move_unit` returns 0 (move ok), 1 (placed or init path),
`$DC` (220, `combat_target_check` failure), `$E6` (230, attack
dispatched, needs mode 7 and action arg `$E6`), or what blocked the
step (a character number, `$E6`, `$FE`, `$FF`; `docs/error-codes.md`).

- `$6D` (code 109, site `$033960`): fires on any nonzero return. The
  block at `L033944` is case 0 of the 18-entry switch in
  `npc_place_char`, dispatched through the offset table at `L0346F2`
  via the head at `L034716`. The `bra.w L034716` at `$033940` branches
  TO the switch head, which jumps back to `$033944` when the index is
  0. Table decoded from the ROM bytes: case 0 offset -3556 from
  `$034728` lands exactly on `$033944`. So error 109 can fire in
  normal play when the switch index is 0 and `combat_move_unit`
  returns nonzero. Correction note, 2026-12-11: an earlier
  name-reference-only check wrongly called this site dead, because its
  label is referenced nowhere and the preceding instruction is an
  unconditional branch. The offset table holds relative offsets, not
  labels, so the name scan missed it. Only the table decode settles
  it. See `docs/dead-code.md`.
- `$6E`, `$6F`, `$70`, `$71` (codes 110 to 113, sites `$034B1A`,
  `$034A7E`, `$034BC4`, `$03384A`, `$0338EC`, `$034976`): fire only
  when the return exceeds 200 (`$DC`, `$E6`, `$FE`, `$FF`). Their blocks
  are referenced and live. The `$71` sites skip the call entirely
  when the action arg is 4, and `$6E`/`$70` check a saved return value
  from an earlier `combat_move_unit` call in the same routine.
- 113 and 111 do fire (see above); 109, 110 and 112 have not been seen.

## The timer: there is no timer

There is no countdown on the Void screen and no timer that expires.

- The number N is the error code, printed as a decimal. It is not
  elapsed time and not a countdown. See the 26 possible values above.
  A value like 200 or 400 can never be an elapsed-seconds reading.
- `sys_wait_button_press` (`$12FB4`), which runs after the text box
  is drawn, has two parts. First a fixed busy-wait loop: a counter
  runs from 0 to `$9C40` (40,000 iterations, roughly 0.1 seconds at
  7.67 MHz). This is a settle delay before reading the joypad, not a
  countdown. Then it polls `joypad_queue_pop` until the high nibble
  (`$F0`) of the joypad byte is nonzero, that is until a button is
  pressed. There is no timeout. If no button is pressed, the screen
  stays up forever.
- After the button press, `soft_reset` runs and the machine resets.
  There is no path back into the game.

### The elapsed-time counters, and why they do not feed the display

The game does have elapsed-time counters, but none of them is read by
`text_blit` (verified: no time-counter address appears in `$12072`):

- `$FF0010` (`ram_sys_field_0010`, 4 bytes): frame counter, `addq.l #1`
  once per VBlank at `$127A` in `vblank_handler`. Readers are only
  `main_init`, `vblank_handler`, and `sys_rng_seed_frame`, which seeds
  the RNG (`$FF0072`) from it. Nothing displays it. At 60 frames per
  second it is the closest thing to an elapsed-seconds counter.
- `$FF0030`: a frame counter incremented each main iteration.
- `$FF0220`: frame counter for the 16-frame music streamer tick.
- `$FF0E16`: the world clock for the day and night cycle, set to 0 or
  540 by CAMP, not a real-time counter.

Why the number reads as elapsed time anyway: the error codes 109 to
113, 200, 230 to 234, and 400 to 402 fall in the range of plausible
elapsed seconds for a session of a few minutes, and the code varies
from crash to crash. "In a mere 200 seconds" after three minutes of
play looks like a timer. It is the error code.

## A real crash does not show the Void screen

The exception vectors prove this. All CPU exception vectors are
`$00000000`: bus error (2), address error (3), illegal instruction
(4), divide by zero (5), CHK, TRAPV, privilege violation, trace, and
line 1010 and 1111. The only nonzero vectors are reset (`$000200`),
HBlank level 4 (`$001270`, a single `rte`), and VBlank level 6
(`$001272`, the real handler). The game has no fault handlers. A
genuine CPU fault jumps to address `$00000000`, the vector table
itself, and executes whatever the first bytes decode as (`0x00FFEC1E`
decodes as `ori.b #0,d7`, then falls into the header). In practice a
fault is a hang, not a recovery and not the Void screen.

One such hang was found on 2026-12-29, in the original too: ENTER while
facing an entrance more than one step below. The ENTER handler
`sys_struct52_flag_test` (`$0265BE`) finds nothing to enter ahead and
calls itself for the party's own square (direction 4), but the pending
direction `$FF011C` of the last blocked step replaces the 4 every time,
until the stack runs over the game's memory. Five overworld spots: the
general store at (147,176) from the west and the north, and the places
at (238,152) and (308,123) from the north and (274,97) from the west.
Fixed in the topdown build (`td_enthere`): ENTER opens the ground the
party stands on, as on any other square.

## Internet claims, verdicts

### CouchSoup: 0.04 percent chance per step to meet Void and die

Source: couchsoup.com, "Sega Genesis Retro-spective: Naughty Dog's
Rings of Power", in the "interesting facts" list: "There is a 0.04%
chance that stepping on any square in the game, you will cross paths
with Void, who is effectively this game's devil. You are then killed
via text box and told you are dead. At any point in this game you can
just die, and there is nothing you can do about it."

Verdict: false as a designed mechanic, true in feel.

- False: there is no per-step random roll that leads to the Void
  screen. No `error_show` site is in a random-roll or step handler,
  and no 1-in-2500 roll exists on the step path. The step-related
  sites are grid and record consistency guards. The figure 0.04
  percent matches nothing in the code.
- True in feel: the screen can appear while walking into people met in
  the open (113, 111) or just near a bridge (232), it ends the run (soft
  reset, unsaved progress lost), and once it appears there is nothing
  to do except press a button and reset.
- Possible source of the confusion: the article places the claim next
  to a dream screenshot, and the game does have scripted dream
  sequences in which the demon Void speaks ("You dream of the demon
  Void: ..."). The dream text and the death screen share the name
  Void. This is an inference, not a code fact.

### Dayset's hypothesis: random crash masked as void, timer shows time from the beginning of the game, sort of

Verdict: half true, with the mechanism corrected.

- "Random crash": the crash is real and looks random, but it is not
  a random roll and not a CPU crash. It is a deterministic fatal-error
  guard firing on inconsistent state. A genuine CPU fault never shows
  the Void screen, it hangs at `$00000000`.
- "Masked as void": true. The screen dresses a generic fatal-error
  handler in story fiction. The text presents an internal error code
  as the demon Void exterminating the party.
- "Timer shows time from the beginning of the game, sort of": the
  number is the error code, not elapsed time, and it can only be one
  of 26 constants. The "sort of" holds because the larger codes read
  as plausible elapsed seconds. The game's real elapsed counter,
  `$FF0010`, is not read by the display.

## What is still unpinned

1. (closed 2026-12-29) 111 and 113 fire in normal play, see above.
2. (closed 2026-12-29) `$46` cannot happen.
3. `$190` to `$192`: prove the bound on the vessel word high byte by
   enumerating all writers, or live-probe the three dispatchers.
4. Not covered by the 2026-12-29 hunt (about 60 game hours, emulator):
   saving and loading, own boats and dragons, recruits, real hardware.
