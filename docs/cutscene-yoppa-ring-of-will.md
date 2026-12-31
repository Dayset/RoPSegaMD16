# Buc confronts Yoppa over the Ring of Will

The scripted scene in which Buc tracks Yoppa down and demands the Ring
of Will. Yoppa has it, and is under orders from the High Priest to
deliver it to the Temple; he refuses, and tells Buc he must fight him
for it. Four lines of dialog — two each — and an exit grant; no moves,
no spawns, no poses, no SFX. Documented here as part of the RE spec
for the tribute remake (M7).

**How the dialog works in these scenes — read first.** Op-6's `w4` is
*not* the text record. The op-6 handler (`$02D964`) calls
`text_event_resolve` (`$032D4C`) with kind 11; the kind-11 path
(`$032D68`) dispatches on the third argument via table `$032DDE` to
`$032D9E`, which sets the result to **`w4 + $60` (96)** and copies
`$D3102[w4]+8/+10` into the out struct. The tail (`$032EB0`) then calls
`text_record_dispatch` (`$013654`), which fetches text record
**`w4+96`** from the `$DDBD8` table and copies its text into `$FFBB86`
(`&P` sequences become NUL paragraph breaks). `text_enqueue_message`
(`$026B58`) enqueues (`$FFBB86`, mode 1, speaker picture) into the
`$FFBC94` message ring. So the line the player sees for op-6 `w4=N`
is **text record N+96**. This is live-proven for the sibling scenes
(§9): case 2's `w4=366/367` displayed texts 462/463, and case 7's
`w4=571–583` displayed texts 667–679. The earlier reading of this
scene (texts 469–472, tomes and magic sand and the glass blower) is
wrong — those lines are dialog records 373–376 of the master and
assistant glass-blower NPCs, not this scene's dialog.

## At a glance

- **Script:** ROM `$1A4C0`–`$1A4E8`, 5 records, 8 bytes each, opcode =
  `abs(byte0)`, negative `byte0` chains to the next record,
  non-negative `byte0` pauses. Pointer `$FFC384`, engine
  `sys_event_run` (`$02D56A`).
- **Location:** anchor **195** nibble 3 (key (52,84) = 5°2′/8°4′,
  dest 159, chunk 236 32×32; §8) — the Great Cathedral interior, on
  Keef's directions (dialogue event 465 sets the spawn gate, bit
  139; Keef chain live-proven 2026-12-17, §8/§9). Live-proven
  2026-12-16 (§9). The leaf Keef wants is obtained at anchor
  401 (Fluffi cave, sensor puzzle, event 141 type-6 tile
  grant at (17,17); live-proven 2026-12-17, §8/§9).
- **Entry:** select Yoppa (C/TALK facing him): topic-10 greeting
  event 468, text 564, then case 5 in `menu_select_screen`
  (`$02D3DC`) in the same dispatch — no menu option to pick (§1).
- **The scene:** four lines, Buc and Yoppa alternating. Buc demands
  the Ring; Yoppa refuses under the High Priest's orders; Buc must
  fight him for it.
- **Exit:** op-0 grants 0 XP and clears the dialog lock (`$FF0110`),
  then calls `combat_battle_end` (`$03599C`) because `w4=1`, which
  transitions into a real battle against Yoppa's group (loc
  159 → 80, live-proven §6/§9). Winning it grants **ring code 640
  (Will)** to the leader, clears bits 139+140, and Yoppa does not
  respawn on re-entry (forged-stat live proof §9, mechanism §6).

## 1. Entry

`menu_select_screen` (`$02D3DC`) sets `$FFC384` to one of ten script
pointers; case 5 is `$1A4C0` (dispatch table `$02D480`, base `$02D4A4`).
The only in-game caller is `$02A188`, inside `npc_attitude_positive`
(`$0298D2`): it pushes a local `-$6(a6) & 0xFFF` as the case — the local
is the out-param of a `$32D4C` text/menu call. Record 468's word0 is
topic **10**, so (as pinned for Tutu's event 406, 2026-12-15) this is
not a TALK-menu option: topic 10 is queued when a new talk target is
selected (`combat_select_unit` `$02A2CA` sets `$FF02A5 = 10`; the tick
dispatches topic 10 first selection, 12 on repeat). So the entry is:
**walk up to Yoppa and select him (C/TALK facing him)** — greeting
564 and case 5 fire in the same dispatch. An earlier reading ("pick
the menu option that yields case 5") is corrected here.
Live-proven 2026-12-16 (§9): real-pad walk + C at anchor 195,
`$FF02A0` = 22 (Yoppa's type-1 slot), `$FF02A5` = 10, text 564,
script pointer `$1A4C0`, lock `$FFFF`.

The entry record is `$D3102` index 468 (12 bytes, verbatim
`00 0A 00 6B 00 00 91 6F 40 05 F0 00`): kind 10, identity 107
(`0x6B`), `w8=0x4005`, `w10=0xF000`. How it is found:
`npc_attitude_positive` calls `shop_record_score` (`$0331A4`), which
scans the `$D3102` table (1005 records × 12 bytes) scoring `+0x10000`
if record+0 == kind and `+0x4000` if record+2 == the talked-to char's
`+0x02`, plus `RNG(0x400)` jitter; the best index wins. The out struct
gets out+0 = record+8, out+2 = record+10, out+4 = best index. The
first dispatch (table `$029F8A`) runs on the top nibble of record+10
(`0xF000` → nibble 15, falls through to `$029FBA`); the second dispatch
(table `$02A1EE`) runs on the top nibble of record+8 (`0x4005` →
nibble 4 → `$02A17C` → `menu_select_screen` with case = `0x4005 &
0xFFF` = 5). Kind 10 is the first-selection greeting topic (the `$022xxx` tick
dispatch, `$0220AA`: topic 10 when bit 0 of `$FF02A2` is clear,
topic 12 on repeat selection).

Other same-case records ruled out as entries (their `w8` top nibble
is not 4, so the second dispatch never reaches `menu_select_screen`):
index 209 (`0xB005`/`0x3000`, kind 10, identity 133), index 210
(`0x1005`/`0xF000`, kind 22, identity 2175), indices 834/837
(`0x9005`/`0xF000`, kinds 24/41, identity 0).

The greeting the player hears on entry is text 564 (record 468+96),
from `disasm/text/records_ddbd8.txt`:

- **564:** "So Buc, you have tracked me here. I assume you are after
  the Ring of Will."

## 2. Script table

Verbatim ROM bytes, `$1A4C0`–`$1A4E8`. `w4` is the record's word at
+4, `w6` the word at +6, `b1`/`b2`/`b3` the bytes at +1/+2/+3. Opcode
is `abs(byte0)`; a negative `byte0` means "run the next record
immediately", a non-negative `byte0` pauses until the next engine tick
— and for op-6, until the player dismisses the displayed message with
a button press (`$FF010A` reads 0 while a message is on screen; the
engine resumes when it is dismissed).

| addr | bytes | op | meaning |
|---|---|---|---|
| `$1A4C0` | `06 00 00 00 01 D5 00 00` | +6 | Enqueue text 565 (Buc, `w6=0`). Pauses. |
| `$1A4C8` | `06 00 00 00 01 D6 00 C1` | +6 | Enqueue text 566 (Yoppa, `w6=193`). Pauses. |
| `$1A4D0` | `06 00 00 00 01 D7 00 00` | +6 | Enqueue text 567 (Buc, `w6=0`). Pauses. |
| `$1A4D8` | `06 00 00 00 01 D8 00 C1` | +6 | Enqueue text 568 (Yoppa, `w6=193`). Pauses. |
| `$1A4E0` | `00 00 00 00 00 01 00 00` | 0 | Grant 0 XP; clear `$FF0110`; `w4=1` → `combat_battle_end`. |

`$1A4E8` begins the next script (`menu_select_screen` case 6).

### Opcode handlers used here (dispatch `$02DBB8`, base `$02DBE8`)

- op 0 → `$02D5D4`: loops the party list `$FF0E82`, calls
  `inv_apply_resource` (`$02BBD2`) `(member, 0x401, w6, 1)` per
  member — quotient `0x401` = major 16, minor 1 → `xp_grant`
  (`$02C4E2`), +`w6` XP (0 here) — then clears `$FF0110`. **If
  `w4 != 0`, it then calls `combat_battle_end` (`$03599C`) with
  (leader, `char[leader]+0x29` byte), skipped if that byte is `$FF`.
  `combat_battle_end` plays song 20 first, then branches on both
  groups alive to `npc_attitude_positive` (event `0x36`=54),
  `world_location_transition` (`$01DA6C`), or combat-flag cleanup.
- op 6 → `$02D964`: resolve the speaker (below), call
  `text_event_resolve(3, 11, w4)` → displayed text record `w4+96`
  in `$FFBB86`, enqueue it via `text_enqueue_message`. `b1=0` in
  all four records here, so no message is consumed immediately; the
  player dismisses each line with a button press.

`sys_event_run` (`$02D56A`) runs one record per call from `$FFC384`
(gated by `combat_turn_run`, `$0226BC`: `$FF0110 != 0` and grid+`$A`
(`$FFB0B6`) == 0); after each handler `L02DBEA` adds 8 to `$FFC384`
and returns unless `byte0` was negative (chain).

## 3. Actors

- **Yoppa** (name index 143) — identity 107 (`0x6B`). His whole
  `$D3102` tree is five records: index 468 (kind 10, the entry,
  greeting 564) and indices 469–472 (kind 3, the four script lines
  565–568). The entry NPC *is* one of the script speakers — he
  speaks the greeting and lines 566/568.
- **Buc** (name index 57) — the party leader; speaks lines 565/567.

Speaker ids are **per-scene**: op-6 resolves `w6` with
`npc_attitude_raise_by_id` (`$02D50C`), which scans for a type-1 char
whose `+0x02` equals the id and returns the attitude byte at
`char[that char's +0x14].+0x26`; the speaker picture byte passed to
`text_enqueue_message` is `char[result].+0x16` (read at `$FF02CA +
result*52`). If `w6==0xFF` the speaker is `b3`; if the id is not found
it returns `$FF` and the handler reads a garbage byte at `$FF02CA +
0xFF*0x34` = `$FF3E96` — a harmless byte read, no crash.
`w6=0` resolves to Buc wherever the leader's `+0x14` link points at
Buc (slot_0-calibrated: leader char 0 has `+0x14=1` →
`char[1].+0x26` = 1 → Buc). `w6=193` is Yoppa's template id: at anchor 195 the type-1 char
(slot 22 in the §9 probe) carries `+0x02` = 193 and `+0x14` = 23,
its type-4 twin (slot 23, `+0x02` = 107 = spawnlist[0], at (15,17))
carries `+0x26` = 23 and portrait byte `+0x16` = `$36`. So the
speaker resolution lands on the twin and Yoppa's picture byte is
**`$36` (54), observed live** on the greeting and lines 566/568
(§9). 193 does not resolve in the loc-156 char setup, which is why
the 2026-12-13 probe enqueued `$00` (the garbage byte at `$FF3E96`)
for the `w6=193` lines there; that was a probe-setup artefact, not
the scene's portrait.

Why identity 107 is Yoppa: he speaks the greeting ("So Buc, you have
tracked me here. I assume you are after the Ring of Will.") and the
refusal ("I wish I could, but I am under orders from the High Priest
to deliver the Ring to the Temple."), and Darius's account confirms
the quest — text 670: "Poor old Yoppa went to all that trouble to
find the Ring of Will and bring it back to the Cathedral. But you also
took his Ring."

One asymmetry to note: the entry identity (107) and the speaker id
(193) differ here — unlike Imino (2289 − `0x800` = 241 = `w6`) and
Darius (2472 − `0x800` = 424 = `w6`), where entry scoring and speaker
resolution converge on the same `+0x02` value. Identity 107 is below
`0x800`, so `shop_record_score` matches it directly against the
talked-to char's `+0x02` (small path, `$0332A8`) — live at anchor
195 that is the type-4 twin's `+0x02` = 107 (spawnlist[0] of template
193's group [107, 113, 121, 129, 137, 145], Yoppa + five Nobodies at
(14–16, 18–19)); the speaker `w6=193` matches the type-1 char's
`+0x02` = 193 (the template id), whose `+0x14` links to the twin.
Both halves are now observed in the same live setup (§9), so the
attribution no longer rests on the tree + line content alone.

## 4. Dialog (verbatim)

From `disasm/text/records_ddbd8.txt`, displayed records (`w4+96`).

- **565** (`$1A4C0`, `w4=469`, Buc): "I am afraid so Yoppa. Give it
  to me and we will avoid a fight."
- **566** (`$1A4C8`, `w4=470`, Yoppa): "I wish I could, but I am
  under orders from the High Priest to deliver the Ring to the
  Temple."
- **567** (`$1A4D0`, `w4=471`, Buc): "The Temple is not all powerful,
  Yoppa. There are other forces in the universe. I must have that
  Ring."
- **568** (`$1A4D8`, `w4=472`, Yoppa): "Then I am afraid you must
  fight me for it..."

The story: Yoppa found the Ring of Will and is carrying it back to
the Cathedral for the Temple. Buc intercepts him and demands it.
Yoppa refuses under orders; Buc invokes "other forces in the
universe"; Yoppa answers with a fight.

## 5. Effects

None in the script: no moves, spawns, poses, or SFX records. The
only state change the script itself makes is the op-0 exit (§6).

## 6. Exit

Op-0 (`$1A4E0`, handler `$02D5D4`): 0 XP to each party member
(`w6=0`), clears `$FF0110` (dialog unlock), and because `w4=1` calls
`combat_battle_end` (`$03599C`) with (leader, `char[leader]+0x29`).
In the real setup that byte is **22** — Yoppa's type-1 slot, written
by the selection path (`$FF02A0` = 22 likewise; at entry, before any
selection, it is `$FF`, and in the plain absent-Yoppa control C
selected Ak Thul's slot 4 and the byte became 4). So the call is not
skipped: **it transitions into a real battle** against Yoppa's
group. Live (§9): lock cleared at frame 5221, loc 159 → 80 and the
leader twin moved to (5,7) by frame 5239, combat flags `$FF010E`
went `$0000` → `$0001` → `$0801`/`$2803`, and the leader twin took
damage (HP 20 → 4 by frame 5419; in the exploratory run the party
was killed outright, *"You have been killed in battle."*). The
closing line ("you must fight me for it...") is literal: winning
that fight is how the Ring of Will changes hands — no grant record
exists in the script itself. The victory path is now pinned
statically and live-proven with a labelled forged-stat probe (§9):

**Mechanism (static, `rop.s`).** The names are swapped:
`combat_battle_end` (`$03599C`) *enters* a battle (both groups
alive per `combat_group_alive` `$036A00`, which returns 0 = someone
alive, 1 = all dead; then `world_location_transition(2, 80,
enemy)` and group flag setup), and `combat_battle_start`
(`$0362D6`) *leaves* it. On victory (combat-flags bits 6–8 == 0) it calls `npc_attitude_adjust(enemy group slot)`
(`$035656`, call at `$03663C`) before returning via
`world_location_transition(3, $FF0E96, -1)` to loc 159. That
routine, in order:

1. `sys_copy_stride6_2d284(5, char_template_idx[enemy])`
   (`$02D284`) scans the `$D601E` event table (161 × 6 bytes) for a
   type-5 record whose `w1` is the defeated template **193** and
   whose event bit is set: **event 140** (`aa 80 00 c1 01 00`,
   code `w0 & $7FF` = **640**, type 5, `w1` = 193). Bit 140 is
   init-set (event 140's `w0` top bit is 1; the init scan sets bit
   *i* from event *i*'s `w0` top bit, §8) — it is the unclaimed-
   ring flag, not set by any dialogue. If found and set:
   `inv_apply_resource(leader, 640, 1, 1)` (`$02BBD2`; value byte
   from record+4), **clear bit 140**, `ram_enemy_reward`
   (`$FFC410`) = 640. (No type-5 match / bit clear → reward =
   `$7530` = 30000, no item.)
2. `sys_copy_stride6_2d284(0, 193)` finds **event 139**
   (`00 00 00 c1 00 00`, type 0, `w1` = 193 — the spawn gate
   itself) and **clears bit 139**. So the earlier "no clearer in
   the `$D3102` scan, presumably respawns" reading is replaced:
   the clearer is the battle-reward path, and Yoppa does not
   respawn after victory (live §9). If no kind-0 record matched,
   `world_seen_record(template)` would run instead.
3. Loot: gold total `$FFC40C` = 20 + Σ over the 6 enemy members
   `(rand(19)+11) × level` (level = order high nibble), granted to
   the leader as code `$400`; XP total `$FFC40E` = 6 + Σ
   `(rand(7)+5) × level`, divided by party size and clamped to
   [1, 50] per member, granted as code `$401` to each party-array
   member. Then `text_enqueue_message($56, 6, 0, 0)`: the
   "Battle successful." box (`$027C64` string build) — *"You
   earned <xp> experience per person. You also captured <gold>
   gold pieces and a Will (rings)."* (item/category names via
   `$D66A8`/`$D6768` → name table `$CD431`: code 640 = "Will",
   category 10 = "rings"; the " and a …" clause is omitted when
   reward = `$7530`). No post-battle dialogue with Yoppa exists.

**Where the ring lands.** Code 640 = category 10, minor 0.
`inv_apply_resource`'s category-10 arm (`$02BD70`) writes the bit
via `sys_bitmap_write(char[leader]+$2E, 0, 1)` (`$02B68C`) — the
leader char's own ring bitmap at +$2E, byte 0 bit 0 (word
`$0100` big-endian), *not* the `$FFC340` items bitmap (category
13, unchanged live) — and grants **500 XP** to each party-array
member (minor 0 → `$1F4`; minors 4/10 give 350/3000).

## 7. Camera

No camera records: no op-1 teleport, no op-5 moves. The camera stays
where the entry TALK left it; the scene plays in place.

## 8. Location

**Anchor 195, nibble 3 — pinned 2026-12-16.** Template 193
(`$CF1AC + 24*193 = $D03C4`, key word `$30C3`, placement (15,17)
dir 0, home 60, w12 10, b18 90, b19 2, spawnlist
[107, 113, 121, 129, 137, 145] = Yoppa + five Nobodies) is the only
Yoppa template besides the classroom template 6 at anchor 43
(ev3-gated, cleared by the intro script). Anchor 195's `$D1D00`
record (`$D249E`, bytes `00 34 00 54 9F 19 05 00 10 66`): key
(52,84) = 5°2′/8°4′, dest 159, msg 25, chunk 236 (32×32); the
party enters at (15,1) dir 2, song 3. The other templates there
are 184 Nobody, 185 Ak Thul (15,24), 186–192 Men, and 194 NEXUS
(5,9) — a large pillared hall, consistent with the Great
Cathedral: the walkthrough Cathedral coordinate 5°0′/8°2′
(key (50,82), `docs/maps.md`) has no exact anchor, and 195
(52,84) is the nearest anchor key to it (next nearest is 201 at
(51,74)). Scoped negative: no table or doc checked names anchor
195 directly — the anchor `msg` byte 25 ("The center entrance to
this huge building leads to the Conjurors' Guild hall and the
Library of Perfection") does not name it either, and `msg` is
known not to index location names (`docs/npc-by-location.md`).
The Cathedral identification rests on Keef's directions (below),
the key proximity, the NEXUS occupant, and the hall itself, not
on a name table.

**The spawn gate and its setter.** Template 193 is gated by event
bit **139** (kind-0 event; init CLEAR — `shop_merchant_scan` sets
bit *i* from event *i*'s w0 top bit, and event 139's is clear).
Plain entry to anchor 195 therefore has no Yoppa (§9 control).
The setter is dialogue event **465** (`$D3102 + 12*465 = $D46CE`,
bytes `00 32 00 BE 00 00 91 6F 73 58 C0 8B`): topic 50, identity
190 (Keef — template 298 at anchor 308 nibble 1, spawnlist
[190, 73]), text **561** *"He said he was going to the Great
Cathedral with his prize. You can look for him there."* Its
first-dispatch word `wA = $C08B` is key **12 = SET**, operand 139
— bit 139 directly (operands < 256 are not shifted; the −95
mapping in `npc_attitude_event_apply` `$02B6E0` applies only at
≥ 256). Its second-dispatch word `w8 = $7358` is key 7, operand
856: `inv_apply_resource(leader, 856, -1, 0)` at `$02A11A` plus a
type-14 message — the Fluffi leaf (code 856) handed over. A full
scan of the 1,005 `$D3102` records finds event 465 the **only**
SET/CLEAR/TOGGLE of effective bit 139, and the only record whose
operand chains to 465 is event 464.

How 465 is reached: event **464** (`$D46C2`, bytes
`00 09 00 BE 00 FE 91 6F F3 58 01 D1`) is topic 9, identity 190,
text **560** *"You actually found the leaf -- amazing. Well, I'm
really sorry, but I traded my Ring to a priest named Yoppa for a
good luck charm."* Its byte+5 = `$FE` is the state condition
"leader holds code 856" (`$2C8F2(leader, w8 & 0xFFF) != 0`, per
`docs/logic-audit.md` §25.2; here `w8 = $F358`, operand 856), and
its `wA = $01D1` is key 0, operand **465** — chain into event 465
in the same dispatch, so one conversation with Keef while holding
the leaf shows 560 then 561, takes the leaf, and sets bit 139.
Yoppa then stands at anchor 195 on the next entry. (Keef's wider
tree, identity 190, events 457–467 / texts 553–563: he found the
Ring of Will in a bagel, text 557, and wants the Fluffi leaf from
Gomez, texts 558–559.)

**Which verb yields topic 9 — pinned 2026-12-17: TALK → Show.**
Menu 23 TALK (`$CD310`) index 7 is Show, C-code 23, kind 1. In
`verb_exec` (`$01F296`) the C-code dispatch at `L02068E` lands
C 23 on arm `L020430`, which — if the message queue
(`queue_depth($FF0E18)`) is empty — calls
`npc_attitude_positive(char, 9)`: topic **9** (the same dispatch
gives Bribe C 25 → `L020466` → topic 8, and Job/Class/City/Quest
C 50–53 → topics 22–25). So the normal-play route is: **talk to
Keef, pick Show while holding the leaf**. Code 856 is category
13 (856 = 13×64 + 24): the items bitmap `$FFC340` bit 24, tested
by `item_category_of(leader, 856)` (`$02C8F2`) and written by
`inv_apply_resource` (`$02BBD2`) with the bitmap value taken from
its 4th argument — the take arm's (leader, 856, −1, 0) clears
the bit. The chain is live-proven (§9), and obtaining the leaf
itself is now live-proven too (next subsection).

**Obtaining the leaf — pinned and live-proven 2026-12-17.**
There is no giver NPC: "Gomez" is the tree's name (Keef texts
558–559), the Asylum lunatic only gives the coordinates (text
569, dialogue record 473, topic 25 = Quest, identity
`0x800+291`: *"Did you know that there is a Fluffi Tree of
Gomez in a cave at 0'7" 19'2"?"*), and Fen Ho's paper repeats
the hint (texts 580/1159: eight stumps, eight grass mounds).
The grant is a **tile pickup**: `$D601E` event **141**
(`b3 58 31 91 11 11`, type 6, code `w0 & $7FF` = **856**, init
SET, key `w1 = $3191` = anchor **401** nibble 3, cell
`w2 = $1111` = **(17,17)**). Anchor 401's `$D1D00` record
(`$D2CAA`, `00 07 00 C0 AE 21 05 00 10 66`) has key (7,192) =
0°7′/19°2′ exactly, dest 174, chunk 251 (32×32), party enters
(1,1) dir 0, no NPC templates. (Its `msg` byte 33, "This
Citadel is the home of the Holy Order of Paladins of Nexus",
is the known msg-text artefact — `docs/maps.md`'s "Citadel of
Nexus sensors" label for this anchor is that artefact; the
room is the Fluffi cave.) Mechanism: B facing a cell (input
code `$23`, `menu_verb_input` bit-4 arm) calls
`world_step_tile` (`$02A562`); for a non-special tile with no
char on it, `$02AC2E` builds the key (anchor word `$FF0E92`,
stepped cell x/y) and calls `sys_copy_stride6_2d284(6, key)`;
on a match with its event bit set it grants
`inv_apply_resource(leader, 856, +1, 1)` (`$02AC8A`), enqueues
the type-12 message ("LEAF TAKEN. (ITEMS)", picture byte
`$56`), plays song 8, and **clears bit 141** — so the leaf can
be obtained once; a repeat B at the cell falls through to
"There is nothing of interest there." Uniqueness sweep: all
1,005 `$D3102` dialogue records checked — operand 856 occurs
only in record 464 (`w8 = $F358`, the holds-leaf condition)
and record 465 (`w8 = $7358`, key 7 = take); the give arm is
first-dispatch key 6 (`$6358`, 31 such records, none 856) and
second-dispatch key 6 is a no-op. All 161 `$D601E` events
checked — event 141 is the only code-856 record (type counts
0:49, 1:31, 2:10, 3:16, 4:10, 5:23, 6:22). All 45
`inv_apply_resource` call sites checked — immediate code
arguments are only `$400`/`$401`/`$34C`/`$34F`/`$386`/`$395`/
`$450`, never 856; the variable-code sites are the dialogue
operand, event code, battle-reward (= event), shop, save
restore and spell-category families above. Shop cannot sell
it either: buy code is merchant-category×64+stock, and
`shop_merchant_setup`'s category scan keeps the *last*
shop-code match, so category 13 (shop code 0, with categories
17/18 also 0 after it) is never the merchant category.

**The puzzle.** The leaf cell (17,17) is behind eight
sensor/door pairs (table `$01B4EE`, 8×4 bytes
door-x/door-y/sensor-x/sensor-y): doors (7,3) (28,6) (19,29)
(15,22) (6,18) (1,23) (11,12) (14,17), sensors (4,1) (1,6)
(9,9) (19,11) (22,28) (12,24) (9,26) (25,9) — the eight
bit-11 tile-1 cells of chunk 251. Dest 174 sets
`$FF013E = 5`: `world_step_event` case 5 (`$032824`) toggles
a sensor cell's bit 11 when the leader steps on it (sfx
`$26`), and `world_ambient_event` case 5 (`$032576`) rewrites
each door cell every tick to tile `$CD` (closed, class 4)
while its sensor bit is set, tile 0 (open) once cleared.
Sensors start set (doors closed), so each sensor must be
stepped an odd number of times. BFS over chunk 251 (state
x/y/sensor-mask, passable classes {5,6,7,9,17,18,19,25,26,27,
28} or ≥`$23`, doors passable only while open) gives a
461-step solve from (1,1) to (16,17) facing the leaf, each
sensor stepped exactly once, order **0,2,1,3,7,4,6,5** — the
path is embedded in `tools/cutscene_probe.py` (`LEAF_PATH`).
Sensor state lives in the cached chunk-251 buffer: leaving
the cave does not reset it, but eviction from the 4-slot
chunk cache during a longer absence does (live-proven §9,
`--leaf-reset`).

## 9. Live-proven vs static-only

**Live-proven at the real location (2026-12-16):** probe
`tools/cutscene_probe.py --yoppa-walk --set-event-bit 139`
(stable-retro). Forged, labelled: the anchor word `$FF0E92 =
$30C3`, the shipped `world_location_transition(1, 159, -1)` call
(arriving at anchor 195), and bit 139 set before entry (the
shipped setter is Keef's dialogue event 465, §8 — not run live).
Everything after arrival is real pads: hold Down, leader twin
(15,1) → (15,15), settle, C (TALK). Observed:

- **Spawn:** template 193 spawned by the shipped ev139 gate —
  type-1 slot 22 (`+0x02` = 193, `+0x14` = 23), type-4 twin
  slot 23 (`+0x02` = 107) at (15,17), twin portrait byte
  `+0x16` = `$36`, `+0x20` = 80, `+0x22` = 5000. The five
  Nobody group members stood at (14–16, 18–19).
- **Greeting + entry:** C selected him (`$FF02A0` = 22,
  `$FF02A5` = 10, `char[leader]+0x29` = 22 at frame 4861);
  frame 4880 greeting text **564** with picture byte **`$36`**,
  script pointer `$1A4C0`, dialog lock `$FFFF` — topic-10
  greeting and case 5 in the shipped dispatch, no menu pick.
- **Lines:** 565 picture `$17` (frame 4905), 566 picture
  **`$36`** (4984), 567 `$17` (5063), 568 **`$36`** (5142),
  texts verbatim as §4. Yoppa's real speaker/portrait byte is
  `$36` (54); the `$00` of the loc-156 probe was the unresolved
  garbage byte (§3).
- **Exit:** op-0 at `$1A4E0` cleared the lock (frame 5221) and
  `combat_battle_end` transitioned into battle: loc 159 → 80,
  leader twin (5,7) (5239), pointer `$1A4E8` (5262), combat
  flags `$0801`/`$2803`, leader-twin HP 20 → 4 (5419). Bit 139
  stayed set throughout (bitmaps pre/post-entry, script
  start/end). Runner stopped 300 frames after phase 5; the
  fight's outcome was not observed in this run (exploratory
  run: party killed).

**Plain control (2026-12-16):** `--yoppa-walk` without the bit:
entry at frame 4146, loc 159, templates 184–192 + 194 spawned,
**no template 193 / twin 107** (slots `$FFFF`), bit 139 clear.
The same walk + C at (15,15)/(15,16) selected Ak Thul (slot 4,
`char[leader]+0x29` = 4) with a generic greeting; no script
started. So Yoppa's presence at anchor 195 is exactly the
bit-139 gate, nothing else.

**Regression (2026-12-16):** `cutscene_probe.py 5` plain at
loc 156 still runs as before (armed 3937, texts 565–568,
pictures `$17`/`$00`/`$17`/`$00`, pointer `$1A4E8`, lock
cleared) — the tool extension did not break the case modes.

**Earlier live proof (2026-12-13):** probe
`tools/cutscene_probe.py 5` armed the script at loc 156 and
logged texts 565–568 in order (Buc picture `$17`; Yoppa lines
`$00` unresolved there). Superseded for portrait/exit/location
by the anchor-195 run above; kept as the dialog-order proof in
isolation.

**Keef chain live-proven at the real location (2026-12-17):**
probe `tools/cutscene_probe.py --keef-walk [--grant-leaf]`
(stable-retro). Forged, labelled: the anchor word `$FF0E92 =
$1134` (nibble 1 | anchor 308), the shipped
`world_location_transition(1, 104, -1)` call (arriving at anchor
308 nibble 1, party enters (9,5) dir 3), and in the leaf run
`inv_apply_resource(leader, 856, +1, 1)` before entry (the leaf
quest itself not run; shipped count `item_category_of(leader,
856)` 0 → 1, still 1 after entry). Everything after arrival is
real pads: hold Up (leader twin (9,5) → (9,3), Keef's row), Left
to (8,3) facing west, C (TALK) — scan-ahead selected Keef
(`$FF02A0` = 2, his type-1 slot; twin slot 3, `+0x02` = 190, at
(2,3), portrait byte `+0x16` = `$03`), topic-10 greeting "Hello
traveler." picture `$03` (frame 4607; no identity-190 topic-10
record exists, so the generic greeting), TALK menu 23 open at
index 0. Seven Down taps stepped the cursor 0 → 7 = **Show**
(the `------` separator at index 4 is not skipped), B (PICK) at
frame 5543 set `$FF02A5` = 9. Observed, both runs: frame 5558
Buc's "Take a look at this." (text 117) picture `$17`. Then:

- **Leaf run:** frame 5576 text **560** verbatim (§8), picture
  `$03` (ring slot arg0); frame 5577 text **561** verbatim and
  **bit 139 clear → set** in the same dispatch — event bitmap
  diff post-entry → at-set is exactly byte 17 `$37` → `$3F`
  (bit 3), no other byte changed; the resulting bitmap equals
  the conditional `--yoppa-walk --set-event-bit 139` post-entry
  bitmap byte for byte. Code-856 count at bit-set = **0** (leaf
  taken; items bitmap `$FFC340` back to `01 00 00 00 00`), and
  the end screenshot shows the type-14 message "LEAF LOST.
  (ITEMS)". So events 464 → 465 fire chained from TALK → Show,
  take the leaf, and set Yoppa's spawn gate, all in shipped code
  driven by real input after the forged arrival/grant.
- **Plain control (no leaf):** frame 5576 "You have nothing
  that interests me." (text 118, the generic topic-9 response)
  picture `$03`; events 464/465 did not fire and bit 139 stayed
  clear through the end of the pad program (frame 7669; later
  A/MORE presses produced only generic lines, "Thanks again!" /
  "I have nothing more to say on that topic."). Event bitmap
  unchanged pre-entry → post-entry → final.

**Regression (2026-12-17):** `cutscene_probe.py 5` plain at
loc 156 (armed 3937, texts 565–568, pictures `$17`/`$00`,
pointer `$1A4E8`), `--yoppa-walk` plain (Yoppa absent, slots
`$FFFF`, bit 139 clear, Ak Thul selected) and `--yoppa-walk
--set-event-bit 139` (template 193 slot 22, twin 23 at (15,17),
portrait `$36`, battle loc 80, combat flags `$0801`) all still
run as before — the tool extension did not break the earlier
modes.

**Battle victory + ring grant live-proven, forged-stat
(2026-12-17):** probe `tools/cutscene_probe.py --yoppa-victory`
(stable-retro; implies `--set-event-bit 139`). Forged, labelled,
in addition to the anchor word / transition / bit 139 above:
Buc's mode-4 twin current/max HP 20 → 140 after entry, and —
once the shipped battle spawn had placed Yoppa's group at loc 80,
before any combat round — the six battle enemy chars' current/max
HP 80/95 → 5 (battle chars are freshly spawned from spawn
records; forging the entry twins does not carry over, observed).
Nothing else: no item/XP/gold/event-bit writes. Weaker forges
were tried first and Buc still died: HP 140 alone (frame 9122,
5–10 damage a hit against healing enemies) and a
level-8-equivalent Power/order/stat forge (frame 9104, overwritten
or ineffective in battle setup). Plain control re-run unforged
2026-12-17: *"You have been killed in battle. Your quest is
over."* at frame 5920, Buc HP 20 vs Yoppa 80 + five Nobodies 95.
Everything else is shipped code driven by real pads (walk, C
select, A/B/C rotation for messages/battle orders). Observed:

- Enemy HPs all 0 by frame **9039** (Buc twin HP 41); frame
  **9145** leader +$2E `$0000` → **`$0100`** and party-array XP
  0 → 500 (ring grant, §6); frame **9146** `ram_enemy_reward`
  0 → **640** and **bit 140 set → clear**; frame **9147** gold
  total **602** (leader gold 1000 → 1602), XP total **50**
  (party XP 500 → **550** = 500 ring + 50 battle), message-ring
  arg0 **`$56`** enqueued, and **bit 139 set → clear**; frame
  **9149** return to loc 159, leader twin back at (15,15) by
  9191. Items bitmap `$FFC340` unchanged (`01 00 00 00 00`)
  throughout, exactly as the category-10 mechanism predicts.
  Level-up message screenshot: *"Congratulations, Buc has earned
  550 experience points therefore reaching the Order of
  Intellect. Maximum Health is now 65 points and Maximum Power
  is 4000 points."* No Yoppa post-battle dialogue; the only
  post-return speech is bystander Ak Thul auto-selecting.
- **Re-entry:** hook re-entered anchor 195 through the shipped
  transition at frame ~10093 (900 frames after the return):
  template-193 slot **`$FFFF`**, twin-107 slot **`$FFFF`** — no
  respawn. Event bitmap post-entry → after-re-entry diff is
  exactly byte 17 `$3F` → `$27` (bits 139 and 140 cleared, no
  other byte changed), matching the §6 mechanism byte for byte.

**Regression (2026-12-17):** `cutscene_probe.py 5` plain (armed
3937, ptr `$1A4E8`), `--yoppa-walk` plain (Yoppa absent, bit 139
clear, Ak Thul selected), `--yoppa-walk --set-event-bit 139`
(template 193 slot 22, portrait `$36`, battle loc 80),
`--keef-walk --grant-leaf` (bit 139 set at 5577, leaf taken) and
`--keef-walk` plain (no bit 139) all still run as before.

**Leaf obtained live at the real location (2026-12-17):**
probe `tools/cutscene_probe.py --leaf-walk` (stable-retro).
Forged, labelled: the anchor word `$FF0E92 = $3191`, the
shipped `world_location_transition(1, 174, -1)` call (arriving
at anchor 401 nibble 3, party enters (1,1)), and the re-entry
transitions (via dest 159) for the repeat check. Everything
else is real pads, closed-loop on the leader twin's cell.
Observed:

- **Plain control first:** B at the entry cell (frame 4426)
  enqueued "There is nothing of interest there." (arg0 `$0D`);
  bit 141 stayed set, items bitmap unchanged
  (`01 00 00 00 00`), code-856 count 0 pre- and post-entry
  (shipped `item_category_of`).
- **Solve + grant:** the 461-step BFS path walked cell by
  cell; sensor steps at frames 4666 (sensor 0, (4,1)), 5611
  (2, (9,9)), 6002 (1, (1,6)), 7054 (3, (19,11)), 8470 (7,
  (25,9)), 10243 (4, (22,28)), 12461 (6, (9,26)), 13090 (5,
  (12,24)) — each once, every door crossed after its sensor.
  One artefact en route: the forged transition from the
  Academy carries its ev10 mode-5 ground item (code 66) into
  the cave at (11,4), on the path (its ev9 sibling, code 768
  at (4,3), was left alone); B facing it picked it up by the
  shipped mode-5 arm (frame 5224, arg0 `$48`, event bit 10
  cleared) and the walk continued. At (16,17) facing east, B:
  frame **15769** items bitmap `01 00 00 00 00` →
  **`01 00 00 01 00`** (bit 24 exactly, as category 13 minor
  24 predicts), message arg0 `$56`, screenshot *"LEAF TAKEN.
  (ITEMS)"*; frame **15771** bit 141 set → clear. Hook count
  at bit-clear = **1** (0 → 1). Event bitmap post-entry → at
  bit-clear diff is exactly byte 1 `$F7` → `$F3` (bit 10, the
  Academy-item pickup above) and byte 17 `$37` → `$17`
  (bit 141), no other byte changed; pre-entry → post-entry
  and at-clear → after-re-entry → final diffs are empty.
- **Repeat / re-entry:** hook re-entered anchor 401 (frame
  16775, via dest 159); chunk 251's sensor state persisted in
  the chunk cache across that re-entry (doors still open —
  stepping sensor 0 on the first repeat attempt closed door 0
  again, observed, so the committed repeat walk is the
  doors-open 201-step path avoiding sensor cells). Second
  walk to (16,17) + B (frame 21536): "There is nothing of
  interest there." (arg0 `$0D`, screenshot), bit 141 stayed
  clear, items bitmap unchanged, sampled code-856 count stayed
  **1**. No giver to respawn; the leaf cell simply stops
  granting once bit 141 is clear.

**Regression (2026-12-17):** `cutscene_probe.py 5` plain at
loc 156 (armed 3937, texts 565–568, pointer `$1A4E8`) and
`--keef-walk` plain (no leaf, bit 139 clear, menu index 7)
still run as before — the tool extension did not break the
earlier modes.

**Leaving the cave does not reset the sensors; cache eviction
does (live-proven 2026-12-18):** probe
`tools/cutscene_probe.py --leaf-reset` (stable-retro, short and
long hook variants, deterministic across runs). Static
mechanism: `map_chunk_load` (`$019692`) is a 4-slot round-robin
cache (counter `$FFA894` & 3, slot→index `$FFA884`, pointer
table `$FFA896`, buffers `$FF868C` + slot×2048);
`map_chunk_load_buf` (`$01C802`) loads only on a null cached
pointer, and eviction clears the evicted chunk's pointer —
no invalidation on leaving a location. Forged, labelled: the
anchor word `$FF0E92 = $3191`, the shipped
`world_location_transition(1, 174, -1)` arrival, the exit
through the shipped `world_location_transition(0, 0, -1)`
(shipped call site `$026ADA`; hook-triggered after standing at
the entry cell, not the shipped exit path), the re-entry
transition, and battle HP during the overworld phase (leader
twin 140, other mode-4 chars 5, as the victory probe — random
battles have no flee option and killed the solo party in an
unforged exploratory run; the forge touches neither cache nor
sensors). Everything else is real pads. Both runs: entry frame
4146, chunk 251 loaded into slot 0 (`$FF868C`; slots
[251, 36, 47, 233], counter 0), all 8 sensor cells `$0801`
(bit 11 set) and door cells `$00CD` pre-toggle (frame 4385);
real-pad walk (1,1)→(4,1) via (2,2)/(3,2)/(4,2) stepped
sensor 0 once — sensor 0 `$0801` → **`$0001`**, door 0
`$00CD` → **0** (frame 4609), other sensors/doors unchanged;
back to (1,1), exit frame **4981** (loc `$FFFF`, locword
`$33FF`, leader restored to the saved overworld cell
(117,113)) with cache and cells byte-identical to pre-exit —
the exit transition itself loads no chunk and resets nothing.

- **Short excursion (control):** 2 cells south and back
  ((117,114), (117,115), (117,114), (117,113); frames
  5086–5169), re-entry frame **5234**. Cache unchanged
  throughout ([251, 36, 47, 233], counter 0, ptr251 `$FF868C`);
  post-re-entry settled (frame 5834) sensor 0 still `$0001`,
  door 0 still 0, sensors 1–7 still `$0801`/`$00CD`. Leaving
  and returning does **not** reset the puzzle while chunk 251
  stays cached.
- **Long excursion:** south-preferring adaptive walk, 114
  steps to the (116,125)/(116,126) area. At frame 10673–10683
  overworld neighbour chunks loaded in round-robin order —
  37 into slot 1, 36 into slot 2, 47 into slot 3 (counter
  0 → 3, slots [251, 37, 36, 47]) — chunk 251 still cached,
  sensor 0 still toggled. A random battle at frame 17374
  (loc 27) loaded chunk 104 into slot 0 at frame **17383**,
  evicting chunk 251 (ptr251 → null); battle arena chunk 157
  followed into slot 1, the battle was won under the labelled
  HP forge, and the hook re-entered anchor 401 at frame
  **18024**, reloading chunk 251 into slot 2 (`$FF968C`).
  Post-re-entry settled (frame 18624): **all 8 sensors back
  to `$0801`, all 8 doors back to `$00CD`** — the puzzle had
  reset, exactly and only because its chunk was evicted and
  reloaded from ROM. (Exploratory variants agree: east is a
  town complex whose anchor tiles enter loc 22/23, and an
  idle long absence also evicted 251 via battle/NPC chunk
  loads; the committed long run is the south walk above.)

So the reset is conditional on 4-slot cache eviction, not on
leaving: a short trip out and back keeps opened doors open,
while enough other chunk loads during the absence (overworld
neighbours, interiors, battles) cycle the cache and the next
entry reloads the cave pristine. The leaf grant gate (bit
141) is unaffected either way.

**Regression (2026-12-18):** `cutscene_probe.py 5` plain at
loc 156 (armed 3937, pointer `$1A4E8`), `--keef-walk` plain
(no leaf, bit 139 clear, menu index 7) and `--leaf-walk`
(grant frame 15771, re-entry 16775, code-856 count 1) still
run as before — the tool extension did not break the earlier
modes.

**Overland arrival, on-foot half closed 2026-12-24**
(`--overland195` + `--overland-sweep`, plain original ROM,
no hook, no forge of any kind). Decision: anchor 195 was
picked as the shortest honest overland target, but static
analysis showed no remainder anchor is reachable on foot
from game start at all, so the batch closed that half
exhaustively instead of faking an arrival. Correction
pinned: the party on foot is movement mode 0, not mode 1;
`tools/passability.py`'s long-standing model is the mode-1
(Dino) rules (now labelled as such, with mode-0 rules
added). Mode 0 passes classes 5,6,7,8,9,17,18,19 and >=35,
class 10 E/W only, 11 N/S only, quadrant classes 25-28
only toward their open quadrant (25: W/N, 26: W/S, 27: E/S,
28: E/N; handlers $01D4CA/$01D52E/$01D592/$01D5F6); slope
|dH| allowance <4 (<5 classes 10/11, <10 class 17).
Directed BFS over chunks 0-76 from live start (111,125)
and spawn (109,130) reaches only **359 cells** on foot
(bbox x97-127, y105-134); no approach cell of anchors
195/249/308/391/392/401/405 is in that component. Mode 1
(Dino) reaches 9,068 cells and anchor 195's east approach
(53,84) in 99 steps from (111,125) (102 from spawn), but
none of the other remainder approaches. The sole mode-1
exit west is choke cell (97,121) class 27 (removing it
strands 304 cells); its west step is refused in mode 0.
Live, real pads only, three fresh runs from (111,125)
(leader +6 = 0, HP 20, gold 1000): choke run walks the
17-step mode-0 BFS path to (98,121) (frame 3897) and holds
West 3,000 frames -- position never leaves (98,121);
first contact loc 8 at frame 4591, solo Buc killed in
battle loc 80, HP 0, "You have been killed in battle."
Academy run walks 18 steps to (117,113), faces West + B:
anchor 30 / dest 156 entered frame 3899, locword **$301E**
(= $3000|30), saved approach cell (117,113), msg 29 "The
fabled Sorcerer's Academy.", twin (29,16). Shop run walks
26 steps to (124,112), faces West + B: anchor 33 / dest 53
entered frame 4092, locword **$3021**, saved (124,112),
msg 27 "A vehicle master.", twin (8,5), template 445 slot
2 / twin slot 3 id 27 at (5,9) portrait/category $381C,
twin +0x25 = 0; TALK greeting "Hello, Sir! Welcome to the
Vehicle Depot.", Buy (menu index 5) answers "I'm sorry, I
don't have anything to sell." with shop category $FF02A8 =
$7530 sentinel -- template 445 w14 $FE00 means the Mind
Vehicle Depot merchant never registers as a shopkeeper
(+0x25 > 0 test at $02A454; sibling template 443 w14
$0201 does), so no Dino/Boat can be bought in Mind as
shipped. Shipped entry (B facing the anchor cell, entry
handler $0265BE, locword always $3000|anchor, approach
cell saved to $FF0E9A/$FF0E9C, msg byte enqueued) matches
the forged probes' nibble-3 convention exactly; forged
probes that used nibbles 1/2 (e.g. Keef 308, Fezzik 405)
used a word shipped overland entry would not produce.
Scoped remainder: vessel-mode arrival (Dino to 195 is
99 steps statically, but the Dino must be obtained
outside Mind; anchors 249/308/391/392/401/405 are not
even Dino-reachable from start) and un-forged victory.
Regression 2026-12-24: case 5 plain, `--yoppa-walk` plain
and `--set-event-bit 139`, `--keef-walk` plain all re-run
as before.

**Vessel-mode arrival, obtainment + gate closed 2026-12-24**
(`--vessel` + `--vessel-sweep`). Plain verdict: a vessel
*can* be obtained from game start, but cannot be *used*
until the story clears event bit 0 -- the anti-sequence-
break gate is real, and anchor 405 cannot be entered by
B+direction at all (corrected 2026-12-26: it is a
stand-on entry, see the 405 entry below). Static: all-mode components from
(111,125) are foot 359 / Dino 9,068 / Boat 1 / Ship 1 /
Dragon 78,848 (Boat/Ship cannot move from the start
cell). Shop Buy lists are the template w14 offset/count
window (`shop_merchant_setup` $02A454): crafts template
440 sells Ship+Boat (anchors 75/106/211/239/292/333/388),
442 Boat only (81/153/223/304), 443 Dino only
(76/80/186/210/224/240/291/305/387), 441/445 count 0
cannot sell, 444 Dragon-only has no real anchor; no
selling crafts anchor is foot-reachable. The only
DragSt/BoatSt/BrigSt sellers in the ROM are roaming-pool
template 31 (placeholder anchor 2, w14 $1603, w12 32)
and template 396 at anchor 348 (243,139), whose
approaches are unreachable by foot/Dino/Boat/Ship from
start; Mind store templates 17/446 windows (0,3)/(0,2)
exclude stones. Template 31 prices (m20=32 doubles,
attitude 52): DragSt 986, BoatSt 631, BrigSt 336.
Statue USE ($02E4B4) requires overworld + event bit 0
clear (bne $02E4D2); bit 0 starts set, the Academy intro
does not clear it (live), and the clearer is the
Thalmus-death script record $1A1D8 (op -11, bit 0).
Dragon static approaches from start: 195 E (53,84)
class 9 dist 99, 249 S (152,20) class 9 dist 146, 308 E
(244,180) class 9 dist 188, 391 S (331,92) class 18
dist 253, 392 E (13,184) class 9 dist 157, 401 E
(8,192) class 6 dist 170 (dismount S (7,193) class 5,
then foot to E), 405 S (329,185) class 18 dist 278 --
but anchor 405 key class 19 never satisfies B-facing
entry (facing-cell class 16 or dir+12, $0267CA).
Correction 2026-12-26: shipped B-entry to 405 is
not impossible and needs no script transition --
it is a stand-on entry via the handler's dir-4
recursion (see the 405 entry below); this batch
scoped only B facing the key. Live plain ROM,
real pads, no forge: chase roaming template 31 to
adjacency at (104,128)/(103,128), B-enter its terrain
chunk loc 17, TALK merchant twin, Buy list
DragSt 986 / BoatSt 631 / BrigSt 336, buy DragSt
(gold 1000->14, goods byte 22 = 1), CAMP out to
(104,128), Academy intro (bit 0 still set), USE DragSt
refused "You can't use that now.", statue kept.
Live gateforge (labelled, only the $02E4D2 bne NOPed,
checksums refixed; DragSt bought in-run as above): USE
summons Dragon type-2 at (117,112) +0x06=4, goods 22
consumed, B+U boards (leader +0x06=4, pos (117,112)),
fly mode-4 BFS (92 steps static) to (53,84) HP 20->12
(supplies loss; Dragon cost 38/38 -- a 249-length flight
starves solo Buc, live-observed "You die of hunger and
thirst"), C dismounts, B+L enters anchor 195 loc 159
locword $30C3 saved (53,84) twin (15,1). Scoped
remainder then: un-forged story progression through
the Thalmus-death bit-0 clear (closed below), live
Dragon arrival at 249/308/391/392/401 (static only;
supplies/gold chain needed), anchor 405 entry
mechanism, un-forged victory.

**Bit-0 story progression closed 2026-12-24**
(`--bit0-story` + `--bit0-sweep`). Plain verdict: the
whole opening story is shipped play inside the 359-cell
foot component, and after it DragSt USE summons/boards
the Dragon with no forge at all. Correction: no menu
option yields case 0 vs case 1 -- both are topic-10
greeting chains. Exactly 8 dialogue records ($D3102,
12 B each, text = rec+96) arm a cutscene case via w8
nibble 4 (rec104 case 1, rec113 case 0, 365/401/406/
468/540/570 cases 2-7). Chain, static: rec103 (Thalmus
identity 94, b5 $FC = bit 161 clear, scorer $0333FA)
SETs bit 161 (w10 $C100) and chains rec104 case 1
(STUN lesson, script $1A228, 25 XP); Ak Thul at Temple
anchor 43 (key (120,107) dest 52) rec604-606 (b5 $FF =
not holding paper 1094) SETs bits 161/162, grants
paper; rec106 (b5 $FD = bit 162 set, scorer $033430)
CLEARs 162, chains rec107 SET bit 163 -> 108-110
(texts 202-206: key/chest/Map, hermit, Eye); $D601E
ev9 Sorc Key 768 ground item Academy (4,3), ev11/12
chest/Map 838 at (7,3), ev7 Algoro (template 20)
spawn gate, ev8 kind-5 battle reward So Eye 848 for
template 20 (hermit anchor 46 key (118,119) dest 66;
rec98 topic-38 bit-163 arm CLEARs 163 + battle-ends,
shipped trigger live is TALK -> Fight index 10);
rec111 (b5 $FE = holding Eye 848) chains rec112
(grant CLUE code 65) -> rec113 case 0 (SET bit 164,
script $19F90; tail $1A1D0 op-9 stage (164,122),
$1A1D8 op-11 clear bit 0, bits 1-5 clear, bit 6 set,
op-0 65 XP). Live plain ROM, real pads, no forge, one
continuous run (frames in probe_bit0story_log.json):
buy DragSt 986 (gold 1000->14, goods22=1), USE control
refused "You can't use that now." (bit 0 set, statue
kept), case 1 (bit 161 set, XP 25, bit 0 still set),
Ak Thul (bit 162 set, papers 4100000000), assignment
(162 clear, 163 set, texts 202/204/206 in buffer),
Sorc Key (keys 0100) + chest Map (items bit 6), Algoro
TALK -> Fight victory (HP 20->12, gold 14->49, XP
25->40, Eye items bit 16, bits 7/8 clear), Eye return
(texts 207-209, bit 164 set, script $00019F90), case 0
dialog 210-219 in buffer, dispersal overworld
(164,122) bits 0-5 clear / 6 set (bitmap byte0
$3F->$40, byte20 $0B->$1B incl. bit 164), USE DragSt
un-forged: goods22 consumed, Dragon type-2 mode-4 at
(164,123), B+D boards (leader +0x06=4). Scoped
remainder then: live Dragon arrival at
249/308/391/392/401 (static only; supplies/gold chain
needed), anchor 405 entry mechanism, un-forged
victory, topic-38 caller origin (Fight route
live-proven; rec98 static).

**Live Dragon arrival at 249 + 308 closed 2026-12-25**
(`--dragon249 [--dragon-target N]` + `--dragon-sweep`).
Plain verdict: the supplies/gold chain is gem
arbitrage, and anchors 249 and 308 are now entered
live on the plain ROM with no forge of any kind.
Correction: Bribe on template 31 does NOT discount
DragSt -- $2EA92 computes (att-50)*v with muls.w
then ext.l ($02EB64-$02EB6C), truncating the product
to int16 before divs #140, so DragSt (raw 101,
v=1000 after m20=32 doubling) costs 986 at attitude
52 but 1110 at attitude 100 (50*1000=50000 -> int16
-15536 -> -110), not 643. Funding instead: Bribe the
Mind shopkeeper at anchor 44 (template 17, m20=2,
halving slot 2; 10 gold, attitude -> 100), buy 8
Gems (slot 2, raw 56) at 64 each, sell them to
roaming template 31 (m20=32, doubling slot 2,
attitude 52) at 395 each (price 790, sell = price/2),
buy DragSt at 986, stock food/water at anchor 44
(8/6 per +100 unit at attitude 100). Static sweep:
Dragon BFS from dispersal (164,122) to the
249/308/391/392 approaches (152,20)/(244,180)/
(331,92)/(13,184) is 114/138/197/213 steps at 38/38
food/water per step (401: 226, 405: 228, static
only). Live plain ROM, real pads, no forge, one
continuous run per target (bit-0 story through
Algoro first, gold 1037): Bribe anchor 44 (gold
1027, attitude 100, m20=2), 8 Gems bought (gold
515), template 31 met at (105,124) chunk loc 27
(attitude 52, m20=32), gems sold (gold 3675),
DragSt bought (gold 2689), USE control refused
while bit 0 set (frame 89415, "You can't use that
now."), supplies at anchor 44 (249: 42 food + 40
water units, gold 2113, food 5145 / water 5231;
308: 51 + 49 units, gold 1987, food 6045 / water
6131), case 0 dispersal (164,122), USE un-forged,
board mode 4 at (164,123) HP 35. 249: flight 106
steps to approach (152,20) frame 129581, HP 35,
food 658 / water 750; dragon momentum carries it
onto key cell (152,19) class 12 where C-dismount is
refused (terrain 5/9/18 only), retreat to (152,21)
class 9, dismount, walk foot to (152,20), B+U
enters anchor 249 loc 69 locword $30F9 saved
(152,20) twin (9,5) frame 131961, gold 2113, food
543 / water 635. 308: flight 138 steps to approach
(244,180) frame 133170, HP 35, food 646 / water
738; dismount at (244,179), B+L enters anchor 308
loc 104 locword $3134 saved (244,180) twin (9,5)
frame 134840, gold 1987, food 607 / water 699.
391/392 remain static-only: live attempts at 391
failed in the probe's flight controller (dragon
momentum/turn oscillation at (330..332,123) and at
the y=92 turn, supplies burned) -- that is a probe
limitation, not evidence the anchor is unreachable;
392 was not attempted live. Scoped remainder: live
Dragon arrival at 391/392/401, anchor 405 entry
mechanism, un-forged victory, topic-38 caller
origin. Regression 2026-12-25: `--dragon-sweep` +
`--bit0-sweep` green, case 5 plain re-run green;
standalone `--bit0-story` now dies to timing-shifted
roaming battles (camp academy sorcerer hunter) after
the shared chase/entry refactor -- the dragon runs
above include the full bit-0 story through case 0
live in the same code, so the story chain itself is
re-proven; the standalone mode's timing fragility is
recorded, not hidden.

**Live Dragon arrival at 391 + 392 + 401 closed
2026-12-26** (`--dragon249 --dragon-target
391|392|401` + `--dragon-sweep`). Plain verdict:
all three remainder anchors are now entered live on
the plain ROM with no forge, and the 391 failure
above was parity, not momentum. Correction: the
Dragon moves exactly **2 cells per world tick**
(cell changes in pairs ~20-26 frames apart, no
glide on release -- measured live from the boarding
cell (164,123): release at (324,123) after a
160-cell east leg stops dead, food burn exactly
160x38), so only same-parity cells as the boarding
cell are reachable mounted. Anchor 391's turn
column x=331 and approach row y=92 are both
opposite parity to boarding (164,123), so the old
greedy controller oscillated 330<->332 at y=123
until supplies ran out (reproduced 2026-12-26:
died of hunger at (336,123), step 290, food/water
1/1). Fix (probe tool only): fly cardinal legs to
a parity-matched dismountable cell near the
approach (`_dragon_dismount_cell`: terrain 5/9/18,
shortest foot walk, then shortest flight; static
sweep pins the cells), C-dismount, walk the last
cells on foot (stride 1), B-enter. Static: BFS
from dispersal to the 391/392/401 approaches
(331,92)/(13,184)/(8,192) is 197/213/226 steps;
dismount cells (330,91)/(12,185)/(8,193), flight
198/214/226 cells, foot 2/2/1 (401's approach
(8,192) is class 6, not dismountable; (8,193) is
class 5). Live plain ROM, real pads, no forge, one
continuous run per target (same gem-arbitrage +
supplies chain as 249/308, buffer raised to +1200
for these targets): 391 supplies 78 food + 75
water units (gold 1615, food 8745 / water 8731),
board (164,123) HP 35, legs R166 to (330,123) +
U32 to dismount (330,91) frame 142751 food
1104 / water 1096, foot 2 to (331,92), B+U enters
anchor 391 loc 122 locword $3187 saved (331,92)
frame 144347, gold 1615, food 1094 / water 1086.
392 supplies 84 + 81 units (gold 1531, food
9345 / water 9331), legs D62 to (164,185) + L152
to dismount (12,185) frame 145064 food
1096 / water 1088, foot 2 to (13,184), B+L enters
anchor 392 loc 170 locword $3188 saved (13,184)
frame 146688, gold 1531, food 1094 / water 1086.
401 supplies 89 + 86 units (gold 1461, food
9845 / water 9831), legs D70 to (164,193) + L156
to dismount (8,193) frame 146856 food
1140 / water 1132, foot 1 to (8,192), B+L enters
anchor 401 loc 174 locword $3191 saved (8,192)
twin (1,1) frame 148427, gold 1461, food
1137 / water 1131. Scoped remainder: anchor 405
entry mechanism, un-forged victory, topic-38
caller origin. Regression 2026-12-26:
`--dragon-sweep` + `--bit0-sweep` green, case 5
plain re-run green, 249 re-proven live with the
new controller (legs L12 + U102, 114 cells to
dismount (152,21), foot 1, B+U loc 69 locword
$30F9 saved (152,20) frame 131195, gold 2113,
food 695 / water 787 -- the 2026-12-25 run's
"momentum carries it onto the key cell" was the
same stride-2 parity effect); standalone
`--bit0-story` still dies to timing-shifted
roaming battles (2026-12-26: camp temple battle,
HP 0 at frame 41163) -- recorded, not hidden; the
four dragon runs above re-prove the full story
chain live in the same code.

**Anchor 405 stand-on entry closed 2026-12-26**
(`--dragon249 --dragon-target 405` +
`--anchor405-sweep`). Plain verdict: anchor 405 is
entered by standing ON its key cell and pressing
B; no teleport, event, script or vessel mechanism
is involved, and the 2026-12-24 "shipped B-entry
to 405 is impossible" claim is corrected -- it
scoped only B facing the key. Static: the B
handler `sys_struct52_flag_test` ($0265BE) looks
up an anchor at the facing cell
(`world_location_lookup` $026B08 scans all 455
$D1D00 records, exact key match, index or 0) and
enters it if the facing class is 16 or dir+12
($0267CA) -- or if dir == 4 and an anchor exists
at the target cell ($0267F4 `cmpi.w #4,dir` /
`tst.w d6`, class test bypassed). When the facing
test fails and no entity stands on the facing
cell, the handler recurses with dir 4
($0268F6-$026906), and `world_get_step_delta(4)`
is (0,0) ($01E076, dir >= 4 arm), so the recursion
targets the leader's own cell. Mode must be 0 or
2 ($026800); locword $3000|anchor, transition(1,
dest, -1), msg enqueued. Anchor 405 key (329,184)
is class 19 (foot-passable from S/W), neighbours
N/E class 1, S/W class 18, so every facing
direction fails the facing test and falls through
to the stand-on recursion. Sweep classification
of all 455 anchors by key class: 398 facing-class
(16 or 12-15), 23 stand-on-only (foot-passable
key; 405 and 403 class 19, the rest msg 16/33
class 6/8/9/17/18), 4 impassable-key (398/452
class 0, 453/454 class 1), 30 placeholder keys
(999,999) -- stand-on is a designed entry family,
not a 405 quirk. Anchor 405 is the only dest-131
anchor; the only location event naming anchor 405
is ev100 (Ring ground item). Live plain ROM, real
pads, no forge, one continuous run (same
gem-arbitrage + supplies chain, 89 food + 86 water
units, gold 1461, food 9845 / water 9831): board
(164,123) HP 35, legs D62 to (164,185) + R164 to
dismount (328,185) frame 146985 food 1140 / water
1132, foot east to (329,185); facing control B+U
toward the key does NOT enter 405 (terrain chunk
loc 22 instead, frame 147740; CAMP back out to
(329,185)); step north onto key (329,184), face
north, B enters anchor 405 loc 131 locword $3195
saved (329,184) twin (4,1) frame 151208, gold
1461, food 1026 / water 1021. Fezzik (template
342) was not spawned on this entry (clock 113
after the CAMP control; spawn is time-gated and
was live-proven under forged arrival 2026-12-20)
-- recorded, not claimed. Scoped remainder:
un-forged victory, topic-38 caller origin.
Regression 2026-12-26: `--anchor405-sweep` +
`--dragon-sweep` + `--bit0-sweep` +
`--vessel-sweep` green, case 5 plain re-run green.

**Topic-38 caller origin closed 2026-12-26**
(`--topic38` + `--topic38-sweep`). Plain verdict:
topic 38 is the **Job follow-up**, and rec98 is
reachable in shipped play -- asking Algoro about
his Job while bit 163 is set fires it. The
2026-12-24 "shipped trigger live is TALK -> Fight
index 10; rec98 static-only, caller unknown"
framing is corrected: Fight is one shipped
trigger, not the only one, and rec98 is not dead
code. Mechanism, static: TALK menu 23 index 0
Job (C 50, `$CD31C`) dispatches topic 22 at
`$020508` (Job/Class/City/Quest C 50-53 -> topics
22/23/24/25, arms `$0204DC`/`$020514`/`$02054C`/
`$020584`); `npc_attitude_positive` stores
topic+16 in `$FF02A4` for topics 14-29
(`$02995E` cmpi #14, `$029966` cmpi #29, `$029972`
add #16, `$029976` store), so Job arms 38
(Class/City/Quest arm 39/40/41 the same way --
record counts 53/40/72/99 for topics 22-25 and
51/40/37/38 for 38-41). The tick
`npc_merchant_attitude_tick` (`$021FE6`, called
`$02278C` when combat flag bit 0 is clear) has
two topic sources: `$FF02A5` when `$FF02A2` bit 1
is set (dispatch `$022208`; codes 1/8/9/10/47/48/
58 special, 14-45 passthrough at `$0221EE`), and
the bark arm at `$022240` when bit 1 is clear --
bit 2 clear, `$FF010A` > 1, dialog lock
`$FF0110` = 0, `$FF0112` = 0, `$FF02A4` != 0 --
dispatching `npc_attitude_positive(-char,
$FF02A4)` at `$0222B0` (negated char = mode 5 in
`text_event_resolve`, scorer flag 1, seen-bitmap
`$FFB00A` test `$033678` / mark `$033722`, so a
bark record fires once per selection;
`shop_merchant_setup` clears `$FF02A4` at
`$02A47E` and the seen bitmap on reselection).
Rec98 (`$D3102`+12*98: topic 38, identity 97,
b4 2, b5 `$FD` = bit 163 set via scorer arm
`$033430`, w8 `$D102`, w10 `$3001`, text 194
"Time to die, Sorcerer!") wins the topic-38
scorer for identity 97 while bit 163 is set by
bound: score >= $1C000 (topic $10000 + identity
$4000 + condition $8000, threshold exactly
$1C000, attitude range b6/b7 `$91`/`$6F`), every
other topic-38 record <= $1A000 + <$400 RNG
jitter (identity bonus only for the two id-97
records, rec96 at $14000, text 192 chain w8
`$0061` -> rec97 text 193 -- the bit-163-clear
arm, static-only). Its dispatches: w10 nibble 3
-> subdispatch `$029DA0` operand 1 =
`combat_battle_end` (`$029CD6`), then w8 nibble
13 -> `npc_attitude_event_apply(258, 0)` CLEAR
bit 258-95 = 163. Completeness sweep
(`--topic38-sweep`, byte-verified): all 36
`npc_attitude_positive` jsr sites with topic
literals (13/52/55/47/48/1/9/8/22/23/24/25/58/
46/12/10/49/-1/-2/2/57/56/54/53, plus the
`$FF02A5` passthrough `$0221FE` and `$FF02A4`
bark `$0222B0` -- no literal 38 anywhere); all
13 `text_event_resolve` jsr sites (only
`npc_attitude_positive` at `$0299F6` passes a
scorer topic; the rest topic 11 direct, 59, or
0 with mode 1/2/4); both `shop_record_score`
callers (resolve mode-3/5 arm `$032E66` and its
topic-51 fallback recursion `$0336FA`); the
26-menu verb table `$CCDB8`-`$CD430` exact (Fight
is C 16 + FIGHT submenu 1, combat orders, no
topic); raw absolute-long occurrences
`$FF02A5` = 3 (`$022056` tick read, `$02995A`
topic copy, `$02A3F6` select writes 10) and
`$FF02A4` = 4 (bark read/test, store, setup
clear) -- scoped: pointer/offset writes are not
excluded by the raw sweep alone, but no other
writer exists in the generated disassembly and
the menu system writes its C-code to `$FFBB6C`,
not `$FF02A5`. Live plain ROM, real pads, no
forge of any kind, one continuous run (dragon
ordering -- story first, no DragSt chase; the
standalone ordering still dies deterministically
at the camp-temple battle, frame 41163, before
Algoro): case 1, Ak Thul, assignment (bit 163
set), Sorc Key + Map, hermit anchor 46 loc 66,
C-talk Algoro greeting text 190 (frame 41471,
`$FF02A5` = 10), B pick Job index 0 -- text 191
"I used to be a mighty Sorcerer..." (42402),
`$FF02A4` = 38, `$FF02A5` = 22, bit 163 still
set -- then A dismiss and the bark arm fires
rec98: text 194 "Time to die, Sorcerer!"
(43615), loc 66 -> 80 battle, bit 163 set ->
clear, `$FF02A4` still 38. Battle won with B
pads (HP 20 -> 8, gold 1000 -> 1035, XP 25 ->
40, So Eye items bit 16, ev7 bit 7 clear --
same reward as the Fight route), door exit
(frame 46125; in this ordering the door step
itself exits, B would re-enter terrain chunk
loc 16 -- observed, probe skips it), Academy
return case 0 (bit 164 set, script `$19F90`),
dispersal (164,122) bits 0-5 clear / 6 set, XP
105, frame 55691. No Fight pick anywhere in the
run. Scoped remainder: un-forged victory only.
Regression 2026-12-26: `--topic38-sweep` +
`--bit0-sweep` + `--dragon-sweep` +
`--anchor405-sweep` + `--vessel-sweep` green,
case 5 plain re-run green, `--dragon249` live
re-run green (Fight route unchanged).

**Recruitment mechanism pinned; Hack leg live
(2026-12-27):** un-forged victory needs a real party,
and joining is dialogue, not a menu verb. Exactly
five `$D3102` records carry first-dispatch (w10)
key 3 with low 3-7 (`--recruit-sweep`, byte-verified):
rec172/154/201/232/257 subdispatch
(`$029C94` -> `$029DB4`, table `$029DA0`) to `$029D16`,
`npc_spawn_party_member(low-3)` (`$02EE6C`), which
spawns a mode-4 char from spawn record arg+2, writes
party array `$FF0E82[arg+1]`, sets spell-selector
byte +0x25 = arg+1 and links it from the leader.
Spawn records 2-6 are Slash/Feather/Mortimer/
Obliky/Alexi, so party slots are fixed 1-5 in that
order. Each join is gated by a guild symbol (833
Knight, 834 Archer, 835 Necromancer, 836 Enchanter,
837 Conjurer): Slash = Show 833 to Hack (id 115,
template 74, anchor 57) rec171 -> rec172 spawn,
rec173 CLEAR spawn gate ev13, rec174 take 833 +
50 XP; 833 is the ev17/ev18 chest at anchor 57
(19,22), granted by no dialogue record. Feather =
Arrow (anchor 85 nibble 4) Show map 1089 -> grant
834 rec138, Show 834 to Quill (anchor 100) rec153
-> rec154 spawn, CLEAR ev19/ev21, +100 XP.
Mortimer = Flemm (anchor 104 nibble 2) greeting
rec194 grants 835, Show 836 rec199 SETs bit 167,
Mortimer greeting rec201 (bit 167) spawns, CLEAR
ev29, +150 XP. Obliky = Xylotyl (anchor 123
nibble 6, night-only, ev32-gated) greeting rec236
grants 836, Show 837 rec240 SETs bit 169, Obliky
greeting rec232 spawns, CLEAR ev31, +150 XP.
Alexi = Haze (anchor 137 nibble 5) greeting rec261
grants 837, Show 835 rec266 SETs bit 170, Alexi
greeting rec257 spawns, grant 862, CLEAR ev41,
+150 XP. Live leg, plain ROM one continuous run
(`--dragon249 --dragon-target 57`): story, gem
arbitrage, DragSt, case 0 dispersal -- whose text
itself says "Seek my friend Hack..." -- Dragon
22 cells to dismount (172,109), foot 2, B-enter
anchor 57 loc 157 locword $3039 (frame 121053),
interior BFS (chunk 234) to Hack's twin (23,8),
greeting chain texts 263-265 ("...the Black Priest
Scourge stole the key... I will let Slash join your
quest"), bit 165 clear -> set, party array
[1,0,0,0,0,0] unchanged, Slash placement present
(ev13 set); TALK -> Show without 833 gives the
generic "You have nothing that interests me." and
no join. Scoped remainder then: obtaining 833
(Scourge's key -> treasury chest), map 1089,
Xylotyl's ev32 restoration, each Show/join run,
spell buying, and the un-forged Yoppa victory
itself.

**Knight symbol + Slash join live un-forged
(2026-12-27):** the whole chain is shipped data
(`--knight-sweep` + `--knight-symbol`, one plain-ROM
continuous run extending the Hack leg above, frame
186755, no forge). Kngt Key 769 (cat 12 minor 1,
price rec 139) is kind-5 battle reward ev15
(`ab01005b0100`, w1 = template 91) -- the only 769
in all 161 events and, apart from rec175's
holds-test, all 1,005 dialogue records (31 key-6
give codes, none 769/833; cat 12/13 merchant key
B = 0, not shop-buyable). Template 91 (spawn 44,
level 1 rank 8, HP 35, gate ev14 init SET) is the
only branch-1 template at anchor 50 (key (172,114)
class 9 = stand-on entry, dest 38, chunk 115);
entry lands locword $3032 nibble 3 with Scourge
absent, B facing stair 283 at (5,2) goes dest-1 to
dest 37 / locword $2032 (chunk 114, stair 282
back), where he auto-attacks ("Die Sssorcerer
sscum!"). Live: guard Show-without-key control
first (generic "You have nothing that interests
me.", bit 16 clear, door tile 274); exit guild
east door, foot 7 cells to anchor 50 (facing B
control enters terrain loc 30, not 38; stand-on B
enters loc 38, saved (172,114)); stair down,
battle won with B pads (HP 35 -> 15, gold
2161 -> 2205, XP 102 -> 113, keys `0100` -> `0300`,
bits 14/15 set -> clear); re-entry + stair down
again: no Scourge, no second key. Treasury door
ev16 (kind 1 code 99, (15,24), init CLEAR) opens
by guard template 76 (14,25) identity 2124 rec175
topic 9 Show holds 769 (text 271 "My apologies,
Sorcerer...") SET bit 16, tile 274 -> 275 --
live; rec176 topic 8 Bribe (text 272) SETs bit 16
the same way, static-only here: the door can be
bribed, the chest cannot. Locked chest ev17
(kind 2 code 101 = key 769, (19,22)) + contents
ev18 (kind 4 code 833 Kn Sym, w1 = 17): B facing
it grants 833 (screenshot "Kn Sym taken.
(ITEMS)", items `4100010000` -> `4300010000`, bits
17/18 clear/set -> set/clear, tile 263 -> 264);
close/reopen grants nothing ("There is nothing
interesting in that chest."). No dialogue record
sets/clears bits 14/15/17/18; bit 16's only
setters are rec175/176. Show 833 to Hack rec171
-> rec172-174 (texts 267-270): party
[1,0,0,0,0,0] -> [1,14,0,0,0,0] (Slash mode-4
char 14, spawn id 2, HP 20), bit 13 set -> clear,
833 taken ("Kn Sym lost. (ITEMS)"), XP 113 -> 163
(+50); repeat Show no second join, guild re-entry
placement Slash absent (bit 13 clear) with party
slot 1 persisting. Correction: symbols 833-837
are cat 13 minors 1-5 (price recs 154-158), not
minors 65-69 as the recruit sweep first said.
Scoped remainder: Feather/Mortimer/Obliky/Alexi
joins (map 1089, Xylotyl's ev32 restoration),
spell buying, and the un-forged Yoppa victory
itself (now with a real 2-person party).

**Spell buying live un-forged (2026-12-27):**
spells are ordinary shop purchases from discipline
merchants, gated by party membership
(`--spell-sweep` + `--spell-buy`, one plain-ROM
continuous run extending the Knight-symbol run
above, frame 274366, no forge). Static: category
table `$D66A0` cats 1-6 are the spell blocks
(price bases 1/21/41/61/81/101, count 20, cap 1,
merchant-kind byte B = 8..13);
`shop_merchant_setup` (`$02A454`) matches the
talked-to char's +0x17 against B (requires +0x25
count > 0) and copies template w14 offset/count
(+0x24/+0x25) to the shop window. Buy (`$01FCA4`)
checks gold and already-have (cap 1), then the
discipline gate at `$01FD86`: cat <= 6 requires
party array[cat-1] nonzero, else message $1E and
no sale. Transaction deducts the price (code
$400) and grants code cat*64+slot;
`inv_apply_resource`'s cat<10 arm (`$02BCFE`)
routes to the party member whose order low
nibble == cat and sets bit slot in that char's
+0x2E known-spell bitmap (same field rings use).
Live: exit the Knight guild, foot to anchor 51
(key (168,117) class 15, approach east (169,117)
B+L, dest 45 locword $3033), Knight merchant
template 79 (spawn 111, window offset1/count2,
shopcat 2, attitude 100): Buy list "CLEAVE /
KNIVES", *"Cleave will cost 65 gold"* -- Cleave
65 gold (2205 -> 2140), Slash bitmap +0x2E
`01000000` -> `03000000` (bit 1; bit 0 = Stab
already known); Knives 65 (2140 -> 2075), bitmap
-> `07000000` (bit 2); repeat Buy charges 0 and
changes nothing. CAMP exit dropped into a roaming
battle (won, +37 gold, XP 163 -> 170, return via
terrain loc 30, camp again to overworld). Archer
merchant template 82 at anchor 54 (key (163,113)
class 12, entry B+U from (163,114), dest 46,
shopcat 3, offset 3) is the refusal control: Buy
answers *"You can't get that spell right now --
come back later when you have a party member who
can use it."*, gold unchanged 2112, bitmaps
unchanged -- no Feather, no Archer spells. Sorc
merchant template 81 at anchor 53 (key (162,114),
B+L from (163,114), dest 47, shopcat 1, offset
3): Inform 129 gold (2112 -> 1983), Buc bitmap
`03000000` -> `0b000000` (bit 3; bits 0/1 =
Stun/Clue already known); Jolt 129 (1983 ->
1854), bitmap -> `1b000000` (bit 4); repeat Buy
charges 0. Prices match raw 36 -> base 100 and
raw 56 -> base 200 at attitude 100
(100 - 50*100/140 = 65, 200 - 50*200/140 = 129).
Talk-selection note: adjacent C never selected
these counter merchants; the probe's deterministic
distance-ordered cell search selected them at
(5,4)/(5,6)/(6,5), and night entry (clock ~100)
never selected until day (clock >= 600) -- the
mechanism behind both is unpinned, recorded as
observed. Scoped remainder then: Feather/
Mortimer/Obliky/Alexi joins, SPELLS-menu
assignment (closed below), and the un-forged
Yoppa victory itself.

**SPELLS-menu assignment live un-forged
(2026-12-28):** plain verdict first -- there is
no world-menu spell assignment; out of combat
PICK selection is an exact no-op, and +0x25 is
written only in combat, where PICK is the cast
menu. This corrects the earlier static claim
that SPELLS -> PICK -> C=8 `spell_assign_by_rank`
assigns in the world. (`--spell-assign` +
`--spell-assign-sweep`, one plain-ROM continuous
run extending the spell-buy run above, frame
325726, no forge.) Static: MAIN Spells ($CCDD2)
opens menu 24 SPELLS ($CD3B6, header A=$43)
"Choose party member below" ($01EDDE); cursor
clamped to present party members
(`world_party_count($43)`, $01F1E6), selection
writes the member's discipline (party-array
index + 1) to $FFBB6F ($01FAB0) and opens menu
25 PICK ($CD416), known spells only
(`shop_count/find_nth_category_item`
$02CC14/$02CC62, so Buc's Inform is list index
2 but slot 3). In `verb_exec` ($01F31C) menu 25
out of combat branches $01F36C -> $01F454 and
never sets $FFBB6C=8 / $FFBB70=slot ($01F3BC/
$01F410), so the C=8 dispatch ($02068E ->
$02027E) is unreachable there. In combat
($FF010E bit 0) PICK selection calls
`spell_menu_cast` ($03C2F4, actor $FF0EAA):
rank-table w0 bit 15 set writes actor +0x25 =
slot ($03C33C) then `spell_pick_target`; bit 15
clear goes through `spell_can_cast` ($03C248:
slot 0 always, else cost <= Power and record w1
low nibble <= level nibble) with no +0x25 write.
Only a nonzero return reaches the generic arm
and C=8 `spell_assign_by_rank` ($037A9A: last
leader-member with order low nibble == $FFBB6F
and +0x2C bit 13 clear wins, member +0x25 =
$FFBB70 at $037B3E, combat arm sets order bit 8,
$FFC382 = member, combat bit 10; it never checks
the known-spell bitmap -- the listing is the
only gate). Live out of combat (gold 1854, Buc
bitmap `1b000000` +0x25 0, Slash `07000000`
+0x25 0, stale $FFBB70=22): Buc PICK Inform/
Jolt/Stun and Slash PICK Cleave/Knives/Stab each
left menu 25, $FFBB6C=0, $FFBB70=22, both +0x25
= 0, gold/bitmaps unchanged; SPELLS cursor
wrapped 0,1,0,1 over Buc/Slash -- absent
Feather/Archer is not offered; close/reopen
changed nothing. Live battle (wander to
(172,115), roaming battle loc 80 frame 301144,
PICK auto-opened for actor Buc $FFBB6F=1 frame
301464, START a no-op there): Inform (list 2,
slot 3, w0 $8E05 bit 15, w1 low nibble 2 > Buc
level 1) wrote Buc +0x25 0 -> 3 with no cast,
Power 2000 unchanged, menu stayed 25, $FFBB70
still stale 22; Jolt (list 3, slot 4, w0 $1499
bit 15 clear) refused, +0x25 stayed 3; Clue
(list 1, slot 1) cast through: $FFBB70=1,
combat flags $0001 -> $0401, $FFC382=1, Power
2000 -> 1820, Slash HP 20 -> 16, +0x25 reset
to 0 by the turn machinery and PICK reopened
for Buc (Slash never got a menu turn);
re-Inform restored +0x25=3 and ten C taps plus
START could not close combat PICK (+0x25=3
persisted throughout); Stun (list 0, slot 0)
cast with $FFBB70=0 and won, gold 1854 -> 1900,
XP 170 -> 176, +0x25 back to 0. Post-battle
CAMP exit to the overworld and both world PICK
lists reopened (bb6f 1/2) with bitmaps intact.
Scoped remainder then: Feather/Mortimer/Obliky/
Alexi joins (Feather closed below) and the
un-forged Yoppa victory itself (supplies/gold
chain for 401 -> 308 -> 195 and the 555-HP enemy
group remain the blockers, not attempted live in
this batch; note Inform/Jolt cannot be cast by
level-1 Buc and Slash's Cleave/Knives cast path
is still unobserved -- he never got a battle
menu turn).

**Feather join live un-forged (2026-12-30):**
plain verdict -- Feather joins party slot 2 by
dialogue, and the whole prerequisite chain is
shipped data with no forge anywhere.
(`--feather-join` + `--feather-sweep`, one
plain-ROM continuous run extending the
Knight-symbol run, frame 437687, no forge.)
Static chain (`feather_static_sweep`, exhaustive
dialogue/event occurrence sweeps): Flower 904
(cat 14 minor 8, goods slot 8) is bought -- its
only dialogue records are gatekeeper rec143/144
and the only goods-merchant window with offset 8
is template 151 at anchor 145, buy list Flower
alone; gatekeeper template 105 (anchor 85
nibble 3, booth column (5,9) behind counter tile
253) Show 904 rec143 -> rec144 SETs bit 20 (its
only dialogue setter), takes 904, door ev20 at
chunk 141 (2,6) tile 274 -> 275; Arrow template
104 (nibble 4, dest 65) greeting rec131 SETs bit
166, Show map 1089 rec137 -> rec138 grants Ar
Sym 834 (its only dialogue grant; cat 13 not
shop-buyable) -> rec139 takes the map; map 1089
comes only from Lenny template 102 (anchor 90)
Show Flip Stone 900 rec146 -> rec147 takes 900
-> rec148 grants 1089 -> rec149 CLEARs bit 22,
SETs bit 132; 900 is the ev23 ground item at
anchor 99 (stand-on entry, cell (6,5)); Quill
template 114 (anchor 100, Mines of Misery dest
58) Show 834 rec153 -> rec154 spawn-party
Feather slot 2 -> rec155 CLEARs ev19 (door above
seals) -> rec156 CLEARs ev21 (Feather placement
gate) -> rec157 takes 834, +100 XP. Live:
Knight merchant anchor 51 Cleave/Knives for
Slash (65 each, gold 248 -> 118, bitmap
`07000000`), Dragon re-board at (172,109) and
flight west to Flower merchant anchor 145
(dismount (44,143)), Flower bought 118 -> 114
(goods8 = 1, greeting ANSWER Yes first), flight
to Mines approach (37,80), staged descent
(bandits do not respawn; exit + heal between
floors, explicit Stun/Stab casting, no Berzerk)
and Quill Show-without-834 control ("You have
nothing that interests me.", party [1,14,0],
bits 19/21 set, Feather placement slot 12 at
(8,2)); Lenny Show-without-Flip control (same
refusal, goods4 = 0, bit 22 set -- selected-NPC
identity is now verified by merchant slot, after
a run talked to the Mayor template 100 instead);
Flip Stone B-pickup at anchor 99 (goods4 = 1,
bit 23 clear, repeat B grants nothing); Lenny
Show 900 ("You kept your end of the bargain...
here, I'll make a map for you." / "<Lenny Flips
Out>", goods4 taken, papers `41` -> `43`, bit 22
clear, bit 132 set); gatekeeper talked across
the counter from stand (3,9) facing east (C scan
fails at distance 6; the locked bit-20 door is
avoided in the search BFS), Show Flower ("Go on
in -- Guildmistress Arrow is upstairs.",
goods8 1 -> 0, bit 20 set, door tile 274 ->
275); stair to dest 65, Arrow Show map ("Go to
the Mines of Misery... give this Symbol to
Quill... She'll allow Feather to join you.",
items `41` -> `45` = Ar Sym bit, papers map bit
taken, bit 166 set), repeat Show reminder only;
exit on foot (CAMP exit/wake at the Arrow
approach dropped into a lethal roaming battle
twice), walk to the Mines, re-descend, Quill
Show 834 ("I'm pleased to present Feather,
Arrow's best student.", party [1,14,9,0,0,0],
Feather char slot 9 mode 4 id 3 HP 20, XP 185
-> 285, bits 19/21 clear, 834 taken), repeat
Show generic refusal, no second join. Scoped
remainder: Mortimer/Obliky/Alexi joins and the
un-forged Yoppa victory itself.

**Static-only** (verified verbatim against ROM bytes / `rop.s`,
not run live): the Cathedral name identification (§8, scoped
there); winning
the Yoppa battle with an un-forged party (the victory/grant
path itself is live-proven above under the labelled stat
forge).

## 10. Open items

- Vessel obtainment/gate closed 2026-12-24 (`--vessel`,
  §9): DragSt buyable plain-ROM from roaming template 31
  for 986, USE gated on bit 0 (clearer $1A1D8 Thalmus-
  death script); gate-forged Dragon flight enters anchor
  195 live; anchor 405 B-facing impossible (key class
  19; stand-on entry closed 2026-12-26, §9). Bit-0 story progression closed 2026-12-24
  (`--bit0-story`, §9): full opening chain plain-ROM
  in one run through case 0 (bits 0-5 clear, 6 set,
  dispersal (164,122)), DragSt USE un-forged summon +
  board. Live Dragon arrival at 249 + 308 closed
  2026-12-25 (`--dragon249`, §9): gem-arbitrage
  funding (Bribe anchor-44 shopkeeper, Gems 64 -> 395,
  DragSt 986; Bribe on template 31 would raise
  DragSt to 1110 via the $02EB68 int16 truncation),
  supplies, case 0, un-forged flight, dismount,
  B-entry loc 69 / loc 104. Live Dragon arrival at
  391 + 392 + 401 closed 2026-12-26
  (`--dragon249 --dragon-target 391|392|401`, §9):
  Dragon stride is exactly 2 cells/tick (parity, not
  momentum -- the 2026-12-25 391 oscillation was the
  greedy controller chasing opposite-parity x=331),
  stride-aware leg flight to parity-matched
  dismount cells (330,91)/(12,185)/(8,193), foot
  2/2/1, B-entry loc 122 / 170 / 174 locwords
  $3187 / $3188 / $3191; 249 re-proven with the new
  controller. Anchor-405 stand-on entry closed
  2026-12-26 (`--dragon-target 405` +
  `--anchor405-sweep`, §9): B facing the class-19
  key fails, B standing on it enters via the dir-4
  recursion ($0267F4/$026906, step-delta(4)=(0,0));
  live loc 131 locword $3195 saved (329,184),
  facing control loc 22 not 405. 23 of 455 anchors
  are stand-on-only. Topic-38 caller origin closed
  2026-12-26 (`--topic38` + `--topic38-sweep`, §9):
  topic 38 is the Job follow-up ($FF02A4 = topic+16
  for topics 14-29, tick bark arm $022240 dispatch
  $0222B0 mode 5); rec98 live-fired by TALK -> Job
  at Algoro with bit 163 set (text 194, bit 163
  cleared, battle loc 80, Eye, case 0 dispersal,
  plain ROM no forge) -- correcting the Fight-only
  framing. Recruitment pinned + Hack leg live
  2026-12-27 (`--recruit-sweep` +
  `--dragon-target 57`, §9): five spawn-party
  records, guild symbols 833-837, fixed party
  slots; Hack greeting bit 165 set, Show-without-
  symbol control no join. Knight symbol + Slash
  join closed 2026-12-27 (`--knight-symbol` +
  `--knight-sweep`, §9): Scourge template 91 at
  anchor 50 (stand-on entry, stair to dest 37,
  auto-attack) -> ev15 Kngt Key 769, guard rec175
  Show key SET bit 16 (door ev16), locked chest
  ev17/ev18 Kn Sym 833, Show to Hack rec171-174
  joins Slash party slot 1 (+50 XP, bit 13 clear),
  all controls live un-forged. Spell buying
  closed 2026-12-27 (`--spell-buy` +
  `--spell-sweep`, §9): Knight merchant anchor 51
  Cleave/Knives 65 each (Slash +0x2E bits 1/2),
  Archer anchor 54 refusal verbatim (no Feather),
  Sorc anchor 53 Inform/Jolt 129 each (Buc bits
  3/4), repeat buys charge 0. SPELLS-menu
  assignment closed 2026-12-28 (`--spell-assign`
  + `--spell-assign-sweep`, §9): world PICK
  selection is a no-op (correcting the static
  C=8 assignment claim); combat PICK is the cast
  menu -- Inform writes Buc +0x25=3 uncast, Jolt
  refused, Clue/Stun cast via bb70=1/0, battle
  won gold 1854 -> 1900. Feather join closed
  2026-12-30 (`--feather-join` +
  `--feather-sweep`, §9): Flower 904 anchor 145,
  Quill/Lenny Show controls, Flip Stone ev23,
  Lenny map 1089, gatekeeper bit 20/door ev20,
  Arrow Ar Sym 834, Quill Show joins Feather
  party slot 2 (+100 XP, bits 19/21 clear), all
  live un-forged. Remainder: Mortimer/Obliky/
  Alexi joins, un-forged victory.
  Original
  item: vessel-mode arrival at anchors 195/308/401 (in-room
  walks, C-select, TALK cursor to Show, greeting, script,
  battle transition, sensor puzzle and leaf grant are
  live-proven; arrivals were forged transitions). On-foot
  arrival is closed as impossible from game start
  2026-12-24 (§9, `--overland195`): 359-cell foot
  component, class-27 choke at (97,121) live-blocked,
  shipped B-entry live-pinned at anchors 30/33, Mind
  Vehicle Depot merchant cannot sell as shipped. The full chain is now
  live-proven end to end in pieces: leaf at anchor 401 (§8/§9)
  → Keef TALK → Show, leaf taken, bit 139 set → Yoppa at
  anchor 195 → battle victory, ring code 640 (forged-stat).
- ~~Whether leaving the Fluffi cave to the overworld and
  returning resets chunk 251's sensors~~ — answered
  2026-12-18 (§9): no reset on leaving/returning while chunk
  251 stays in the 4-slot cache; reset only after eviction
  and reload during a longer absence.
- Anchor 195's name in a name table, if one exists — checked
  tables/docs do not name it (§8); "Great Cathedral" rests on
  Keef's text 561 + key proximity + occupants.
