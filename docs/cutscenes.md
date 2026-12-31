# Cutscenes — complete inventory

> **The checklist.** Every cutscene (event script) in the game, starting from
> Buc meeting Thalmus. Each row: scene name, script address, entry (which
> NPC/dialog/location triggers it), one-line summary, and status. The list is
> **complete** — a static-only row with its address and entry is here rather
> than missing. Per-scene detail lives in `docs/cutscene-<name>.md` behind
> each row; this file is what to read first.

## Enumeration — closed

The set is bounded by construction. `menu_select_screen` (`$02D3DC`) has a
10-word dispatch table at `$02D480` (base `$02D4A4`; target = `$02D4A4` +
word, verified against ROM bytes) — exactly 10 cases, cases 0–9. `sys_event_run`
(`$02D56A`) has exactly one caller (`$022778` in `combat_turn_run`,
`$0226BC`); `$FFC384` is written only by `menu_select_screen` (10 sites)
plus the pointer advance (`addq.l #8` at `$02DBFA`). All 10 scripts were
decoded in full (198 records total; decode in
`.scratch-cutscenes/decode_all.txt`, decoder `decode_scripts.py`): all end
in op-0, no overlaps, no sharing. A second `menu_select_screen` caller
exists (`$0368D8` in `combat_battle_start`, `$0362D6`) but it passes a
hardcoded 8 behind two gates that cannot both pass — dead code (case 8).

The 11th row is the final animation (game completed, 11 rings found). It
is **not** a `menu_select_screen` case: the ending is driven by the
item-USE dispatcher (the Holy Seal gate, `$02DD9A`) plus the normal
location-transition system, with the Darius monologue as case 7. See
`docs/cutscene-final-animation.md`.

## The engine in brief

`sys_event_run` (`$02D56A`) executes 8-byte records from the pointer in
`$FFC384`. Record layout: byte 0 = signed opcode (negative byte 0 chains,
non-negative pauses), byte 1 = b1, byte 2 = b2, byte 3 = b3, bytes 4–5 =
w4 (big-endian), bytes 6–7 = w6 (big-endian). Call chain: main loop
`$D28E` → `combat_turn_run` (`$0226BC`, gates `$FF0110 != 0`, grid+`$A`
== 0) → `sys_event_run` → opcode handlers (dispatch table `$02DBB8`,
base `$02DBE8`; target = `$02DBE8` + word, recomputed from ROM bytes —
all 16 verified). Entry: TALK to an NPC → `npc_attitude_positive`
(`$0298D2`) → `menu_select_screen` (`$02D3DC`) → case → `$FFC384` +
`$FF0110 = $FFFF`.

### The +96 rule — read this before trusting any dialog number

Op-6 displays text record **w4 + 96**, not w4. The op-6 handler (`$02D964`)
calls `text_event_resolve(3, 11, w4)` (`$032D4C`); arg1 = 3 dispatches via
the table at `$032DDE` to `$032D9E`, which does `add.w #$60,d0` (+96).
The same +96 applies to the TALK greeting path (`shop_record_score`,
`$0331A4`, returns best + 96 via `add.w #$60` at `$03373C`) and to op-15's
`text_event_resolve(3, 11, …)` call. The resolver has other offsets for
other callers (arg1 = 4 → +1101, arg1 = 2 → +58, arg1 = 1 → +0) — the
+96 is specific to the op-6 / kind-11 path.

This overturned the pre-work readings of **every** scene, including the
landed Buc doc: its dialog is records 221–226, not 125–130 (corrections
applied; see below). Every dialog line in the per-scene docs is quoted at
the shifted (displayed) number; the raw w4 is shown alongside it.

### Opcode table (handlers verified from the `$02DBB8` table bytes)

| Op | Handler | What it does |
|---|---|---|
| 0 | `$02D5D4` `sys_event_op0_grant` | Party XP (`xp_grant` `$02C4E2` per member, w6) + dialog unlock; clears `$FF0110` |
| 1 | `$02D802` `sys_event_op1_teleport` | Teleports the party leader's attitude-resolved char to (b1, b2); ignores w4 |
| 2 | `$02D892` `sys_event_op2_spawn` | Spawn a char |
| 3 | `$02D852` `sys_event_op3_place` | Place a char |
| 4 | `$02D8F4` `sys_event_op4_spawn` | SFX + mode-6 projectile spawn (via `npc_spawn_at_step` `$02B190`) |
| 5 | `$02D7D6` `sys_event_op5_move` | Move a char (via `combat_move_unit` `$024984`, through `npc_attitude_raise_by_id` `$02D50C`) |
| 6 | `$02D964` `sys_event_op6_text` | Enqueue text record **w4 + 96** (speaker: `npc_attitude_raise_by_id`(w6), or b3 if w6 == `$FF`) |
| 7 | `$02DA0A` `sys_event_op7_check` | Attacker check — husks the target (`combat_attacker_check` `$023AE0`, type → `$A0`); scaffold fan-out via `sys_struct52_nibble_read` `$025B4E` |
| 8 | `$02DA3E` `sys_event_op8_kill` | Kill a char: clears +`$1C` cur HP, sets status bit 13 (dead), SFX 91 |
| 9 | `$02DAB4` `sys_event_op9_stage` | Stage leader return coords: `$FF0E9A` = w4, `$FF0E9C` = w6 |
| 10 | `$02DAD4` `sys_event_op10_flush` | Flush + SFX |
| 11 | `$02DB06` `sys_event_op11_event` | `npc_attitude_event_apply` (`$02B6E0`, w4, b3) — event-bit write + location-gated tile/grant/spawn |
| 12 | `$02DB2A` `sys_event_op12_noop` | No-op |
| 13 | `$02DB2E` `sys_event_op13_pose` | Cast pose (draw-record heading/template) |
| 14 | `$02DB88` `sys_event_op14_step` | Step |
| 15 | `$02D67C` `sys_event_op15_resolve` | Text-event resolve (`world_find_char_template` `$031998` + `text_event_resolve(3, 11, …)`) |

Two corrections to the landed Buc doc's opcode table are baked in here:
op 1 is `$02D802`, **not** `$02D67C` (that is op 15's handler, and it is
not a teleport); op 11's arg order is (w4, b3). The `sys_event_op1_teleport`
name was mis-assigned at `$02D67C` in `disasm/symbols/auto.csv` before this
change; it now lives at `$02D802`, and `$02D67C` is `sys_event_op15_resolve`.

Text records: `disasm/text/records_ddbd8.txt` (1,184 records, type 5).
Char struct: 52 B at `$FF02B4`; id→char via `npc_attitude_raise_by_id`
(`$02D50C`), which returns the attitude byte at char[nameIdx].+`$26` —
the w4→char mapping is **per-scene**, from the char setup at entry. Do not
carry one scene's mapping onto another.

## The checklist

`[x]` = identified and documented (doc linked; draft unless noted).
Status carries live-verified vs static-only and open items, per scene.

|  | Scene | Script | Entry | What happens | Status | Doc |
|---|---|---|---|---|---|---|
| [x] | **Thalmus dies** (case 0) | `$19F90` (83 recs, ends `$1A220`, 65 XP) | TALK to Thalmus holding So Eye 848, greeting rec111→112→113 → case 0 | The game's opening: Thalmus lectures on the Rings of Power and the Rod of Creation; Darius fires twice south at him (no damage on contact); Thalmus dies by script (op-8) and disperses the students; the party wakes outside a strange city seeking Hack. | Script flow, walk, firing, kill, op-7/op-11 **live-verified** (probes k–k7); dialog text 210–220 **live-verified** (2026-12-13 message-buffer probe, speaker pictures `$24`/`$25`/`$0D`); entry chain + post-scene dispersal live-proven plain 2026-12-24 (`--bit0-story`); location 15 identity open. | `docs/cutscene-thalmus-death.md` |
| [x] | **Buc, the STUN lesson** (case 1) | `$1A228` (46 recs, ends `$1A390`, 25 XP) | first TALK to Thalmus, greeting rec103→104 → case 1 | Thalmus demonstrates STUN, firing four shots west at the wall while his five students stand by; students protected twice (aim + collision). | **Documented on main** (`docs/cutscene-buc.md`); walk/fire/exit live-verified; dialog 221–226 **live-verified** (2026-12-13 message-buffer probe, speaker picture `$24` on all six lines — `b3=36` is Thalmus's portrait); the +96/handler corrections are applied in the Buc doc — see below. | `docs/cutscene-buc.md` |
| [x] | **Imino, Ring of Advancing** (case 2) | `$1A398` (3 recs, ends `$1A3A8`, 0 XP) | TALK to Imino (identity 2289), menu option 10 → case 2 | Imino found the Ring of Advancing on Old Richi and challenges Buc to take it from him (2 lines + exit grant). | Dialog **live-verified** (probe_case2); speakers, exit transition, location number static-only. | `docs/cutscene-imino-ring-of-advancing.md` |
| [x] | **Thespian, false mustache** (case 3) | `$1A3B0` (1 rec, op-0, 0 XP) | TALK to the thespian (identity 2432), menu option 25 → case 3 | The thespian hands Buc his false mustache (entry grant: item-flag bit 20 + song 8); the script is a 1-record unlock. | Script record **live-proven** (2026-12-14 probe: op-0 unlocks, no dialog, XP/bitmaps unchanged, item-flag bit 20 stays clear — grant is entry-side); entry greeting/grant/song static-only (no theatre save state). | `docs/cutscene-thespian-false-mustache.md` |
| [x] | **Tutu's tower** (case 4) | `$1A3B8` (33 recs, ends `$1A4B8`, 500 XP) | Select/talk to Tutu, topic-10 greeting event 406 → case 4 | Buc walks into the Great Enchanter Tutu's tower, is frozen and imprisoned, and is offered help by Fiver, who works for Tutu. | Dialog **live-verified in segments** (2026-12-14 probes: text 503, picture `$00` unresolved; text 504 picture `$4B`; ev79 cleared/ev80 set/ev81 cleared-then-set; 500 XP observed). Full script hangs at op-3 place id 389 at loc 156; op-15 jail fallback live-pinned (picture `$4A`); bit-174 setter dialogue event 324 **live-proven 2026-12-15** at anchor 249 (TALK → City = topic 24 → 322 → yes → 323 → 324; City selection live-confirmed via `verb_exec`, Fiver absent on re-entry). Entry greeting **live-proven at anchor 391 2026-12-16** (topic 10, no menu text; text 502 picture `$2C`, case 4 same dispatch; plain jail abort and bit-174 completion both at the real location, texts 503 `$2C`/504 `$4B`, 500 XP); **normal-play walk + C (TALK) select live-proven 2026-12-16** (`--tutu-walk`, forged arrival only; Tutu AI mode 2 never proximity-selects), ev81 tile cell (5,4) live-read 275→274→275 (kind mapping in the Tutu doc corrected: kind 1 = tile `0x112`, kind 0 = spawn gate), and TALK cursor navigation to City + Yes live-proven at anchor 249 (`--fiver-walk`). | `docs/cutscene-tutu.md` |
| [x] | **Yoppa, Ring of Will** (case 5) | `$1A4C0` (5 recs, ends `$1A4E8`, 0 XP) | Select Yoppa at anchor 195 (identity 107), topic-10 greeting → case 5 | Buc demands the Ring of Will; Yoppa refuses under the High Priest's orders to deliver it to the Temple and tells Buc he must fight him for it (4 lines + exit grant). | Dialog **live-verified at anchor 195** (2026-12-16 `--yoppa-walk --set-event-bit 139`: plain entry Yoppa absent, bit-139 entry template 193 spawns at (15,17), real-pad walk + C select, greeting 564 picture `$36`, texts 565–568 pictures `$17`/`$36`/`$17`/`$36`, op-0 `combat_battle_end` into battle loc 80); spawn-gate setter dialogue event 465 (Keef, text 561, SET bit 139) **live-proven 2026-12-17** at anchor 308 (`--keef-walk`: TALK → Show = topic 9, texts 560/561 picture `$03`, leaf code 856 taken, bitmap diff exactly byte 17 `$37`→`$3F`; plain no-leaf control generic text 118, bit 139 clear; arrival + leaf grant forged, labelled); battle victory/ring grant **live-proven 2026-12-17** with a labelled forged-stat probe (`--yoppa-victory`: Buc HP 140, enemy HP 5; ring code 640 to leader +$2E bit 0, +500 XP, gold 602, XP 50/member, bits 139+140 cleared, no respawn on re-entry; mechanism §6 of Yoppa doc); leaf obtained live 2026-12-17 at anchor 401 (`--leaf-walk`: plain B control, 461-step sensor-puzzle solve, B at (17,17) event 141 grant code 856 count 0→1, items bitmap bit 24, bit 141 cleared, repeat B after re-entry grants nothing; arrival forged, labelled); on-foot overland arrival closed impossible 2026-12-24 (`--overland195` plain ROM, no forge: foot is movement mode 0, 359-cell component from start, no remainder-anchor approach foot-reachable, class-27 choke (97,121) live-blocked and solo Buc killed holding West, shipped B-entry live at anchors 30/33 locwords $301E/$3021 matching forged nibble-3, Mind depot merchant template 445 cannot sell as shipped; Dino-mode 195 approach 99 steps statically, vessel obtainment + arrival still open). | `docs/cutscene-yoppa-ring-of-will.md` |
| [x] | **Fezzik, Ring of Perfection** (case 6) | `$1A4E8` (7 recs, ends `$1A518`, 0 XP) | Select Fezzik at anchor 405 (identity 108), topic-10 greeting record 540 → case 6 | Buc brings the Sun and Moon gems; the gems are fitted, the Ring of Perfection materializes — and Fezzik takes it and fights Buc for it (op-0 into battle). No ring is granted by the scene; the ev100 ground item grants it on pickup after. | **Live-verified at anchor 405** (2026-12-20 `--fezzik-walk [--grant-gems]`: greeting 636 picture `$32` = 50, Fezzik portrait live; plain lacks-a-gem text 637 picture `$32`, abort at `$1A4F0`, bit 100 clear, A-dismiss resets in the rig; both-gems 638 `$17`/639 `$32`/640 `$0D`/641 `$32`, bit 100 set, op-0 battle loc 80; forged arrival/gems labelled). Ring pickup **live-proven 2026-12-20** (`--fezzik-ring [--set-bit100]`: bit-100-clear control no spawn/nothing granted; bit set → ev100 mode-5 at (2,5) anchor 405, B grants code 650 "PERFCTIN TAKEN. (RINGS)" + 3000 XP, leader +`$2E` `0x0004`, bit 100 cleared, repeat/re-entry grant nothing; forged arrival/bit labelled). Battle victory + scene→victory→pickup chain **live-proven 2026-12-20** (`--fezzik-victory [--unforged]`: continuous labelled HP hold + A/B/C pads win; reward `$7530` no direct grant, bit 99 cleared/no respawn, bit 100 stays, battle return itself spawns ev100 at (2,5) for the same-run pickup, 747 gold/50 XP, repeat talk absent, two re-entries grant nothing; un-forged control dies — solo Buc killed; forged arrival/gems/HP labelled). Gem obtainment **live-proven 2026-12-21** (`--sun-gem [--grant-key]`: ev97/98 locked chest anchor 164 nibble 1 (5,5), plain "You can't budge that without a key.", Sun Key 778 → "SUN KEY USED." + code 859, bits 97/98 1/0, close/reopen/re-entry grant nothing; twin position forged — lava platform terrain-33 impassable in rig. `--moon-gem [--set-bit101]`: ev101 tile pickup anchor 158 nibble 3 (5,5) pool of foam, plain bit-101-clear nothing, bit set → "M GEM TAKEN." code 860, bit 101 cleared, repeat/re-entry nothing; key/bit prerequisites forged). Priest dialogue **live-proven 2026-12-21** (`--sun-priest [--grant-medsup]`: anchor 164 nibble 2 dest 108, Quest rec521-523 embalming-fluid chain, plain Show "You have nothing that interests me.", MedSup 858 forged → Show rec524/525 takes it (ring `$035A`) and grants Sun Key 778 (ring `$030A`), repeat Show no second key. `--moon-priest [--set-bit183]`: anchor 158 nibble 2 dest 109, plain Quest rec531-533 grants note 1112 (ring `$0458`), bit 101 clear, repeat replays; bit 183 forged → Quest rec534 text 630 sets bit 101 0→1, no note. Arrival + spawn time gates forged, labelled). MedSup obtainment **live-proven 2026-12-21** (`--medsup [--grant-pass]`: anchor 114 nibble 2 dest 76, plain no-pass guard rec526 text 622 auto-greeting into battle loc 80, no grant; pass 1111 forged → guard rec527 text 623, Necromancer template 131 greeting rec528/529 texts 624/625 grants code 858 + sets bit 182, repeat TALK generic "Welcome." no second grant; pass source ev102 tile pickup anchor 298 nibble 3 (14,9) not run). Pass obtainment **live-proven 2026-12-22** (`--pass-pickup [--clear-bit102] [--chain-guard]`: anchor 298 nibble 3 dest 162 chunk 239 32×32, entry (4,29); clear-bit-102 control B at (14,9) grants nothing; plain B from (14,10) "PASS TAKEN. (PAPERS)" code 1111, inv `000001000000000100000000`→`000001000000000100800000`, bit 102 cleared, repeat/re-entry nothing; chain run carries the genuine pass to anchor 114 — guard text 623, Necromancer texts 624/625 grant MedSup 858 + bit 182, repeat no second grant — retiring the pass forge). Sparta arena chain **live-proven 2026-12-22** (`--sparta [--grant-note] [--unforged]`: anchor 322 nibble 3 dest 166, plain no-note Show/guard text 634 refuse, bit 90/183 clear, door tile 274 blocks; note forged → King Show rec536 text 632, guard rec539 text 635 sets bit 90, door 274→275, beasts 313-316 C-select battles won with labelled HP hold, bits 91/92 clear, King greeting rec537 text 633 sets bit 183, re-entry beasts absent, chained to Moon Priest rec534 setting bit 101 — retiring the bit-183 forge; un-forged control dies in first arena battle). Sun platform walk **closed 2026-12-23** (`--sun-platform [--grant-key]` + `--sun-platform-sweep`: chunk 184 platform x/y 3-7 class 33, chest 3 cells from the floor ring, B facing-cell only; only anchors 164/158 enter dest 105-110, stairs B-activated 282/283 in two disconnected halves {105,106,107}/{108,109,110}, no tile-change event for chunk 184, class-33 handler $1D6F2 passes only mode 7 or mode 6+combat bit, interior twin mode 6 ($0106) with combat bit clear, USE movement goods overworld-only; live four-side holds/B grant nothing with or without key, stair 107<->106 loop real pads -- chest unreachable as shipped, design quirk). Vessel-mode arrival closed 2026-12-26: anchor 405 is a stand-on entry (B on the class-19 key via dir-4 recursion $0267F4/$026906; `--dragon-target 405` live loc 131 locword $3195, facing control loc 22 not 405 — correcting the 2026-12-24 B-entry-impossible claim); un-forged victory open (on-foot arrival closed impossible 2026-12-24, `--overland195`). | `docs/cutscene-fezzik.md` |
| [x] | **Darius, endgame monologue** (case 7) | `$1A520` (14 recs, ends `$1A588`, 0 XP) | TALK to Darius (identity 2472), menu option 10 → case 7 | Darius reveals he let the others find the Rings while he waited in Kaos, thanks Buc for bringing him all eleven, and reveals VOID (13 lines + exit grant). Greeting 666 arrives by the TALK path; bark 680 ("Die Sssorcerer sscum!") is a hostile TALK, not in the script. | Dialog **live-verified, all 13 lines** (probe_case7); speakers, exit transition, location number static-only. | `docs/cutscene-darius-endgame.md` |
| [x] | **Case 8 — battle-start stub** | `$1A590` (5 recs, ends `$1A5B0`, 0 XP) | **None reachable** | Op-15 resolution + three no-ops + 0 XP. Its only other caller (`$0368D8` in `combat_battle_start`) is dead code: two gates that cannot both pass. | **Static-only, unreachable.** | `docs/cutscene-case8.md` |
| [x] | **Case 9 — 50-XP grant** | `$1A5B8` (1 rec, op-0, 50 XP) | **None found** | A single op-0 granting 50 XP; no TALK trigger, no caller passes 9. Possibly a vestigial reward for a removed quest step. | **Static-only, unreachable.** | `docs/cutscene-case9.md` |
| [x] | **Final animation** (11 rings) | Gate `$02DD9A` in `sys_dispatch_action_2dcce` `$02DCCE`; Darius monologue is `sys_event_run` case 7 (`$1A520`); ending is `scene_draw` (`$17B88`) via step-event case 6 | USE the Holy Seal at loc 392 with all 11 ring bits set and event bit 143 clear → room 170; TALK Darius (template 424, bit 144) → battle; victory clears bit 144; step at Y≤20 → ending | Door opens (tile 275 at (15, 27)); Darius group in room 170, greeting 666 + monologue 667–679 → battle; post-victory step plays Book of Buc scroll, pictures, credits, text 1121, play resumes at the Academy. | **Live-proven 2026-12-18** (`--darius-walk`/`--darius-victory`, forged arrival/door bit/HP labelled; bit-144/143 controls live); Holy Seal USE in normal play **live-proven 2026-12-18** (`--seal-use`: real-pad START → Inven → Items → H Seal inside room 170; plain/10-ring text 1120 + door blocks, 11-ring text 1119 + bit 143 set + tile 275 + walk through, repeat 1120; forged arrival/seal grant/ring bits labelled); obtaining the seal **live-proven 2026-12-19** (`--seal-chest`: Bandit HQ treasury chest ev129/130 code 861 behind Bandit-ID door ev127 + Lenny treasury door ev128; plain 662/locked, ID-only 663/treasury locked, full 664 + "H SEAL TAKEN." + reopen empty; forged arrival/ID grant/bit 132 labelled); both prerequisites **live-proven 2026-12-19** (`--id-chest`: ID chest ev135/136 anchor 303, arrival only forged; `--lenny-rescue`: plain no-Flip-Stone control + `--grant-flip` chain rec145–149, bits 22 clear/132 set, Lenny absent on re-entry, forged 900 labelled); Flip Stone obtain **live-proven 2026-12-19** (`--flip-stone [--clear-bit23]`, ev23 anchor 99, arrival forged); spawn-table-28 Woman identity **closed 2026-12-23** (`--woman28`/`--woman28-control`: template 443 generic Vehicle Depot crafts merchant via branch 2 at anchors 76/80/186/210/224/240/291/305/387 dest 53, live at anchor 76 greeting + crafts Buy list, sibling anchor-292 control template 440; Nexus is spawn 76/template 194 anchor 195); vessel-mode arrival + un-forged victory open (on-foot arrival closed impossible 2026-12-24, `--overland195`). | `docs/cutscene-final-animation.md` |

## Status summary

- **Dialog text live-verified (message buffer logged):** cases 0, 1, 2, 5, 7
  outright; case 4 in segment/conditional probes and case 6 at its
  real location with forged gems (below); case 3
  has no dialog and its single record is live-proven. Cases 0 (texts
  210–220), 1 (221–226) and 5 (565–568) were logged 2026-12-13 with
  `tools/cutscene_probe.py` (stable-retro, VBlank-hook probe ROMs arming
  the script at loc 156); cases 2 and 7 by the earlier BlastEm probes;
  cases 3, 4, 6 on 2026-12-14 with the same tool. 7 of 10 menu scripts
  have live dialog-text proof (4 and 6 under the stated conditions);
  cases 8 and 9 are unreachable.
- **Cases 4/6 conditions (2026-12-14):** both scripts contain the
  all-zero op-15. At loc 156 template 342 is absent and event-bit 174
  is clear, so op-15 takes its fallback: picture `$4A`, *"You rot
  forever in the jail cell…"*, dialog lock cleared, script aborted,
  game resets — a jail game-over, now live-pinned. Case 6's dialog
  (638–641) is proved with bit 174 forced set (op-15 returns
  silently, the same flow as both-gems-present; superseded
  2026-12-20 by `--fezzik-walk [--grant-gems]` at anchor 405
  itself, greeting/lacks-a-gem/both-gems all live). Case 4 additionally
  hangs at its op-3 place of id 389 (unresolved at loc 156), so its
  dialog/effects are proved as segments from `$1A3C8` and `$1A418`.
- **Static-only:** per-scene remainders below
  (entry greetings, real-location triggers, unresolved speaker
  portraits). The only save state on hand is `slot_0` (location 156,
  Thalmus's room, mid-game); actors who do not resolve there leave
  picture byte `$00` in the probe log, recorded as unobserved.
- **Unreachable in the shipped ROM:** cases 8, 9.
- **No scene casts a spell record.** Case 0 and case 1 both fire mode-6
  projectiles (op-13 pose + op-4 spawn) that look like spells and are not:
  no spell record is referenced, no Power is deducted, the spell system
  never starts. The projectiles cannot hurt friendlies on contact — the
  collision-level protection is live-proven in case 0 by the shipped scene
  with no patch (Thalmus stays 140/140 through both impacts).

## Corrections to the landed Buc doc (`docs/cutscene-buc.md`) — applied

The Buc doc landed as PR #224 before the +96 rule and the handler
corrections were found. All eight deltas below are **applied and
verified in `docs/cutscene-buc.md`** (dialog 221–226 in §2/§5, op-1
`$02D802`, op-15 `$02D67C`, op-6 w4+96, op-11 arg order (w4, b3),
op-7 mechanism, El Gripa name 76); the list is kept as the record of
what changed, not as owed work:

1. **Dialog 125–130 → 221–226** (the STUN lesson; supports the doc's STUN
   reading). Text 226's "speaker 36" is resolved: live picture byte
   `$24` = 36 = Thalmus's portrait (2026-12-13 probe).
2. **Op-1 handler is `$02D802`, not `$02D67C`** (that is op 15's handler).
   Conclusion "Buc teleports to (6,17)" still holds via the
   leader-attitude indirection.
3. **Op-15 row is backwards** (`$02D67C` *is* the op-15 handler).
4. **Op-6 row is missing the +96** (enqueue w4+96 via
   `text_event_resolve(3, 11, w4)`).
5. **Op-11 arg order is (w4, b3)**, not (b3, w4).
6. **Op-7 row overgeneralizes** the w4 = 2 instance (El Gripa); the general
   mechanism is `combat_attacker_check` husking + the scaffold fan-out.
7. **El Gripa's name is 76, not 95** (95 is his `+0x02` id; 76 is `+0x14`).
8. The final-animation doc's earlier "sys_event_run ruled out" claim is
   already corrected in that doc (case 7 is the Darius script).

## Live-proven vs static-only — how to read it

"Live-verified" means observed on a running game with the script
pointer injected (`$FFC384` = script, `$FF0110` = `$FFFF`): BlastEm
0.6.3.4 from the `slot_0` state (probes k–k7, probe_case2,
probe_case7; logs in `.scratch-cutscenes/`), or stable-retro from a
fresh boot via the Buc route to loc 156 with a VBlank-hook probe ROM
(`tools/cutscene_probe.py`, cases 0/1/5 on 2026-12-13, cases 3/4/6 on
2026-12-14 — case 4 as segments, case 6 also with event-bit 174
forced; the tool's `--script`/`--set-event-bit` flags reproduce
exactly those conditions). Injection
bypasses the TALK menu, so entry menu text and the pre-menu greeting are
static-only everywhere except where the `$D3102` record pins them.
"Static-only" means traced to ROM bytes / `disasm/src/rop.s` and quoted
verbatim, but never run. Nothing here claims live proof it does not have.

## Open items (by scene; detail in the per-scene docs)

- **Cases 0/1:** entry closed 2026-12-24 (greeting chains
  rec103/104 and rec111-113, no menu option; full opening
  story + un-forged DragSt USE live plain, `--bit0-story`);
  identity of location 15 / (164,122) open;
  the per-tick mode-6 stepper (unlocated — the remaining piece for a fully
  "protection off" ROM); whether the mode-6 effect corresponds to Stun
  mechanically (remake design question).
- **Case 2:** exact Richi room / location number; `combat_battle_end`
  branch after op-0 w4 = 1.
- **Case 3:** confirm item-flag bit 20 is the false mustache (find the read
  site testing bit 20 of `$FFC340`); Lucius's location and which spell text
  494 grants; entry grant needs a theatre save state to probe (the
  script record is live-proven, 2026-12-14).
- **Case 4:** tower record is **391** (answered 2026-11-24, issue #273:
  both Tutu templates spawn at 391; record 389 is only an op-11
  tile-event location); tile 274/275/263/264 visuals; op-15 fallback
  is the jail game-over (answered 2026-12-14); bit-174 setter
  **pinned 2026-12-14, live-proven 2026-12-15**: dialogue event
  324 (Fiver leaving town, `w8 = $C10D` SET operand 269 →
  bit 174, reached by topic 24 → event 322 → yes → 323 → 324;
  texts 418/419/420, ev53 cleared, bit 174 set at anchor 249;
  see `docs/cutscene-tutu.md` §5/§9) — with it clear the scene
  aborts at op-15 into the jail game-over, so helping Fiver
  first is required to complete the scene. Menu text pinned
  2026-12-15: TALK → **City** (C 52 → topic 24; Job 22 / Class 23 /
  Quest 25), live-confirmed; event 406 is the topic-10 greeting on
  selecting Tutu, not a menu option, **live-proven at anchor 391
  2026-12-16** (text 502 picture `$2C` = 44, case 4 same dispatch;
  plain op-15 jail abort and conditional bit-174 completion at
  the real location); Fiver's removal on re-entry live-proven.
  Remainder: vessel obtainment/gate closed 2026-12-24 (`--vessel`: DragSt 986 from roaming template 31 plain-ROM, USE bit-0 gated, clearer $1A1D8; gate-forged Dragon enters 195; 405 B-facing impossible class 19, stand-on entry closed 2026-12-26 `--dragon-target 405` loc 131); live Dragon arrival 249 closed
  2026-12-25 (`--dragon249`: gem arbitrage + supplies +
  case 0 + un-forged flight, B-entry loc 69; see Yoppa
  doc §9) and 391 closed 2026-12-26
  (`--dragon-target 391`: Dragon stride 2 cells/tick,
  parity-matched dismount (330,91), foot 2, B-entry
  loc 122 locword $3187); (in-room walk,
  C-select, TALK cursor and tile cell all live-proven
  2026-12-16; on-foot arrival closed impossible
  2026-12-24, `--overland195`). Topic-38 caller
  origin closed 2026-12-26 (`--topic38`: topic 38 =
  Job follow-up via `$FF02A4` = topic+16 + tick
  bark arm `$022240`; Algoro rec98 live-fired by
  TALK -> Job with bit 163 set, text 194, battle,
  Eye -- Fight is not the only shipped trigger;
  see Yoppa doc §9).
  Recruitment mechanism pinned + Hack leg live
  2026-12-27 (`--recruit-sweep`,
  `--dragon-target 57`): joining is five dialogue
  spawn-party records gated by guild symbols
  833-837, fixed party slots Slash/Feather/
  Mortimer/Obliky/Alexi; Hack greeting at anchor
  57 live un-forged, bit 165 set, Show without
  833 no join. Knight symbol + Slash join live
  un-forged 2026-12-27 (`--knight-symbol` +
  `--knight-sweep`): Scourge template 91 anchor
  50 (stand-on, stair dest 37) ev15 Kngt Key 769,
  guard rec175 bit 16/door ev16, chest ev17/ev18
  Kn Sym 833, Hack rec171-174 Slash party slot 1.
  Spell buying live un-forged 2026-12-27
  (`--spell-buy` + `--spell-sweep`): discipline
  merchants gated by party array[cat-1] ($01FD86);
  Knight anchor 51 Cleave/Knives 65 each (Slash
  +0x2E bits 1/2), Archer anchor 54 refusal
  verbatim (no Feather), Sorc anchor 53
  Inform/Jolt 129 each (Buc bits 3/4), repeat
  buys charge 0. SPELLS-menu assignment live
  un-forged 2026-12-28 (`--spell-assign` +
  `--spell-assign-sweep`): world PICK selection
  is an exact no-op (no assignment; absent
  Feather not offered), combat PICK is the cast
  menu -- Inform writes Buc +0x25=3 without
  casting, Jolt refused, Clue/Stun cast through
  `spell_assign_by_rank` (bb70=1/0), roaming
  battle won (gold 1854 -> 1900).
  Feather join live un-forged 2026-12-30
  (`--feather-join` + `--feather-sweep`):
  Flower 904 bought anchor 145 (template 151,
  only offset-8 goods window), Mines descent +
  Quill Show-without-834 control, Lenny anchor
  90 Show-without-Flip control, Flip Stone ev23
  anchor 99, Lenny map 1089 (bit 22 clear, bit
  132 set), gatekeeper anchor 85 Show Flower
  (bit 20 set, door ev20 tile 274 -> 275),
  Arrow Show map -> Ar Sym 834, Quill Show 834
  joins Feather party slot 2 (party [1,14,9],
  XP 185 -> 285, bits 19/21 clear), repeat-Show
  controls at each step.
  Remainder: Mortimer/Obliky/Alexi joins,
  un-forged victory.
- **Case 5:** confrontation site **pinned 2026-12-16**: anchor 195
  nibble 3 (Great Cathedral interior on Keef's directions; event 465
  sets spawn-gate bit 139, chained from event 464 holding code 856);
  Yoppa portrait `$36` and op-0 battle transition live-proven;
  Keef dialogue **live-proven 2026-12-17** (TALK → Show = topic 9
  → events 464 → 465, leaf taken, bit 139 set; see Yoppa doc
  §8/§9); battle victory + ring code 640 grant live-proven
  2026-12-17 (forged-stat probe, bits 139/140 clear, no respawn);
  leaf obtained **live-proven 2026-12-17** at anchor 401
  (event 141 type-6 tile grant at (17,17) behind the 8-sensor
  puzzle, count 0→1, bit 141 cleared, repeat grants nothing;
  see Yoppa doc §8/§9).
  Remainder: live Dragon arrival 401 closed
  2026-12-26 (`--dragon249 --dragon-target 401`:
  stride-2 leg flight 226 cells to dismount (8,193),
  foot 1 to (8,192), B-entry loc 174 locword $3191;
  308 closed 2026-12-25, B-entry loc 104; story
  bit-0 progression closed
  2026-12-24, `--bit0-story`; vessel obtainment/gate
  closed 2026-12-24, `--vessel`; on-foot closed
  impossible, `--overland195`).
  Sensor
  reset **live-proven 2026-12-18** (`--leaf-reset`, PR #402):
  sensors persist on leaving while chunk 251 stays in the
  4-slot cache, reset only on cache eviction.
- **Case 6:** whose portrait 13 is (answered 2026-11-24, issue #273:
  the unattributed narration face, `$B86AE` rec 13; live picture byte
  `$0D` on text 640, 2026-12-14); where the Ring of Perfection goes
  (no grant of 650 exists in any dialog/script; a reader of bit 100
  HAS been found — `world_enter_location`'s kind-3 loop spawns ev100
  as a mode-5 ground item at (2,5) in anchor 405, and its pickup
  **live-proven 2026-12-20** grants code 650, bit 100 cleared,
  once-only — answered, see Fezzik doc §9); greeting 636 / lacks-a-gem
  637 / both-gems scene at anchor 405 **live-proven 2026-12-20**
  (`--fezzik-walk [--grant-gems]`, Fezzik portrait `$32`, op-0 battle
  loc 80; A-dismiss of 637 resets in the rig); battle victory +
  scene→victory→same-run pickup **live-proven 2026-12-20**
  (`--fezzik-victory`, labelled forged stats; reward `$7530`, bit 99
  cleared, bit 100 stays until pickup, battle return spawns ev100;
  `--unforged` control dies); gem obtainment **live-proven
  2026-12-21** (`--sun-gem [--grant-key]` ev97/98 chest +
  `--moon-gem [--set-bit101]` ev101 pool pickup, see Fezzik
  doc §9); priest dialogue **live-proven 2026-12-21**
  (`--sun-priest [--grant-medsup]` Quest + Show gives Sun
  Key 778 for MedSup 858; `--moon-priest [--set-bit183]`
  Quest gives note 1112, with bit 183 sets bit 101);
  MedSup obtainment **live-proven 2026-12-21**
  (`--medsup [--grant-pass]` Necromancer rec528/529 at
  anchor 114 grants 858 + bit 182 behind the guard's
  pass-1111 check, repeat once-only; pass forged);
  pass obtainment **live-proven 2026-12-22**
  (`--pass-pickup [--clear-bit102] [--chain-guard]`
  ev102 tile pickup anchor 298 (14,9) grants 1111,
  bit 102 cleared, once-only; chained with the genuine
  pass to the anchor-114 guard/Necromancer).
  Sparta arena chain **live-proven 2026-12-22**
  (`--sparta [--grant-note] [--unforged]` anchor 322:
  guard rec539 bit-90 door, beasts 313-316, King
  rec537 sets bit 183, chained to Moon Priest rec534
  bit 101; see Fezzik doc §9).
  Remainder: anchor-405 entry, un-forged victory
  (live Dragon arrival 392/401 closed 2026-12-26,
  `--dragon249 --dragon-target 392|401`: stride-2
  legs to dismount (12,185)/(8,193), foot 2/1,
  B-entry loc 170 / 174 locwords $3188 / $3191;
  249/308 closed 2026-12-25; story bit-0
  progression closed
  2026-12-24; Sun lava-platform walk closed
  2026-12-23; on-foot arrival closed impossible
  2026-12-24, `--overland195`).
- **Case 7:** fight trigger **live-proven 2026-12-18** in room 170
  (TALK → greeting 666 portrait `$25` → monologue → op-0 battle
  loc 80; Darius slot 2/twin 3, leader +`0x29` = 2); who says
  text 680 (VOID-cultist bark family, speaker unpinned).
- **Case 8:** ever reachable in an earlier build? What the `+14` == 251
  templates share; template 424's role at record 60.
- **Case 9:** what it rewards, if anything; any path outside
  `menu_select_screen` that reaches it.
- **Final animation:** ending chain **live-proven 2026-12-18**
  (room-170 Darius fight, victory bit-144 clear, `scene_draw`
  ending, text 1121, Academy return; see
  `docs/cutscene-final-animation.md`). Holy Seal USE in
  normal play **live-proven 2026-12-18** (`--seal-use`,
  real pads inside room 170; forged arrival/seal grant/ring
  bits labelled). Obtaining the seal **live-proven
  2026-12-19** (`--seal-chest`, Bandit HQ treasury chest;
  forged arrival/ID grant/bit 132 labelled); ID chest +
  Lenny rescue **live-proven 2026-12-19** (`--id-chest` /
  `--lenny-rescue [--grant-flip]`, arrival + 900 grant
  labelled); obtaining the Flip Stone **live-proven
  2026-12-19** (`--flip-stone [--clear-bit23]`, ev23 mode-5
  pickup at anchor 99, bit 23 cleared, no respawn; arrival
  forged, also buyable as trade goods); spawn-table-28
  Woman identity **closed 2026-12-23** (`--woman28`:
  template 443 Vehicle Depot crafts merchant, branch 2
  anchors 76/80/186/210/224/240/291/305/387, live at
  anchor 76; Nexus = spawn 76/template 194 anchor 195).
  Remainder: vessel-mode arrival, un-forged victory
  (on-foot arrival closed impossible 2026-12-24,
  `--overland195`).
- **Engine:** the grid+`$A` (`$FFB0B6`) writer / cycle driver (gates
  `sys_event_run` calls); the `$0A`-execution gate during the pan; op-0
  w4 meaning (0 vs 1 across scripts).
