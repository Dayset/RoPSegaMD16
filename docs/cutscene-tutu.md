# The Tutu cutscene (Tutu's tower)

The scripted scene in which Buc walks into the tower of the Great Enchanter
Tutu, is frozen and imprisoned by him, and is then rescued — in the loose
sense — by Fiver, who is doing work for Tutu. This is event-script case 4
(`menu_select_screen` `$02D3DC`). It is documented here as part of the RE
spec for the tribute remake (M7): every record, actor, line of dialog, and
the tile-change events it fires.

> **A correction that shapes this whole document.** The dialog lines a
> cutscene shows are **not** the raw text records numbered by the script's
> `w4`. Op-6 calls `text_event_resolve(3, 11, w4)` (`$02D964` → `$02D9CA`),
> and with arg1 = 3 the resolver takes the `L032D9E` path
> (`$032D9E`–`$032DA6`): the displayed text record is **w4 + 0x60 (96)**,
> via `text_record_dispatch` (`$032EB0`–`$032EC4`, tables `$DDBD8` /
> `$E0A18`). The same +96 shift applies to TALK-dialog events (event N
> displays text N+96) and to op-15's `text_event_resolve(3, 11, 541)`,
> which shows text 637, not 541. Every line quoted below is therefore given
> by its **displayed** text-record number, with the raw `w4` / event id in
> parentheses. An earlier reading of this scene quoted the raw records
> (407/408) and attributed them to the King of Doggania; that attribution
> is withdrawn — the King's lines belong to another scene (see §10).

## At a glance

- **Script:** ROM `$1A3B8`–`$1A4B8`, 33 8-byte records, opcode = `abs(byte0)`,
  negative `byte0` chains to the next record, non-negative `byte0` pauses.
  Pointer `$FFC384`, engine `sys_event_run` (`$02D56A`, dispatch `$02DBB8`,
  relative jump table, base `$02DBE8`).
- **Location:** Tutu's tower, anchor 391 (resolved 2026-11-24, issue #273; see §8). The scene's event calls are gated on records 389, 390 and 391 (see §8 for what each one is).
- **Entry:** select/talk to Tutu (template 389) — event 406 is his
  topic-10 greeting, not a TALK-menu option (pinned 2026-12-15, §1) —
  → case 4 in `menu_select_screen` (`$02D3DC`).
- **The scene:** Tutu freezes Buc and locks him in his cell (text 503);
  Fiver, who works for Tutu, offers to help (text 504). No spell record is
  cast and no combat happens — the "FREEZE!" is dialog only.
- **Effects:** event-bit writes 79, 80, 81 in the `$FFC326` bitmap
  (with tile changes only where the scene's location matches the event's
  gate), the op-15 resolution (see §5), and 500 XP per party member.
- **Exit:** op-0 grants 500 XP to each party member and clears the dialog
  lock (`$FF0110`).

## 1. Entry

`menu_select_screen` (`$02D3DC`) sets `$FFC384` to one of ten script
pointers; case 4 is `$1A3B8` (dispatch table `$02D480`, base `$02D4A4`).
The in-game caller is `$02A188`, inside `npc_attitude_positive`
(`$0298D2`): it pushes a local `-$6(a6) & 0xFFF` as the case. The case is
reached from TALK-dialog event 406:

- Event 406 in the `$D3102` table (12-byte records): `+2 = 2437`,
  `+8 = 0x4004`, `+10 = 0xF000`. The second dispatch (table `$02A1EE`,
  on `(rec+8 rol 4) & 0xF` = 4) takes action 4 → `$02A17C` →
  `menu_select_screen(rec+8 & 0xFFF)` = case 4 (`$02A188`).
- Event 406's own dialog text is text 502 (406 + 96): *"Stop Invader! I
  didn't invite you into my tower. FREEZE!"* — Tutu's greeting, spoken
  when the player picks the option that leads into the scene.
- **Which menu-option text yields event 406 — ANSWERED 2026-12-15:
  none; it is the greeting.** Event 406's record (`$D440A`, bytes
  `000a 0985 0000 916f 4004 f000`) has word0 = topic **10** and
  identity `0x985 - 0x800 = 389`; it is the only dialogue record for
  identity 389 (and identity 390, the post-scene Tutu, has none).
  Topic 10 is not produced by any TALK-menu entry (the menu topics
  are 22–25, below): it is queued when a new talk target is selected.
  `combat_select_unit` (`$02A2CA`), on selecting a different NPC
  outside combat, calls `shop_merchant_setup` (`$02A454`; arg push
  `$02A3DC`, call `$02A3E0` — an earlier `$02A3DC` citation of the
  routine itself was wrong), sets
  `$FF02A2` bit 1 and `$FF02A5 = 10` (`$02A3F2`); the tick
  (`npc_merchant_attitude_tick` `$021FE6`, code-10 arm `L0220AA`)
  then calls `npc_attitude_positive(char, 10)` the first time
  (`$FF02A2` bit 0 clear, `$0220D6`; bit 0 is cleared by
  `shop_merchant_setup` at `$02A466` and set by the tick at
  `$0220D2`), and topic 12 on a repeat selection. So walking up to /
  selecting Tutu in his tower fires text 502 and case 4 directly;
  there is no menu text to pick. **Live-proven at anchor 391
  2026-12-16 (§9):** text 502 with picture byte `$2C` (44), case 4
  starting in the same dispatch. **Normal-play selection
  live-proven 2026-12-16 (§9):** Tutu never proximity-selects
  (his AI mode 2 is the stationary arm of `npc_place_char`
  `$0337EE`, dispatch table `$0346F2` index 2 → `$0339A0` return;
  only modes 5 and 17 run the proximity arms `$0339A4`/`$033B8C`
  that set `$FF0120`). The player walks up and presses **C
  (TALK)** facing him; the shipped scan-ahead selects him
  (`$FF02A0` = his slot, `$FF02A5` = 10) and the greeting fires.
  In menus, **B is PICK** and **A is MORE** (message advance);
  C in a menu closes it without picking (all live-observed, §9).

### The TALK menu → topic mapping (pinned 2026-12-15)

The verb/menu table at `$CCDB8` parses as 26 menus ending exactly at
`$CD430`: a 12-byte header (10-byte name, type byte at +10, entry
count at +11) followed by 14-byte entries (11-byte name, +11 =
submenu menu index or 0, +12 = C-code, +13 = kind). Menu 23 is
**TALK** (`$CD310`, header `54 41 4c 4b 00…00 53 0b`, type `S`,
11 entries): Job (`$CD31C`, C 50), Class (`$CD32A`, C 51),
**City (`$CD338`, bytes `43 69 74 79 00 00 00 00 00 00 00 00 34 01`,
C 52)**, Quest (`$CD346`, C 53), `------`, Buy (submenu 5), Sell
(submenu 10), Show (C 23), Bribe (`$CD38C`, C 25), `------`, Fight
(submenu 1). `verb_exec` (`$01F296`) dispatches type `S` to
`L01F60C`; for a plain entry the generic arm (`L01F814`) copies the
C-code to `$FFBB6C` when kind +13 = 1 (`$01F868`) and, with no
submenu, falls into the C-code dispatch at `L02068E`. Its cumulative
subtractions land C 50/51/52/53 on `L0204DC`/`L020514`/`L02054C`/
`L020584`, which push topics **22/23/24/25** respectively — so
**Job → 22, Class → 23, City → 24, Quest → 25**. The City arm
(`L02054C`: `move.w #$18,-(a7)`, `npc_attitude_raise(leader, 0)`,
`npc_attitude_positive(char, 24)` at `$020578`) is the normal-play
route to Fiver's event 322: **talk to Fiver and pick "City"**. The
same dispatch corroborates the deal menu: ANSWER (menu 19, `$CD1AC`)
Yes C 13 → topic 47, No C 14 → topic 48. Live-confirmed
2026-12-15 (§9): selecting City via the shipped `verb_exec` fired
event 322 and text 418.

After loading the pointer, `menu_select_screen` clears `$FF00AC` and
`$FFA7FA`, sets `$FFB08A=$FF`, `$FF009C=$FFFF`, `$FF0110=$FFFF` (dialog
lock), calls `$138A8`, then `$1E5A0` or `$26DD2`, then `$26E44` if
`$FF009C!=0`. From then on the script runs on its own, about one
`sys_event_run` call per 4 ticks, gated by `grid+$A` (`$FFB0B6`).

## 2. Script table

Verbatim ROM bytes, `$1A3B8`–`$1A4B8`. `w4` is the record's word at +4,
`w6` the word at +6, `b1`/`b2`/`b3` the bytes at +1/+2/+3. Opcode is
`abs(byte0)`; a negative `byte0` (`F3`, `FC`, …) means "run the next
record immediately", a non-negative `byte0` pauses until the next engine
tick. Handler addresses are from the verified dispatch table `$02DBB8`
(relative offsets, base `$02DBE8`).

| addr | bytes | op | meaning |
|---|---|---|---|
| `$1A3B8` | `FF 06 01 00 00 00 00 00` | -1 | Leader teleport to (6,1). Handler `$02D802`. |
| `$1A3C0` | `FD 05 03 00 01 85 00 00` | -3 | Place id 389 (Tutu) at (5,3). Handler `$02D852` (`sys_event_op3_place`). |
| `$1A3C8` | `06 00 00 00 01 97 01 85` | +6 | Text w4=407 → **text 503** (Tutu). Speaker `raise_by_id(389)`. Handler `$02D964` (`sys_event_op6_text`). |
| `$1A3D0` | `FB 00 00 03 01 85 00 00` | -5 | Move id 389, step b3=3. Handler `$02D7D6` (`sys_event_op5_move` → `combat_move_unit` `$024984`). |
| `$1A3D8` | `05 00 00 02 00 00 00 00` | +5 | Move id 0 (leader), step b3=2. |
| `$1A3E0` | `FB 00 00 00 01 85 00 00` | -5 | Move id 389, step b3=0. |
| `$1A3E8` | `05 00 00 02 00 00 00 00` | +5 | Move id 0, step b3=2. |
| `$1A3F0` | `FB 00 00 00 01 85 00 00` | -5 | Move id 389, step b3=0. |
| `$1A3F8` | `05 00 00 03 00 00 00 00` | +5 | Move id 0, step b3=3. |
| `$1A400` | `FB 00 00 00 01 85 00 00` | -5 | Move id 389, step b3=0. |
| `$1A408` | `05 00 00 02 00 00 00 00` | +5 | Move id 0, step b3=2. |
| `$1A410` | `0D 00 00 01 01 85 00 04` | +13 | Pose id 389, heading b3=1 (east), template base w6=4. Handler `$02DB2E` (`sys_event_op13_pose`). |
| `$1A418` | `F5 00 00 00 00 4F 00 00` | -11 | Event call w4=79, b3=0. Handler `$02DB06` → `npc_attitude_event_apply` (`$02B6E0`). |
| `$1A420` | `F5 00 00 01 00 50 00 00` | -11 | Event call w4=80, b3=1. |
| `$1A428` | `05 00 00 02 00 00 00 00` | +5 | Move id 0, step b3=2. |
| `$1A430` | `05 00 00 02 00 00 00 00` | +5 | Move id 0, step b3=2. |
| `$1A438` | `0B 00 00 00 00 51 00 00` | +11 | Event call w4=81, b3=0. |
| `$1A440` | `05 00 00 02 00 00 00 00` | +5 | Move id 0, step b3=2. |
| `$1A448` | `0D 00 00 00 00 00 00 04` | +13 | Pose id 0 (leader), heading b3=0, template base w6=4. |
| `$1A450` | `0F 00 00 00 00 00 00 00` | +15 | Text-event resolve (all-zero record). Handler `$02D67C`. See §5. |
| `$1A458` | `FE 06 01 02 00 DA 00 00` | -2 | Spawn template 218 (Fiver) at (6,1), b3=2. Handler `$02D892` (`sys_event_op2_spawn` → `npc_place_group` `$02D004`). |
| `$1A460` | `05 00 00 02 00 DA 00 00` | +5 | Move id 218, step b3=2. |
| `$1A468` | `05 00 00 02 00 DA 00 00` | +5 | Move id 218, step b3=2. |
| `$1A470` | `05 00 00 03 00 DA 00 00` | +5 | Move id 218, step b3=3. |
| `$1A478` | `FA 00 00 4B 01 98 00 FF` | -6 | Text w4=408 → **text 504** (Fiver). Speaker portrait b3=75 (w6=0xFF). |
| `$1A480` | `F5 00 00 01 00 51 00 00` | -11 | Event call w4=81, b3=1. |
| `$1A488` | `0D 00 00 02 00 DA 00 04` | +13 | Pose id 218, heading b3=2, template base w6=4. |
| `$1A490` | `05 00 00 01 00 DA 00 00` | +5 | Move id 218, step b3=1. |
| `$1A498` | `05 00 00 00 00 DA 00 00` | +5 | Move id 218, step b3=0. |
| `$1A4A0` | `05 00 00 00 00 DA 00 00` | +5 | Move id 218, step b3=0. |
| `$1A4A8` | `0D 00 00 03 00 DA 00 04` | +13 | Pose id 218, heading b3=3, template base w6=4. |
| `$1A4B0` | `07 00 00 00 00 DA 00 00` | +7 | Attacker check, id 218. Handler `$02DA0A` (`sys_event_op7_check` → `combat_attacker_check`). |
| `$1A4B8` | `00 00 00 00 00 00 01 F4` | +0 | Grant: 500 XP per party member, clear `$FF0110`. Handler `$02D5D4` (`sys_event_op0_grant`). |

### Opcode handlers (dispatch `$02DBB8`, base `$02DBE8`)

The dispatch table holds signed word offsets from `$02DBE8`; every
handler address below was recomputed from the table bytes
(`$02DBB8`–`$02DBD7`) and matches the task's engine map.

| op | handler | name | does |
|---|---|---|---|
| 0 | `$02D5D4` | `sys_event_op0_grant` | Grant w6 XP per party member; clear `$FF0110`. |
| 1 | `$02D802` | *(unnamed — see REPORT)* | Teleport the party LEADER to (b1,b2); reposition camera; ignores w4. |
| 2 | `$02D892` | `sys_event_op2_spawn` | Spawn template char + `npc_place_group` (`$02D004`). |
| 3 | `$02D852` | `sys_event_op3_place` | Place char id w4 at (b1,b2). |
| 5 | `$02D7D6` | `sys_event_op5_move` | Move char id w4 one step (b3 = direction) via `combat_move_unit` (`$024984`). |
| 6 | `$02D964` | `sys_event_op6_text` | Enqueue text w4 (displayed as w4+96); speaker = char[`npc_attitude_raise_by_id` (w6)].portrait, or b3 if w6 == 0xFF. |
| 7 | `$02DA0A` | `sys_event_op7_check` | Attacker check on char id w4. |
| 11 | `$02DB06` | *(unnamed — see REPORT)* | Call `npc_attitude_event_apply` (`$02B6E0`, w4, b3). |
| 13 | `$02DB2E` | `sys_event_op13_pose` | Set draw record: +2 = b3 (heading), +4 = w6 (template base). |
| 15 | `$02D67C` | *(misnamed `sys_event_op1_teleport` — see REPORT)* | Text-event resolve: Fezzik/gems check, else the location-392 / bit-174 / message branch. See §5. |

## 3. Actors

Char struct 52 B at `$FF02B4`; id → char via `npc_attitude_raise_by_id`
(`$02D50C`), which scans type-1 chars for `+0x02 == id` and returns the
attitude byte at `char[nameIdx].+0x26`. The mapping is per-scene, from the
char setup at entry — do not carry the Buc setup's mapping onto this
scene.

### Tutu — id 389

- Template 389 (`$CF1AC` + 24×389): word0 = 186, words all 0,
  `+12 = 19`, `+16 = 0x46` (70, home attitude, signed word), `+18 = 90`,
  `+19 = 2`.
- The template's spawn list starts with spawn 186 (`$CECF0` + 6×186):
  name index 88 = **'Tutu'**, portrait byte 44. The dialog names him
  "the Great Enchanter Tutu" (texts 502/503), so id 389 is Tutu — the
  name comes from the spawn table, the title from the dialog.
- Placed at (5,3) by the script (`$1A3C0`); posed east (b3=1) at
  `$1A410`.

### Fiver — id 218

- Template 218 (`$CF1AC` + 24×218): word0 = 155, words all 0,
  `+12 = 32`, `+14 = 250`, `+16 = 0x32` (50, home attitude, signed word),
  `+18 = 90`, `+19 = 2`.
- The template's spawn list starts with spawn 155: name index 94 =
  **'Fiver'**, portrait byte 75. Text 504's speaker portrait is b3=75
  and the line introduces itself as Fiver — the identification is
  consistent on both legs (template → spawn → name, and dialog →
  portrait).
- Spawned mid-scene at (6,1) by op-2 (`$1A458`), the same cell the
  leader teleported to at the scene's start.

### The leader — id 0

- The party leader (w4=0 in the moves/poses). Teleported to (6,1) by
  op-1 (`$1A3B8`); the camera follows the leader.

## 4. Dialog (verbatim)

Displayed text records (raw `w4` in parentheses). All three lines are
from `disasm/text/records_ddbd8.txt`.

- **Text 502** (entry, event 406 → 406+96; Tutu): *"Stop Invader! I
  didn't invite you into my tower. FREEZE!"*
- **Text 503** (op-6, w4=407; Tutu, speaker = char[`raise_by_id(389)`]):
  *"That will teach you not to trespass in the tower of the Great
  Enchanter Tutu! Now rot forever in my cell!"*
- **Text 504** (op-6, w4=408; Fiver, speaker portrait b3=75): *"Why
  hello Buc, fancy meeting you here. It's Fiver. I'm doing some work for
  Tutu, but since you helped me out when I was in need, I'll give you a
  hand."*

No other dialog is shown in this scene. In particular, the King's
lines (raw text records 403–410: the Milk of Youth, the Regent, the
Ring of Division) are **not** in this script — they belong to another
scene (see §10).

## 5. Effects

### The op-11 event calls — `npc_attitude_event_apply` (`$02B6E0`)

Op-11 (`$02DB06`) calls `npc_attitude_event_apply(w4, b3)`. The
routine first sets/clears bit w4 in the event bitmap at `$FFC326`
(`sys_bitmap_write`), then looks up the 6-byte record at
`$D601E + 6*w4` and dispatches on its kind
(`rol5(word0) & 0xF`, jump table `$02BBB4`, offsets from
`$02BBCC`: kind 0 → `$02B9B8`, 1 → `$02B73C`, 2 → `$02B7CE`,
3 → `$02B860`; kinds ≥ 4 return after the bitmap write only).
**Correction (2026-12-16):** an earlier reading rotated this
mapping by one (kind 0/1 as the tile kinds); the live tile cell
below exposed it, and `docs/npc-by-location.md` had it right.
Kind 0 is the template spawn/remove gate (record +2 = template
id); kinds 1/2 are change-a-map-tile events via
`world_pos_add_x` (`$0319EC`, tile bases `0x112`/`0x107`
respectively — 0x107/0x108 is the closed/open chest pair), which
writes `value & 0x1FF` into the map cell at (b4, b5), preserving
high bits, only if the current location (`$FF0E92 & 0x3FF`) and
chunk nibble match the record's +2 word; kind 3 spawns a mode-5
ground item.

| call | event record | effect |
|---|---|---|
| `$1A418` w4=79, b3=0 | ev79: w0=`0x8000` kind 0, template 389 | Bit 79 **cleared** (b3 is the bitmap value): template 389's spawn gate closes (first-meeting Tutu removed). |
| `$1A420` w4=80, b3=1 | ev80: w0=`0x0000` kind 0, template 390 | Bit 80 set: template 390's spawn gate opens (post-scene Tutu on later entries). |
| `$1A438` w4=81, b3=0 | ev81: w0=`0x8863` kind 1, loc 391, chunk 6, b4=5, b5=4 | Bit 81 **cleared**. At location 391: tile `0x112`+0 = **274** at (5,4). |
| `$1A480` w4=81, b3=1 | ev81 (same record) | Bit 81 **set**. At location 391: tile `0x112`+1 = **275** at (5,4). |

The scene fires all three events in sequence. Ev79/ev80 flip
the two Tutu spawn gates (79 cleared, 80 set — live-observed
2026-12-14, §9); ev81 flips the tile at (5,4) between 274 and
275. **Tile cell live-read 2026-12-16 (§9):** chunk-199 buffer
(via the `$FFA896` pointer table), cell index 4×11+5: entry
(init SET) `0x0113` = 275, after the `$1A438` op-11 `0x0112` =
274, after the `$1A480` op-11 (bit-174 run) 275 again — the
op-11 path and the entry loop agree on base `0x112`, contrary
to the earlier rotated kind mapping. On screen (5,4) is the
chest/door-like object between the entry path and Tutu;
pressing B (GET) facing it from (5,5) before the scene says
*"It is locked and will not budge."* Tile 275 is also the
Fount-door tile (ev143, `docs/cutscene-final-animation.md`), so
274/275 is a closed/open door pair; whether this cell is
Buc's cell door specifically is not pinned beyond that.

### The op-15 resolve — `$02D67C`

The all-zero op-15 at `$1A450` runs the op-15 handler verbatim
(`$02D67C`):

1. `world_find_char_template(0x156 = 342)` (`$031998`) — looks for
   Fezzik's template char. In Tutu's tower Fezzik is (presumably)
   absent, so the routine takes the else branch (`L02D740`).
2. Else branch: if (`$FF0E92 & 0x3FF`) == `0x188` (392) → release
   `party[0]` and start spell effect 9. The tower is not record 392,
   so this does not fire here.
3. Else if `sys_bitmap_test($FFC326, 0xAE = 174)` != 0 → return
   silently. Bit 174 is byte 21, mask `$40`, of the `$FFC326`
   bitmap. There is no event record 174: the `$D601E` table has
   161 records (0–160), so the bytes at `$D601E + 6*174` are song
   data, not a tile event (an earlier kind-1/loc-264 reading of
   those bytes is withdrawn). Its setter is pinned below.
4. Else: clear `$FF0110`, `text_show_message(0x4A = 74, 0x25 = 37)`,
   `$FF0112 = 1`, `song_request(4)`, `msg_queue_consume(1)` ×3.
   **Live-pinned 2026-12-14 (§9):** picture byte `$4A` (74) and the
   line *"You rot forever in the jail cell. You should have helped
   more people out when they were in trouble with the law."* — a
   jail game-over. Clearing `$FF0110` gates `sys_event_run` off, so
   the script **aborts at op-15** and the game resets to title
   shortly after; Fiver's spawn, text 504 and the 500 XP never run.

So in this scene op-15 is a jail game-over abort — unless bit 174 is
already set, in which case it returns silently and the scene
proceeds.

**What sets bit 174 — PINNED 2026-12-14: helping Fiver leave town.**
Dialogue event 324 (`$D3102 + 12*324 = $D4032`, bytes
`0032 08da 0000 916f c10d d035`) is a topic-50 record for
identity `0x8DA - 0x800 = 218` (Fiver), displaying text 420
(*"<Fiver darts out the door>"*). Its first-dispatch word
`wA = $D035` is key 13 CLEAR operand 53 — ev53 is Fiver's spawn
gate at anchor 249 (key (152,19), dest 69; template 218 at
nibble 3, (2,9), init SET), so clearing it removes him on
re-entry. Its second-dispatch word `w8 = $C10D` is key 12 SET
operand 269, and `npc_attitude_event_apply` (`$02B6E0`) maps
operands ≥ 256 to bit `operand - 95` (`sub.w #$5f` at `$02B6F4`),
so 269 sets bit **174**. That ≥256 encoding is why earlier
searches for operand/op-11 `w4 = 174` found nothing: bits
161–183 are all set this way, by operands 256–278.

The surrounding records are the Fiver quest: the Magistrate and
jailer want him killed for cheating the Regent at poker (texts
412–414), a friend says to ask him to leave instead (text 416),
Fiver pleads his case (texts 417–418), and the topic-50 records
323/324/325 are his thanks (text 419), his exit (text 420, the
bit-174 setter), and his plea (text 421). How 324 is reached
(corrected 2026-12-15; an earlier RNG-tie-break reading of
323/324/325 is withdrawn): no `npc_attitude_positive` call site
passes topic 50 — `npc_merchant_attitude_tick` (`$021FE6`)
dispatches menu codes 14–45 as topics, 47/48/58 as the yes/no
answers, and the remaining callers pass 0/1/2/8/9/10/12/46/49
or −1/−2. The entry is event **322** (topic 24, identity 218,
text 418 *"I'll leave town… Do we have a deal?"*), the only
Fiver record at topic 24, so `shop_record_score` (`$0331A4`)
selects it on identity + topic. Its `wA = $A145` is key 10: with
no yes/no pending, the first dispatch (`$029E2A`) stores
`$FF02A6 = 322`, opens the deal menu (`cmd24_handler` arg
`$13`) and sets `$FF02A2` bit 2. Answering yes makes the tick
call `npc_attitude_positive(char, -1)`, which re-resolves event
322 from `$FF02A6`; key 10 with topic −1 resolves its `w8`
operand **323** (text 419), and 323's `w8 = $0144` is key 0
operand **324**, chaining into event 324 in the same dispatch
loop. Answering no (topic −2) resolves the `wA` operand 325
(text 421, the plea) and sets nothing. No prerequisite bit
gates 322 (`b5 = 0`), and Fiver stands at anchor 249 from new
game (ev53 init SET), so bit 174 is reachable well before the
tower. **Live-proven 2026-12-15 (§9):** the full
322 → yes → 323 → 324 chain ran in the main loop at anchor 249,
texts 418/419/420 with picture byte `$4B`, ev53 cleared, then
bit 174 set. This is exactly what text 504
means by *"since you helped me out when I was in need"*, and the
jail line's *"helped more people out when they were in trouble
with the law"*: enter Tutu's tower without having helped Fiver
and the shipped scene aborts into the jail game-over; help him
first and op-15 returns silently and Fiver rescues Buc.

Uniqueness, by family searched 2026-12-14: all 1,005 `$D3102`
dialogue records (first dispatch key 12 SET / 13 CLEAR / 5
TOGGLE: 34 records; second dispatch key 12/13: 35 records;
effective bit 174 occurs once, event 324 SET, and no clearer);
all 198 cutscene-script records (12 op-11s, effective bits
0–6, 79–81, 100 — none 174 or 269); all 15 `sys_bitmap_write`
call sites on `ram_event_flags` (init `shop_merchant_scan`
`$02B5F4` sets bits 0–160 from record top bits and **clears
161–183**, so 174 starts clear; shop writes clear 62/63 and set
180; lookup-driven writes take their bit from
`sys_copy_stride6_2d284`, which scans only records 0–160;
save/load restores bits 0–183 from the save buffer); and no
direct byte writes to `$FFC326`–`$FFC33D` exist in
`disasm/src/rop.s` (no literal or equate in that range except
`ram_event_flags` itself). Readers: op-15's test at `$02D76E`
is the only hard-coded reader of 174; the dialogue state
conditions cover bits 161–183 via `b5 = $FC/$FD`, `b4 = bit-161`,
for every value except `b4 = 13` (bit 174), and the
`world_enter_location` event loops scan only records 0–160.

### The rest

- **Op-7** (`$1A4B0`): attacker check on Fiver (id 218) via
  `combat_attacker_check`.
- **Op-0** (`$1A4B8`): 500 XP per party member; clears `$FF0110`.

No item is granted or taken, no character is killed, and no spell is
cast in this scene. Tutu's "FREEZE!" is dialog, not a spell record.

## 6. Exit

Op-0 at `$1A4B8` (bytes `00 00 00 00 00 00 01 F4`): 500 XP to each
party member, `$FF0110` cleared. The scene ends; control returns to
normal play.

## 7. Camera

Op-1 (`$1A3B8`, handler `$02D802`) teleports the party leader to (6,1)
and repositions the camera on the leader. There is no other camera move
in the script; Fiver's spawn at (6,1) puts him on the leader's cell.

## 8. Location, chunk, room

The `$D1D00` table is 455 records × 10 B: +0 word = overworld key X,
+2 word = key Y, +4 byte = destination location number, +5 byte =
message index. **The tower is anchor 391 (resolved 2026-11-24,
issue #273).** Both Tutu templates spawn there — template 389 at
nibble 6, (5,3), and template 390 at nibble 5, (5,4) (see
`docs/npc-by-location.md`). The first-meeting swap is the scan-set
bits: ev79 init SET gates template 389 (cleared by the Tutu script's
op-11 `$1A418`, b3=0); ev80 init CLEAR gates template 390 (set by
op-11 `$1A420`, b3=1). Live probe entering 391 nibble 5 spawns Tutu
(template 390) plus ev85 as a mode-5 ground item at (3,6)
(`scratch-273/probe_273_t391.log.txt`).

| record | key (X,Y) | +4 dest | +5 msg | note |
|---|---|---|---|---|
| 389 | (274,97) | 163 | 83 | **Not the tower** — an op-11 tile-event location (ev79's gate record). The script's "id 389" is template 389 (Tutu), which spawns at anchor 391, not at record 389. |
| 390 | (312,82) | 171 | 83 | **Lunatic Asylum** (per `docs/maps.md`) — not the tower. |
| 391 | (331,91) | 122 | 83 | **Tutu's tower.** |
| 392 | (12,184) | 170 | 83 | Scripted-encounter room (spell effect 9); not the tower — but op-15's else branch tests for it. |

Template 389's `+16` = 70 is the home **attitude** (signed word), not
a location — the earlier "home location (`+16`) is record 70" was the
same error as in the Fezzik doc.

### Setup list (anchor 391, Tutu's tower)

From `docs/npc-by-location.md` (rendered from the ROM) and the live probe
(`scratch-273/probe_273_t391.log.txt`). The tower is anchor 391, key
(331,91), dest 122, msg 83, chunk 199 (11x11); the party enters at song
rec 122: (5,9) dir 0 song 7.

- Template 390, Tutu, floor nibble 5, at (5,4) dir 0. Gate ev80, init
  CLEAR, set by the Tutu script's op-11 `$1A420` (b3=1). Spawn list
  [186, 138, 137, 137] = Tutu + three Nobodies. Home 65466 (signed -70),
  w12 19, b18 10, b19 5.
- Template 389, Tutu, floor nibble 6, at (5,3) dir 0. Gate ev79, init
  SET, cleared by the Tutu script's op-11 `$1A418` (b3=0). Spawn list
  [186] = Tutu. Home 70, w12 19, b18 90, b19 2.
- The first meeting shows template 389 (ev79 starts set, ev80 starts
  clear); after the scene runs, ev79 is clear and ev80 is set, so later
  entries show template 390 instead. The two Tutus never appear together.
- Location events at 391: ev85 (kind 3, nibble 5) spawns a mode-5 ground
  item, code 339, at (3,6) when bit 85 is set (live-proven, renders as a
  small red tablet); ev81 (kind 1, nibble 6) is the tile event at (5,4),
  see §5.
- Records 389 and 390 are separate rooms, not the tower: 389 is key
  (274,97), dest 163, chunk 240 (32x32), with eight seen-ring-gated Man
  templates at nibble 3; 390 is the Lunatic Asylum, key (312,82), dest
  171, chunk 248 (32x32), with Man templates at nibble 3. The script's
  "id 389" is template 389 (Tutu), not anchor 389.

## 9. Live-proven vs static-only

**Live-proven (2026-11-24, issue #273).** The 391 spawn is verified
by emulator probe, not by injecting into `slot_0`: the probe forges
`$FF0E92`/`$FF0E98`/`$FF0E16`, clears the seen ring, sets the event
bitmap, and calls `world_enter_location` directly
(`scratch-273/build_probe_273.py`, `run_probe_273.py`,
`probe_273_t391.log.txt` + screenshot). Entering anchor 391 nibble 5
spawns Tutu (template 390, mode 1, +0x20 = 19, +0x22 = −70) and ev85
(mode 5, code 339, +0x06 = $207) at (3,6), visible in the room view as
a small red tablet on the ground. The earlier "none is safe with the
save on hand" caveat is superseded by this method. Everything else
above is from ROM bytes and `disasm/src/rop.s` unless marked open.

**Script probes (2026-12-14, `tools/cutscene_probe.py`, armed by
pointer at loc 156).** The full script cannot run there: op-1
teleports the leader, then the pointer sticks at `$1A3C0` — the
op-3 place of id 389, which does not resolve at loc 156 — and the
game resets ~126 frames later. Text 503, the event-bit writes,
text 504 and the XP grant are therefore proved as segments, and
the op-15 behaviour both ways:

- `--script 0x1A3C8 --freeze 0x1A3D0`: text **503** enqueued
  verbatim; speaker picture byte `$00` — `raise_by_id(389)` does
  not resolve at loc 156, so Tutu's portrait (44, static) is
  unobserved live.
- `--script 0x1A418` (plain): ev79 cleared (1→0), ev80 set (0→1),
  ev81 cleared (1→0), leader moves run, then op-15 takes the jail
  fallback (picture `$4A`, jail line, lock cleared, reset). The
  records after op-15 never run.
- `--script 0x1A418 --set-event-bit 174`: op-15 returns silently;
  Fiver spawns, moves and poses; text **504** enqueued verbatim
  with picture byte `$4B` (75, the b3 override); ev81 set (0→1);
  op-7 runs; op-0 grants **500 XP** (leader XP 0→500, HP
  unchanged) and clears the lock at `$1A4C0`.

**Dialogue event 324 live-proven (2026-12-15,
`tools/cutscene_probe.py --fiver-leave`).** From the Buc route at
loc 156 the hook forges entry to anchor 249 nibble 3
(`$FF0E92 = $30F9`, `$FF0E98 = 69`, `world_enter_location`
`$03090A`; Fiver spawns as char slot 2, +2 = 218), calls
`shop_merchant_setup` (`$02A454`) on him, and arms the
menu-option byte `$FF02A5 = 24` with `$FF02A2` bit 1. The main
loop's own `npc_merchant_attitude_tick` then runs the shipped
dialogue: frame 4098 text **418** (picture `$4B` = 75, Fiver's
portrait, observed live) with `$FF02A6 = 322`; the runner's
A/B/C presses answer the deal menu (*"Please answer the
question."* → *"Yes, of course."*, picture `$17`); frame 4171
ev53 clears with texts **419** and **420** in the ring (both
picture `$4B`); frame 4174 bit **174** sets. Event bitmap
`bff7…fcfe62fb…a70100…` → `bff7…fcfe42fb…a70140…`: byte 6
`$62 → $42` (ev53), byte 21 `$00 → $40` (bit 174), no other
byte changes. The hook's forced-yes fallback (`$FF02A5 = 47`
after 1200 unanswered frames) never armed — the menu answer was
the game's. Forged, labelled: the location entry, the merchant
setup call, and the topic-24 menu byte. Not proved by this run:
walking to anchor 249 in normal play. (Which menu-option text
yields code 24 and Fiver's removal on re-entry were proved by the
two runs below.) Regression with the extended tool, same
day: case-4 segment `--script 0x1A418` plain still aborts at
op-15 into the jail line (picture `$4A`), and with
`--set-event-bit 174` still reaches text 504 (picture `$4B`)
and freezes at `$1A4C0`.

**Menu text for topic 24 live-confirmed (2026-12-15,
`tools/cutscene_probe.py --fiver-city`).** Same forged anchor-249
entry + merchant setup, but `$FF02A5` is not forged: the hook forges
the TALK menu state (menu 23 record `$CD310` in `$FFBB82`,
`$FFA7F8 = 23`, selection index `$FFBB72 = 2` = City, leader talk
target = Fiver's slot) and calls the shipped `verb_exec`
(`$01F296`) once. Frame 4091: `$FF02A6 = 322` and text **418**
(*"I'll leave town… Do we have a deal?"*) in the message buffer —
City → C 52 → topic 24 → event 322, as traced in §1. Forged,
labelled: the location entry, merchant setup, menu state and talk
target; the entry dispatch, topic and event selection are the
shipped code. Limit, honestly: `verb_exec` was called from the
VBlank hook and the game did not resume cleanly afterwards (the
post-call snapshot in the hook never ran), so this run proves the
City → 322 step only, not the full chain — that remains the
`--fiver-leave` run above, and cursor navigation/rendering of the
TALK menu in normal play is still unobserved live.

**Fiver's removal on re-entry live-proven (2026-12-15,
`--fiver-leave` extended).** After bit 174 set (phase 4), the hook
waits 240 frames, re-enters anchor 249 (`$FF0E92 = $30F9`,
`$FF0E98 = 69`, `world_enter_location` `$03090A`) with ev53 clear
and rescans the char table for template 218: **absent**
(`fiver_slot_after_reentry = $FFFF`, vs slot 2 on first entry;
event bitmap unchanged by the re-entry,
`bff7…fcfe42fb…a70140…`). Forged: the re-entry call itself, as with
the first entry; the spawn gating is the shipped code.

**Entry greeting live-proven at anchor 391 (2026-12-16,
`tools/cutscene_probe.py --tutu-greeting`).** From the Buc route at
loc 156 the hook forges entry to anchor 391 nibble 6
(`$FF0E92 = $6187`, `$FF0E98 = 122`, 11x11 grid base
`$FFA7FC = $FFB09C` — the write `world_location_transition` makes
for dest < 153 at `$01DC08`; leaving loc 156's 32x32 grid base in
place resets the game one frame after the greeting arm, observed
before this was added), calls `world_enter_location` (`$03090A`)
and Tutu spawns by the shipped ev79 gate: template 389 char slot 2,
mode-4 twin slot 3, twin portrait byte **44**, `+0x20 = 19`,
`+0x22 = 70`; template 390 absent (`$FFFF`); bitmap unchanged by
entry (`bff7…f3dcbe…a70100…`, ev79 = 1, ev80 = 0, ev81 = 1). The
hook then calls `shop_merchant_setup` (`$02A454`) on him and arms
`$FF02A5 = 10` with `$FF02A2` bit 1 once — exactly
`combat_select_unit`'s writes at `$02A3E4`–`$02A3F2` — and the main
loop's own tick dispatches topic 10: frame 4084 text **502**
(*"Stop Invader! I didn't invite you into my tower. FREEZE!"*,
picture byte `$2C` = 44, Tutu's portrait observed live) with
`$FFC384 = $1A3B8` and `$FF0110 = $FFFF` — event 406 and case 4 in
one dispatch. The full script then runs at the real location:
frame 4126 text **503** (picture `$2C` — `raise_by_id(389)`
resolves at 391, unlike loc 156), Tutu/leader moves and pose
(pointer steps `$1A3D0`–`$1A448`), ev79 cleared and ev80 set
(bitmap `…f3dcbe…` → `…f35cbd…` at script end), ev81 cleared at
its op-11 (the loc-391 tile-263 write's gate is satisfied; the
tile cell itself was not read). Plain (bit 174 clear) op-15 takes
the jail fallback at the real location: frame 4979 picture `$4A`,
*"You rot forever in the jail cell…"*, lock cleared, pointer stops
at `$1A458`, game resets to title shortly after. Forged, labelled:
the location entry (incl. grid base), the merchant-setup call, and
the topic-10 byte. Not proved: walking to anchor 391 and selecting
Tutu with the cursor in normal play.

**Conditional completion at anchor 391 (2026-12-16,
`--tutu-greeting --set-event-bit 174`).** Same forged entry and
greeting (text 502, picture `$2C`, frame 4084), with bit 174 set by
the hook after entry (labelled conditional — the shipped setter is
event 324, §5). Op-15 returns silently, Fiver spawns/moves/poses,
text **504** runs (frame 5289, picture `$4B`), ev81 is set again
(bitmap `…f35cbf…a70140…`), op-7 runs, and op-0 completes the
scene at the real location: pointer `$1A4C0`, lock cleared, leader
XP 0 → 500. So the whole case-4 scene, greeting included, is now
live-proven at anchor 391 under exactly the bit-174 condition the
shipped game requires.

**Shipped selection call (2026-12-16, `--tutu-select`).** Same
forged entry, but no menu byte forged: the hook calls the shipped
`combat_select_unit` (`$02A2CA`, selector = leader's twin slot 1,
target = Tutu's twin slot 3) once. It queues the greeting exactly
as traced — `$FF02A0 = 2` (Tutu), `$FF02A5 = 10`, `$FF02A2 =
$000A` — but the call runs in VBlank-hook context (it opens the
cmd24 menu) and the game does not resume afterwards, the same
limit as `--fiver-city`'s `verb_exec`. This proves the queue
writes live, not the dispatch; the dispatch is `--tutu-greeting`
above. Regression with the extended tool, same day:
`--fiver-leave` still runs 322 → yes → 323 → 324 (ev53 cleared,
bit 174 set, Fiver absent on re-entry) and case 5 still freezes at
`$1A4E8` with texts 565–568.

**Normal-play walk + select at anchor 391 (2026-12-16,
`tools/cutscene_probe.py --tutu-walk`).** The hook waits 200
VBlanks after the Buc route reaches loc 156 (forging earlier, or
at delays 0/120/300, races the Academy entry and can trip
error 24 / reset; delays 60/160/200/240/360/480 worked), sets
only `$FF0E92 = $6187` and calls the shipped
`world_location_transition(1, 122, -1)` (`$01DA6C`), which
releases the Academy chars, sets the 11×11 grid and location
mode, and enters 391 nibble 6 (leader twin (5,9), Tutu slot 2 /
twin 3 at (5,3), cell (5,4) = 275). No merchant setup, menu
byte or selection call is forged. Real pads only: hold Up,
leader twin (5,9) → (5,5) (frames 4400–4462; walking straight
into Tutu's cell also works, his twin is displaced — he never
proximity-selects, §1), then C (TALK) facing north: frame 4582
`$FF02A5 = 10`, frame 4601 text **502** picture `$2C` with
`$FFC384 = $1A3B8`, `$FF0110 = $FFFF`, `$FF02A0 = 2` — the
shipped input path selects Tutu and case 4 starts. Plain run:
text 503, cell (5,4) 275 → 274 at the ev81 op-11 (frame 5259,
ptr `$1A440`), op-15 jail abort frame 5487. Conditional
`--set-event-bit 174` (labelled; shipped setter is event 324):
cell 274 → 275 at frame 5791, text 504, ptr `$1A4C0`, leader
XP 0 → 500. Forged, labelled: the anchor word and the
transition call (arriving at 391). Not proved: walking to
anchor 391 overland in normal play.

**Normal-play TALK cursor + City + Yes at anchor 249
(2026-12-16, `--fiver-walk`).** Same method (transition(1, 69,
-1), `$FF0E92 = $30F9`; leader twin (9,5), Fiver slot 2 at
(2,9)). Real pads: walk to (8,9), C facing west — scan-ahead
selects Fiver (frame 4977, `$FF02A0 = 2`, `$FF02A5 = 10`),
topic-10 greeting *"Doggon's slime bucket Regent sent you,
right?…"* picture `$4B`, TALK menu 23 opens at index 0. Two
6-frame Down taps step the cursor 0 → 1 → 2 (City; held Down
auto-repeats ~every 6 frames, highlight rendering observed in
the menu screenshots), B (PICK): frame 5453 `$FF02A5 = 24`,
question text, frame 5488 event **322** (`$FF02A6 = 322`, text
418, ANSWER menu 19 index 0 = Yes). A (MORE) advances the
message, B picks Yes: frame 5823 `$FF02A5 = 47`, *"Yes, of
course."*, frame 5844 text 420 with ev53 cleared, frame 5847
bit **174** set; bitmap `…fcfe62fb…a70100…` →
`…fcfe42fb…a70140…`, exactly the `--fiver-leave` diff. So the
full Fiver chain is now live-proven through real cursor
navigation, superseding the hook-context `verb_exec` limit of
`--fiver-city`. Forged, labelled: anchor word + transition
call. Not proved: walking to anchor 249 overland.
Regression with the extended tool, same day: `--fiver-leave`
(322 → yes → 324, Fiver absent on re-entry), `--tutu-greeting`
(jail abort, cell 274) and case 5 (freeze `$1A4E8`) all pass.

## 10. Open items

1. **Which `$D1D00` record is Tutu's tower — ANSWERED 2026-11-24
   (issue #273): 391** (390 is the Asylum). Both Tutu templates spawn
   at 391 — 389 at nibble 6, 390 at nibble 5 — and the live probe
   entering 391 nibble 5 spawns Tutu (template 390) plus ev85. Record
   389 is only an op-11 tile-event location, not the tower.
2. **What tiles 274/275 depict — largely answered 2026-12-16:**
   the ev81 cell (5,4) live-reads 275 → 274 → 275 across the
   scene (§5/§9); 275 is the Fount-door tile, so the pair is
   closed/open door. (Tiles 263/264 were the rotated kind
   mapping's error; kind 2's 0x107 base is the chest pair and
   is not used here.) Whether (5,4) is Buc's cell door
   specifically remains unpinned.
3. **The op-15 fallback message (74, 37) — ANSWERED 2026-12-14:**
   picture `$4A`, *"You rot forever in the jail cell…"* (§5, §9).
4. **What sets event-bit 174 — ANSWERED 2026-12-14,
   live-proven 2026-12-15 (§5, §9):** dialogue event 324, Fiver
   leaving town (topic-50 record, identity 218, text 420;
   `w8 = $C10D` SET operand 269 → bit 269−95 = 174,
   `wA = $D035` CLEAR ev53, his spawn gate at anchor 249),
   reached by topic 24 → event 322 → yes → 323 → chain to 324.
   Reachable before the tower; without it the scene aborts at
   op-15 into the jail game-over, with it Fiver rescues Buc.
   Menu text pinned 2026-12-15: TALK → **City** (C 52 → topic 24,
   §1), live-confirmed via `verb_exec` (§9); Fiver's removal on
   re-entry after ev53 clears also live-proven (§9). Remainder:
   walking to anchor 249 in normal play.
5. **The menu-option text that yields event 406 — ANSWERED
   2026-12-15 (§1): none.** Event 406 is topic 10, identity 389 —
   the greeting queued by `combat_select_unit` (`$FF02A5 = 10`) when
   Tutu is selected as talk target. TALK-menu topics are Job 22 /
   Class 23 / City 24 / Quest 25. Static-pinned; greeting not yet
   run live at anchor 391.
6. **Move/pose compass mapping** — op-5 b3 values (0–3) and op-13 b3
   headings are recorded verbatim; which b3 is which compass direction
   is not pinned here (b3=1 reads as east in the task's note for Tutu's
   pose).
7. **The King's scene is elsewhere.** The Milk-of-Youth / Regent /
   Ring of Division lines (raw text records 403–410) are not in this
   script. They are reached from other events (e.g. event 401, the
   Regent's mustache line, triggers case 3) — that scene is not this
   document's subject, and nothing here should be read as the King's
   story.
