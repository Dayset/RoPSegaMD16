# The Fezzik cutscene (Ring of Perfection)

The scripted scene in which Buc brings the Sun and Moon gems to Fezzik,
the two of them fit the gems into the slots at opposite ends of the room,
a Ring materializes — and Fezzik takes it. This is event-script case 6
(`menu_select_screen` `$02D3DC`). It is documented here as part of the RE
spec for the tribute remake (M7): every record, actor, line of dialog,
and the event call that does *not* grant the Ring.

> **A correction that shapes this whole document.** The dialog lines a
> cutscene shows are **not** the raw text records numbered by the script's
> `w4`. Op-6 calls `text_event_resolve(3, 11, w4)` (`$02D964` → `$02D9CA`),
> and with arg1 = 3 the resolver takes the `L032D9E` path
> (`$032D9E`–`$032DA6`): the displayed text record is **w4 + 0x60 (96)**,
> via `text_record_dispatch` (`$032EB0`–`$032EC4`, tables `$DDBD8` /
> `$E0A18`). The same +96 shift applies to TALK-dialog events (event N
> displays text N+96) and to op-15's `text_event_resolve(3, 11, 541)`,
> which shows text 637, not 541. Every line quoted below is therefore
> given by its **displayed** text-record number, with the raw `w4` /
> event id in parentheses. An earlier reading of this scene quoted the raw
> records (542–545) and identified the speaker as a crystal-ball "seer";
> that identification is withdrawn — the speaker is Fezzik, and the
> crystal-ball lines belong to another thread (see §10).

## At a glance

- **Script:** ROM `$1A4E8`–`$1A518`, 7 8-byte records, opcode = `abs(byte0)`,
  negative `byte0` chains to the next record, non-negative `byte0` pauses.
  Pointer `$FFC384`, engine `sys_event_run` (`$02D56A`, dispatch `$02DBB8`,
  relative jump table, base `$02DBE8`).
- **Location:** the trap room — event 100's location gate is `$D1D00`
  record 405 (key (329,184)); Fezzik's home is record 60 (see §8).
  Arrival is a **stand-on entry** (**live-proven un-forged
  2026-12-26**, §9): the key is class 19, so B facing it fails the
  class-16/dir+12 test ($0267CA), but B standing on it enters via
  the B handler's dir-4 recursion ($0267F4/$026906) — Dragon to
  dismount (328,185), foot onto the key, B, loc 131 locword $3195.
  This corrects the 2026-12-24 "shipped B-entry impossible" claim,
  which scoped only B facing the key.
- **Entry:** select Fezzik (C/TALK facing him at anchor 405): dialogue
  record 540 is the topic-10 greeting (identity 108), so the greeting
  text 636 and case 6 in `menu_select_screen` (`$02D3DC`) dispatch in
  the shipped path — no menu option is involved (**live-proven
  2026-12-20**, §9).
- **The scene:** Fezzik has been waiting for someone to help him open
  the trap and get the Ring of Perfection (text 636). If Buc lacks the
  two gems, Fezzik says so (text 637); otherwise the gems are fitted,
  the Ring materializes (text 640) — and Fezzik claims it (text 641).
- **Effects:** event-bit 100 set in the `$FFC326` bitmap; **no ring is
  granted by the scene** — there is no `inv_apply_resource` call
  anywhere in the script, and no dialog event grants item 650 (Ring of
  Perfctin). The scene grants **0 XP**. But bit 100 is the spawn gate
  for ev100, a mode-5 ground item (code 650) at (2,5) in anchor 405,
  and picking it up **does** grant the Ring — **live-proven
  2026-12-20** (`--fezzik-ring [--set-bit100]`, §9): "PERFCTIN TAKEN.
  (RINGS)", leader ring word +`$2E` `0x0000`→`0x0004`, bit 100
  cleared, no respawn. In fiction Fezzik takes the Ring; mechanically
  it is left on the ground for Buc — and the battle return itself
  spawns it, so the pickup works in the same continuous run after
  victory (**live-proven 2026-12-20**, §9), no leave/re-enter needed.
- **The gems:** Sun gem 859 is the contents of the locked
  chest ev97/98 at anchor 164 nibble 1 (5,5), opened with
  the Sun Key (778) the Sun Priest gives for MedSup 858;
  Moon gem 860 is the ev101 tile pickup at anchor 158
  nibble 3 (5,5) in the pool of foam, gated by bit 101
  from the Moon Priest after the Sparta arena chain.
  Both **live-proven 2026-12-21** (§9), with the Sun
  chest position forged and the key/bit-101 prerequisites
  forged. The forged position is now explained
  (**2026-12-23**, §9): the Sun lava platform is
  unreachable in normal play as shipped — no entry, stair,
  event, movement mode, item or spell reaches it — so the
  Sun gem chest cannot be opened without a position
  forge; that remainder is closed as a design quirk. The
  priest dialogue chains that supply those prerequisites
  are also **live-proven 2026-12-21** (§9): Sun Priest
  Quest + Show of MedSup gives the Sun Key; Moon Priest
  Quest gives the note, and with bit 183 set sets bit 101.
  Obtaining MedSup itself is likewise **live-proven
  2026-12-21** (§9): the Necromancer (template 131) at
  anchor 114 gives it in his greeting (rec528→529, bit
  182 once-only), behind the lab guard's pass check
  (code 1111). Obtaining the pass itself is likewise
  **live-proven 2026-12-22** (§9): the ev102 tile pickup
  at anchor 298 (14,9), chained in one run to the guard
  and the Necromancer with no pass forge. The Sparta
  arena chain that sets bit 183 is likewise
  **live-proven 2026-12-22** (§9): note 1112 shown to
  the King (rec536) and the arena guard (rec539, bit 90
  door) at anchor 322, arena beasts 313–316 defeated
  (bits 91/92 cleared), King greeting rec537 sets bit
  183, chained in one run to the Moon Priest rec534
  setting bit 101 with no bit-183 forge.
- **Exit:** op-0 (w4=1, as case 5) grants 0 XP, clears the dialog
  lock (`$FF0110`) and ends into battle with Fezzik's group (loc 80;
  **live-proven 2026-12-20**, §9). Victory (**live-proven
  2026-12-20** with labelled forged stats, §9) grants no item
  directly (reward `$7530`), clears bit 99 (Fezzik never respawns),
  leaves bit 100 set, and returns to anchor 405 with the ev100
  ground Ring already spawned at (2,5) for the same-run pickup.
  The lacks-a-gem branch instead aborts at op-15, and dismissing
  text 637 then resets the game in the probe rig (§9).

## 1. Entry

`menu_select_screen` (`$02D3DC`) sets `$FFC384` to one of ten script
pointers; case 6 is `$1A4E8` (dispatch table `$02D480`, base `$02D4A4`).
The in-game caller is `$02A188`, inside `npc_attitude_positive`
(`$0298D2`): it pushes a local `-$6(a6) & 0xFFF` as the case. The case is
reached from TALK-dialog event 540:

- Event 540 in the `$D3102` table (12-byte records): `+2 = 108`,
  `+8 = 0x4006`, `+10 = 0xF000`. The second dispatch (table `$02A1EE`,
  on `(rec+8 rol 4) & 0xF` = 4) takes action 4 → `$02A17C` →
  `menu_select_screen(rec+8 & 0xFFF)` = case 6 (`$02A188`).
- Event 540's own dialog text is text 636 (540 + 96): *"So we meet
  again, Buc. I have been waiting here for someone to show up and help
  me open the trap and get the Ring of Perfection."* — Fezzik's greeting.
- **No menu option yields event 540 (answered 2026-12-20):** record
  540's bytes are `00 0A 00 6C 00 00 91 6F 40 06 F0 00` — byte+1 =
  10 (topic 10, the first-selection greeting), word+2 = 108
  (Fezzik's twin identity), word+8 = `$4006` (action 4, case 6).
  Selecting Fezzik dispatches topic 10 into record 540, exactly as
  Tutu (406) and Yoppa (468); the TALK menu (23) opens behind the
  greeting but no option is picked. Live-proven at anchor 405 (§9):
  `$FF02A0` = 2 (template-342 slot), `$FF02A5` = 10, text 636
  picture `$32`, script pointer `$1A4E8`, lock `$FFFF`.

After loading the pointer, `menu_select_screen` clears `$FF00AC` and
`$FFA7FA`, sets `$FFB08A=$FF`, `$FF009C=$FFFF`, `$FF0110=$FFFF` (dialog
lock), calls `$138A8`, then `$1E5A0` or `$26DD2`, then `$26E44` if
`$FF009C!=0`. From then on the script runs on its own, about one
`sys_event_run` call per 4 ticks, gated by `grid+$A` (`$FFB0B6`).

## 2. Script table

Verbatim ROM bytes, `$1A4E8`–`$1A518`. `w4` is the record's word at +4,
`w6` the word at +6, `b1`/`b2`/`b3` the bytes at +1/+2/+3. Opcode is
`abs(byte0)`; a negative `byte0` means "run the next record
immediately", a non-negative `byte0` pauses until the next engine tick.
Handler addresses are from the verified dispatch table `$02DBB8`
(relative offsets, base `$02DBE8`).

| addr | bytes | op | meaning |
|---|---|---|---|
| `$1A4E8` | `0F 00 00 00 00 00 00 00` | +15 | Text-event resolve (all-zero record). Handler `$02D67C`. See §5. |
| `$1A4F0` | `06 00 00 00 02 1E 00 00` | +6 | Text w4=542 → **text 638**. Speaker `raise_by_id(0)` (leader). Handler `$02D964` (`sys_event_op6_text`). |
| `$1A4F8` | `06 00 00 00 02 1F 01 56` | +6 | Text w4=543 → **text 639**. Speaker `raise_by_id(342)` (Fezzik). |
| `$1A500` | `FA 00 00 0D 02 20 00 FF` | -6 | Text w4=544 → **text 640**. Speaker portrait b3=13 (w6=0xFF). |
| `$1A508` | `0B 00 00 01 00 64 00 00` | +11 | Event call w4=100, b3=1. Handler `$02DB06` → `npc_attitude_event_apply` (`$02B6E0`). |
| `$1A510` | `06 00 00 00 02 21 01 56` | +6 | Text w4=545 → **text 641**. Speaker `raise_by_id(342)` (Fezzik). |
| `$1A518` | `00 00 00 00 00 01 00 00` | +0 | Grant: w4=1, w6=0 → **0 XP** per party member, clear `$FF0110`. Handler `$02D5D4` (`sys_event_op0_grant`). |

### Opcode handlers used (dispatch `$02DBB8`, base `$02DBE8`)

| op | handler | name | does |
|---|---|---|---|
| 0 | `$02D5D4` | `sys_event_op0_grant` | Grant w6 XP per party member; clear `$FF0110`. |
| 6 | `$02D964` | `sys_event_op6_text` | Enqueue text w4 (displayed as w4+96); speaker = char[`npc_attitude_raise_by_id` (w6)].portrait, or b3 if w6 == 0xFF. |
| 11 | `$02DB06` | *(unnamed — see REPORT)* | Call `npc_attitude_event_apply` (`$02B6E0`, w4, b3). |
| 15 | `$02D67C` | *(misnamed `sys_event_op1_teleport` — see REPORT)* | Text-event resolve: Fezzik/gems check, else the location-392 / bit-174 / message branch. See §5. |

## 3. Actors

Char struct 52 B at `$FF02B4`; id → char via `npc_attitude_raise_by_id`
(`$02D50C`), which scans type-1 chars for `+0x02 == id` and returns the
attitude byte at `char[nameIdx].+0x26`. The mapping is per-scene, from
the char setup at entry — do not carry the Buc setup's mapping onto this
scene.

### Fezzik — id 342

- Template 342 (`$CF1AC` + 24×342): word0 = 108, words
  (108, 113, 121, 130, 137, 145), `+12 = 34`, `+16 = 0x3C` (60, home
  attitude, signed word), `+18 = 90`, `+19 = 2`.
- The template's spawn list starts with spawn 108 (`$CECF0` + 6×108):
  name index 144 = **'Fezzik'**, portrait byte 50. The remaining list
  entries (113, 121, 130, 137, 145) are all name index 0 = 'Nobody' —
  generic/encounter stat blocks, not named characters.
- Fezzik is the speaker of texts 636 (entry), 639 and 641 (via
  `raise_by_id(342)`), and the template the op-15 handler looks up.
  He is **not** a crystal-ball seer: the seer reading came from the
  unshifted raw text records 540–546; the shifted lines are Fezzik's
  Perfection-trap dialog.

### The leader — id 0

- The party leader (w4=0 / w6=0 in the op-6 speaker resolution). Speaks
  text 638 (*"I have both of the gems Fezzik."*) — the line is addressed
  to Fezzik, and the speaker resolves via `raise_by_id(0)`, the id-0
  slot (the leader in the `slot_0` setup; per-scene mapping otherwise
  open).

## 4. Dialog (verbatim)

Displayed text records (raw `w4` / event id in parentheses). All lines
are from `disasm/text/records_ddbd8.txt`.

- **Text 636** (entry, event 540 → 540+96; Fezzik): *"So we meet again,
  Buc. I have been waiting here for someone to show up and help me open
  the trap and get the Ring of Perfection."*
- **Text 637** (op-15, shown only if the leader lacks both gems; see
  §5): *"Unfortunately, both the Sun and the Moon gems are needed to
  free the Ring."*
- **Text 638** (op-6, w4=542; leader): *"I have both of the gems
  Fezzik."*
- **Text 639** (op-6, w4=543; Fezzik): *"Good, then let me help you get
  the Ring."*
- **Text 640** (op-6, w4=544; speaker portrait b3=13): *"The two of you
  each take a gem and fit it into the slots at opposite ends of the room.
  Suddenly a Ring materializes in the center of the chamber."*
- **Text 641** (op-6, w4=545; Fezzik): *"The Ring of Perfection. I'm
  afraid you're out of luck, Buc. This Ring is mine."*

No other dialog is shown in this scene. The crystal-ball / Ahab /
Bandit Hole lines (raw text records 540–546) are **not** in this script
— they are the raw records for events 540–546, and the lines the player
actually sees from those events are the +96 records 636–642 (see §10).

## 5. Effects

### The op-15 resolve — `$02D67C`

The all-zero op-15 at `$1A4E8` runs the op-15 handler verbatim
(`$02D67C`):

1. `world_find_char_template(0x156 = 342)` (`$031998`) — looks for
   Fezzik's template char. If found (the normal case here — this is
   Fezzik's scene):
2. `item_category_of(0x35B = 859, leader)` (`$02C8F2`) — tests whether
   the leader has item 859. Item categories (`$D66A0`, 20 records × 10
   B): category 13 = "items", count 33; item 859 = price record 180 =
   **"S Gem"** (Sun gem), item 860 = price record 181 = **"M Gem"**
   (Moon gem). If the leader does **not** have the S Gem, the text path
   runs: `text_event_resolve(3, 11, 0x21D = 541)` → displays **text
   637** (*"Unfortunately, both the Sun and the Moon gems are needed to
   free the Ring."*), `text_enqueue_message` with the speaker from
   char[`raise_by_id(342)`], clears `$FF0110`, `combat_select_unit`,
   `menu_set_mode(0)`.
3. If the leader **does** have the S Gem, `item_category_of(0x35C =
   860, leader)` is tested: if the leader also has the M Gem, the
   handler returns with no text (both gems present — the scene proceeds
   to text 638); if the leader has the S Gem but not the M Gem, the
   text path runs as above.
4. If template 342 is **not** found, the else branch (`L02D740`)
   runs: location 392 → release `party[0]` + spell effect 9; else
   bit 174 test → return; else message (74, 37) + song 4. Not expected
   in this scene. Bit 174's setter is pinned (2026-12-14, see
   `docs/cutscene-tutu.md` §5): dialogue event 324, Fiver leaving
   town (`w8 = $C10D`, SET operand 269 → bit 174; live-proven
   2026-12-15, `docs/cutscene-tutu.md` §9) — so this
   branch also returns silently for a player who helped Fiver,
   even with Fezzik absent. **Live-pinned 2026-12-14 (§9):** that message is
   picture `$4A` with *"You rot forever in the jail cell. You should
   have helped more people out when they were in trouble with the
   law."*, the lock clears, the script aborts and the game resets —
   a jail game-over, not a benign fallback.

Note the order: the op-15 gem check runs **before** the cutscene's
own lines. If Buc lacks a gem, text 637 is shown and the branch
clears `$FF0110`, which gates `sys_event_run` off — the same lock
clear that live-aborts the script in the jail fallback (§9) — so
text 638 (*"I have both of the gems Fezzik."*) never displays and
the contradiction never plays out. **Live-proven 2026-12-20 at
anchor 405 (§9):** text 637 picture `$32`, pointer stops at
`$1A4F0`, lock clear, target deselected (`$FF02A0` = 255), bit 100
clear, no text 638. Dismissing text 637 with A then resets the
game in the probe rig (idle/B/C leave the message up); whether a
normal overland arrival behaves identically is unobserved, as
arrival in the probe is forged.

### The op-11 event call — `npc_attitude_event_apply` (`$02B6E0`)

Op-11 (`$02DB06`) at `$1A508` calls `npc_attitude_event_apply(100, 1)`.
The routine first sets bit 100 in the event bitmap at `$FFC326`
(`sys_bitmap_write`), then looks up the 6-byte record at
`$D601E + 6*100` and dispatches on its kind (`rol5(word0) & 0xF`,
jump table `$02BBB4`).

- ev100: w0 = `0x1A8A`, kind 3, location 405, chunk 2, b4 = 2, b5 = 5.
  Code word0 & `0x7FF` = `0x28A` = 650 = **Ring of Perfctin** (ring
  items are 640–650; category 10 = rings, count 11 at `$D6707`).
- Kind 3 (`L02B9B8`) is the spawn/place-NPC path via the `$CF1C0`
  table — but it does **not** fire for this record. The guard passes
  only if `npc_attitude_raise_by_id(rec+2 word)` returns exactly
  $FFFF (not found — `moveq #$ff` sign-extends to $FFFF), which it does
  here (rec+2 = `0x2195`, no char carries it); then the routine indexes
  `$CF1C0` by rec+2 × 24 = 206,328 bytes past the table base — out of
  the 1 MB ROM. The read returns $FFFF, whose low 10 bits (1023) never
  match the current location (405), so the location gate fails and the
  path bails to the tail (which runs `combat_attacker_check` only if a
  char was found — none was). The same out-of-ROM index holds for all
  16 kind-3 records, so kind 3's spawn path **inside
  `npc_attitude_event_apply`** is effectively dead in the shipped ROM;
  its only reliable effect is the bitmap write. **Scoping note
  (2026-11-24, issue #273): the bit IS read elsewhere — by
  `world_enter_location`'s kind-3 loop (`L030CCC`, `$030CCC`), which
  checks only the event bit (`sys_bitmap_test($FFC326, d6)`) and
  spawns the event as a mode-5 entity on entry to the anchor. Live
  probe (`scratch-273/probe_273_t405.log.txt`): entering anchor 405
  with bit 100 set spawns ev100 as a mode-5 char (code 650, +0x06 =
  $202) at (2,5) — a gold-key ground item, visible in the room-view
  screenshot. So the op-11's effect is: set bit 100; the Ring then
  appears as a ground item in anchor 405 on entry. **Update
  2026-12-20: it is pickable and the pickup grants code 650**
  (live-proven, §9) via `world_step_tile`'s mode-5 arm (`$02A68C`),
  the same mechanism as the Flip Stone ev23 — no `inv_apply_resource`
  for 650 is needed. See open item 2 (answered).**
- **Net effect of the op-11 call itself: event-bit 100 is set. Nothing
  else happens at call time.** No NPC spawns, no item is granted, no
  tile changes. (The bit's effect lands later, on entry to anchor 405
  — see the scoping note above.)

### The Ring is not granted here

- The script contains no `inv_apply_resource` call. The op-11 does not
  grant anything (see above). The closing op-0 grants 0 XP.
- A scan of all `$D3102` dialog events for the grant action
  (first-dispatch action 6, `+10` nibble 6 → `inv_apply_resource(leader,
  id & 0xFFF, 1, 1)` at `$029B4E`) finds **no event granting item 650**
  (Ring of Perfctin). The ring grants that do exist nearby are
  different rings: event 313 grants 643 (Division), event 442 grants
  642, event 448 grants 649 (Calling), event 497 grants 647.
- The Ring of Calling (item 649) is granted by **event 448**
  (`+10 = 0x6289` → `inv_apply_resource(leader, 649, 1, 1)` + message +
  song 8). Event 448's own dialog text is text 544 (448+96) — the
  *"Here, take the Ring"* line — but event 448 is not the seer's
  dialog and not part of case 6; its speaker/context is not pinned.
  Do not conflate it with this scene.
- In-fiction, the Ring of Perfection materializes (text 640) and
  Fezzik takes it (text 641). A reader of event-bit 100 **has** been
  found (2026-11-24, issue #273): `world_enter_location`'s kind-3 loop
  (`L030CCC`) spawns ev100 as a mode-5 ground item at (2,5) in anchor
  405 on entry with bit 100 set. **The ground item is pickable and
  grants the Ring (live-proven 2026-12-20, §9)** — so Buc does get
  the Ring of Perfection, by picking it up in the trap room after the
  scene (spawn is on entry — and the battle return counts as an
  entry: **live-proven 2026-12-20**, §9, the ground Ring is already
  at (2,5) when play returns to 405 after victory, so no
  leave/re-enter step is needed; the earlier inference that one
  was is withdrawn). Whether bit 100 is also
  read as "Perfection obtained / attempted" anywhere else is still
  open; the pickup clears it, so it reads as a one-shot spawn gate.

## 6. Exit

Op-0 at `$1A518` (bytes `00 00 00 00 00 01 00 00`): w4=1, w6=0 — **0 XP**
to each party member, `$FF0110` cleared, and w4=1 ends into battle
with Fezzik's group (loc 80), as case 5's op-0 does
(**live-proven 2026-12-20**, §9: pointer `$1A520`, leader twin
repositioned to (5,7), Fezzik twin (5,3) with the five Nobody
twins). Fezzik takes the Ring in fiction and fights Buc for it;
the ground-item Ring (ev100) is what Buc picks up afterwards.
Battle victory and the full scene→victory→pickup chain are
**live-proven 2026-12-20** (§9, `--fezzik-victory`): with the
continuous labelled HP hold (Darius pattern) and A/B/C pads the
battle is won, `npc_attitude_adjust` finds no type-5 reward
record for template 342 (reward `$7530`, no direct grant),
clears bit 99 via the type-0 ev99 record, leaves bit 100 set,
and the return to anchor 405 spawns ev100 at (2,5) immediately.
The un-forged control (`--unforged`) loses: solo Buc (HP 20)
is killed ~618 frames into the battle, so an un-forged victory
remains an honest remainder.

## 7. Camera

There is no op-1 in this script — no teleport, no camera move. The
scene plays wherever the player stands when talking to Fezzik.

## 8. Location, chunk, room

The `$D1D00` table is 455 records × 10 B: +0 word = overworld key X,
+2 word = key Y, +4 byte = destination location number, +5 byte =
message index. Two records matter here:

| record | key (X,Y) | +4 dest | +5 msg | note |
|---|---|---|---|---|
| 60 | (164,113) | 49 | 19 | NOT a location for this scene — template 342's `+16` = 60 is the home **attitude** (signed word), not an anchor. Anchor 60's own msg is 19 ("A secret temple hidden in the jungle."). |
| 405 | (329,184) | 131 | 16 | **The scene runs here.** Event 100's location gate — the trap room (per text 640's room with slots at opposite ends). |

**Resolved 2026-11-24 (issue #273, live probe
`scratch-273/probe_273_t405.log.txt`): the scene runs at anchor 405.**
Entering 405 (nibble 2) spawns Fezzik (template 342, mode 1) and ev100
(the Ring, mode 5) at (2,5). Record 60 is ruled out: it is only the
`+16` home-attitude value, and anchor 60 is a jungle temple (msg 19),
not the trap room. Note that record 405's key (329,184) is close in X to the
Temple of Variation's record 393 (key (330,62)) but far in Y — they are
different rooms.

### Setup list (anchor 405, the trap room)

From `docs/npc-by-location.md` (rendered from the ROM) and the live probe
(`scratch-273/probe_273_t405.log.txt`). The trap room is anchor 405, key
(329,184), dest 131, msg 16, chunk 208 (11x11); the party enters at song
rec 131: (4,1) dir 2 song 15.

- Template 342, Fezzik, floor nibble 2, at (3,8) dir 2. Gate ev99
  (`80 00 01 56 00 00`, kind 0, w1 = 342), init SET; victory
  clears bit 99, so Fezzik does not respawn (**live-proven
  2026-12-20**, §9). Spawn list [108, 113, 121, 130, 137, 145] =
  Fezzik + five Nobodies. Home 60, w12 34, b18 90, b19 2.
- Location event at 405: ev100 (kind 3, nibble 2) spawns a mode-5 ground
  item, code 650 (Ring of Perfctin), at (2,5) when bit 100 is set
  (live-proven, renders as a gold key). The bit is set by the scene's
  op-11 `$1A508`; the Ring appears on entry after the scene — the
  battle return is such an entry (**live-proven 2026-12-20**, §9) —
  it is not granted by the script or by victory. **B facing it picks it up and grants code
  650 (live-proven 2026-12-20, §9), clearing bit 100 — once only, no
  respawn on re-entry.**
- ev99's kind-0 tile gate is anchor 342, not the trap room, so the op-11
  call has no tile effect at 405; ev99 matters here only as Fezzik's
  spawn gate.

## 9. Live-proven vs static-only

**Live-proven (2026-11-24, issue #273).** The 405 spawn is verified
by emulator probe, not by injecting into `slot_0`: the probe forges
`$FF0E92`/`$FF0E98`/`$FF0E16`, clears the seen ring, sets the event
bitmap, and calls `world_enter_location` directly
(`scratch-273/build_probe_273.py`, `run_probe_273.py`,
`probe_273_t405.log.txt` + screenshot). Entering anchor 405 nibble 2
spawns Fezzik (template 342, mode 1, +0x20 = 34, +0x22 = 15) and ev100
(mode 5, code 650, +0x06 = $202) at (2,5), visible in the room view as
a gold key on the ground. The earlier "none is safe with the save on
hand" caveat is superseded by this method. Everything else above is
from ROM bytes and `disasm/src/rop.s` unless marked open.

**Script probes (2026-12-14, `tools/cutscene_probe.py 6`, armed by
pointer at loc 156).** Plain, the script aborts at its first
record: template 342 is absent at loc 156 and bit 174 is clear, so
op-15 takes the jail fallback (picture `$4A`, *"You rot forever in
the jail cell…"*, lock cleared at `$1A4E8`, pointer stops at
`$1A4F0`, game resets). With `--set-event-bit 174` op-15 returns
silently — the same observable flow as the both-gems-present
branch — and the rest of the script runs to completion:

- Text **638** verbatim, picture `$17` (leader/Buc, `raise_by_id(0)`).
- Text **639** verbatim, picture `$00` — `raise_by_id(342)` does
  not resolve at loc 156, so Fezzik's portrait (50, static) is
  unobserved live.
- Text **640** verbatim, picture `$0D` (13, the b3 narration face).
- Op-11 sets event-bit **100** (0→1, live-observed in `$FFC326`).
- Text **641** verbatim, picture `$00` (Fezzik unresolved, as 639).
- Op-0: XP 0→0, items bitmap unchanged (no ring grant), lock
  cleared, pointer ends at `$1A520`.

**Pickup live-proven (2026-12-20, `tools/cutscene_probe.py
--fezzik-ring` plain control and `--fezzik-ring --set-bit100`
conditional run; forged arrival at anchor 405 nibble 2 labelled in
both, bit 100 forged set before entry in the conditional run — as
case 6's op-11 leaves it — real pads inside).** Entry (4,1) dest 131
chunk 208, Fezzik template 342 (slot 2, twin slot 3 at (3,8)) plus
the five Nobody twins in both runs. Control (bit 100 clear, its
initial state): no code-650 entity (only the unrelated leftover
Academy mode-5s 768 at (4,3) / 66 at (11,4)), B at entry and B facing
(2,5) from (1,5) both "There is nothing of interest there.", event
bitmap and leader ring word unchanged, code-650 count 0. Conditional
run: mode-5 entity slot 9, id 650 at (2,5), char +0x14 = 100; walk
to (1,5), face east, B — grant frame 4849, message ring slot 0 arg0
`$0043` (picture 67, the category-10 byte) / arg1 `$000C` (type 12) /
arg2 `$028A` (code 650). Screenshots: first the queued XP box
"Congratulations, Buc has earned 3000 experience points therefore
reaching the order of Influence. Maximum Health is now 95 points and
Maximum Power is 6000 points." (the Q10 minor-10 XP side-effect, see
`docs/cutscene-final-animation.md`), then behind it "PERFCTIN TAKEN.
(RINGS)" with the ring picture. Bit 100 cleared (event bitmap diff
post-entry→final exactly byte 12 `$DD`→`$CD`), leader ring word
+`$2E` `0x0000`→`0x0004` (bit 650%64 = 10), code-650 count
(`item_category_of` `$02C8F2`) 0 pre/post-forge → 1 after re-entry;
the `$FFC33E` inventory bitmaps are unchanged (rings live in the
per-char +`$2E` bitfield, not there). Repeat B on the empty cell:
"There is nothing of interest there.", ring word unchanged. Hook
re-entry via anchor 90: entry (4,1), **no code-650 respawn** (bit-100
gate), walk back to (1,5) and B grants nothing — the ground Ring is
once-only. Static backing: ev100 record bytes `1A 8A 21 95 02 05`
(kind 3, code 650, w1 `$2195` = anchor 405 nibble 2, offset (2,5));
`world_step_tile`'s mode-5 arm (`$02A68C`) takes the grant path
because 650/64 = 10 > 6, grants via `sys_struct52_set_field`, clears
the bit named by char +0x14, enqueues the type-12 message and plays
song 8 — identical to ev23 (Flip Stone), whose probe this reuses.
Regressions re-run green: `--flip-stone` (bit 23 cleared, count 1,
no respawn) and `--flip-stone --clear-bit23` (no spawn, count 0).

**Greeting, lacks-a-gem branch and both-gems scene at anchor 405
live-proven (2026-12-20, `tools/cutscene_probe.py --fezzik-walk`
plain control and `--fezzik-walk --grant-gems` conditional run;
forged arrival at anchor 405 nibble 2 labelled in both, gem grants
forged in the conditional run, real pads inside).** Entry (4,1)
dest 131 chunk 208; Fezzik template 342 slot 2, twin slot 3
identity 108 at (3,8), twin portrait byte +`$16` = **50** (hook
scan), plus the five Nobody twins. B control at entry: "There is
nothing of interest there." Walk to (2,8), face east, C (TALK):
`$FF02A0` = 2, `$FF02A5` = 10, menu 23, greeting text **636**
verbatim picture `$32` (50, Fezzik — portrait byte observed live;
screenshot shows his face), pointer `$1A4E8`, lock `$FFFF`.
Plain run (gem counts 859/860 = 0/0): A advances the greeting,
op-15 finds template 342 present and neither gem held, text
**637** verbatim picture `$32`, pointer stops at `$1A4F0`, lock
cleared, `$FF02A0` = 255 (deselected), bit 100 clear, XP 0, no
text 638 — the contradiction never plays out. Dismissing text
637 with A then resets the game (loc 0 at frame 5335, RAM cleared
at 5337; idle/B/C leave the message up, checked in exploratory
runs), so no repeat select or ring-cell B after the lacks-a-gem
branch is observed; arrival is forged, so whether normal
overland arrival resets identically is unobserved. Conditional
run (codes 859+860 granted via shipped `inv_apply_resource`
before entry, counts 0→1 each, items bitmap
`000001000000000100000000`→`000001000018000100000000`): the full
scene at anchor 405 itself — 636 picture `$32`, 638 picture
`$17` (leader), 639 picture `$32` (Fezzik, resolved live at last),
640 picture `$0D`, op-11 sets bit 100 (event bitmap byte 12
`$CD`→`$DD`, final bitmap diff exactly that byte), 641 picture
`$32`, op-0 pointer `$1A520`, lock cleared, XP 0, leader ring
word unchanged, gems not consumed (items bitmap unchanged
entry→battle), and the scene ends into **battle** (loc 80,
leader twin (5,7), Fezzik twin (5,3) HP 140 plus Nobody twins).
The runner stops at the battle transition. Regressions re-run
green: `--fezzik-ring` plain (no spawn, ring word `0000`) and
`--set-bit100` (pickup, ring word `0004`, bit 100 cleared, count
1), `--flip-stone` plain/`--clear-bit23`, and case 6 with
`--set-event-bit 174` at loc 156 (texts 638–641, pictures
`$17`/`$00`/`$0D`/`$00` as before).

**Battle victory + scene→victory→pickup chain live-proven
(2026-12-20, `tools/cutscene_probe.py --fezzik-victory` and
`--fezzik-victory --unforged` control; forged arrival and
forged Sun/Moon gem grants labelled in both, continuous
labelled battle HP hold in the victory run only — Fezzik-group
type-4 chars held at HP 1, leader twin at HP 500, Darius
pattern — real pads inside).** Static predictions, all
confirmed: no direct item grant, bit 99 clears, bit 100 stays
until pickup, no respawn. Scene as the `--grant-gems` run
(636/638/639/640/641, bit 100 set at op-11 frame 5452), battle
loc 80 from frame 5638 (leader twin (5,7) HP 500 held, Fezzik
twin (5,3) + five Nobodies HP 1 held), A/B/C pads win it:
bit 99 clears at frame 15091 (the `npc_attitude_adjust`
type-0 ev99 clear), return to loc 131 frame 15093 with
`$FFC410` enemy reward `$7530` (no type-5 record for template
342 — the Ring is not handed over), battle gold total 747
(leader gold 1000→1747), battle XP total 50/member, leader
ring word still `0000`, gems still held (counts 859/860 = 1/1,
items bitmap unchanged), bit 100 still set — and the char
table on return already holds ev100 as a mode-5 entity
(slot 2, id 650) at (2,5): **the battle return spawns the
ground Ring, no leave/re-enter is needed.** Walk to (2,6),
face north, B: pickup grants code 650 (frame 15430, message
ring arg0 `$0043` / arg1 `$000C` / arg2 `$028A`), leader ring
word `0000`→`0004`, bit 100 cleared, and the queued box reads
"Congratulations, Buc has earned 3050 experience points
therefore reaching the order of Influence…" (50 battle XP +
3000 ring XP). Repeat talk: template 342 absent from the char
table. Hook re-entry via anchor 90 (frame 32835→131): entry
(4,1), Fezzik slot `$FFFF`, no code-650 entity, B at (2,5)
grants nothing, ring word stays `0004`, gem counts still 1/1,
event bitmap diff vs pre-entry exactly byte 12 `$CD`→`$C5`
(bits 99+100 clear). Second hook re-entry (frame 49654→131):
same absence, B grants nothing, ring count 1 — once-only, no
respawn. Un-forged control: identical scene, battle from
frame 5638 with no HP hold, solo Buc killed at frame 6282
("You have been killed in battle. Your quest is over."),
bits 99/100 still set, no rewards — an un-forged victory
(with a real party/levels) is not run. Regressions re-run
green: `--fezzik-ring` plain (no spawn, ring word `0000`),
`--set-bit100` (pickup, `0004`, bit 100 cleared, no respawn),
`--fezzik-walk` plain (lacks-a-gem, A-dismiss reset, loc 0)
and `--grant-gems` (scene into battle loc 80, bits 99/100
set).

**Obtaining the Sun/Moon gems — pinned and live-proven
2026-12-21 (`tools/cutscene_probe.py --sun-gem [--grant-key]`
and `--moon-gem [--set-bit101]`; forged arrival labelled in
all four runs, real pads inside).** Exhaustive static sweep:
all 1,005 `$D3102` dialogue records checked — the 31
first-dispatch key-6 give records grant codes 65/274/642/
643/647/649/771/773/777/778/834–837/840/849/850/852/854/
857/858/862/1089/1094/1105/1107/1108/1112/1115–1117, none
859/860, and no `w8`/`w10` low bits equal 859/860 in any
record. All 161 `$D601E` events checked (kind counts 0:49,
1:31, 2:10, 3:16, 4:10, 5:23, 6:22) — exactly one record
carries code 859 and exactly one carries code 860 (below);
the 23 kind-5 battle rewards and 16 kind-3 mode-5 spawns
contain neither. Shops cannot sell them: buy code is
merchant-category×64+minor, category 13's merchant key
B = 0, so `shop_merchant_setup`'s last-match scan never
selects it (category 18, also B = 0, wins) — price records
180/181 ("S Gem"/"M Gem", raw 99) are value only. No
immediate 859/860 at any of the 45 `inv_apply_resource`
call sites in `disasm/src/rop.s`. Text mentions are exactly
three: 621 (sun gem), 630 (Moon gem), 637 (both, §4).

- **Sun gem (859): a locked chest in the Sun temple.**
  Event **97** (`106e10a40505`, kind 2, code 110 = locked,
  init CLEAR, key anchor **164** nibble 1, cell **(5,5)**;
  anchor 164 key (268,154) = 26°8′/15°4′, dest 107, chunk
  184) pairs with event **98** (`a35b00610100`, kind 4
  chest contents, code **859**, init SET, `w1` = 97,
  amount 1) — the same chest mechanism as the H Seal
  (ev129/130). Code 110 needs key item 110+668 = **778**
  ("Sun Key", price record 148). The key is dialogue
  record **525**'s give arm (`w10 = $630A`, text 621:
  *"I shouldn't do this but you can have my key… The sun
  gem opens half of the way to Perfection."*), chained from
  record 524 (topic 9 = Show, identity 366, `b5 = $FE`
  holding MedSup **858**, text 620; `w8 = $735A` takes the
  MedSup). Identity/template 366 is the Sun Priest at
  anchor 164 nibble 2, (5,9); his Quest chain is records
  521–523 (topic 25 = Quest, texts 617–619, the embalming
  fluid request). No dialogue record sets or clears bits
  97/98 (full SET/CLEAR/TOGGLE sweep: 50/18/1 words), so
  the chest contents are once-only. Live: plain run (no
  key) B facing the chest — *"You can't budge that without
  a key."*, tile 263, bits 97/98 = 0/1, gem count 0.
  `--grant-key` (code 778 forged via shipped
  `inv_apply_resource`, labelled; inv bitmap byte 0
  `$00`→`$04`): B opens it — queued boxes "SUN KEY USED.
  (KEYS)" (message ring arg0 `$57`/arg1 `$000B`/arg2
  `$030A` = 778) then "S GEM TAKEN. (ITEMS)" (`$56`/
  `$000C`/`$035B` = 859), tile 263→264, bits 97/98 =
  1/0, inv bitmap `000401000000000100000000`→
  `000401000008000100000000`, gem count 0→1 (after
  re-entry snapshot). Close (tile 264→263, bit 97 clear),
  reopen *"There is nothing interesting in that chest."*,
  hook re-entry via anchor 90 repaints tile 264 and
  close/reopen grants nothing — once-only. **Caveat:** the
  chest cell is ringed by terrain-33 lava/platform tiles
  272/273, impassable on foot from the floor ring in this
  rig (B from (5,8) facing it grants nothing, with or
  without the key; the stair tile 283 at (9,9) transitions
  nibble 1→0, loc 107→106), so the leader twin position
  (5,6) facing north is additionally forged after
  entry/re-entry, labelled. How the platform is walked
  onto in normal play was not observed here; it is
  answered below (**2026-12-23**): it cannot be, as
  shipped. The chest grant itself runs shipped.
- **Moon gem (860): a gated tile pickup in the Moon
  temple pool.** Event **101** (`335c309e0505`, kind 6
  tile pickup, code **860**, init **CLEAR**, key anchor
  **158** nibble 3, cell **(5,5)**; anchor 158 key
  (258,152) = 25°8′/15°2′, dest 110, chunk 187) — the
  same mechanism as the Flip Stone/leaf tile grants: B
  facing the cell with bit 101 set grants
  `inv_apply_resource(leader, 860, 1, 1)`, clears bit
  101, enqueues the type-12 message, song 8. Bit 101's
  only setter in the dialogue sweep is record **534**
  (topic 25 = Quest, identity 373 = the Moon Priest,
  template 373 at anchor 158 nibble 2, (5,9); `b4` = 22,
  `b5 = $FD` = bit 183 set; `w8 = $C065` SET 101;
  text 630: *"Thank you for negotiating on the behalf of
  my people. You can find the Moon gem hidden in the
  center of our pool of foam on the top floor of the
  temple."*). His Quest chain is records 531–533 (texts
  627–629; record 533 gives code **1112**, the "note" to
  the Spartan king). Bit 183's only setter is record
  **537** (topic 10 greeting, identity 307 = the King of
  Sparta, `b4` = 92/`b5 = $FA` = bit 92 clear — ev92 is
  template 314's spawn gate, cleared by the arena
  victory; `w10 = $C116`, operand 278−95 = 183; text 633,
  the arena-triumph favour). Live: plain run (bit 101
  clear, its initial state) walk into the foam pool
  (tiles 474, terrain 1) to (5,6), face north, B —
  *"There is nothing of interest there."*, gem count 0.
  `--set-bit101` (bit forged before entry, labelled, as
  record 534 leaves it; post-entry bitmap byte 12
  `$CD`→`$ED`): B at (5,6) grants — screenshot "M GEM
  TAKEN. (ITEMS)", message ring arg0 `$56`/arg1 `$000C`/
  arg2 `$035C` = 860, bit 101 cleared, inv bitmap
  `000001000000000100000000`→`000001000010000100000000`,
  gem count 0→1. Repeat B and hook re-entry via anchor
  90 (entry (1,4), walk back to (5,6), B) grant nothing —
  once-only. No position forge was needed: the pool foam
  is walkable, unlike the Sun lava platform.
- Regressions re-run green: `--fezzik-ring` plain (no
  spawn, ring word `0000`) and `--set-bit100` (pickup,
  count 650 = 1, bit 100 cleared), `--flip-stone` plain
  (count 900 = 1, bit 23 cleared) and `--clear-bit23`
  (count 0), `--fezzik-walk` plain (lacks-a-gem, reset)
  and `--grant-gems` (scene into battle, bit 100 set),
  `--id-chest` (grant, phase 6).

**Priest dialogue chains — live-proven 2026-12-21
(`tools/cutscene_probe.py --sun-priest [--grant-medsup]`
and `--moon-priest [--set-bit183]`; forged arrival and
spawn time gate labelled in all four runs, real pads
inside).** Both priests sit at (5,9) in nibble 2 of their
temple anchor (Sun: anchor 164, locword `$20A4`, dest 108,
chunk 185, template 366, spawn gated `$FF0E16>=558` forged
to 600; Moon: anchor 158, locword `$209E`, dest 109,
chunk 186, template 373, spawn gated `$FF0E16<=557`
forged to 0). One TALK session each: walk up, C-select
(greeting *"Welcome to the Celestial City area."*, menu 23,
topic 10), then menu picks by Down taps (Quest index 3 =
topic 25, Show index 7 = topic 9; `$FF02A5` confirms
25/9), A-advancing the MORE boxes between picks. Rig
notes: the TALK menu stays open behind the dialogue
boxes and C does not close it while a MORE box is up;
extra A taps at the open menu re-pick the current item
(a second Quest chain was observed that way), so the
runner A-advances only until the menu index moves again.

- **Sun Priest (records 521–525):** Quest runs the
  embalming-fluid chain live — *"I'm one of the guardians
  of the Ring of Perfection…"*, *"…special embalming
  fluids…"*, *"Try looking it up at the university
  library…"* (ring arg0 `$36` throughout). Plain Show
  (no MedSup): *"Take a look at this."* → *"You have
  nothing that interests me."*, inv bitmap unchanged
  (`000001000000000100000000`), no key. `--grant-medsup`
  (code 858 forged via shipped `inv_apply_resource`,
  labelled; count 0→1, inv bitmap
  `…000004000100000000`): Show runs *"Thank you for the
  embalming supplies…"* then *"I shouldn't do this but
  you can have my key… The sun gem opens half of the way
  to Perfection."* — MedSup taken and Sun Key granted in
  the same pick (ring arg0 `$56`/arg2 `$035A` = 858 lost,
  arg0 `$57`/arg2 `$030A` = 778 taken; inv bitmap
  `000001000004000100000000`→`000401000000000100000000`).
  Repeat Show in the same session: *"You have nothing
  that interests me."*, bitmap unchanged — no second key.
  So the `--sun-gem --grant-key` forge is now backed by
  the shipped dialogue that grants the key; obtaining
  MedSup itself is run in the next batch below.
- **Moon Priest (records 531–534):** plain Quest runs
  *"Like my brother the Sun Priest I am a guardian of
  the Ring of Perfection…"*, *"…Warriors of Sparta attack
  us frequently…"*, *"Take my message to the Spartan
  king…"* and grants the note (ring arg2 `$0458` = 1112;
  inv bitmap `000001000000000100000000`→
  `000001000000000100000100`), bit 101 stays clear;
  repeat Quest replays the chain, bitmap unchanged.
  `--set-bit183` (bit forged before entry, labelled, as
  the Sparta arena chain leaves it): Quest instead runs
  record 534 — *"Thank you for negotiating on the behalf
  of my people. You can find the Moon gem hidden in the
  center of our pool of foam on the top floor of the
  temple."* — and bit 101 sets 0→1 in the same pick, no
  note granted; repeat Quest replays text 630, bit 101
  stays set. So the `--moon-gem --set-bit101` forge is
  now backed by the shipped dialogue that sets the bit;
  the Sparta arena chain that sets bit 183 (record 537
  and the arena victory clearing ev92's gate) was not
  run here.
- Regressions re-run green: `--sun-gem` plain (locked
  refusal) and `--grant-key` (grant, reopen empty),
  `--moon-gem` plain (nothing) and `--set-bit101`
  (grant, repeat nothing), `--fezzik-walk` plain
  (lacks-a-gem branch).

**Obtaining MedSup 858 — pinned and live-proven
2026-12-21 (`tools/cutscene_probe.py --medsup
[--grant-pass]`; forged arrival labelled in both runs,
real pads inside).** Exhaustive static sweep: all 1,005
`$D3102` dialogue records checked — exactly one record
grants code 858, record **529** (`003208830000916f
c115635a`, topic 50 chain, identity 131, `wA = $635A`
first-dispatch key-6 give 858, `w8 = $C115` SET operand
277 → bit **182**; text 625: *"There will be no charge
for the fluids. A Necromancer never gets in the way of a
good embalming job."*). The only other records whose
`w8`/`w10` low bits equal 858 are the Sun Priest's
Show/take pair 524/525. All 161 `$D601E` events checked
(kind counts as the gem sweep) — none carries code 858.
Shops cannot sell it: category 13's merchant key B = 0,
as the gems (price record 179, "MedSup", raw 99, is
value only). No immediate 858/`$35A` at any of the 45
`inv_apply_resource` call sites in `disasm/src/rop.s`.
So rec529 is the only source in the families checked.
The Russian guide's cemetery lead verifies from ROM
data, below.

- **The Necromancer and the lab guard (anchor 114).**
  Record 529 chains from record **528** (`000a088315fc
  916f0211e064`, topic 10 greeting, identity **131**,
  `b4` = 21/`b5 = $FC` = bit 182 (21+161) **clear**,
  `w8` = 529 chain; text 624: *"Greetings. I'm busy
  working on an experiment right now. I take it you want
  some embalming fluids."*) — so the greeting itself
  grants MedSup, once-only: bit 182's only setter in the
  dialogue sweep is rec529, and ev182 (`00220a05030a`,
  kind 0) inits it CLEAR. Record 530 (topic 22, text
  626, *"I am the head researcher into the chemical side
  of Necromancy."*) grants nothing. Identity/template
  131 is at anchor **114** nibble 2, (5,6) dir 1, home
  90, w12 5, spawn [127] = Nobody, b18 90, b19 12;
  anchor 114 key (156,183) = 15′6″/18′3″, dest 76,
  chunk 153, entry (5,8) dir 0 song 14 — the guide's
  cemetery coordinates exactly. The guard is template
  **130** at (3,3) dir 3, home 50, spawn
  [127,127,127,127,64,64], b19 5: record **526**
  (topic 10, identity 130, `b5 = $FF` = leader does
  **not** hold `w8 & $FFF` = 1111, `wA = $3001`; text
  622: *"No one enters here without a pass. Prepare to
  die."*) vs record **527** (`b5 = $FE` = holds 1111,
  `wA = $3000`; text 623: *"I see you have a pass. Go
  on in."*). Code 1111 is category 17 minor 23, price
  record 243 "pass"; its source is event **102**
  (`b457312a0e09`, kind 6 tile pickup, code 1111, init
  SET, key anchor **298** nibble 3, cell **(14,9)** —
  beside template 268 at (15,10), whose topic-23 record
  517, text 613, says the Necromancers *"gave me a
  pass. I still have it around here somewhere."*;
  anchor 298 key (254,54), dest 162, chunk 239 32×32).
  No dialogue record grants 1111 (the 31 key-6 gives
  list in the gem sweep has no 1111), and ev102 is the
  only `$D601E` record carrying it.
- **Live, plain control (no pass):** entry (5,8) dest
  76 chunk 153, guard template 130 slot 2 auto-greets
  on entry — text 622 verbatim, ring arg0 `$0009`,
  `$FF02A0` = 2, `$FF02A5` = 10 — and battle follows
  (loc 80, leader twin (5,7), guard twins HP 125/80);
  idle-observed, solo Buc is killed (*"You have been
  killed in battle…"*), inv bitmap unchanged
  (`000001000000000100000000`), MedSup count 0, bit 182
  clear. Without the pass the lab cannot be entered in
  this rig; whether a stronger party could win the
  guard battle and then talk to the Necromancer is not
  run here.
- **Live, `--grant-pass`** (code 1111 forged via shipped
  `inv_apply_resource`, labelled; pass count 0→1, inv
  bitmap `…000100800000`): entry text 623 verbatim,
  ring arg0 `$0009`, no battle, loc stays 76; guard
  slot 2 + Necromancer template 131 slot 9, twin slot
  10 (wandered to (9,6) by the entry snapshot). Walk to
  (5,7), face east, C: `$FF02A0` = 9, `$FF02A5` = 10,
  menu 23, greeting text 624 then 625 verbatim (ring
  arg0 `$0009`; screenshot shows the TALK menu over
  text 624) — MedSup granted and bit 182 set in the
  same select (inv bitmap
  `000001000000000100800000`→`000001000004000100800000`,
  event bitmap final vs post-entry exactly byte 22
  `$00`→`$40`). A-advance/C-close, repeat TALK (two
  C-scan misses on the wandering twin, then select
  slot 9 at (1,7)): greeting is the generic *"Welcome."*,
  inv bitmap unchanged, bit 182 stays set — no second
  MedSup, once-only. So the `--sun-priest
  --grant-medsup` forge is now backed by the shipped
  dialogue that grants MedSup; obtaining the pass
  itself (ev102 at anchor 298) was forged here and
  remains a remainder, as does walking to anchor 114
  overland.
- Regressions re-run green: `--sun-priest` plain (Quest
  chain, Show *"You have nothing that interests me."*,
  inv unchanged) and `--grant-medsup` (Show takes 858,
  grants Sun Key 778, inv
  `000001000004000100000000`→`000401000000000100000000`,
  repeat Show nothing), `--moon-priest` plain (note
  1112 granted, bit 101 clear, repeat replays).

**Obtaining the pass 1111 — live-proven 2026-12-22
(`tools/cutscene_probe.py --pass-pickup
[--clear-bit102] [--chain-guard]`; forged arrival
labelled in all runs, real pads inside).** Static pin as
above: ev102 (`b457312a0e09`, kind 6 tile pickup, code
1111, init SET, key anchor 298 nibble 3, cell (14,9));
no dialogue record grants 1111 and ev102 is the only
`$D601E` record carrying it. Anchor 298 is a 32×32
interior (chunk 239, dest 162), so the prereq runner's
grid/cell-tile stride is now per-kind (32 here, 11
elsewhere). Entry (4,29) dir 0, loc 162, locword
`$312A`; template 268 is slot 10, its twin slot 13 at
(15,10) beside the pickup cell (tile 233); bit 102 is
set pre-entry (init SET, event bitmap byte 12 `$CD`),
pass count 0, inv bitmap `000001000000000100000000`.

- **Control, `--clear-bit102`** (bit 102 cleared before
  entry, labelled forged, as `--clear-bit23`): entry B
  control and B facing (14,9) from (14,10) both show
  *"There is nothing of interest there."*, inv bitmap
  unchanged, bit 102 stays clear — no grant without the
  bit. (Plain is the success run, not a control: ev102
  inits SET, as the Flip Stone ev23.)
- **Live, plain `--pass-pickup`** (arrival only forged):
  entry B control grants nothing; walk to (14,10), face
  north, B — *"PASS TAKEN. (PAPERS)"* (pickup screenshot;
  the type-12 box does not land in the `$FFBB86` text
  buffer, which still reads the control line), inv
  bitmap `000001000000000100000000`→
  `000001000000000100800000` (the same bitmap the
  `--grant-pass` forge produced), bit 102 clears 1→0 in
  the same press (event bitmap final vs post-entry
  exactly byte 12 `$CD`→`$8D`). Repeat B and hook
  re-entry via anchor 90 (entry (4,29) again) + B at
  (14,9) grant nothing, inv bitmap and bit 102
  unchanged — once-only.
- **Live, `--chain-guard`** (same run continued: after
  the re-entry check the hook transitions to anchor 114
  nibble 2 / dest 76, labelled forged arrival as
  `--medsup`, carrying the genuinely obtained pass; no
  pass forge anywhere in the run, pass count pre-entry
  0): guard auto-greeting is rec527 text 623 *"I see
  you have a pass. Go on in."* verbatim (ring arg0
  `$0009`, `$FF02A5` = 10), no battle, loc stays 76.
  The greeting box blocks movement until A-dismissed
  (approach walks blocked at entry (5,8) without it —
  observed, then fixed in the runner). Walk to the
  Necromancer, C: `$FF02A0` = 9, greeting texts 624
  then 625 verbatim, MedSup granted and bit 182 set in
  the same select (inv bitmap
  `000001000000000100800000`→`000001000004000100800000`,
  event bitmap final vs after-second-reentry exactly
  byte 22 `$00`→`$40`). Repeat TALK (two C-scan misses
  on the wandering twin, then select slot 9): generic
  *"Hello."*, inv bitmap unchanged, bit 182 stays set —
  no second MedSup. So the `--medsup --grant-pass`
  forge is retired: pass pickup → guard → Necromancer
  now runs end-to-end on shipped code with only the two
  arrivals forged. Walking to anchor 298 or 114
  overland is still not run.
- Regressions re-run green: `--medsup` plain (guard
  text 622, battle loc 80, killed, no grant) and
  `--grant-pass` (text 623, Necromancer grant + bit
  182, repeat *"Welcome."*), `--moon-gem` plain
  (nothing) and `--set-bit101` (grant, repeat/re-entry
  nothing), `--flip-stone` plain (bit 23 cleared,
  count 1 after re-entry, no respawn).

**Sparta arena chain — pinned and live-proven
2026-12-22 (`tools/cutscene_probe.py --sparta
[--grant-note] [--unforged]`; forged arrival labelled in
all runs, real pads inside).** Static pin: anchor **322**
nibble 3, key (115,215), dest 166, chunk 243 (32×32),
entry (30,15) dir 3. King template **307** at (23,16)
(spawn 181, twin HP 125): record **535** (topic 22,
text 631 *"I am the King of Sparta…"*), record **536**
(topic 9 = Show, `b5 = $FE` holding note **1112**,
`w8 = $F458`, text 632 *"So, those pathetic fools want
mercy… Prove yourself in my arena!"*, no chain/effect
word), record **537** (topic 10 greeting, `b4` = 92 /
`b5 = $FA` = bit 92 **clear**, `w10 = $C116` SET
operand 278 → bit **183**, text 633 *"Your triumph in
the arena entitles you to a favor…"*). Arena guard
template **312** at (18,16) (spawn 176, HP 65): record
**538** (`b5 = $FF`, not holding 1112, text 634 *"You
can't enter the arena until the King has given you
permission."*) vs record **539** (`b5 = $FE`, holding
1112, `w10 = $C05A` SET bit **90**, text 635 *"Very
well, you may enter. To be victorious, you must kill
both the bears and the dragons. Talk to the King when
you are done."*). Bit 90 is ev90 (`08633142110f`, kind
1, code 99, init CLEAR, anchor 322 nibble 3, cell
(17,15)): the arena door tile, 274 closed / 275 open.
Arena beasts, all home −90, `b19` 11: template **313**
(15,14, spawn 87, HP 140, gated ev91 `800001390000`
kind 0 init SET), **314** (12,13, spawn 92, HP 140,
gated ev92 `8000013a0000` init SET), **315** (14,16,
spawn 86, HP 95) and **316** (13,16, spawn 91, HP
125), the latter two seen-ring gated. Full dialogue
sweep: rec537 is bit 183's only setter and rec539 bit
90's only setter among the records checked; no record
sets/clears bits 91/92 (victory clears them, as ev99).
Note the exact gates: rec537 tests bit 92 only (not
91, not the note), and the guard tests the note
directly — Showing it to the King (rec536) has no
effect word, so it is flavour, not a mechanical
prerequisite, on the static reading.

- **Live, plain control (no note):** entry (30,15)
  dest 166, King slot 4 / guard slot 16 / beasts
  313–316 slots 18/20/22/24, bits 90/91/92/183 =
  0/1/1/0, door tile 274. King greeting generic
  *"Hello."* (bit 92 set, rec537 gated off), Show
  *"You have nothing that interests me."*, guard
  text 634 verbatim (no TALK menu, sel 255), walk to
  (16,15) west of the door has no path (wall column
  x=17), repeat King greeting *"Hello."* — bits
  90/183 stay clear, note count 0.
- **Live, `--grant-note`** (code 1112 forged via
  shipped `inv_apply_resource`, labelled; count 0→1,
  inv bitmap `000001000000000100000000`→
  `000001000000000100000100`; continuous labelled
  battle HP hold as `--fezzik-victory` — non-leader
  type-4 chars HP 1, leader twin HP 500): King Show
  runs text 632 verbatim; guard greeting text 635
  verbatim sets bit 90 in the same select (sel 16,
  TALK menu open) and the door tile repaints
  274→275. Arena battles by C-selecting each beast
  (313 *"GRRRRRrrrrowl!"*, 314 *"Roooaaaaarrr!"*,
  315 growl, 316 roar; wrong scan-hits on templates
  308/312 observed and dismissed/retried in the
  runner): victories return to loc 166, reward
  `$7530` each, gold/XP totals 248/50 (313, bit 91
  clears), 172/50 (314, bit 92 clears), 135/50
  (315), 223/41 (316), leader gold 1000→1778. All
  four beasts were killed in this run; whether
  315/316 are required is not separately run — the
  rec537 gate is bit 92 only (static, above). King
  greeting then runs text 633 verbatim and sets bit
  183 0→1 in the same select; repeat greeting
  replays text 633, bit stays set. Hook re-entry via
  anchor 90: entry (30,15), templates 313–316 all
  absent, bits 90/91/92/183 = 1/0/0/1 (event bitmap
  post-entry→after-reentry `…befacd…`→`…bee6cd…`
  byte 11, plus byte 22 `$00`→`$80`), King greeting
  text 633 again. The run then hook-transitions
  (via anchor 90, spawn time gate forged, labelled)
  to the Moon Priest anchor 158 nibble 2 carrying
  the genuinely set bit 183: Quest runs rec534 text
  630 and sets bit 101 0→1, repeat Quest replays —
  retiring the `--moon-priest --set-bit183` forge.
  Rig note: an earlier chain variant died on the
  error-402 Void screen at the Moon transition
  (screenshot; `docs/error-codes.md` — fatal-error
  display, not a timer); routing via anchor 90 and
  clearing the clock between transitions runs clean.
  Walking to anchor 322 overland is still not run,
  and obtaining the note itself is the Moon Priest
  rec533 grant (live-proven `--moon-priest` plain),
  forged here.
- **Live, `--grant-note --unforged`** (no HP hold):
  identical King/guard chain, solo Buc is killed in
  the first arena battle (template 313, *"You have
  been killed in battle…"*), bits 91/92/183 stay
  1/1/0 — an un-forged arena victory is not run.
- Regressions re-run green: `--moon-priest` plain
  (note chain, bit 101 clear) and `--set-bit183`
  (rec534, bit 101 set), `--flip-stone` (bit 23
  cleared), `--fezzik-walk` plain (lacks-a-gem).

**Sun temple lava platform — unreachable as shipped,
closed 2026-12-23 (`tools/cutscene_probe.py
--sun-platform [--grant-key]`, static sweep
`--sun-platform-sweep` embedded in the live log; forged
arrival labelled, key forged in the `--grant-key` run,
no position forge, real pads inside).** Plain verdict:
there is no normal-play route onto the platform, so the
ev97/98 Sun gem chest cannot be opened in the shipped
game; the `--sun-gem` position forge is the only way the
grant has been run. Exhaustive static sweep, scoped to
the tables named:

- **Geometry.** Chunk 184 (dest 107) is class-9 floor
  (tile 287) everywhere except 32 class-33 cells (tiles
  272/273, `$5EDC4` props `$8701`/`$857E`): the solid
  5×5 platform block x/y 3–7 holding the chest cell
  (5,5) (tile 273 under the ev97 paint 263), seven
  scattered cells (1,1)/(5,1)/(9,1)/(1,5)/(9,5)/(1,9)/
  (5,9), and the class-34 stair tile 283 at (9,9). The
  nearest floor cell to the chest is 3 cells away on
  every side, and B acts on the facing cell only
  (`world_step_tile` `$02A562`), so no B from the ring
  reaches the chest.
- **Entries.** Of all 455 `$D1D00` anchors, only 164
  (key (268,154), dest 107, song entry (1,4)) and 158
  (key (258,152), dest 110, entry (1,4)) enter the dest
  105–110 temple stack; no anchor lands on dest
  105/106/108/109, so those floors' song entries (all
  (5,5)) are never party placement. Stairs are
  B-activated (`world_step_tile` `$02AB0A`: tile 282 =
  dest+1, 283 = dest−1, player cell kept): dest 105
  stair (1,1) up, 106 (1,1) down/(9,9) up, 107 (9,9)
  down, 108 (1,1) up, 109 (1,1) down/(9,9) up, 110
  (9,9) down. The stack is two disconnected halves
  {105,106,107} and {108,109,110} — the Sun Priest
  floor (108) is reached from the Moon entrance, not
  from the Sun platform floor — and no stair lands on
  or beside the platform.
- **Events/templates.** The only `$D601E` event keyed to
  anchor 164 is ev97 itself (kind 2, nibble 1, (5,5));
  ev98 is its kind-4 contents link. No kind-1 door
  paint, sensor or tile-change event exists for chunk
  184, and dest 107's hazard case `$FF013E` is 0 (only
  dest 158/160/170/172/174 dispatch). Placement
  templates at anchor 164 are 362–366; nibble 1 has only
  template 365 (Woman) at floor cell (5,2). Nothing
  spawns on the platform.
- **Movement modes.** `move_cost_calc` (`$1C892`)
  dispatch `$1D784` via `$1D73E`: the class-33 handler
  `$1D6F2` (likewise 31 `$1D68E`, 32 `$1D6C0`) passes
  only travel mode 7, or mode 6 with `$FF010E` bit 0
  set; class 34 (`$1D722`) passes only mode 7. The
  interior leader twin is mode 6 (live: twin `+0x06 =
  $0106`, high byte 1; Woman twin `$011B`), and bit 0
  is combat-only — set at battle entry (`$035AA2`,
  after the transition to loc 80) and cleared on the
  battle return (`$036658`), so chunk-184 walking
  always has it clear. Foot/Dino/Boat/Ship/Dragon
  (modes 0–4) all fail the handler, and vessels are
  released on location entry regardless. Mode 5
  (dispatch skipped, free pass) and mode 7 are
  `+0x06` high bytes 2/3, which no leader setter
  produces (boarding copies a vessel's 1–4; mode-5
  ground items cannot be boarded).
- **Items/spells.** USE dispatch
  `sys_dispatch_action_2dcce` (`$02DCCE`): the movement
  goods — FlipSt (minor 4, `$02E116`), GateSt (11,
  `$02E1B0`), DragSt/BoatSt statues (22/23, `$02E4B4`),
  BrigSt bridge (24, `$02E64A`) — all head with
  `cmpi.w #1,ram_location_mode`, overworld only and
  refused in-location; the bridge additionally needs a
  facing stream tile `$30`/`$31`. Items USE arms are
  minors 6/7/15/29 only (Map/Sxtnt overworld, Finger at
  anchor 188, H Seal at anchor 392). No world-cast
  spell path exists (`docs/spells.md` §6.8).
- **Live, plain and `--grant-key`** (key count 0→1
  forged, labelled; inv bitmap `00040100…`): entry
  (1,4) loc 107 locword `$10A4`, twin `+0x06 $0106`,
  `$FF010E $0000`, `ram_location_mode` 2, hazard 0,
  chest tile 263, bits 97/98 = 0/1. Holding into the
  platform 480 frames from south (5,8), east (8,5),
  west (2,5) and north (5,2) never moves the twin;
  B facing the chest from each side shows *"There is
  nothing of interest there."* and grants nothing in
  both runs (gem count 0, bits 97/98 stay 0/1, tile
  stays 263). Stair loop with real pads: B facing 283
  at (9,9) from (9,8) → loc 106 locword `$00A4`, twin
  still (9,8), chunk 183 grid live; B facing 282 at
  (9,9) → back to loc 107. Screenshot: the chest sits
  on a raised lava block ringed by floor — as shipped
  it is scenery, not a reachable chest.
- Regressions re-run green: `--sun-gem` plain (locked,
  bits 97/98 = 0/1) and `--grant-key` (grant, gem count
  1 after re-entry), `--moon-gem --set-bit101` (grant,
  bit 101 cleared), `--woman28-sweep`.

**Anchor-405 arrival live-proven un-forged 2026-12-26**
(`tools/cutscene_probe.py --dragon249 --dragon-target 405` +
`--anchor405-sweep`; full entry in
`docs/cutscene-yoppa-ring-of-will.md` §9). Stand-on entry:
key (329,184) class 19, neighbours N/E class 1, S/W class
18; B handler `sys_struct52_flag_test` ($0265BE) enters a
facing anchor only on class 16/dir+12 ($0267CA), but its
dir-4 arm ($0267F4) bypasses the class test when an anchor
exists at the target cell, and the failure path recurses
with dir 4 ($026906) where `world_get_step_delta(4)` is
(0,0) ($01E076) — the leader's own cell. 23 of 455 anchors
are stand-on-only by key class (398 facing-class, 4
impassable-key, 30 placeholder (999,999)); 405 is the only
dest-131 anchor and ev100 the only event naming it. Live
plain ROM, real pads, no forge: gem-arbitrage + supplies,
case 0, Dragon legs D62 + R164 (226 cells) to dismount
(328,185), foot to (329,185), facing control B+U enters
terrain chunk loc 22, not 405 (CAMP out), step onto the
key, B enters loc 131 locword $3195 saved (329,184) twin
(4,1) frame 151208. Fezzik was not spawned on this entry
(clock 113 after CAMP; time-gated spawn, live-proven under
forged arrival above) — arrival is proven, same-run
greeting is not claimed.

Not live-proven: an un-forged battle victory (the
controls lose) and walking to anchors 298/114/322
overland. The Sun platform walk is
closed above as unreachable as shipped, not merely
unobserved.

## 10. Open items

1. **Who is portrait 13? — ANSWERED 2026-11-24 (issue #273, item 1).**
   Portrait 13 is the **unattributed narration face**, not a named NPC:
   `$B86AE` record 13 is a distinct face (unique palette, zero shared
   tiles with any other record), and its only three uses in the ROM are
   op-6 records with w6 = `0x00FF` (b3 override) for narration lines —
   texts 218, 219 (Thalmus-death dispersal) and 640 (this scene). No
   spawn record has portrait byte 13. Rendered at
   `scratch-273/portraits/rec13_6x6.png` (also
   `~/workspace/rop-work/blind-spots/cutscenes/portrait13.png`).
2. **Where does the Ring of Perfection go? — ANSWERED 2026-12-20.**
   A reader of event-bit 100 **has** been found: `world_enter_location`'s
   kind-3 loop (`L030CCC`) spawns ev100 as a mode-5 ground item at (2,5)
   in anchor 405 on entry with bit 100 set (live probe
   `scratch-273/probe_273_t405.log.txt`; the item renders as a gold
   key). No grant of item 650 exists in any dialog event or cutscene
   script, but none is needed: **B facing the ground item picks it up
   and grants code 650** (live-proven 2026-12-20, §9 — "PERFCTIN
   TAKEN. (RINGS)", leader +`$2E` bit 10 set, 3000-XP side-effect,
   bit 100 cleared, once-only, no respawn). Bit 100 is the one-shot
   spawn gate for the Ring's ground item, and the battle return
   itself is a spawning entry (**live-proven 2026-12-20**, §9:
   scene→victory→same-run pickup, reward `$7530`, bit 99 cleared,
   Fezzik absent on both re-entries); whether anything else reads
   bit 100 is still open.
3. **The gem-check contradiction — answered 2026-12-20.** The
   lacks-a-gem branch clears `$FF0110` and live-aborts the script
   at `$1A4F0` (§9): text 637 shows, text 638 never follows, bit
   100 stays clear. Entry is not gated on the gems — the greeting
   and scene start without them — but dismissing text 637 with A
   resets the game in the probe rig (forged arrival; normal
   overland arrival unobserved).
4. **The crystal-ball thread.** The Ahab / Bandit Hole / "Here, take
   the Ring" lines (raw text records 540–546) are the raw records for
   events 540–546, whose displayed texts are 636–642. Text 541 (the
   Ahab line) would be displayed by event 445 (445+96) or op-6 w4=445
   — which event or scene actually shows it is unpinned. The
   Observatory (text 902: *"Hello sir, welcome to the Observatory..."*,
   west of Richi per text 441) may be the seer's location, but the
   seer's identity and location are not pinned.
5. **Which record the scene runs at — ANSWERED 2026-11-24 (issue
   #273): 405.** Live probe entering anchor 405 spawns Fezzik and the
   Ring (see §8). Record 60 was never a candidate: template 342's
   `+16` = 60 is the home attitude, not a location.
6. **The menu-option text that yields event 540 — answered
   2026-12-20:** none. Record 540 is topic 10 / identity 108, the
   first-selection greeting itself (§1, §9).
7. **Op-0's w4=1 — answered for this scene 2026-12-20:** it ends
   into battle with Fezzik's group (loc 80), as case 5 (§6, §9);
   the XP amount is w6 = 0.
