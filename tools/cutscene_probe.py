#!/usr/bin/env python3
"""Live dialog probe for menu_select_screen cutscene cases (issue #274).

Builds a scratch probe ROM from rop-original.gen (never committed):
a VBlank hook at $1272 jumps to scratch code at $FD400 which, once the
game reaches location 156 (Thalmus's room, via the Buc route) with the
dialog lock clear, arms the requested script ($FFC384 = script,
$FF0110 = $FFFF, $FF010A = 2, $FFA7FA = 0) and freezes the engine
($FF0110 = 0) when the script pointer reaches the freeze address.
Header + runtime checksums are fixed with tools/checksum.py logic so
the probe ROM boots. The runner (stable-retro, see tools/md_run.py)
steps the Buc route, rotates A/B/C to dismiss messages after arming,
and logs every change of the message buffer ($FFBB86), the current
message-ring slot ($FFBC94 + idx*210, idx = $FFC324; +0 = speaker
picture byte, +10 = text), the script pointer and the dialog lock.

  cutscene_probe.py <case> [--rom rop-original.gen] [--out DIR]

Cases: 0 ($19F90, freeze $1A228), 1 ($1A228, freeze $1A398),
3 ($1A3B0, freeze $1A3B8), 4 ($1A3B8, freeze $1A4C0),
5 ($1A4C0, freeze $1A4E8), 6 ($1A4E8, freeze $1A520). The freeze
address is always one record past the closing op-0, so the grant
itself runs before the hook stops the engine. --set-event-bit N
additionally sets event bit N ($FFC326 bitmap) when arming; this
exists for cases 4/6, whose op-15 fallback clears the dialog lock
and halts the script when template 342 is absent and bit 174 is
clear (the loc-156 state) -- a bit-174 run is a conditional probe,
not the plain scene, and its output files carry a _bit174 suffix.
--script/--freeze override the case's start/end addresses for
segment probes (case 4 hangs at its op-3 place of id 389, which
does not resolve at loc 156, so its later records are probed as
segments; suffix _s<addr>). Segment/conditional results prove
only the records actually run, under the stated conditions.
Writes <out>/probe_case<N>.gen and
<out>/probe_case<N>_log.json; prints each distinct buffer text.
Needs tools/vasm/vasmm68k_mot and stable-retro on PYTHONPATH.

--fiver-leave (no case) live-proves dialogue event 324 setting
event bit 174, the op-15 gate for cases 4/6. The hook waits for
loc 156, forges entry to anchor 249 nibble 3 (dest 69, Fiver's
room; $FF0E92=$30F9) and calls world_enter_location ($03090A),
then shop_merchant_setup ($02A454) on the spawned Fiver char
(+2 = 218) -- the TALK-target setup combat_select_unit performs.
It then arms the menu-option byte $FF02A5=24 with $FF02A2 bit 1
(topic 24 in npc_merchant_attitude_tick, $021FE6) and lets the
main loop run the dialogue itself: event 322 (text 418, the
deal) sets $FF02A6=322 and opens the yes/no menu (cmd24). The
runner's A/B/C presses answer it ("Yes, of course."), which
dispatches topic -1: event 323 (text 419) chains by its w8
key-0 operand 324 into event 324 (text 420), whose wA clears
ev53 and whose w8 SET operand 269 sets bit 174. Only if the
menu is still unanswered 1200 frames after it opens does the
hook force $FF02A5=47 + bit 1 (the yes code); the log records
whether that fallback armed. Forged, and labelled as such: the
location entry, the merchant setup call, and the topic-24 menu
byte (the menu text is TALK > City, pinned 2026-12-15; see
--fiver-city). After bit 174 sets, anchor 249 is re-entered with
ev53 clear and the char table rescanned for template 218 (Fiver's
removal on re-entry; $FFD814 = slot or $FFFF if absent). The
actor, selection, dispatch, chain, texts and bit writes are the
shipped code running in the main loop. Writes
<out>/probe_fiver324.gen and <out>/probe_fiver324_log.json.

--fiver-city: as --fiver-leave, but the topic-24 byte is not forged;
the TALK menu state is forged instead (menu 23 "TALK" at $CD310,
selection index 2 = "City" at $CD338, leader talk target = Fiver)
and the shipped verb_exec ($01F296) is called once, proving which
menu-option text yields topic 24: event 322 fires with text 418.
verb_exec runs in VBlank-hook context here and the game does not
resume cleanly afterwards, so the runner stops once 322 + its text
are observed; the full chain and re-entry are --fiver-leave's. Writes
<out>/probe_fivercity.gen and <out>/probe_fivercity_log.json.

--tutu-greeting / --tutu-select (no case) live-prove Tutu's entry
greeting at anchor 391 (case 4). The hook waits for loc 156, forges
entry to anchor 391 nibble 6 (dest 122, Tutu's tower;
$FF0E92=$6187, 11x11 grid base $FFA7FC=$FFB09C as
world_location_transition writes for dest < 153) and calls
world_enter_location ($03090A), so template
389 spawns by the shipped ev79 gate. --tutu-greeting then calls
shop_merchant_setup ($02A454) on him and arms $FF02A5=10 with
$FF02A2 bit 1 -- exactly the writes combat_select_unit ($02A3E4-
$02A3F2) makes when a new talk target is selected -- and lets the
main loop's npc_merchant_attitude_tick dispatch topic 10 (first
selection, bit 0 clear) into dialogue event 406: text 502, then
menu_select_screen case 4 (script $1A3B8) in the shipped path.
--tutu-select instead calls the shipped combat_select_unit
($02A2CA, selector = leader's mode-4 twin, target = Tutu's mode-4
twin) once from the hook and forges no menu byte; it runs in
VBlank-hook context, so whether the game resumes cleanly is part
of what the log shows. Plain (bit 174 clear) the case-4 script is
expected to abort at op-15 ($1A450) into the jail game-over at the
real location; --set-event-bit 174 additionally sets bit 174 after
entry (conditional variant, _bit174 suffix) so op-15 returns
silently and the scene can complete. Forged, labelled: the
location entry and, per mode, the merchant-setup call + topic-10
byte or the combat_select_unit call itself. Writes
<out>/probe_tutu[_bit174].gen / probe_tutuselect[_bit174].gen and
matching _log.json files.

--tutu-walk (no case) is the normal-play variant: the hook waits
200 VBlanks after the Buc route reaches loc 156 (forging the
transition earlier, or at some other delays, races the Academy
entry and can trip error 24 / reset -- observed at delays 0, 120
and 300; 60, 160, 200, 240, 360 and 480 worked, 200 is used),
sets only the anchor word $FF0E92=$6187 and calls the shipped
world_location_transition(1, 122, -1) ($01DA6C), which releases
the Academy chars, sets the 11x11 grid base and location mode,
and enters anchor 391 nibble 6 through world_enter_location.
No merchant setup, no menu byte, no selection call is forged:
the runner then drives real pads only -- idle, hold Up (leader
twin (5,9) -> (5,5), north toward Tutu at (5,3); Tutu's AI mode
2 never proximity-selects, unlike modes 5/17), then C (TALK) --
and the shipped input path selects Tutu ($FF02A0, $FF02A5=10),
dispatches topic 10 and starts case 4. A/B/C rotation after the
script starts only dismisses messages. The log also records the
ev81 tile cell (5,4): chunk 199 buffer via the $FFA896 pointer
table, cell index 4*11+5, word masked to tile id & $1FF.
Forged, labelled: the anchor word and the transition call (i.e.
arriving at anchor 391); walking within the tower and selecting
Tutu are real input. Walking to anchor 391 overland is still
not proved. Writes probe_tutuwalk[_bit174].gen/_log.json plus
phase/greeting/end screenshots.

--fiver-walk (no case) is the same normal-play method at anchor
249: delayed shipped transition(1, 69, -1) with $FF0E92=$30F9,
then real pads only -- walk (9,5) -> (8,9), C (TALK) facing west
(scan-ahead selects Fiver at (2,9); topic-10 greeting, TALK menu
23 opens at index 0), two short Down taps (held Down auto-repeats
about every 6 frames; 6-frame taps step once) to index 2 = City,
B (PICK) -> topic 24 -> event 322 -> ANSWER menu 19, A (MORE) to
advance the message, B to pick Yes (index 0) -> topic 47 ->
323 -> 324, ev53 cleared and bit 174 set. Forged, labelled: the
anchor word and transition call; walking, selection, cursor
navigation and the answer are real input. Writes
probe_fiverwalk.gen/_log.json plus menu/city/answer/end shots.

--yoppa-walk (no case) is the normal-play method at anchor 195
(case 5, Yoppa / Ring of Will): delayed shipped transition
(1, 159, -1) with $FF0E92=$30C3 (anchor 195 nibble 3, 32x32
chunk 236, party enters (15,1) dir 2), then real pads only --
hold Down (leader twin (15,1) -> (15,15), south toward Yoppa's
twin at (15,17)), settle, C (TALK). Template 193 is gated by
event bit 139 (init CLEAR; shipped setter is dialogue event
465, Keef telling Buc Yoppa went to the Great Cathedral), so
the plain run is the absent-Yoppa control and
--set-event-bit 139 sets the bit BEFORE the transition (the
spawn gate is read at entry; labelled conditional) so template
193 spawns by the shipped gate. Selecting Yoppa dispatches
topic 10 into record 468 (greeting text 564) and case 5
($1A4C0) in the shipped path; A/B/C rotation after the script
starts only dismisses messages. The runner stops 300 frames
after the hook sees the script pointer reach $1A4E8 (op-0
done), logging loc/mode/combat flags, leader +$29 and HPs so
the op-0 combat_battle_end outcome is recorded before the
resulting fight can kill the party. Forged, labelled: the
anchor word, the transition call, and (conditional run) bit
139. Walking to anchor 195 overland and the Keef dialogue
that sets bit 139 in normal play are still not proved.
Writes probe_yoppawalk[_bit139].gen/_log.json plus
entry/greeting/end screenshots.

--keef-walk (no case) is the normal-play method at anchor 308
nibble 1 (Keef, template 298 at (2,3), spawnlist [190, 73]; the
shipped setter of Yoppa's spawn-gate bit 139): delayed shipped
transition(1, 104, -1) with $FF0E92=$1134 (nibble<<12 | anchor),
party enters (9,5) dir 3, then real pads only -- walk north to
Keef's row, C (TALK) facing west (scan-ahead selects him, topic-10
greeting, TALK menu 23 opens), Down taps to index 7 = Show
(C-code 23; verb_exec arm L020430 pushes topic 9), B (PICK).
Topic 9 selects dialogue event 464 (identity 190) only while the
leader holds code 856 (the Fluffi leaf; byte+5=$FE state
condition); 464 chains (wA key 0, operand 465) into event 465 in
the same dispatch, which takes code 856 (w8=$7358, key 7) and
SETs bit 139 (wA=$C08B). Plain run is the no-leaf control: Show
fires the generic topic-9 response and bit 139 stays clear.
--grant-leaf additionally calls the shipped
inv_apply_resource(leader, 856, +1, 1) ($02BBD2) in the hook
before the transition (labelled forged; the leaf quest itself is
not run). Code 856 is category 13 (items bitmap $FFC340, bit 24);
the bitmap value written is the 4th argument, so the take arm's
(leader, 856, -1, 0) clears the bit and flag 1 sets it. The hook
logs the shipped item_category_of(leader, 856) count ($02C8F2)
before/after the grant, after entry, and when bit 139 sets, plus
event bitmaps pre/post-entry and at bit-139-set. Forged,
labelled: the anchor word, the transition call, and (leaf run)
the code-856 grant. Walking to anchor 308 overland and obtaining
the leaf in normal play are still not proved. Writes
probe_keefwalk[_leaf].gen/_log.json plus entry/menu/show/end
screenshots.

--leaf-walk (no case) live-proves obtaining the Fluffi leaf
(code 856) itself, the step before Keef: delayed shipped
transition(1, 174, -1) with $FF0E92=$3191 (anchor 401 nibble 3,
key (7,192) = 0'7"/19'2" of text 569, chunk 251 32x32, party
enters (1,1) dir 0), then real pads only. The grant is $D601E
event 141 (type 6, code 856, init SET, key anchor 401 nibble 3
cell (17,17)): world_step_tile ($02A562, B button facing the
cell, input code $23) looks the cell up via
sys_copy_stride6_2d284(6, key) and, while bit 141 is set, grants
inv_apply_resource(leader, 856, +1, 1), enqueues the type-12
"GAINED" message, and clears bit 141 ($02AC2E-$02AD00). The
cell is behind the 8-sensor/8-door puzzle ($01B4EE table,
world_step_event case 5 toggles a sensor's bit 11, ambient
case 5 writes its door cell tile $CD closed / 0 open): the
runner first does a plain B control at the entry cell (no
grant), then closed-loop walks the BFS solve path over chunk
251 (461 steps, each sensor stepped exactly once, order
0,2,1,3,7,4,6,5, ending (16,17) facing the leaf at (17,17)),
presses B, and -- after the hook re-enters anchor 401 through
the shipped transition (via dest 159, so chunk 251 reloads and
the sensors reset, as leaving and re-entering would) -- solves
and presses B a second time
(repeat check: bit 141 stays clear, count stays 1). The hook
logs item_category_of(leader, 856) pre-entry, post-entry, at
bit-141-clear, and continuously after re-entry, plus event and
items bitmaps at the same points. Forged, labelled: the anchor
word and the transition calls (arriving/re-entering); the
puzzle, the grant and the repeat behaviour are shipped code on
real pads. Walking to anchor 401 overland is still not proved.
Writes probe_leafwalk.gen/_log.json plus entry/leaf/end shots.

--leaf-reset (no case) live-proves whether leaving the anchor-401
cave to the overworld resets chunk 251's 8 sensors. Static
prediction: no explicit invalidation -- map_chunk_load ($019692)
is a 4-slot round-robin cache (counter $FFA894 & 3, slot->index
$FFA884, pointer table $FFA896, buffers $FF868C + slot*2048),
map_chunk_load_buf ($01C802) loads only on a null cached
pointer, and eviction clears the evicted chunk's pointer, so
mutated sensor bits persist while chunk 251 stays cached and
reset only once other chunk loads evict its slot. Two runs
(short/long hook variants): forged entry as --leaf-walk
(transition(1, 174, -1), $FF0E92=$3191), real-pad walk
(1,1)->(4,1) stepping sensor 0 once (door 0 opens) and back to
(1,1), hook exit through the shipped transition(0, 0, -1)
(call site $026ADA) once the leader twin has stood at (1,1)
for 180 frames, then either a short overworld excursion
(2 cells south and back to the exit cell, hook re-enters
after a 60-frame stand there) or a long one (adaptive
south-preferring real-pad walk until chunk 251's cached
pointer goes null, hook re-enters 600 frames later; a
non-battle interior/contact location stepped into en route
is exited by the hook after 900 frames through the same
shipped transition(0, 0, -1)), hook re-entry
transition(1, 174, -1). The runner reads
all 8 sensor/door cell words (buffer + 2*(y*32+x) via the
$FFA896 pointer) and the cache tables ($FFA884/$FFA896/
$FFA894/$FFA880) post-entry, post-toggle, pre/post-exit,
pre-re-entry and post-re-entry. Forged, labelled: the anchor
word and the transition calls (arriving, leaving, re-entering;
the exit/re-entry triggers are hook timers/position, not the
shipped exit tile/menu path). The sensor toggle, door rewrite,
overworld chunk loading/eviction and any reset are shipped
code. Random overworld battles have no flee option and kill
the solo party (observed), so during the overworld phase the
hook also forges battle HP (leader twin 140, other mode-4
chars 5, as --yoppa-victory; labelled, touches neither cache
nor sensors) and the runner answers battles with A/B/C pads.
Writes probe_leafreset_{short,long}.gen,
probe_leafreset_log.json plus shots.

--darius-walk (no case) is the normal-play method at anchor 392
nibble 3 (Darius / final animation, room 170 Fount of Heaven
interior): the hook first exits via shipped transition(0, 0, -1)
(clears $FF013E/$FF0140, replicating real arrival from the
overworld; without it the Academy aura $FF0140=$FFFF is
inherited through the dest-170 branch and op-0 shows aura text
1122 instead of battle -- observed), then delayed shipped
transition(1, 170, -1) with $FF0E92=$3188, party enters
(15,30), then real pads only -- closed-loop waypoints
(15,26)->(10,26)->(10,10)->(15,10) around the walled column 15,
C (TALK) facing Darius
(template 424 at (15,9), spawnlist [110,114,117,127,138,143],
gated by event bit 144, init SET, so the plain run spawns him
by the shipped gate), A/B/C rotation to dismiss. Observed:
greeting 666 (rec570, portrait $25), case-7 monologue
667-679 ($1A520), op-0 ($1A588) combat_battle_end into battle;
the runner stops 300 frames after the script pointer passes
$1A590, logging loc/mode/combat flags, leader +$29 and HPs.
Bit 143 (Holy Seal door) is set before entry in all runs, as
the shipped gate leaves it, so tile 275 (road) repaints at
(15,27); --clear-event-bit 143 skips that set (closed-door
control: tile 274 blocks the walk north).
--clear-event-bit 144 is the absent-Darius control (labelled
forged clear before entry): walk north past Y=20, where
step-event case 6 fires spell effect 9 and scene_draw
($17B88) plays the ending (Book of Buc scroll, pictures,
credits; A taps advance picture stages) before play resumes
at the Academy. --darius-victory additionally
forges battle HP continuously in phase 4 (leader twin held
500, Darius-group chars held 1; one-shot 140/5 and 500/1
forges still lose, observed; labelled), waits for the
shipped return to loc 170, where the first step at Y<=20
with bit 144 now clear fires the ending directly. Darius
no-respawn on re-entry is the --clear-event-bit 144 control
(same gate state). Forged, labelled:
the anchor word, the transition calls, the bit-143 door set,
and per variant the bit-144/143 clear or the battle HP.
Walking to anchor 392
overland, the Holy Seal door opening, and an un-forged
victory are still not proved. Writes
probe_dariuswalk[_nobit144].gen / probe_dariusvictory.gen and
matching _log.json plus entry/greeting/battle/ending/end shots.

--seal-use (no case) live-proves the Holy Seal USE in normal
play at anchor 392 / room 170: forged entry as --darius-walk
(exit transition, then transition(1, 170, -1) with
$FF0E92=$3188) but with event bit 143 CLEAR (the shipped
initial state; the hook clears it after snapshotting the
pre-entry bitmap, so the closed door tile 274 repaints at
(15,27)), then real pads only -- START (MAIN), B (Inven),
Down, B (Items: $FFBB6F=13, menu state 7 = USE list at
$CCFDA, owned category-13 items only), Down taps to the
H Seal entry (minor 29; index = owned minors below 29 in
the $FFC340 items bitmap), B (PICK: C=21 arm $0203E8 calls
sys_dispatch_action_2dcce($FFBB6F=13, $FFBB70=29, 1), gate
$02DD9A), A dismiss, C quit, then a closed-loop walk north
through the door cell (15,27) to (15,26) and on to (10,10)
(blocked at (15,28) while the door is closed). Forged,
labelled: the anchor word, the transition calls, the
code-861 grant via shipped inv_apply_resource(leader, 861,
+1, 1) (seal obtainability in normal play is still open --
no dialog grant or $D601E consumer found; --no-seal skips
the grant and shows the USE list without it), and with
--seal-rings N the leader ring bitmap +$2E first N bits (the
11-ring state the gate counts via item_category_of
640..650). Plain run (seal granted, rings as shipped) is
the control: text 1120, bit 143 stays clear, door blocks.
--seal-rings 10 is the boundary control; --seal-rings 11
is the conditional success run, which additionally repeats
the USE (text 1120 again, bit stays set) before walking
through the opened door (tile 275). Walking to anchor 392
overland and obtaining the seal/rings in normal play are
still not proved. Writes probe_sealuse[_rings<N>][_noseal]
.gen/_log.json plus entry/main/uselist/after_use/end shots.

--seal-chest (no case) live-proves obtaining the Holy Seal
(code 861) itself at anchor 321 (Bandit HQ, dest 164, chunk
241, party enters (3,15)): the seal is the contents of the
treasury chest $D601E event 129 (type 2, code 0 = unlocked,
cell (25,28)) / event 130 (type 4, code 861, init SET),
granted by world_step_tile's chest arm ($02A8AA-$02AAD4: B
facing tile 263, type-4 lookup by the type-2 index,
inv_apply_resource(leader, 861, 1, 1), bit 130 cleared).
Two tile-274 doors gate it and B cannot open either (type-1
code 99 fails text_item_grant_message): door ev127 at
(21,17) opens when Man template 335's kind-10 greeting
rec567 (text 663, b5=$FE holds code 1113 Bandit ID) SETs
bit 127, and treasury door ev128 at (25,24) opens when
Lenny template 334's greeting rec568 (text 664, b5=$FA
bit 128 clear) SETs bits 128+131; Lenny only spawns with
bit 132 set (his City of Speed rescue chain rec145-149).
Plain run is the control: no ID, Lenny absent -- greeting
662, B at door 127 fails, walk through blocked.
--grant-id additionally grants code 1113 via shipped
inv_apply_resource before entry (labelled forged; the ID
chest ev135/136 at anchor 303 is static-pinned, same
type-4 mechanism): door 127 opens, treasury stays shut.
--lenny-rescued additionally sets bit 132 before entry
(labelled forged rescue state) for the full run: TALK
Man, walk through, TALK Lenny, walk to (25,27), B the
chest three times (open = grant, close, reopen = no second
grant), then the hook re-enters anchor 321 (via dest 159)
900 frames after bit 130 clears so the entry repaint
(chest tile 264, doors 275) and Belmont template 333's
bit-131 spawn are logged. Forged, labelled: the anchor
word, the transition calls, and per variant the ID grant
and bit 132. Walking to anchor 321 overland, obtaining
the Bandit ID, and rescuing Lenny are still not proved.
Writes probe_sealchest[_id][_lenny].gen/_log.json plus
entry/man/lenny/chest/end shots.

--id-chest / --lenny-rescue (no case) live-prove the two
--seal-chest prerequisites that were forged there. --id-chest:
anchor 303 nibble 2 (dest 100, chunk 177, entry (5,1)), chest
ev135/ev136 at (3,3) granting code 1113 Bandit ID (unlocked,
same type-4 mechanism as the seal chest); plain run, arrival
only forged -- B control at entry, B open (grant), close,
reopen empty, hook re-entry via anchor 90 (repaint, B again
grants nothing). --lenny-rescue: anchor 90 nibble 3 (dest 68,
chunk 145, entry (5,9)), Lenny template 102 at (3,3) gated by
ev22 (init SET); plain run is the no-Flip-Stone control (TALK
greeting rec145 text 241, TALK menu Show = topic 9 without
code 900), --grant-flip grants code 900 via shipped
inv_apply_resource before entry (labelled forged; its ev23
mode-5 spawn at anchor 99 stays static-pinned) for the full
chain rec146-149 (texts 242-245, 900 taken, code 1089 map
paper given, bit 22 CLEAR, bit 132 SET) plus hook re-entry
via anchor 303 showing Lenny absent. Walking to anchors
303/90 overland and obtaining the Flip Stone are still not
proved. Writes probe_idchest / probe_lenny[_flip]
.gen/_log.json plus entry/chest/greeting/show/reentry/end
shots.

--flip-stone (no case) live-proves obtaining the Flip Stone
itself, removing the --lenny-rescue --grant-flip forge:
anchor 99 nibble 3 (dest 57, chunk 134, entry (4,1)), ev23
kind 3 (w0 $9B84, code 900 cat 14, offset (6,5)); bit 23 is
init SET (w0 top bit via shop_merchant_scan) and no dialogue
record / script op-11 / shop write moves it (full sweeps), so
plain run forges arrival only: mode-5 entity spawns at (6,5)
(+0x14 = event 23), B facing it runs world_step_tile's
mode-5 arm ($02A68C: sys_struct52_set_field grant, bit 23
cleared via +0x14, type-12 message picture 68, song 8),
hook re-entry via anchor 90 must show no respawn (bit 23
clear) and flip count 1. --clear-bit23 is the labelled
control: bit 23 cleared before entry, no spawn, B at (6,5)
grants nothing, count 0. Flip Stones are also ordinary
trade goods (price rec 190, base 50; guide buy 27), so the
ground item is not the only source -- it is the free one.
Writes probe_flipstone[_clear23].gen/_log.json plus
entry/pickup/reentry/end shots.

--fezzik-ring (no case) live-proves the Ring of Perfection
ground-item pickup, the ev100 twin of --flip-stone: anchor
405 nibble 2 (dest 131, chunk 208, entry (4,1)), ev100 kind 3
(w0 $1A8A, code 650 cat 10 rings, offset (2,5), w1 $2195).
Unlike bit 23, bit 100 is NOT init SET -- it is set by case
6's op-11 ($1A508) -- so the plain run is the control (bit
100 clear, forged arrival only: no ev100 spawn, B at (2,5)
grants nothing) and --set-bit100 is the labelled conditional
run (bit 100 forged set before entry, as the scene leaves
it): mode-5 entity at (2,5), B facing it must grant code 650
via the same world_step_tile mode-5 arm ($02A68C), clear bit
100, repeat B grants nothing, hook re-entry via anchor 90
must show no respawn. Fezzik (template 342) also spawns at
(3,8) in both runs. Writes probe_fezzikring[_bit100]
.gen/_log.json plus entry/pickup/repeat/reentry/end shots.

--fezzik-walk (no case) is the normal-play method at anchor 405
(case 6 itself, at Fezzik's real location): forged arrival only
(transition(1, 131, -1), $FF0E92=$2195), then real pads -- B
control at entry, walk to Fezzik (template 342, twin identity
108 at (3,8)), C (TALK). Dialogue record 540 is topic 10 /
identity 108 (bytes 00 0A 00 6C ... 40 06), so selecting him
dispatches the greeting (text 636) and menu_select_screen
case 6 ($1A4E8) in the shipped path -- no menu option is
involved. Plain run is the lacks-a-gem control: op-15 finds
template 342 present, the leader holds neither gem (859/860
counts logged 0), so text 637 shows, the lock clears, the
script aborts before text 638 and bit 100 stays clear;
dismissing text 637 with A then resets the game in this rig
(idle/B/C leave the message up), so no repeat select or
ring-cell B after the lacks-a-gem branch is observed.
--grant-gems additionally grants codes
859+860 via shipped inv_apply_resource before entry (labelled
forged; obtaining the gems in normal play is not run here) for
the both-gems scene at anchor 405 itself: texts 636/638/639/
640/641 with Fezzik's portrait byte live, op-11 sets bit 100,
and op-0 (w4=1, as case 5) ends into battle with Fezzik's
group (loc 80); the runner stops there. Forged, labelled:
the anchor word, the transition call, and (gems run) the
two gem grants. Battle victory, the scene-to-pickup chain
(the pickup itself is --fezzik-ring), walking to anchor
405 overland and obtaining the gems are still not proved.
Writes probe_fezzikwalk[_gems].gen/_log.json plus
entry/greeting/scene/battle/end shots.

--fezzik-victory (no case) continues --fezzik-walk --grant-gems
through the battle and the scene-to-pickup chain in one run:
forged arrival + forged Sun/Moon gem grants (labelled, as
--fezzik-walk), real-pad walk/C-select/scene, then the loc-80
battle driven with A/B/C pads while the hook continuously
holds Fezzik-group type-4 chars (+$27 = template-342 slot) at
HP 1 and the leader twin at HP 500 (Darius pattern; labelled
forged stats -- one-shot forges lose to the battle HP reset).
--unforged is the control: same run with no HP hold, so an
un-forged victory (or death) is observed as shipped. Static
predictions: npc_attitude_adjust ($035656) finds no type-5
reward record for template 342 (reward $7530, no direct item
grant -- the Ring is not handed over), clears bit 99 via the
type-0 ev99 record (Fezzik does not respawn), and leaves bit
100 set; the ev100 ground Ring spawns only on entry to anchor
405, so whether the battle return itself spawns it (pickup in
the same continuous run) or a leave/re-enter is needed is
what the run settles. After the return to loc 131 the runner
logs rewards/XP/gold/bits 99+100/gems/char table, attempts
the (2,5) ring pickup and a repeat talk, then the hook
re-enters anchor 405 via anchor 90 (16000 post-victory
frames, labelled) for absence/pickup checks, and re-enters a
second time for the no-respawn check. Forged, labelled: the
anchor word, transition calls, gem grants, battle HP hold
(not --unforged) and re-entry triggers. Obtaining the gems
and walking to anchor 405 overland are still not proved.
Writes probe_fezzikvictory[_unforged].gen/_log.json plus
entry/greeting/scene/battle/victory/pickup/reentry/end shots.

--sun-gem / --moon-gem (no case) live-prove obtaining the
Sun/Moon gems case 6 needs (codes 859/860; see
docs/cutscene-fezzik.md section 9). --sun-gem: anchor 164
nibble 1 (dest 107, chunk 184, entry (1,4)); chest ev97
(type 2, code 110 = locked, needs key code 778, cell (5,5))
/ ev98 (type 4, code 859 S Gem, init SET). Plain run is the
locked control (arrival only forged, no key): B at the chest
must refuse and grant nothing. --grant-key additionally
grants code 778 via shipped inv_apply_resource before entry
(labelled forged; in normal play the Sun Priest, identity
366 at anchor 164 nibble 2, gives it via dialogue rec525
after Show of MedSup 858, rec524): B opens the chest and
grants 859, close/reopen is empty, hook re-entry via anchor
90 shows no second grant. The chest cell (5,5) is ringed by
terrain-33 lava/platform tiles 272/273 impassable on foot
from the floor ring in this rig (B from (5,8) facing it
grants nothing, with or without the key), so the leader
twin position (5,6) facing north is additionally forged
after entry/re-entry, labelled; walking onto the platform
in normal play is not run here. --moon-gem: anchor 158 nibble 3
(dest 110, chunk 187, entry (1,4)); ev101 (type 6 tile
pickup, code 860 M Gem, cell (5,5), init CLEAR). Plain run
is the bit-101-clear control: B at (5,5) grants nothing.
--set-bit101 forges bit 101 before entry (labelled; in
normal play dialogue rec534, Moon Priest identity 373
topic 25 = Quest gated on bit 183, sets it): B facing (5,5)
grants 860 and clears bit 101, repeat B and hook re-entry
via anchor 90 grant nothing. Real pads inside both.
Writes probe_sungem[_key]/probe_moongem[_bit101]
.gen/_log.json plus entry/pickup/reentry/end shots.

--sun-priest / --moon-priest (no case) live-prove the priest
dialogue chains the gem runs forged (see
docs/cutscene-fezzik.md section 9). --sun-priest: anchor 164
nibble 2 (dest 108, chunk 185), Sun Priest template 366 at
(5,9), spawn time-gated $FF0E16>=558 (forged to 600, labelled;
arrival forged as usual, real pads inside). TALK -> Quest
(menu index 3, topic 25, rec521-523) then TALK -> Show
(index 7, topic 9, rec524): plain run has no MedSup 858 and
must grant no Sun Key 778; --grant-medsup grants 858 via
shipped inv_apply_resource before entry (labelled forged),
Show then takes it and rec525 gives key 778, and a repeat
Show grants no second key. --moon-priest: anchor 158 nibble
2 (dest 109, chunk 186), Moon Priest template 373 at (5,9),
spawn time-gated $FF0E16<=557 (forged to 0, labelled).
TALK -> Quest twice: plain run runs rec531-533 (note 1112
given) and bit 101 stays clear; --set-bit183 forges bit 183
before entry (labelled; in normal play the Sparta arena
chain sets it), Quest then runs rec534 and sets bit 101.
Writes probe_sunpriest[_medsup]/probe_moonpriest[_bit183]
.gen/_log.json plus entry/greeting/quest/show/end shots.

--medsup (no case) live-proves obtaining MedSup 858, the
Sun Priest Show prerequisite the priest batch forged (see
docs/cutscene-fezzik.md section 9). Static pin: dialogue
rec529 (topic 50 chain from rec528 topic-10 greeting,
identity/template 131, the Necromancer at anchor 114
nibble 2 (5,6), key (156,183) = 15'6"/18'3", dest 76,
chunk 153) gives code 858 (wA $635A) and sets bit 182
(w8 $C115); rec528 is gated b4=21/b5=$FC on bit 182
clear, so the grant is once-only. The lab guard template
130 at (3,3) gates entry on the pass code 1111: rec526
(no pass, text 622, wA $3001) vs rec527 (pass held,
text 623); in normal play the pass is the ev102 kind-6
tile pickup at anchor 298 nibble 3 (14,9), init SET.
Plain run is the no-pass control: the guard auto-greets
on entry (text 622), battle follows, no MedSup.
--grant-pass grants code 1111
via shipped inv_apply_resource before entry (labelled
forged; obtaining the pass at anchor 298 is not run
here): guard text 623, then TALK the Necromancer --
greeting texts 624/625 grant 858 and set bit 182 -- and
a repeat TALK grants no second MedSup. Arrival forged
as usual, real pads inside. Writes probe_medsup[_pass]
.gen/_log.json plus entry/guard/necro/repeat/end shots.

--pass-pickup (no case) live-proves obtaining the pass
code 1111 itself, the prerequisite the MedSup batch forged
(see docs/cutscene-fezzik.md section 9). Static pin: ev102
(b457312a0e09, kind 6 tile pickup, code 1111, init SET,
key anchor 298 nibble 3, cell (14,9), beside template 268
at (15,10) whose text 613 mentions the pass; anchor 298
key (254,54), dest 162, chunk 239 32x32). Plain run is
the success run (arrival only forged, as --flip-stone):
entry B control, B facing (14,9) grants 1111 and clears
bit 102, repeat B grants nothing, hook re-entry via
anchor 90 grants nothing (once-only). --clear-bit102
clears bit 102 before entry (labelled forged control, as
--clear-bit23): B at (14,9) grants nothing. --chain-guard
(with plain --pass-pickup) additionally hook-transitions
after the re-entry check to anchor 114 nibble 2 (dest 76,
labelled forged arrival as --medsup) carrying the
genuinely obtained pass: guard rec527 text 623, then TALK
the Necromancer (rec528/529, MedSup 858, bit 182) and a
repeat TALK, retiring the --grant-pass forge. Real pads
inside. Writes probe_passpickup[_clear102][_chain]
.gen/_log.json plus entry/pickup/reentry[/guard/necro]/
end shots.

--sparta (no case) live-proves the Sparta arena chain that
sets bit 183, the prerequisite the Moon Priest batch forged
(see docs/cutscene-fezzik.md section 9). Static pin: anchor
322 nibble 3 (key (115,215), dest 166, chunk 243 32x32,
entry (30,15)); King template 307 at (23,16) -- rec535
topic 22 text 631, rec536 topic 9 Show gated on holding
note 1112 (text 632), rec537 topic 10 greeting gated
b4=92/b5=$FA on bit 92 clear (text 633, w10 $C116 SET
operand 278 -> bit 183); arena guard template 312 at
(18,16) -- rec538 (no note, text 634) vs rec539 (note
held, text 635, w10 $C05A SET bit 90, the ev90 kind-1
door tile at (17,15)); arena beasts templates 313 (15,14,
spawn 87, gated ev91 init SET) and 314 (12,13, spawn 92,
gated ev92 init SET), plus ungated 315/316. Plain run is
the no-note control: Show/guard refuse, bit 90/183 stay
clear. --grant-note grants code 1112 via shipped
inv_apply_resource before entry (labelled forged; in
normal play the Moon Priest rec533 gives it, live-proven
--moon-priest): Show the King, guard sets bit 90, arena
battles (continuous labelled HP hold as --fezzik-victory;
--unforged drops the hold), King greeting rec537 sets
bit 183, hook re-entry (313/314 absent), then a hook
transition to the Moon Priest anchor 158 nibble 2
(arrival + spawn time gate forged, labelled) carrying
the genuine bit 183: Quest rec534 sets bit 101, retiring
the --set-bit183 forge. Real pads inside. Writes
probe_sparta[_unforged][_note].gen/_log.json plus
entry/king/guard/battle/victory/reentry/moon/end shots.

--woman28 (no case) closes the spawn-table-28 "Woman"
identity remainder (docs/cutscene-final-animation.md O6).
Static sweep (woman28_static_sweep below; rerunnable alone
as --woman28-sweep, and embedded in the live log): spawn
record 28 ($CECF0+6*28 = 00 02 4c 1c 09 02, name idx 2
"Woman", portrait $4C, byte+3 = 28 = crafts merchant
category) is referenced by exactly one of the 462
placement templates, template 443 (spawnlist [28], key
$300B = anchor-key 11 nibble 3, placed (5,9), w12 36,
w14 $0201 time-always, no kind-0 event gate, so only the
seen-ring can suppress her). Anchor 11 itself is a
(999,999) placeholder; template 443 reaches real
locations only via branch 2 (byte at $D1CFC+10*A == 11):
anchors 76, 80, 186, 210, 224, 240, 291, 305, 387, all
dest 53 / msg 27 with real overworld keys. The world_tick
pools (key low10 2/4, templates 30-35 / 36-73) and the
161 location events (kind-3 mode-5 spawns carry item
codes, not spawn records) contain no spawn 28. Nexus is
a different record entirely: spawn 76 (name idx 101
"NEXUS", portrait $28), placed by template 194 at anchor
195 (5,9) -- so she is a generic crafts-shop Woman, not
Nexus and not a room-170 occupant. Live: forged arrival at anchor 76 nibble 3
(dest 53, chunk 130, entry (8,5)) labelled as usual, then
real pads -- observe template 443 at (5,9) with twin
portrait/category word $4C1C, TALK greeting, and the Buy
submenu. --woman28-control is the sibling-shop control:
anchor 292 (dest 53, msg 27, branch-2 byte 15) spawns
template 440 (spawn 27, portrait $38, category 28) at
(8,7) and no template 443. Writes
probe_woman28[control].gen/_log.json plus
entry/greeting/buy/end shots.

--sun-platform (no case) closes the Sun temple lava-platform
walk remainder (docs/cutscene-fezzik.md section 9): how is
the ev97/98 chest platform at anchor 164 nibble 1 (dest 107,
chunk 184, chest cell (5,5)) reached in normal play, given
--sun-gem forged the leader twin position (5,6)? Static
sweep (sunplatform_static_sweep below; rerunnable alone as
--sun-platform-sweep, and embedded in the live log): all
455 anchors (only 164 dest 107 and 158 dest 110 enter the
dest 105-110 stack), song entries, chunks 182-187 grids
and stair tiles 282/283, all 161 location events keyed to
anchors 164/158, placement templates at anchor 164, the
$5EDC4 terrain classes and $1D73E handler addresses for
classes 31-34, and the USE-dispatch movement arms
(statues/bridge/FlipSt/GateSt all gated on
ram_location_mode == 1, overworld only). Live: forged
arrival at anchor 164 nibble 1 labelled as usual, Sun Key
778 granted via shipped inv_apply_resource before entry
with --grant-key (labelled; the genuine priest chain is
--sun-priest), NO position forge, real pads only: walk
the floor ring to all four platform sides, hold into the
platform and B facing the chest from each side, then
B-activate the stair tile 283 at (9,9) down to dest 106
and the tile 282 at (9,9) there back up to dest 107.
Writes probe_sunplatform[_key].gen/_log.json plus
entry/south/east/west/north/stair_down/stair_up/end shots.

--overland195 (no case) closes the on-foot half of the
overland-arrival remainder (docs/cutscene-yoppa-ring-of-will.md
section 9) and live-pins shipped anchor entry. Static sweep
(overland_static_sweep below; rerunnable alone as
--overland-sweep, embedded in the live log): overworld chunks
0-76 (352x224), terrain props $5EDC4 + bit-12 remap $1A5C0,
class handlers $1D73E, anchors $D1D00. Correction pinned
there: the party on foot is movement mode 0, not mode 1;
tools/passability.py's long-standing model is the mode-1
(Dino) rules. Mode 0 passes classes 5,6,7,8,9,17,18,19 and
>=35, class 10 E/W only, 11 N/S only, and the quadrant
classes 25-28 only toward their open quadrant (25: W/N,
26: W/S, 27: E/S, 28: E/N); slope |dH| allowance <4
(<5 classes 10/11, <10 class 17). Directed BFS from the
live start cell (111,125) and spawn (109,130) reaches only
359 cells on foot; no approach cell of remainder anchors
195/249/308/391/392/401/405 is in that component, while
mode 1 (Dino) reaches 9,068 cells and anchor 195's east
approach (53,84) in 99 steps from (111,125) -- but none of
the other remainder approaches. The sole mode-1 exit west
is choke cell (97,121) class 27, whose west step mode 0
refuses. Live, plain original ROM, no hook and no forge of
any kind (three fresh emulator subprocesses, real pads
only, closed-loop mode-0 BFS walks from (111,125) after
the Buc route prefix): choke run walks to (98,121) and
holds West 3,000 frames -- position never leaves (98,121)
before a roaming beast kills solo Buc; academy run walks
to (117,113), faces West + B, enters anchor 30 / dest 156
with locword $301E, saved approach cell (117,113) and msg
29; shop run walks to (124,112), faces West + B, enters
anchor 33 / dest 53 with locword $3021, saved (124,112),
msg 27, then TALKs template 445's twin at (5,9) and picks
Buy: "I'm sorry, I don't have anything to sell." with shop
category $FF02A8 = $7530 sentinel -- the Mind Vehicle
Depot merchant (template 445, w14 $FE00 so twin +0x25 = 0)
cannot sell a Dino/Boat as shipped, so vessel travel must
be obtained elsewhere. Entry therefore matches the forged
probes' nibble-3 convention ($3000|anchor) exactly.
Writes probe_overland195_log.json plus choke/academy/shop
shots; no probe ROM (the original ROM is run as-is).

--vessel (no case) closes the vessel-mode half of the
overland-arrival remainder as far as shipped play allows
(docs/cutscene-yoppa-ring-of-will.md section 9). Static
sweep (vessel_static_sweep; --vessel-sweep): all-mode
components from (111,125) foot 359 / Dino 9,068 / Boat 1
/ Ship 1 / Dragon 78,848; shop Buy list is the template
w14 offset/count window, so crafts 440 Ship+Boat, 442
Boat, 443 Dino sell at branch-2 anchors (none foot-
reachable), 441/445 count 0 cannot sell, 444 Dragon has
no anchor; the only stone (DragSt/BoatSt/BrigSt) sellers
are roaming-pool template 31 (anchor 2, w14 $1603) and
template 396 at anchor 348 (not foot/Dino-reachable);
Mind store windows 17/446 exclude stones. Template 31
prices at m20=32, attitude 52: DragSt 986, BoatSt 631,
BrigSt 336. Statue USE is gated on event bit 0 clear
($02E4B4, bne $02E4D2); bit 0 starts set, the Academy
intro does not clear it, and the clearer is the
Thalmus-death script record $1A1D8. Dragon approaches
to remainder anchors 195/249/308/391/392/401 are
statically reachable with dismountable entry approaches;
anchor 405 key class 19 can never satisfy B+direction
entry (class 16 or dir+12 at $0267CA). Live plain ROM:
chase template 31 to adjacency, B-enter its
terrain chunk, TALK the merchant twin, buy DragSt
1000->14 gold, CAMP out, Academy intro, USE DragSt
refused ("You can't use that now."), statue kept.
Live gateforge (labelled: only the $02E4D2 bne NOPed,
checksums refixed; DragSt still bought in-run): USE
summons Dragon type-2 at (117,112), board (mode 4),
fly to (53,84), dismount, B-enter anchor 195 loc 159
locword $30C3. Writes probe_vessel_log.json plus
buy/goods/use/board/approach/dismount/entry shots.

--bit0-story (no case) closes the un-forged story
progression through the Thalmus-death bit-0 clear
(docs/cutscene-yoppa-ring-of-will.md section 9).
Static sweep (bit0_static_sweep; --bit0-sweep): no
menu option yields case 0/1 -- both are topic-10
greeting chains. Rec103 (b5 FC, bit161 clear) SETs
bit161 and chains rec104 case 1 (STUN lesson);
Ak Thul rec604-606 SETs bits161/162 and grants
paper 1094; rec106 (b5 FD, bit162 set) CLEARs 162,
chains 107 SET bit163 -> 108-110 (key/chest/Map,
hermit Algoro, Eye); $D601E ev8 is the kind-5
battle reward So Eye 848 for template 20 (ev7
spawn gate, ev9 Sorc Key 768 at Academy (4,3),
ev11/12 chest/Map 838 at (7,3)); rec111 (b5 FE,
holding Eye 848) chains 112 (CLUE code 65) ->
113 case 0 (SET bit164). Anchors 30/43/46 are all
in the 359-cell foot component. Live plain ROM,
real pads, no forge, one continuous run: buy
DragSt 986, USE control refused (bit 0 set), case
1, Ak Thul, assignment + key + Map, Algoro TALK
-> Fight victory (Eye), case 0 (bits 0-5 clear,
6 set, dispersal to overworld (164,122)), USE
DragSt un-forged: Dragon summon + board mode 4.
Writes probe_bit0story_log.json plus shots.

--dragon249 (no case) extends the --bit0-story run to a
live un-forged Dragon arrival at a remainder anchor
(docs/cutscene-yoppa-ring-of-will.md section 9). Static
sweep (dragon_arrival_static_sweep; --dragon-sweep):
Dragon BFS from the dispersal cell (164,122) to the
249/308/391/392/401 approaches is
114/138/197/213/226 steps at 38/38 food/water per
step. Funding is gem arbitrage,
not Bribe on template 31: $2EA92's muls.w+ext.l at
$02EB68 truncates (att-50)*v to int16, so attitude 100
would make DragSt cost 1110, not 643. Instead Bribe
the Mind shopkeeper at anchor 44 (template 17, m20=2,
halving slot 2; 10 gold, attitude -> 100), buy 8 Gems
at 64, sell them to roaming template 31 (m20=32,
doubling slot 2) at 395 each, buy DragSt at 986
(attitude 52), and stock food/water at anchor 44.
Live plain ROM, real pads, no forge: bit-0 story
through Algoro, gem arbitrage, DragSt + USE-refused
control, supplies, case 0, USE un-forged, fly to the
anchor approach, dismount, B-enter. --dragon-target
selects 249 (default) / 308 / 391 / 392 / 401 / 405.
Anchor 405 (2026-12-26) is a stand-on entry, not a
facing entry: its key (329,184) is class 19, so
B facing it fails the class-16/dir+12 test at
$0267CA, but sys_struct52_flag_test then recurses
with dir 4 ($026906), world_get_step_delta(4) is
(0,0) ($01E076), and the dir-4 arm at $0267F4
bypasses the class test when world_location_lookup
finds an anchor at the leader's own cell. The 405
run therefore B-faces the key from (329,185) as a
negative control (no entry), steps onto the key,
and B-enters standing on it (loc 131, locword
$3195, saved (329,184)); --anchor405-sweep pins
the handler bytes and classifies all 455 anchors
(398 facing-class, 23 stand-on-only incl. 405,
4 impassable-key, 30 placeholder (999,999)).
Flight controller (2026-12-26): the Dragon moves
exactly 2 cells per world tick (no glide on
release), so only same-parity cells as the boarding
cell are reachable mounted; the earlier greedy
controller oscillated at opposite-parity turns
(391: 330<->332 around x=331) and burned all
supplies. The controller now flies cardinal legs
to a parity-matched dismountable cell near the
approach (_dragon_dismount_cell), C-dismounts, and
walks the last cells on foot (stride 1).
Writes probe_dragon<target>_log.json plus shots.
Target 57 is the Knight guild (Hack greeting +
Show-without-symbol control, 2026-12-27);
--knight-symbol extends that same plain run through
the guard Show-without-key control, foot to anchor
50 (stand-on entry), Fight template 91 (Scourge)
for the ev15 Kngt Key 769, re-entry control, Show
key to the guard (rec175, bit 16, treasury door
ev16), locked chest ev17/ev18 Kn Sym 833,
close/reopen control, and Show 833 to Hack
(rec171-174) so Slash joins party slot 1, with
repeat/re-entry controls. --knight-sweep pins the
static chain (knight_static_sweep). Writes
probe_knight_log.json plus shots.
--spell-buy extends that run after Slash joins:
foot to the Knight spell merchant at anchor 51
(template 79, window offset1/count2 = Cleave/
Knives), Buy both plus a repeat-buy control; the
Archer merchant at anchor 54 (template 82) as the
no-Feather refusal control (discipline gate
$01FD86: party array[cat-1] must be nonzero); and
the Sorc merchant at anchor 53 (template 81,
offset3/count2 = Inform/Jolt). Gold, messages and
each party char's +0x2E known-spell bitmap are
recorded per buy. --spell-sweep pins the static
chain (spell_static_sweep). Writes
probe_spellbuy_log.json plus shots.
--spell-assign extends that run after the buys:
START -> Spells ("Choose party member below",
present members only) -> PICK (known spells only)
selections for Buc and Slash out of combat are
exact no-ops (+0x25, $FFBB6C/$FFBB70, gold and
bitmaps unchanged; absent Feather is not offered),
then a roaming battle auto-opens PICK for Buc:
Inform writes Buc +0x25=3 without casting
(spell_menu_cast w0-bit15 arm, can_cast fails),
Jolt is refused with +0x25 staying 3, Clue casts
(bb70=1, combat bit 10, Power 2000->1820, +0x25
reset 0), re-Inform restores +0x25=3 and C/START
cannot close combat PICK, Stun (bb70=0) wins the
battle (gold 1854->1900). Post-battle world PICK
lists reopen with bitmaps intact.
--spell-assign-sweep pins the static chain
(spell_assign_static_sweep). Writes
probe_spellassign_log.json plus shots.
--feather-join extends the Knight-symbol run
(Slash joined, no spell buys) west: Knight
merchant anchor 51 buys Slash Cleave/Knives,
Dragon re-board + flight to the Flower merchant
anchor 145 (template 151, Flower 904 alone),
flight to the Mines of Misery anchor 100, staged
descent (bandits do not respawn; exit + heal
between floors) and Quill Show-without-834
control, Lenny anchor 90 Show-without-Flip
control, Flip Stone ev23 ground item anchor 99,
Lenny Show 900 -> map 1089, Arrow anchor 85:
Flower gatekeeper (template 105 booth column,
Show 904 SETs bit 20, door ev20) then Arrow
Show map -> Ar Sym 834, back down the Mines:
Quill Show 834, Feather joins party slot 2
(+100 XP, bits 19/21 clear), repeat-Show
controls at each step. --feather-sweep pins the
static chain (feather_static_sweep). Writes
probe_feather_log.json plus shots.

--topic38 (no case) pins topic 38's caller origin
(docs/cutscene-yoppa-ring-of-will.md section 9).
Plain verdict: topic 38 is the Job follow-up.
TALK -> Job (menu 23 index 0, C 50) dispatches
topic 22 at $020508; npc_attitude_positive stores
topic+16 = 38 in $FF02A4 for topics 14-29
($02995E-$029976); the tick's bark arm
($022240, bit 1 clear) then dispatches
npc_attitude_positive(-char, $FF02A4) at $0222B0
(mode 5, seen-bitmap $FFB00A), so Algoro's rec98
(topic 38, identity 97, b5 $FD = bit 163 set,
text 194 "Time to die, Sorcerer!", w8 $D102
CLEAR bit 163, w10 $3001 battle-end) fires in
shipped play after asking his Job -- Fight
(C 16 + FIGHT submenu) is the other shipped
trigger, not the only one. Topics 39/40/41 are
the Class/City/Quest follow-ups the same way.
Static sweep (topic38_static_sweep;
--topic38-sweep): all 36 npc_attitude_positive
call sites and their topic literals, all 13
text_event_resolve call sites (only
npc_attitude_positive passes scorer topics; the
rest are topic 11 direct / 59 / mode 1/2/4),
both shop_record_score callers (resolve +
topic-51 fallback recursion), the 26-menu verb
table ending $CD430, raw absolute-long
occurrences of $FF02A4 (4) / $FF02A5 (3), and a
scorer bound proving rec98 wins topic 38 for
identity 97 while bit 163 is set (score >=
$1C000; every other topic-38 record <= $1A000
+ $400 RNG jitter, rec96 $14000). Live plain
ROM, real pads, no forge: the --bit0-story run
with TALK -> Job at Algoro instead of Fight;
rec98 fires, battle follows, Eye + case 0 chain
unchanged. Writes probe_topic38_log.json.
"""

import argparse, json, os, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CASES = {0: (0x19F90, 0x1A228), 1: (0x1A228, 0x1A398), 3: (0x1A3B0, 0x1A3B8),
         4: (0x1A3B8, 0x1A4C0), 5: (0x1A4C0, 0x1A4E8), 6: (0x1A4E8, 0x1A520)}


def build_probe_rom(case, rom_path, out_dir, set_event_bit=None, suffix="",
                    script=None, freeze=None):
    dflt_script, dflt_freeze = CASES[case]
    script = dflt_script if script is None else script
    freeze = dflt_freeze if freeze is None else freeze
    set_bit = ""
    if set_event_bit is not None:  # bit n = byte n>>3 of $FFC326, mask 1<<(n&7)
        set_bit = ("        ori.b   #$%02X,$%06X\n"
                   % (1 << (set_event_bit & 7), 0xFFC326 + (set_event_bit >> 3)))
    asm = f"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.s   .freeze
        cmpi.w  #156,$FF0E98
        bne.s   .out
        tst.w   $FF0110
        bne.s   .out
        move.b  #1,$FFD800
        move.l  #${script:06X},$FFC384
        move.w  #$FFFF,$FF0110
        move.w  #2,$FF010A
        clr.w   $FFA7FA
{set_bit}        bra.s   .out
.freeze:
        cmpi.l  #${freeze:06X},$FFC384
        blo.s   .out
        clr.w   $FF0110
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""
    src = out_dir / f"probe_case{case}{suffix}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"probe_case{case}{suffix}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"probe_case{case}{suffix}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"probe_case{case}{suffix}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out


def run_probe(case, probe_rom, out_dir, max_frames=24000, suffix="", freeze=None):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    freeze = CASES[case][1] if freeze is None else freeze
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        # &P paragraph breaks are single NULs; double NUL ends the text.
        # Residue of the previous, longer text may follow the terminator.
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def snapshot(r):
        # Party XP (char struct 52 B at $FF02B4, +2 id, +$1A XP, +$1C HP),
        # event bitmap $FFC326 (26 B) and items bitmap $FFC340 (5 B).
        party = []
        for i in range(6):
            idx = w(r, 0xFF0E82 + 2 * i)
            base = 0xFF02B4 + 52 * idx
            party.append({"slot": i, "char": idx, "id": w(r, base + 2),
                          "xp": w(r, base + 0x1A), "hp": w(r, base + 0x1C)})
        return {"party": party,
                "event_bitmap": bytes(r[0xC326:0xC326 + 26]).hex(),
                "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex(),
                "loc": w(r, 0xFF0E98)}

    log, last, armed_at, frozen_at = [], None, None, None
    pre_arm, prev_r, stalled_at, lock_clear_since = None, None, None, None
    for f in range(max_frames):
        r = md.ram()
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        if armed_at is None and r[0xD800]:
            armed_at = f
            pre_arm = snapshot(prev_r if prev_r is not None else r)
        if armed_at is None:
            pad = pads[f] if f < len(pads) else ""
        else:  # rotate A/B/C dismiss presses, 20 frames on / 20 off
            pad = "ABC"[((f - armed_at) // 40) % 3] if (f - armed_at) % 40 < 20 else ""
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (ptr, w(r, 0xFF0110), w(r, 0xFF010A), s(r, 0xFFBB86), idx,
                 w(r, slot), w(r, slot + 6), w(r, slot + 8), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(),
                 bytes(r[0xC340:0xC340 + 5]).hex())
        if state != last:
            log.append({"frame": f, "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[1], "FF010A": "%04X" % state[2],
                        "buf": state[3], "ring_idx": idx,
                        "slot_arg0": "%04X" % state[5], "slot_arg1": "%04X" % state[6],
                        "slot_arg2": "%04X" % state[7], "slot_text": state[8],
                        "loc": w(r, 0xFF0E98), "mode": "%04X" % w(r, 0xFF00AE),
                        "event_bitmap": state[9], "items_bitmap": state[10]})
            last = state
        if (armed_at is not None and ptr >= freeze and w(r, 0xFF0110) == 0
                and frozen_at is None and f > armed_at + 10):
            frozen_at = f
            for _ in range(120):
                md.step("")
            break
        # Op-15's fallback clears $FF0110 mid-script; the engine is then
        # gated off and the pointer never advances again. Give dismiss
        # presses 2400 frames to prove otherwise, then record the stall.
        if armed_at is not None and ptr < freeze and w(r, 0xFF0110) == 0:
            if lock_clear_since is None:
                lock_clear_since = f
            elif f - lock_clear_since >= 2400:
                stalled_at = f
                break
        else:
            lock_clear_since = None
        prev_r = r
        md.step(pad)
    r = md.ram()
    final = {"frames": md.n, "armed_at": armed_at, "frozen_at": frozen_at,
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110), "loc": w(r, 0xFF0E98),
             "mode": "%04X" % w(r, 0xFF00AE), "buf": s(r, 0xFFBB86),
             "stalled_at": stalled_at, "lock_clear_since": lock_clear_since}
    (out_dir / f"probe_case{case}{suffix}_log.json").write_text(
        json.dumps({"final": final, "pre_arm": pre_arm,
                    "post": snapshot(r), "log": log}, indent=1))
    print(f"case {case}", final)
    seen = []
    for e in log:
        if e["buf"] and (not seen or seen[-1] != e["buf"]):
            seen.append(e["buf"])
            print(e["frame"], e["ptr"], "arg0", e["slot_arg0"], "buf=", repr(e["buf"]))
    return final


FIVER_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        move.w  #$30F9,$FF0E92
        move.w  #69,$FF0E98
        jsr     $03090A
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        beq.w   .next
        cmpi.w  #218,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
.found: move.w  d1,$FFD802
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .wait1
        cmpi.b  #2,$FFD800
        beq.w   .arm24
        cmpi.b  #3,$FFD800
        beq.w   .wait2
        cmpi.b  #4,$FFD800
        beq.w   .reenter
        bra.w   .out
.reenter:
        addq.w  #1,$FFD818
        cmpi.w  #240,$FFD818
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$30F9,$FF0E92
        move.w  #69,$FF0E98
        jsr     $03090A
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan: move.w  (a0),d0
        andi.w  #$F,d0
        beq.w   .rnext
        cmpi.w  #218,2(a0)
        beq.w   .rfound
.rnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan
        move.w  #$FFFF,d1
.rfound: move.w d1,$FFD814
        lea     $FFC326,a0
        lea     $FFD8A0,a1
        moveq   #25,d0
.p4:    move.b  (a0)+,(a1)+
        dbra    d0,.p4
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #5,$FFD800
        bra.w   .out
.wait1:
        addq.w  #1,$FFD804
        cmpi.w  #120,$FFD804
        blt.w   .out
        move.b  #2,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        move.w  $FFD802,-(a7)
        jsr     $02A454
        addq.w  #2,a7
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .arm24
.arm24:
        cmpi.w  #322,$FF02A6
        beq.w   .to3
        move.b  #24,$FF02A5
        lea     $FF02A2,a0
        andi.w  #$FFFB,(a0)
        ori.w   #$2,(a0)
        bra.w   .out
.to3:
        move.b  #3,$FFD800
        move.w  $FF02A2,$FFD808
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        bra.w   .out
.wait2:
        btst    #6,$FFC33B
        bne.w   .to4
        addq.w  #1,$FFD80A
        cmpi.w  #7200,$FFD80A
        bgt.w   .to4
        cmpi.w  #1200,$FFD80A
        blt.w   .out
        move.w  #1,$FFD812
        move.b  #47,$FF02A5
        lea     $FF02A2,a0
        ori.w   #$2,(a0)
        bra.w   .out
.to4:
        move.b  #4,$FFD800
        move.w  $FF02A6,$FFD80E
        move.w  $FF02A2,$FFD810
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

# --fiver-city variant: same forged anchor-249 entry + merchant setup,
# but instead of forging $FF02A5=24 it forges the TALK menu state
# (menu 23 at $CD310, selection index 2 = "City", leader talk target =
# Fiver) and calls the shipped verb_exec ($01F296) once. If "City"
# yields topic 24, event 322 fires (text 418, $FF02A6=322) and the
# deal-menu yes chain runs as in --fiver-leave. After bit 174 sets it
# re-enters anchor 249 (world_enter_location again, ev53 now clear)
# and rescans for template 218: $FFD814 = slot or $FFFF if absent.
FIVER_CITY_ASM = FIVER_ASM.replace(
    "        bra.w   .arm24\n.arm24:\n        cmpi.w  #322,$FF02A6\n        beq.w   .to3\n        move.b  #24,$FF02A5\n        lea     $FF02A2,a0\n        andi.w  #$FFFB,(a0)\n        ori.w   #$2,(a0)\n        bra.w   .out\n",
    "        bra.w   .armcity\n.armcity:\n        move.l  #$000CD310,$FFBB82\n        move.b  #23,$FFA7F8\n        move.b  #2,$FFBB72\n        move.b  #1,$FFBB80\n        clr.b   $FFBB6C\n        clr.b   $FFBB6D\n        clr.b   $FFBB6E\n        clr.b   $FFBB6F\n        move.w  $FF02B2,d0\n        mulu.w  #52,d0\n        lea     $FF02B4,a0\n        adda.l  d0,a0\n        move.w  $FF02B2,$14(a0)\n        move.b  $FFD803,$26(a0)\n        move.b  #6,$FFD800\n        jsr     $01F296\n        move.b  $FFBB6C,$FFD81A\n        move.w  $FF02A6,$FFD81C\n        bra.w   .out\n")
FIVER_CITY_ASM = FIVER_CITY_ASM.replace(
    "        cmpi.b  #3,$FFD800\n        beq.w   .wait2\n        bra.w   .out\n",
    "        cmpi.b  #3,$FFD800\n        beq.w   .wait2\n        cmpi.b  #6,$FFD800\n        beq.w   .wait322\n        bra.w   .out\n.wait322:\n        cmpi.w  #322,$FF02A6\n        beq.w   .to3\n        addq.w  #1,$FFD816\n        cmpi.w  #7200,$FFD816\n        bgt.w   .to4\n        bra.w   .out\nbra.w   .out\n")
FIVER_CITY_ASM = FIVER_CITY_ASM.replace("beq.w   .arm24", "beq.w   .armcity")
assert ".armcity" in FIVER_CITY_ASM and ".reenter" in FIVER_CITY_ASM
assert "#24,$FF02A5" not in FIVER_CITY_ASM


def build_fiver_probe_rom(rom_path, out_dir, city=False):
    stem = "probe_fivercity" if city else "probe_fiver324"
    src = out_dir / f"{stem}.s"
    src.write_text(FIVER_CITY_ASM if city else FIVER_ASM)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out


def run_fiver_probe(probe_rom, out_dir, max_frames=24000, city=False):
    stem = "probe_fivercity" if city else "probe_fiver324"
    done_phase = 5
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    log, last, done_at = [], None, None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, s(r, 0xFFBB86), idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF02A6),
                 w(r, 0xFF02A2), w(r, 0xFF0E98), w(r, 0xFF0E92))
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[8],
                        "locword": "%04X" % state[9], "FF02A6": state[6],
                        "FF02A2": "%04X" % state[7], "ev53": bit(r, 53),
                        "bit174": bit(r, 174), "ring_idx": idx,
                        "slot_arg0": "%04X" % state[3], "buf": state[1],
                        "event_bitmap": state[5]})
            last = state
        if phase == done_phase and done_at is None:
            done_at = f
        # City mode: verb_exec runs in the VBlank hook; it fires event
        # 322 (observed below) but the game does not resume cleanly
        # from interrupt context, so stop once 322 + its text are seen.
        if city and done_at is None and w(r, 0xFF02A6) == 322 \
                and "Do we have a deal?" in state[1]:
            done_at = f
        if done_at is not None and f > done_at + 300:
            break
        if phase == 0:
            pad = pads[f] if f < len(pads) else ""
        else:  # dismiss messages; in phase 3 this answers the menu.
            # Without presses the game resets ~3 frames after the
            # topic-24 arm and event 322 never fires (observed
            # 2026-12-15); with them the menu answer is the game's.
            pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
        md.step(pad)
    r = md.ram()
    bitmaps = {}
    for name, off in [("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("after_event322", 0xD860), ("final", 0xD880),
                      ("after_reentry", 0xD8A0)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "ev53": (bm[6] >> 5) & 1, "bit174": (bm[21] >> 6) & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "fiver_slot": w(r, 0xFFD802),
             "FF02A2_after_event322": "%04X" % w(r, 0xFFD808),
             "yes_fallback_armed": w(r, 0xFFD812),
             "FF02A6_final": w(r, 0xFFD80E),
             "FF02A2_final": "%04X" % w(r, 0xFFD810),
             "bb6c_after_verb_exec": int(r[0xD81A]),
             "FF02A6_after_verb_exec": w(r, 0xFFD81C),
             "fiver_slot_after_reentry": w(r, 0xFFD814)}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "log": log}, indent=1))
    print("fiver324", final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 2:
            print(e["frame"], "phase", e["phase"], "02A6", e["FF02A6"],
                  "ev53", e["ev53"], "bit174", e["bit174"],
                  "arg0", e["slot_arg0"], "buf=", repr(e["buf"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final


# --tutu-greeting / --tutu-select: forged entry to anchor 391 nibble 6
# (dest 122; $FF0E92=$6187), template 389 spawns via ev79. Greeting
# mode: shop_merchant_setup + forged $FF02A5=10/bit1 (combat_select_
# unit's own writes), main-loop tick dispatches topic 10. Select mode:
# shipped combat_select_unit(selector=leader twin, target=Tutu twin)
# called once in hook context, no menu byte forged. @SETBIT@ is the
# conditional bit-174 set (after entry, before selection) or empty;
# @SELECT@/@ARM@ pick the trigger. Scratch: $FFD802 tutu389 slot,
# $FFD806 tutu390 slot, $FFD80C leader, $FFD80E tutu twin, $FFD810
# selector, $FFD812 timeout flag, $FFD814 tutu slot at end,
# $FFD81A twin portrait byte, $FFD81C selector +$27, $FFD81E twin
# +$27, $FFD8C0 tutu x/y/+$20/+$22 words; bitmaps $FFD820 pre-entry,
# $FFD840 post-entry, $FFD860 at script start, $FFD880 at script end.
TUTU_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        move.w  #$6187,$FF0E92
        move.w  #122,$FF0E98
        move.l  #$00FFB09C,$FFA7FC
        jsr     $03090A
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next
        cmpi.w  #389,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found: move.w  d1,$FFD802
        move.w  $14(a0),$FFD80E
        move.w  $C(a0),$FFD8C0
        move.w  $E(a0),$FFD8C2
        move.w  $20(a0),$FFD8C4
        move.w  $22(a0),$FFD8C6
        lea     $FF02B4,a0
        moveq   #0,d1
.scan2: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next2
        cmpi.w  #390,2(a0)
        beq.w   .found2
.next2: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan2
        move.w  #$FFFF,d1
.found2: move.w d1,$FFD806
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        move.w  $FFD810,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81C
        move.w  $FFD80E,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $16(a0),d0
        move.w  d0,$FFD81A
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81E
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .wait1
        cmpi.b  #2,$FFD800
        beq.w   .arm
        cmpi.b  #3,$FFD800
        beq.w   .waitend
        cmpi.b  #4,$FFD800
        beq.w   .waitdone
        bra.w   .out
.wait1:
        addq.w  #1,$FFD804
        cmpi.w  #120,$FFD804
        blt.w   .out
        cmpi.w  #$FFFF,$FFD802
        beq.w   .notutu
        move.b  #2,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
@SETBIT@@SELECT@        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .arm
.notutu:
        move.w  #2,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.arm:
        cmpi.l  #$01A3B8,$FFC384
        bhs.w   .started
        addq.w  #1,$FFD80A
        cmpi.w  #7200,$FFD80A
        bgt.w   .timeout
        cmpi.w  #1,$FFD80A
        bne.w   .out
@ARM@        bra.w   .out
.timeout:
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.started:
        move.b  #3,$FFD800
        move.w  $FF02A2,$FFD808
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        bra.w   .out
.waitend:
        cmpi.l  #$01A4C0,$FFC384
        bhs.w   .ended
        cmpi.l  #$01A450,$FFC384
        blo.w   .count3
        tst.w   $FF0110
        beq.w   .ended
.count3:
        addq.w  #1,$FFD816
        cmpi.w  #14400,$FFD816
        bgt.w   .timeout
        bra.w   .out
.ended:
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FF02B4,a0
        moveq   #0,d1
.escan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .enext
        cmpi.w  #389,2(a0)
        beq.w   .efound
.enext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .escan
        move.w  #$FFFF,d1
.efound: move.w d1,$FFD814
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #4,$FFD800
        bra.w   .out
.waitdone:
        addq.w  #1,$FFD818
        cmpi.w  #120,$FFD818
        blt.w   .out
        move.b  #5,$FFD800
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

TUTU_GREETING_SELECT = ("        move.w  $FFD802,-(a7)\n"
                        "        jsr     $02A454\n"
                        "        addq.w  #2,a7\n")
TUTU_GREETING_ARM = ("        move.b  #10,$FF02A5\n"
                     "        lea     $FF02A2,a0\n"
                     "        andi.w  #$FFFB,(a0)\n"
                     "        ori.w   #$2,(a0)\n")
TUTU_SELECT_CALL = ("        move.w  $FFD80E,-(a7)\n"
                    "        move.w  $FFD810,-(a7)\n"
                    "        jsr     $02A2CA\n"
                    "        addq.w  #4,a7\n")


def build_tutu_probe_rom(rom_path, out_dir, select=False, set_event_bit=None,
                         walk=False):
    stem = ("probe_tutuwalk" if walk else
            "probe_tutuselect" if select else "probe_tutu")
    if set_event_bit is not None:
        stem += f"_bit{set_event_bit}"
    asm = TUTU_ASM.replace(
        "@SETBIT@",
        "" if set_event_bit is None else
        "        ori.b   #$%02X,$%06X\n"
        % (1 << (set_event_bit & 7), 0xFFC326 + (set_event_bit >> 3)))
    asm = asm.replace("@SELECT@",
                      "" if walk else
                      TUTU_SELECT_CALL if select else TUTU_GREETING_SELECT)
    asm = asm.replace("@ARM@", "" if select or walk else TUTU_GREETING_ARM)
    if walk:
        # Delay the forged transition until the Academy entry has
        # settled, then enter through the shipped transition
        # (releases chars, grid base, location mode, song, target
        # clear) instead of world_enter_location alone, which
        # leaves the party/render state in the Academy and does
        # not support normal-play movement.
        asm = asm.replace(
            "        tst.w   $FF0110\n        bne.w   .out\n"
            "        move.b  #1,$FFD800",
            "        tst.w   $FF0110\n        bne.w   .out\n"
            "        addq.w  #1,$FFD804\n        cmpi.w  #200,$FFD804\n"
            "        blt.w   .out\n        clr.w   $FFD804\n"
            "        move.b  #1,$FFD800", 1)
        asm = asm.replace(
            "        move.w  #$6187,$FF0E92\n        move.w  #122,$FF0E98\n"
            "        move.l  #$00FFB09C,$FFA7FC\n        jsr     $03090A",
            "        move.w  #$6187,$FF0E92\n"
            "        move.w  #$FFFF,-(a7)\n        move.w  #122,-(a7)\n"
            "        move.w  #1,-(a7)\n        jsr     $01DA6C\n"
            "        lea     6(a7),a7")
        assert "#200,$FFD804" in asm and "$01DA6C" in asm
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_tutu_probe(probe_rom, out_dir, stem, max_frames=30000, walk=False):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    log, last, done_at, jail_at, last_change, done_r = [], None, None, None, 0, None
    entry_at, shots = None, set()
    # Real-pad program for --tutu-walk, relative to the forged
    # transition (phase 1): settle, walk north (5,9)->(5,5),
    # settle, press C (TALK) facing Tutu at (5,3).
    walk_pads = [""] * 240 + ["U"] * 90 + [""] * 60 + ["C"] * 30 + [""] * 600

    def cell54(r):
        buf = (w(r, 0xFFA896 + 4 * 199) << 16) | w(r, 0xFFA896 + 4 * 199 + 2)
        if 0xFF0000 <= buf < 0x1000000 - 2 * 49:
            return w(r, buf + 2 * 49)
        return -1

    def twin_xy(r, slot):
        if slot >= 56:
            return (-1, -1)
        base = 0xFF02B4 + 52 * slot
        return (w(r, base + 0xC), w(r, base + 0xE))

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        if walk and phase >= 1 and entry_at is None:
            entry_at = f
        if walk and phase >= 2 and "walk" not in shots:
            shots.add("walk"); shot("walk")
        if walk and ptr >= 0x1A3B8 and "greeting" not in shots:
            shots.add("greeting"); shot("greeting")
        grid = (w(r, 0xFFA7FC) << 16) | w(r, 0xFFA7FE)
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        state = (phase, s(r, 0xFFBB86), idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF02A6),
                 w(r, 0xFF02A2), w(r, 0xFF0E98), w(r, 0xFF0E92), ptr,
                 w(r, 0xFF0110), int(r[0x02A5]), w(r, 0xFF02A0),
                 w(r, 0xFF00AE), w(r, 0xFF00AC), w(r, 0xFF0094),
                 w(r, 0xFF010A), w(r, 0xFF0112), grid,
                 w(r, grid + 0xA) if 0xFF0000 <= grid < 0x1000000 else -1,
                 leader, w(r, lbase + 0xC), w(r, lbase + 0xE),
                 w(r, 0xFF0E16), w(r, 0xFF010E), cell54(r),
                 twin_xy(r, w(r, lbase + 0x14)),
                 twin_xy(r, w(r, 0xFFD80E)), w(r, 0xFF0120))
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[8],
                        "locword": "%04X" % state[9], "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[11],
                        "FF02A5": state[12], "FF02A0": state[13],
                        "FF02A6": state[6], "FF02A2": "%04X" % state[7],
                        "ev79": bit(r, 79), "ev80": bit(r, 80),
                        "ev81": bit(r, 81), "bit174": bit(r, 174),
                        "ring_idx": idx, "slot_arg0": "%04X" % state[3],
                        "mode": "%04X" % state[14],
                        "FF00AC": "%04X" % state[15],
                        "FF0094": "%04X" % state[16],
                        "FF010A": "%04X" % state[17],
                        "FF0112": "%04X" % state[18],
                        "grid": "%06X" % state[19], "grid_a": state[20],
                        "leader": state[21], "leader_x": state[22],
                        "leader_y": state[23], "FF0E16": state[24],
                        "combat_flags": "%04X" % state[25],
                        "cell54": "%04X" % (state[26] & 0xFFFF),
                        "cell54_tile": state[26] & 0x1FF,
                        "leader_twin_xy": state[27],
                        "tutu_twin_xy": state[28],
                        "FF0120": state[29],
                        "buf": state[1], "event_bitmap": state[5]})
            last = state
            last_change = f
        if phase >= 2 and f - last_change > 3600:
            break  # frozen (e.g. select mode deadlocks in hook context)
        if "rot forever in the jail" in state[1] and jail_at is None:
            jail_at = f
        if phase == 5 and done_at is None:
            done_at = f
            done_r = bytes(r)  # jail abort resets RAM shortly after
        if done_at is not None and f > done_at + 30:
            break
        if jail_at is not None and phase != 5 and f > jail_at + 2400:
            break  # reset/title after the jail abort; hook may not finish
        if phase == 0:
            pad = pads[f] if f < len(pads) else ""
        elif walk and ptr < 0x1A3B8:
            rel = f - entry_at if entry_at is not None else 0
            pad = walk_pads[rel] if rel < len(walk_pads) else ""
        else:  # dismiss messages so dialogue/script advance
            pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
        md.step(pad)
    if walk:
        shot("end")
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    for name, off in [("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("at_script_start", 0xD860), ("at_script_end", 0xD880)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "ev79": (bm[9] >> 7) & 1, "ev80": bm[10] & 1,
                         "ev81": (bm[10] >> 1) & 1,
                         "bit174": (bm[21] >> 6) & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    party = []
    for i in range(6):
        idx = w(r, 0xFF0E82 + 2 * i)
        base = 0xFF02B4 + 52 * idx
        party.append({"slot": i, "char": idx, "id": w(r, base + 2),
                      "xp": w(r, base + 0x1A), "hp": w(r, base + 0x1C)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "jail_at": jail_at,
             "tutu389_slot": w(r, 0xFFD802), "tutu390_slot": w(r, 0xFFD806),
             "leader": w(r, 0xFFD80C), "tutu_twin": w(r, 0xFFD80E),
             "selector": w(r, 0xFFD810),
             "twin_portrait_byte": w(r, 0xFFD81A),
             "selector_plus27": w(r, 0xFFD81C), "twin_plus27": w(r, 0xFFD81E),
             "tutu_x": w(r, 0xFFD8C0), "tutu_y": w(r, 0xFFD8C2),
             "tutu_plus20": w(r, 0xFFD8C4), "tutu_plus22": w(r, 0xFFD8C6),
             "FF02A2_at_script_start": "%04X" % w(r, 0xFFD808),
             "tutu389_slot_at_end": w(r, 0xFFD814),
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110), "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "FF02A0": w(r, 0xFF02A0), "FF02A5": int(r[0x02A5]),
             "FF02A2": "%04X" % w(r, 0xFF02A2), "FF02A6": w(r, 0xFF02A6),
             "entry_at": entry_at,
             "cell54_final": "%04X" % (cell54(r) & 0xFFFF),
             "cell54_tile_final": cell54(r) & 0x1FF}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "party": party, "log": log}, indent=1))
    print(stem, final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 1:
            print(e["frame"], "phase", e["phase"], "ptr", e["ptr"],
                  "lock", e["FF0110"], "02A5", e["FF02A5"],
                  "ev79/80/81", e["ev79"], e["ev80"], e["ev81"],
                  "bit174", e["bit174"], "arg0", e["slot_arg0"],
                  "cell54", e["cell54"], e["leader_twin_xy"],
                  e["tutu_twin_xy"], "buf=", repr(e["buf"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final



def build_fiver_walk_rom(rom_path, out_dir):
    stem = "probe_fiverwalk"
    asm = TUTU_ASM.replace("@SETBIT@", "").replace("@SELECT@", "")
    asm = asm.replace("@ARM@", "")
    asm = asm.replace(
        "        tst.w   $FF0110\n        bne.w   .out\n"
        "        move.b  #1,$FFD800",
        "        tst.w   $FF0110\n        bne.w   .out\n"
        "        addq.w  #1,$FFD804\n        cmpi.w  #200,$FFD804\n"
        "        blt.w   .out\n        clr.w   $FFD804\n"
        "        move.b  #1,$FFD800", 1)
    asm = asm.replace(
        "        move.w  #$6187,$FF0E92\n        move.w  #122,$FF0E98\n"
        "        move.l  #$00FFB09C,$FFA7FC\n        jsr     $03090A",
        "        move.w  #$30F9,$FF0E92\n"
        "        move.w  #$FFFF,-(a7)\n        move.w  #69,-(a7)\n"
        "        move.w  #1,-(a7)\n        jsr     $01DA6C\n"
        "        lea     6(a7),a7")
    asm = asm.replace("cmpi.w  #389,2(a0)", "cmpi.w  #218,2(a0)")
    asm = asm.replace("cmpi.w  #390,2(a0)", "cmpi.w  #999,2(a0)")
    assert "@" not in asm and "$01DA6C" in asm and "#218" in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_fiver_walk(probe_rom, out_dir, stem, max_frames=24000):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n
    # Real-pad program relative to the forged transition (phase 1).
    prog = ([""] * 240 + ["D"] * 90 + ["L"] * 60 + ["D"] * 120
            + ["L"] * 210 + [""] * 60 + ["C"] * 30 + [""] * 300
            + ["D"] * 6 + [""] * 90 + ["D"] * 6 + [""] * 90
            + ["B"] * 30 + [""] * 300 + ["A"] * 20 + [""] * 20
            + ["B"] * 20 + [""] * 900)

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    log, last, entry_at, bit174_at, shots = [], None, None, None, set()
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        twin = w(r, lbase + 0x14)
        tbase = 0xFF02B4 + 52 * (twin % 56) if twin < 56 else lbase
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, w(r, 0xFF0E98), w(r, 0xFF0E92), w(r, 0xFF02A0),
                 int(r[0x02A5]), w(r, 0xFF02A6), w(r, 0xFF00AC),
                 int(r[0xA7F8]), int(r[0xBB72]),
                 (w(r, tbase + 0xC), w(r, tbase + 0xE)),
                 s(r, 0xFFBB86), w(r, slot), bit(r, 53), bit(r, 174),
                 bytes(r[0xC326:0xC326 + 26]).hex())
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[1],
                        "locword": "%04X" % state[2], "FF02A0": state[3],
                        "FF02A5": state[4], "FF02A6": state[5],
                        "FF00AC": "%04X" % state[6], "menu": state[7],
                        "menu_idx": state[8], "leader_twin_xy": state[9],
                        "buf": state[10], "slot_arg0": "%04X" % state[11],
                        "ev53": state[12], "bit174": state[13],
                        "event_bitmap": state[14]})
            last = state
        if entry_at is not None:
            if state[7] == 23 and "menu" not in shots:
                shots.add("menu"); shot("menu")
            if state[7] == 23 and state[8] == 2 and "city" not in shots:
                shots.add("city"); shot("city")
            if state[7] == 19 and "answer" not in shots:
                shots.add("answer"); shot("answer")
            if state[13] and bit174_at is None:
                bit174_at = f; shot("end")
        if bit174_at is not None and f > bit174_at + 600:
            break
        if phase == 5:
            break
        if entry_at is None:
            pad = pads[f] if f < len(pads) else ""
        else:
            rel = f - entry_at
            pad = prog[rel] if rel < len(prog) else ""
        md.step(pad)
    r = md.ram()
    bitmaps = {}
    for name, off in [("pre_entry", 0xD820), ("post_entry", 0xD840)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "ev53": (bm[6] >> 5) & 1,
                         "bit174": (bm[21] >> 6) & 1}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "ev53": (bm[6] >> 5) & 1,
                        "bit174": (bm[21] >> 6) & 1}
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "entry_at": entry_at, "bit174_at": bit174_at,
             "fiver_slot": w(r, 0xFFD802), "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "FF02A0": w(r, 0xFF02A0), "FF02A5": int(r[0x02A5]),
             "FF02A6": w(r, 0xFF02A6), "menu": int(r[0xA7F8]),
             "menu_idx": int(r[0xBB72])}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "log": log},
                   indent=1))
    print(stem, final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 1:
            print(e["frame"], "phase", e["phase"], "02A0", e["FF02A0"],
                  "A5", e["FF02A5"], "02A6", e["FF02A6"],
                  "menu", e["menu"], "idx", e["menu_idx"],
                  e["leader_twin_xy"], "ev53", e["ev53"],
                  "bit174", e["bit174"], "arg0", e["slot_arg0"],
                  "buf=", repr(e["buf"]))
    return final


# --yoppa-walk: forged entry to anchor 195 nibble 3 (dest 159;
# $FF0E92=$30C3) through the shipped transition, optional forged
# bit-139 set BEFORE entry (spawn gate), then real pads only.
# Scratch: $FFD802 template-193 slot, $FFD806 twin (+2=107) slot,
# $FFD80C leader, $FFD80E twin via +$14, $FFD810 selector,
# $FFD812 timeout flag, $FFD814 template-193 slot at script end,
# $FFD81A twin portrait byte (+$16), $FFD81C selector +$27,
# $FFD81E twin +$27, $FFD8C0 twin x/y/+$20/+$22 words; bitmaps
# $FFD820 pre-entry, $FFD840 post-entry, $FFD860 at script start,
# $FFD880 at script end.
YOPPA_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
@SETBIT@        move.w  #$30C3,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #159,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next
        cmpi.w  #193,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found: move.w  d1,$FFD802
        move.w  $14(a0),$FFD80E
        lea     $FF02B4,a0
        moveq   #0,d1
.scan2: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.w   .next2
        cmpi.w  #107,2(a0)
        beq.w   .found2
.next2: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan2
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found2: move.w d1,$FFD806
        move.w  $C(a0),$FFD8C0
        move.w  $E(a0),$FFD8C2
        move.w  $20(a0),$FFD8C4
        move.w  $22(a0),$FFD8C6
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        move.w  $FFD810,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81C
        cmpi.w  #$FFFF,$FFD806
        beq.w   .nobit
        move.w  $FFD806,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $16(a0),d0
        move.w  d0,$FFD81A
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81E
.nobit:
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
@FORGE@        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitstart
        cmpi.b  #6,$FFD800
        beq.w   .reenter
        cmpi.b  #3,$FFD800
        beq.w   .waitend
        cmpi.b  #4,$FFD800
        beq.w   .waitdone
        bra.w   .out
.waitstart:
        cmpi.l  #$01A4C0,$FFC384
        bhs.w   .started
        addq.w  #1,$FFD80A
        cmpi.w  #14400,$FFD80A
        bgt.w   .timeout
        bra.w   .out
.timeout:
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.started:
        move.b  #3,$FFD800
        move.w  $FF02A2,$FFD808
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        bra.w   .out
.waitend:
        cmpi.l  #$01A4E8,$FFC384
        bhs.w   .ended
        addq.w  #1,$FFD816
        cmpi.w  #14400,$FFD816
        bgt.w   .timeout
        bra.w   .out
.ended:
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FF02B4,a0
        moveq   #0,d1
.escan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .enext
        cmpi.w  #193,2(a0)
        beq.w   .efound
.enext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .escan
        move.w  #$FFFF,d1
.efound: move.w d1,$FFD814
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #4,$FFD800
        bra.w   .out
.waitdone:
@WAITDONE@        bra.w   .out
.reenter:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$30C3,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #159,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .rnext
        cmpi.w  #193,2(a0)
        beq.w   .rfound
.rnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan
        move.w  #$FFFF,d1
.rfound: move.w d1,$FFD814
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan2: move.w (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.w   .rnext2
        cmpi.w  #107,2(a0)
        beq.w   .rfound2
.rnext2: lea    52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan2
        move.w  #$FFFF,d1
.rfound2: move.w d1,$FFD8C8
        lea     $FFC326,a0
        lea     $FFD8A0,a1
        moveq   #25,d0
.p4:    move.b  (a0)+,(a1)+
        dbra    d0,.p4
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #5,$FFD800
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""


YOPPA_FORGE = ("        move.w  $FFD810,d0\n"      # leader twin slot
               "        mulu.w  #52,d0\n"
               "        lea     $FF02B4,a0\n"
               "        adda.l  d0,a0\n"
               "        move.w  $1C(a0),$FFD8CA\n"  # shipped HP, logged
               "        move.w  #140,$1C(a0)\n"     # forged current HP
               "        move.w  #140,$20(a0)\n"     # forged max HP
               )
YOPPA_WAITDONE_PLAIN = ("        addq.w  #1,$FFD818\n"
                        "        cmpi.w  #120,$FFD818\n"
                        "        blt.w   .out\n"
                        "        move.b  #5,$FFD800\n")
# Victory: phase 4 waits out the battle (loc 80) for the shipped
# return to loc 159, settles 900 frames, then phase 6 re-enters.
YOPPA_WAITDONE_VICTORY = ("        cmpi.w  #80,$FF0E98\n"
                          "        bne.w   .notbattle\n"
                          "        tst.w   $FFD8CE\n"
                          "        bne.w   .notbattle\n"
                          "        move.w  #1,$FFD8CE\n"
                          "        movem.l d0-d1/a0,-(a7)\n"
                          "        lea     $FF02B4,a0\n"
                          "        moveq   #0,d1\n"
                          ".fscan: move.w  (a0),d0\n"
                          "        andi.w  #$F,d0\n"
                          "        cmpi.w  #4,d0\n"
                          "        bne.w   .fnext\n"
                          "        move.b  $27(a0),d0\n"
                          "        cmp.b   $FFD803,d0\n"
                          "        bne.w   .fnext\n"
                          "        move.w  #5,$1C(a0)\n"
                          "        move.w  #5,$20(a0)\n"
                          "        addq.w  #1,$FFD8CC\n"
                          ".fnext: lea     52(a0),a0\n"
                          "        addq.w  #1,d1\n"
                          "        cmpi.w  #56,d1\n"
                          "        blt.w   .fscan\n"
                          "        movem.l (a7)+,d0-d1/a0\n"
                          ".notbattle:\n"
                          "        cmpi.w  #159,$FF0E98\n"
                          "        bne.w   .battling\n"
                          "        addq.w  #1,$FFD818\n"
                          "        cmpi.w  #900,$FFD818\n"
                          "        blt.w   .out\n"
                          "        move.b  #6,$FFD800\n"
                          "        bra.w   .out\n"
                          ".battling:\n"
                          "        clr.w   $FFD818\n"
                          "        addq.w  #1,$FFD816\n"
                          "        cmpi.w  #30000,$FFD816\n"
                          "        blt.w   .out\n"
                          "        move.w  #1,$FFD812\n"
                          "        move.b  #5,$FFD800\n")


def build_yoppa_walk_rom(rom_path, out_dir, set_event_bit=None,
                         victory=False):
    stem = "probe_yoppavictory" if victory else "probe_yoppawalk"
    if set_event_bit is not None and not victory:
        stem += f"_bit{set_event_bit}"
    if victory:
        set_event_bit = 139
    asm = YOPPA_ASM.replace(
        "@SETBIT@",
        "" if set_event_bit is None else
        "        ori.b   #$%02X,$%06X\n"
        % (1 << (set_event_bit & 7), 0xFFC326 + (set_event_bit >> 3)))
    asm = asm.replace("@FORGE@", YOPPA_FORGE if victory else "")
    asm = asm.replace("@WAITDONE@", YOPPA_WAITDONE_VICTORY if victory
                      else YOPPA_WAITDONE_PLAIN)
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_yoppa_walk(probe_rom, out_dir, stem, max_frames=30000,
                   victory=False):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    # Real-pad program relative to the forged transition (phase 1):
    # settle, walk south (15,1)->(15,15), settle, C (TALK) facing
    # Yoppa's twin at (15,17).
    prog = [""] * 240 + ["D"] * 375 + [""] * 60 + ["C"] * 30 + [""] * 300
    log, last, entry_at, done_at, done_r, shots = [], None, None, None, None, set()
    victory_at = None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            shot("entry")
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        if ptr >= 0x1A4C0 and "greeting" not in shots:
            shots.add("greeting"); shot("greeting")
        if victory and w(r, 0xFF0E98) == 80 and "battle" not in shots:
            shots.add("battle"); shot("battle")
        if victory and "battle" in shots and w(r, 0xFF0E98) == 159 \
                and "victory" not in shots:
            shots.add("victory"); shot("victory")
            victory_at = f
        if victory and victory_at is not None \
                and f - victory_at in (60, 150, 300, 600):
            shot("postbattle%d" % (f - victory_at))
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        ltbase = 0xFF02B4 + 52 * (ltwin % 56) if ltwin < 56 else lbase
        ytwin = w(r, 0xFFD806)
        ytbase = 0xFF02B4 + 52 * ytwin if ytwin < 56 else lbase
        state = (phase, s(r, 0xFFBB86), idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF02A6),
                 w(r, 0xFF02A2), w(r, 0xFF0E98), w(r, 0xFF0E92), ptr,
                 w(r, 0xFF0110), int(r[0x02A5]), w(r, 0xFF02A0),
                 w(r, 0xFF00AE), w(r, 0xFF010E), leader,
                 int(r[lbase - 0xFF0000 + 0x29]),
                 (w(r, ltbase + 0xC), w(r, ltbase + 0xE)),
                 (w(r, ytbase + 0xC), w(r, ytbase + 0xE)) if ytwin < 56 else (-1, -1),
                 w(r, ltbase + 0x1C),
                 w(r, ytbase + 0x1C) if ytwin < 56 else -1,
                 int(r[0xA7F8]),
                 bytes(r[0xC340:0xC340 + 5]).hex(), w(r, 0xFFC410),
                 w(r, 0xFFC40C), w(r, 0xFFC40E), w(r, 0xFFC40A),
                 bit(r, 140),
                 tuple(w(r, 0xFF02B4 + 52 * i + 0x1C)
                       for i in range(56)
                       if (w(r, 0xFF02B4 + 52 * i) & 0xF) == 4
                       and int(r[0x02B4 + 52 * i + 0x27]) == w(r, 0xFFD802))
                 if victory else (),
                 s(r, slot + 10), w(r, lbase + 0x2E), w(r, lbase + 0x1A),
                 w(r, lbase + 0x2A), w(r, ltbase + 0x1A))
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[8],
                        "locword": "%04X" % state[9], "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[11],
                        "FF02A5": state[12], "FF02A0": state[13],
                        "FF02A6": state[6], "FF02A2": "%04X" % state[7],
                        "bit139": bit(r, 139), "ring_idx": idx,
                        "slot_arg0": "%04X" % state[3],
                        "mode": "%04X" % state[14],
                        "combat_flags": "%04X" % state[15],
                        "leader": state[16], "leader_plus29": state[17],
                        "leader_twin_xy": state[18],
                        "yoppa_twin_xy": state[19],
                        "leader_twin_hp": state[20],
                        "yoppa_twin_hp": state[21], "menu": state[22],
                        "items_bitmap": state[23],
                        "enemy_reward": state[24],
                        "battle_gold_total": state[25],
                        "battle_xp_total": state[26],
                        "battle_won_flag": state[27], "bit140": state[28],
                        "enemy_hps": state[29],
                        "slot_text": state[4],
                        "leader_plus2e": "%04X" % w(r, lbase + 0x2E),
                        "leader_xp": w(r, lbase + 0x1A),
                        "leader_gold": w(r, lbase + 0x2A),
                        "twin_xp": w(r, ltbase + 0x1A),
                        "buf": state[1], "event_bitmap": state[5]})
            last = state
        if phase == 5 and done_at is None:
            done_at = f
            done_r = bytes(r)
        if done_at is not None and f > done_at + (600 if victory else 300):
            break
        if victory and "killed in battle" in state[1]:
            done_r = bytes(r)
            break
        # Plain control: Yoppa absent, script never starts; stop
        # after the walk + select program and a settle window.
        if entry_at is not None and w(r, 0xFFD802) >= 56 \
                and f - entry_at > len(prog) + 600:
            done_r = bytes(r)
            break
        if entry_at is None:
            pad = pads[f] if f < len(pads) else ""
        elif ptr < 0x1A4C0:
            rel = f - entry_at
            pad = prog[rel] if rel < len(prog) else ""
        elif victory and "victory" in shots:
            # Idle: A/B/C after the return selects/chats with the
            # bystander Ak Thul and overwrites the message ring.
            pad = ""
        else:  # dismiss messages so dialogue/script advance
            pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
        md.step(pad)
    shot("end")
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    bm_offs = [("pre_entry", 0xD820), ("post_entry", 0xD840),
               ("at_script_start", 0xD860), ("at_script_end", 0xD880)]
    if victory:
        bm_offs.append(("after_reentry", 0xD8A0))
    for name, off in bm_offs:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bit139": (bm[17] >> 3) & 1,
                         "bit140": (bm[17] >> 4) & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    party = []
    for i in range(6):
        pidx = w(r, 0xFF0E82 + 2 * i)
        base = 0xFF02B4 + 52 * pidx
        party.append({"slot": i, "char": pidx, "id": w(r, base + 2),
                      "xp": w(r, base + 0x1A), "hp": w(r, base + 0x1C),
                      "gold": w(r, base + 0x2A)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "yoppa193_slot": w(r, 0xFFD802), "yoppa_twin_slot": w(r, 0xFFD806),
             "leader": w(r, 0xFFD80C), "yoppa_twin_via_plus14": w(r, 0xFFD80E),
             "selector": w(r, 0xFFD810),
             "twin_portrait_byte": w(r, 0xFFD81A),
             "selector_plus27": w(r, 0xFFD81C), "twin_plus27": w(r, 0xFFD81E),
             "twin_x": w(r, 0xFFD8C0), "twin_y": w(r, 0xFFD8C2),
             "twin_plus20": w(r, 0xFFD8C4), "twin_plus22": w(r, 0xFFD8C6),
             "FF02A2_at_script_start": "%04X" % w(r, 0xFFD808),
             "yoppa193_slot_at_end": w(r, 0xFFD814),
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110), "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "mode": "%04X" % w(r, 0xFF00AE),
             "combat_flags": "%04X" % w(r, 0xFF010E),
             "FF02A0": w(r, 0xFF02A0), "FF02A5": int(r[0x02A5]),
             "FF02A2": "%04X" % w(r, 0xFF02A2), "FF02A6": w(r, 0xFF02A6),
             "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex(),
             "enemy_reward": w(r, 0xFFC410),
             "battle_gold_total": w(r, 0xFFC40C),
             "battle_xp_total": w(r, 0xFFC40E),
             "battle_won_flag": w(r, 0xFFC40A),
             "bit139": bit(r, 139), "bit140": bit(r, 140),
             "yoppa_twin_slot_after_reentry": w(r, 0xFFD8C8),
             "leader_twin_hp_before_forge": w(r, 0xFFD8CA),
             "enemies_weakened": w(r, 0xFFD8CC),
             "leader_plus2e": "%04X" % w(r, 0xFF02B4 + 52 * (w(r, 0xFF02B2) % 56) + 0x2E)}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "party": party, "log": log}, indent=1))
    print(stem, final)
    print("party", party)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 1:
            print(e["frame"], "phase", e["phase"], "ptr", e["ptr"],
                  "lock", e["FF0110"], "02A0", e["FF02A0"],
                  "A5", e["FF02A5"], "bit139", e["bit139"],
                  "arg0", e["slot_arg0"], "loc", e["loc"],
                  "mode", e["mode"], "flags", e["combat_flags"],
                  "leader+29", e["leader_plus29"],
                  e["leader_twin_xy"], e["yoppa_twin_xy"],
                  "hp", e["leader_twin_hp"], e["yoppa_twin_hp"],
                  "items", e["items_bitmap"], "reward", e["enemy_reward"],
                  "gold/xp", e["battle_gold_total"], e["battle_xp_total"],
                  "bit140", e["bit140"], "enemy_hps", e["enemy_hps"],
                  "buf=", repr(e["buf"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final


# --keef-walk: forged entry to anchor 308 nibble 1 (dest 104;
# $FF0E92=$1134) through the shipped transition, optional forged
# code-856 grant before entry, then real pads only (TALK > Show =
# topic 9). Scratch: $FFD802 template-298 slot, $FFD806 twin
# (+2=190) slot, $FFD80C leader, $FFD80E twin via +$14, $FFD810
# selector, $FFD812 timeout flag, $FFD81A twin portrait byte
# (+$16), $FFD81C selector +$27, $FFD81E twin +$27, $FFD8C0 twin
# x/y/+$20/+$22 words, $FFD8C8/$FFD8CA code-856 count before/after
# the grant, $FFD8CC count after entry, $FFD8CE count when bit 139
# sets; bitmaps $FFD820 pre-entry, $FFD840 post-entry, $FFD860 at
# bit-139-set. @GRANT@ is the inv_apply_resource grant or empty.
KEEF_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8C8
@GRANT@        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CA
        move.w  #$1134,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #104,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CC
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next
        cmpi.w  #298,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found: move.w  d1,$FFD802
        move.w  $14(a0),$FFD80E
        lea     $FF02B4,a0
        moveq   #0,d1
.scan2: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.w   .next2
        cmpi.w  #190,2(a0)
        beq.w   .found2
.next2: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan2
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found2: move.w d1,$FFD806
        move.w  $C(a0),$FFD8C0
        move.w  $E(a0),$FFD8C2
        move.w  $20(a0),$FFD8C4
        move.w  $22(a0),$FFD8C6
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        move.w  $FFD810,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81C
        cmpi.w  #$FFFF,$FFD806
        beq.w   .nobit
        move.w  $FFD806,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $16(a0),d0
        move.w  d0,$FFD81A
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81E
.nobit:
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitbit
        cmpi.b  #4,$FFD800
        beq.w   .waitdone
        bra.w   .out
.waitbit:
        btst    #3,$FFC337
        bne.w   .bitset
        addq.w  #1,$FFD80A
        cmpi.w  #14400,$FFD80A
        bgt.w   .timeout
        bra.w   .out
.timeout:
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.bitset:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CE
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        movem.l (a7)+,d0-d7/a0-a6
        move.w  $FF02A2,$FFD808
        move.b  #4,$FFD800
        bra.w   .out
.waitdone:
        addq.w  #1,$FFD818
        cmpi.w  #120,$FFD818
        blt.w   .out
        move.b  #5,$FFD800
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

KEEF_GRANT = ("        move.w  #1,-(a7)\n"
              "        move.w  #1,-(a7)\n"
              "        move.w  #856,-(a7)\n"
              "        move.w  $FF02B2,-(a7)\n"
              "        jsr     $02BBD2\n"
              "        lea     8(a7),a7\n")


def build_keef_walk_rom(rom_path, out_dir, grant_leaf=False):
    stem = "probe_keefwalk_leaf" if grant_leaf else "probe_keefwalk"
    asm = KEEF_ASM.replace("@GRANT@", KEEF_GRANT if grant_leaf else "")
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_keef_walk(probe_rom, out_dir, stem, max_frames=30000):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n
    # Real-pad program relative to the forged transition (phase 1):
    # settle, walk north (9,5)->(9,3) (Keef's row), step/face west,
    # settle, C (TALK) -- scan-ahead selects Keef at (2,3), greeting
    # + TALK menu 23 at index 0 -- Down taps to index 7 = Show
    # (6-frame taps step once; held Down auto-repeats ~every 6),
    # B (PICK) -> topic 9, then A (MORE) presses dismiss messages.
    prog = ([""] * 240 + ["U"] * 60 + ["L"] * 30 + [""] * 60
            + ["C"] * 30 + [""] * 300
            + (["D"] * 6 + [""] * 90) * 7
            + ["B"] * 30 + [""] * 300
            + (["A"] * 20 + [""] * 40) * 20)

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    log, last, entry_at, bit139_at, shots = [], None, None, None, set()
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            shot("entry")
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        ltbase = 0xFF02B4 + 52 * (ltwin % 56) if ltwin < 56 else lbase
        ktwin = w(r, 0xFFD806)
        ktbase = 0xFF02B4 + 52 * ktwin if ktwin < 56 else lbase
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, w(r, 0xFF0E98), w(r, 0xFF0E92), w(r, 0xFF02A0),
                 int(r[0x02A5]), w(r, 0xFF02A6), w(r, 0xFF00AC),
                 int(r[0xA7F8]), int(r[0xBB72]),
                 (w(r, ltbase + 0xC), w(r, ltbase + 0xE)),
                 (w(r, ktbase + 0xC), w(r, ktbase + 0xE)) if ktwin < 56 else (-1, -1),
                 s(r, 0xFFBB86), w(r, slot), bit(r, 139),
                 bytes(r[0xC326:0xC326 + 26]).hex(),
                 bytes(r[0xC340:0xC340 + 5]).hex())
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[1],
                        "locword": "%04X" % state[2], "FF02A0": state[3],
                        "FF02A5": state[4], "FF02A6": state[5],
                        "FF00AC": "%04X" % state[6], "menu": state[7],
                        "menu_idx": state[8], "leader_twin_xy": state[9],
                        "keef_twin_xy": state[10], "buf": state[11],
                        "slot_arg0": "%04X" % state[12],
                        "bit139": state[13], "event_bitmap": state[14],
                        "items_bitmap": state[15]})
            last = state
        if entry_at is not None:
            if state[7] == 23 and "menu" not in shots:
                shots.add("menu"); shot("menu")
            if state[7] == 23 and state[8] == 7 and "show" not in shots:
                shots.add("show"); shot("show")
            if state[13] and bit139_at is None:
                bit139_at = f
        if bit139_at is not None and f > bit139_at + 600:
            break
        # Plain control: bit 139 never sets; stop after the pad
        # program and a settle window.
        if entry_at is not None and bit139_at is None \
                and f - entry_at > len(prog) + 600:
            break
        if phase == 5 and bit139_at is None:
            break
        if entry_at is None:
            pad = pads[f] if f < len(pads) else ""
        else:
            rel = f - entry_at
            pad = prog[rel] if rel < len(prog) else ""
        md.step(pad)
    shot("end")
    r = md.ram()
    bitmaps = {}
    for name, off in [("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("at_bit139_set", 0xD860)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bit139": (bm[17] >> 3) & 1}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bit139": (bm[17] >> 3) & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "bit139_at": bit139_at,
             "keef298_slot": w(r, 0xFFD802), "keef_twin_slot": w(r, 0xFFD806),
             "leader": w(r, 0xFFD80C), "keef_twin_via_plus14": w(r, 0xFFD80E),
             "selector": w(r, 0xFFD810),
             "twin_portrait_byte": w(r, 0xFFD81A),
             "selector_plus27": w(r, 0xFFD81C), "twin_plus27": w(r, 0xFFD81E),
             "twin_x": w(r, 0xFFD8C0), "twin_y": w(r, 0xFFD8C2),
             "twin_plus20": w(r, 0xFFD8C4), "twin_plus22": w(r, 0xFFD8C6),
             "code856_before_grant": w(r, 0xFFD8C8),
             "code856_after_grant": w(r, 0xFFD8CA),
             "code856_post_entry": w(r, 0xFFD8CC),
             "code856_at_bit139_set": w(r, 0xFFD8CE),
             "FF02A2_at_bit139_set": "%04X" % w(r, 0xFFD808),
             "loc": w(r, 0xFF0E98), "locword": "%04X" % w(r, 0xFF0E92),
             "FF02A0": w(r, 0xFF02A0), "FF02A5": int(r[0x02A5]),
             "FF02A6": w(r, 0xFF02A6), "menu": int(r[0xA7F8]),
             "menu_idx": int(r[0xBB72]),
             "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex()}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "log": log}, indent=1))
    print(stem, final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 1:
            print(e["frame"], "phase", e["phase"], "02A0", e["FF02A0"],
                  "A5", e["FF02A5"], "02A6", e["FF02A6"],
                  "menu", e["menu"], "idx", e["menu_idx"],
                  e["leader_twin_xy"], e["keef_twin_xy"],
                  "bit139", e["bit139"], "arg0", e["slot_arg0"],
                  "buf=", repr(e["buf"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final


# --leaf-walk: forged entry to anchor 401 nibble 3 (dest 174;
# $FF0E92=$3191) through the shipped transition, then real pads
# only: plain B control at entry, closed-loop BFS solve of the
# 8-sensor puzzle to (16,17), B facing the leaf cell (17,17)
# (event 141 type-6 grant, bit 141 clears), hook re-entry, solve
# + B again (repeat check). Scratch: $FFD80C leader, $FFD810
# selector, $FFD812 timeout flag, $FFD8C8/$FFD8CA code-856 count
# pre/post entry, $FFD8CC count at bit-141-clear, $FFD8CE count
# sampled every VBlank after re-entry; event bitmaps $FFD820
# pre-entry, $FFD840 post-entry, $FFD860 at bit-141-clear,
# $FFD880 after re-entry; items bitmaps (5 bytes) $FFD8D0/$FFD8D8/
# $FFD8E0/$FFD8E8 at the same points. Phases: 1 entered, 4 grant
# captured (900-frame settle, then re-enter), 6 re-entered,
# 5 timeout.
LEAF_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        lea     $FFC340,a0
        lea     $FFD8D0,a1
        moveq   #4,d0
.prei:  move.b  (a0)+,(a1)+
        dbra    d0,.prei
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8C8
        move.w  #$3191,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #174,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CA
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        lea     $FFC340,a0
        lea     $FFD8D8,a1
        moveq   #4,d0
.posti: move.b  (a0)+,(a1)+
        dbra    d0,.posti
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitbit
        cmpi.b  #4,$FFD800
        beq.w   .waitdone
        cmpi.b  #6,$FFD800
        beq.w   .sample
        bra.w   .out
.waitbit:
        btst    #5,$FFC337
        beq.w   .bitclear
        addq.w  #1,$FFD80A
        cmpi.w  #30000,$FFD80A
        bgt.w   .timeout
        bra.w   .out
.timeout:
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.bitclear:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CC
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        lea     $FFC340,a0
        lea     $FFD8E0,a1
        moveq   #4,d0
.p2i:   move.b  (a0)+,(a1)+
        dbra    d0,.p2i
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #4,$FFD800
        bra.w   .out
.waitdone:
        addq.w  #1,$FFD818
        cmpi.w  #900,$FFD818
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$30C3,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #159,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #$3191,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #174,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        lea     $FFC340,a0
        lea     $FFD8E8,a1
        moveq   #4,d0
.p3i:   move.b  (a0)+,(a1)+
        dbra    d0,.p3i
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #6,$FFD800
        bra.w   .out
.sample:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #856,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CE
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

# BFS solve over chunk 251 (passable classes {5,6,7,9,17,18,19,
# 25,26,27,28} or >=$23, doors passable only while their sensor
# has been stepped an odd number of times), state (x, y, sensor
# mask), from entry (1,1) to (16,17). Sensors (4,1) (1,6) (9,9)
# (19,11) (22,28) (12,24) (9,26) (25,9); doors (7,3) (28,6)
# (19,29) (15,22) (6,18) (1,23) (11,12) (14,17) ($01B4EE table).
# 461 steps; sensor step order 0,2,1,3,7,4,6,5, each once.
LEAF_PATH = ("RDRRUDRRDRRURURRRDDDLLDLLDDRRRDDLLRRUULLLUULLLLDLLLRRURRRRRR"
             "RURRUUURRRRRRDDDDLLULLDDDDDDDRRURRDRLULLDLLUUUUUUURRDRRUUURR"
             "RURRRRRDRRRRDDDLDLLLLDLLDDLDDRRRUUDDLLLUURUURRURRDDRRRDDLLDD"
             "LDLLDDRRRRRDDDDDDDDDLLULLLULLLDDRDRRDDDDDLLLUUDDRRRUUUUULLUL"
             "UURRRDRRRDRRUUUUUUUUULLDDLLLLLULLDDDDLDDLLDLDDDRRDDDDLLLUULU"
             "UUUUUULULLLDDLDDDLDURUUULLDLDDDDDDDRRRRUUURUUUDDDDDLDLLLLUUU"
             "UUUURURRRUULLULUUUULLDDDDDDLDDLLDDRDDDDDLLLUUUUUUUUURURUURUU"
             "UULLUULUUURRRDDDRRRRRRRRDRRDDLLLLDDRRRRRR")
LEAF_SENSORS = [(4, 1), (1, 6), (9, 9), (19, 11),
                (22, 28), (12, 24), (9, 26), (25, 9)]
# Repeat walk after re-entry: doors still open (chunk-cache
# sensor state persists), sensor cells avoided (stepping one
# would close its door). BFS, 201 steps, (1,1) -> (16,17).
LEAF_PATH2 = ("RDRRRRDRRURURRRRRRRRRDRRRURRRRRDRRRRDDDLDLLDDRRRDDLLDDLDLLDD"
              "RRRDDLLLLLULLDDDDLDDLLDLDDDRRDDDDLLLUULUUUUUUULULLLLLULUUUUL"
              "LDDDDDDLDDLLDDRDDDDDLLLUUUUUUUUURURUURUUUULLUULUUURRRDDDRRRR"
              "RRRRDRRDDLLLLDDRRRRRR")


def build_leaf_walk_rom(rom_path, out_dir):
    stem = "probe_leafwalk"
    src = out_dir / f"{stem}.s"
    src.write_text(LEAF_ASM)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_leaf_walk(probe_rom, out_dir, stem, max_frames=120000):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    assert len(LEAF_PATH) == 461 and len(LEAF_PATH2) == 201
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    # Closed-loop real-pad driver. Stages: settle, plain B control
    # at the entry cell, solve 1, B at the leaf, idle for the hook
    # re-entry (phase 6), settle, solve 2, B again, settle, done.
    # Each path step holds the direction until the leader twin's
    # cell equals the step target, then idles 8 frames (30 after a
    # sensor cell, so the ambient door rewrite lands).
    delta = {"U": (0, -1), "R": (1, 0), "D": (0, 1), "L": (-1, 0)}
    log, last, entry_at, grant_at, reentry_at = [], None, None, None, None
    stage, stage_f, step_i, step_f, stuck = "settle", 0, 0, 0, None
    b_retry = {}  # (stage, step_i) -> frames spent in B-retry
    b_tried = set()
    xy = (1, 1)
    sensor_steps = []
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            shot("entry")
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        ltbase = 0xFF02B4 + 52 * (ltwin % 56) if ltwin < 56 else lbase
        twin_xy = (w(r, ltbase + 0xC), w(r, ltbase + 0xE))
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, w(r, 0xFF0E98), w(r, 0xFF0E92), twin_xy,
                 bit(r, 141), bytes(r[0xC326:0xC326 + 26]).hex(),
                 bytes(r[0xC340:0xC340 + 5]).hex(),
                 s(r, 0xFFBB86), w(r, slot), s(r, slot + 10),
                 w(r, 0xFF010E), int(r[0xA7F8]))
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[1],
                        "locword": "%04X" % state[2],
                        "leader_twin_xy": state[3], "bit141": state[4],
                        "event_bitmap": state[5],
                        "items_bitmap": state[6], "buf": state[7],
                        "slot_arg0": "%04X" % state[8],
                        "slot_text": state[9],
                        "combat_flags": "%04X" % state[10],
                        "menu": state[11], "stage": stage,
                        "step_i": step_i})
            last = state
        if entry_at is not None and not bit(r, 141) and grant_at is None:
            grant_at = f
            shot("leaf")
        if phase >= 6 and reentry_at is None:
            reentry_at = f
            shot("reentry")
        if phase == 5:
            stuck = stuck or "hook timeout"
            break
        if entry_at is None:
            pad = pads[f] if f < len(pads) else ""
            md.step(pad)
            continue
        stage_f += 1
        pad = ""
        if stage == "settle":
            if stage_f > 240:
                stage, stage_f = "control_b", 0
        elif stage == "control_b":
            pad = "B" if stage_f <= 20 else ""
            if stage_f > 180:
                stage, stage_f, step_i, xy = "solve1", 0, 0, (1, 1)
        elif stage in ("solve1", "solve2"):
            path = LEAF_PATH if stage == "solve1" else LEAF_PATH2
            if step_i >= len(path):
                stage, stage_f = ("leaf_b" if stage == "solve1"
                                  else "leaf_b2"), 0
            else:
                ch = path[step_i]
                dx, dy = delta[ch]
                target = (xy[0] + dx, xy[1] + dy)
                if twin_xy == target:
                    if target in LEAF_SENSORS:
                        sensor_steps.append(
                            {"stage": stage, "step_i": step_i,
                             "sensor": LEAF_SENSORS.index(target),
                             "xy": target, "frame": f})
                    xy = target
                    step_i += 1
                    step_f = 0
                    stage, stage_f = stage + "_idle", 0
                    pad = ""
                elif twin_xy != xy:
                    stuck = ("twin at %s, expected %s or %s, step %d %s"
                             % (twin_xy, xy, target, step_i, ch))
                    break
                elif (stage, step_i) in b_retry:
                    # B facing the blocked cell (ground-item pickup,
                    # world_step_tile mode-5 arm), then retry the step.
                    # Needed once: the forged transition from the
                    # Academy carries its ev10 ground item (code 66)
                    # into the cave at (11,4), on the solve path.
                    b_retry[(stage, step_i)] += 1
                    n = b_retry[(stage, step_i)]
                    pad = "B" if n <= 20 else ""
                    if n > 120:
                        del b_retry[(stage, step_i)]
                        step_f = 0
                else:
                    pad = ch
                    step_f += 1
                    if step_f == 150 and (stage, step_i) not in b_tried:
                        b_tried.add((stage, step_i))
                        b_retry[(stage, step_i)] = 0
                    elif step_f > 900:
                        stuck = ("step %d %s to %s not taken in 900f"
                                 % (step_i, ch, target))
                        break
        elif stage in ("solve1_idle", "solve2_idle"):
            wait = 30 if xy in LEAF_SENSORS else 8
            if stage_f > wait:
                stage, stage_f, step_f = stage[:-5], 0, 0
        elif stage in ("leaf_b", "leaf_b2"):
            pad = "B" if 60 < stage_f <= 80 else ""
            if stage == "leaf_b" and stage_f == 200:
                shot("gained")
            if stage == "leaf_b" and stage_f > 300:
                stage, stage_f = "wait_reentry", 0
            elif stage == "leaf_b2" and stage_f > 600:
                break
        elif stage == "wait_reentry":
            pad = "A" if stage_f in (30, 90) else ""
            if reentry_at is not None and stage_f > 240:
                stage, stage_f, step_i, xy = "solve2", 0, 0, (1, 1)
            elif stage_f > 3000:
                stuck = "no re-entry"
                break
        md.step(pad)
    shot("end")
    r = md.ram()
    bitmaps = {}
    for name, off, ioff in [("pre_entry", 0xD820, 0xD8D0),
                            ("post_entry", 0xD840, 0xD8D8),
                            ("at_bit141_clear", 0xD860, 0xD8E0),
                            ("after_reentry", 0xD880, 0xD8E8)]:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bit141": (bm[17] >> 5) & 1,
                         "items_bitmap": bytes(r[ioff:ioff + 5]).hex()}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bit141": (bm[17] >> 5) & 1,
                        "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex()}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "grant_at": grant_at, "reentry_at": reentry_at,
             "stage": stage, "step_i": step_i, "stuck": stuck,
             "leader": w(r, 0xFFD80C), "selector": w(r, 0xFFD810),
             "code856_pre_entry": w(r, 0xFFD8C8),
             "code856_post_entry": w(r, 0xFFD8CA),
             "code856_at_bit141_clear": w(r, 0xFFD8CC),
             "code856_after_reentry_sampled": w(r, 0xFFD8CE),
             "sensor_steps": sensor_steps,
             "loc": w(r, 0xFF0E98), "locword": "%04X" % w(r, 0xFF0E92),
             "bit141": bit(r, 141),
             "chars": [{"slot": i,
                        "mode": w(r, 0xFF02B4 + 52 * i) & 0xF,
                        "id": w(r, 0xFF02B4 + 52 * i + 2),
                        "xy": (w(r, 0xFF02B4 + 52 * i + 0xC),
                               w(r, 0xFF02B4 + 52 * i + 0xE))}
                       for i in range(56)
                       if (w(r, 0xFF02B4 + 52 * i) & 0xF) != 0],
             "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex()}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "log": log}, indent=1))
    print(stem, final)
    for name, bm in bitmaps.items():
        print(name, bm)
    for e in log:
        if e["phase"] >= 1 and (e["buf"] or e["slot_text"]
                                or e["stage"] not in ("solve1", "solve2",
                                                      "solve1_idle",
                                                      "solve2_idle")):
            print(e["frame"], "phase", e["phase"], e["stage"],
                  "step", e["step_i"], e["leader_twin_xy"],
                  "bit141", e["bit141"], "items", e["items_bitmap"],
                  "arg0", e["slot_arg0"], "buf=", repr(e["buf"]),
                  "slot=", repr(e["slot_text"]))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final

# --leaf-reset: does leaving anchor 401 to the overworld reset
# chunk 251's sensors? Hook phases: 1 entered (runner toggles
# sensor 0 by real pads, returns to (1,1)); hook exits via the
# shipped transition(0,0,-1) after the leader twin stands at
# (1,1) for 180 frames having visited (4,1); 2 overworld
# (runner short/long excursion); hook re-enters via
# transition(1,174,-1) 600 frames after chunk 251's cached
# pointer ($FFA896+251*4) goes null, or after 16000 frames;
# 6 re-entered. Scratch: $FFD800 phase, $FFD804 entry delay,
# $FFD814 visited-(4,1) flag, $FFD816 evicted counter,
# $FFD818 overworld counter, $FFD81A stand counter.
LEAF_RESET_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$3191,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #174,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .incave
        cmpi.b  #2,$FFD800
        beq.w   .overworld
        bra.w   .out
.incave:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        cmpi.w  #4,$C(a0)
        bne.b   .notsensor
        cmpi.w  #1,$E(a0)
        bne.b   .notsensor
        move.w  #1,$FFD814
.notsensor:
        tst.w   $FFD814
        beq.b   .cavedone
        cmpi.w  #1,$C(a0)
        bne.b   .nostand
        cmpi.w  #1,$E(a0)
        bne.b   .nostand
        addq.w  #1,$FFD81A
        cmpi.w  #180,$FFD81A
        blt.b   .cavedone
        move.w  #$FFFF,-(a7)
        clr.w   -(a7)
        clr.w   -(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.b  #2,$FFD800
        bra.b   .cavedone
.nostand:
        clr.w   $FFD81A
.cavedone:
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.overworld:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  $FF02B2,d2
        mulu.w  #52,d2
        lea     $FF02B4,a0
        adda.l  d2,a0
        move.w  $14(a0),d2
        lea     $FF02B4,a0
        moveq   #0,d1
.fscan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.b   .fnext
        cmp.w   d2,d1
        beq.b   .fparty
        cmpi.w  #5,$1C(a0)
        ble.b   .fnext
        move.w  #5,$1C(a0)
        move.w  #5,$20(a0)
        bra.b   .fnext
.fparty:
        cmpi.w  #140,$1C(a0)
        bge.b   .fnext
        move.w  #140,$1C(a0)
        move.w  #140,$20(a0)
.fnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.b   .fscan
        movem.l (a7)+,d0-d7/a0-a6
        cmpi.w  #$FFFF,$FF0E98
        beq.b   .noexit
        btst    #0,$FF010F
        bne.b   .noexit
        addq.w  #1,$FFD820
        cmpi.w  #900,$FFD820
        blt.b   .owcount
        clr.w   $FFD820
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$FFFF,-(a7)
        clr.w   -(a7)
        clr.w   -(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        movem.l (a7)+,d0-d7/a0-a6
        bra.b   .owcount
.noexit:
        clr.w   $FFD820
.owcount:
@SHORT@
        addq.w  #1,$FFD818
        tst.l   $FFA896+1004
        bne.b   .notgone
        addq.w  #1,$FFD816
        cmpi.w  #600,$FFD816
        bge.b   .reenter
.notgone:
        cmpi.w  #@TIMEOUT@,$FFD818
        blt.w   .out
.reenter:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$3191,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #174,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #6,$FFD800
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

LEAF_DOORS = [(7, 3), (28, 6), (19, 29), (15, 22),
              (6, 18), (1, 23), (11, 12), (14, 17)]


LEAF_RESET_SHORT = """        movem.l d0-d7/a0-a6,-(a7)
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        cmpi.w  #117,$C(a0)
        bne.b   .snotback
        cmpi.w  #115,$E(a0)
        bne.b   .snotback
        move.w  #1,$FFD81C
.snotback:
        tst.w   $FFD81C
        beq.b   .sdone
        cmpi.w  #117,$C(a0)
        bne.b   .snostand
        cmpi.w  #113,$E(a0)
        bne.b   .snostand
        addq.w  #1,$FFD81E
        cmpi.w  #60,$FFD81E
        blt.b   .sdone
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .reenter
.snostand:
        clr.w   $FFD81E
.sdone:
        movem.l (a7)+,d0-d7/a0-a6
"""


def build_leaf_reset_rom(rom_path, out_dir, short=False):
    stem = "probe_leafreset_short" if short else "probe_leafreset_long"
    src = out_dir / f"{stem}.s"
    src.write_text(LEAF_RESET_ASM.replace(
        "@SHORT@", LEAF_RESET_SHORT if short else "").replace(
        "@TIMEOUT@", "3000" if short else "16000"))
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_leaf_reset(probe_roms, out_dir, stem, max_frames=60000):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def l(r, a):
        return (w(r, a) << 16) | w(r, a + 2)

    def cache(r):
        return {"slots": [w(r, 0xFFA884 + 2 * i) for i in range(4)],
                "counter": int(r[0xA894]), "count": w(r, 0xFFA880),
                "limit": w(r, 0xFFA882),
                "ptr251": "%06X" % l(r, 0xFFA896 + 251 * 4)}

    def cells(r):
        ptr = l(r, 0xFFA896 + 251 * 4)
        if not ptr:
            return {"ptr251": None, "sensors": None, "doors": None}
        def cell(xy):
            return w(r, ptr + 2 * (xy[1] * 32 + xy[0]))
        return {"ptr251": "%06X" % ptr,
                "sensors": ["%04X" % cell(xy) for xy in LEAF_SENSORS],
                "sensor_bit11": [(cell(xy) >> 11) & 1
                                 for xy in LEAF_SENSORS],
                "doors": ["%04X" % cell(xy) for xy in LEAF_DOORS],
                "door_tiles": [cell(xy) & 0x7FF for xy in LEAF_DOORS]}

    def one_run(mode):
        md = MD(str(probe_roms[mode]))

        def shot(name):
            try:
                from PIL import Image
                Image.fromarray(md.screen()).save(
                    out_dir / f"{stem}_{mode}_{name}.png")
            except Exception:
                pass

        delta = {"U": (0, -1), "R": (1, 0), "D": (0, 1), "L": (-1, 0)}
        snaps, cache_log, events = {}, [], []
        stage, stage_f, step_f = "route", 0, 0
        xy = (1, 1)
        targets = []
        exit_at = reentry_at = evict_at = None
        ow_start = None
        ow_dir, ow_stuck, ow_steps = "D", 0, []
        # (122,117) is a town anchor tile (loc 23) east of the
        # exit cell; stepping on it enters the town.
        blacklist = {(122, 117)}
        last_cache = None
        stuck = None
        for f in range(max_frames):
            r = md.ram()
            phase = int(r[0xD800])
            leader = w(r, 0xFF02B2)
            lbase = 0xFF02B4 + 52 * (leader % 56)
            ltwin = w(r, lbase + 0x14)
            ltbase = 0xFF02B4 + 52 * (ltwin % 56) if ltwin < 56 else lbase
            twin_xy = (w(r, ltbase + 0xC), w(r, ltbase + 0xE))
            leader_xy = (w(r, lbase + 0xC), w(r, lbase + 0xE))
            c = cache(r)
            if c != last_cache:
                cache_log.append({"frame": f, "stage": stage,
                                  "phase": phase, "loc": w(r, 0xFF0E98),
                                  "twin_xy": twin_xy,
                                  "leader_xy": leader_xy, **c})
                last_cache = c
            if phase >= 2 and exit_at is None:
                exit_at = f
                snaps["post_exit"] = {"frame": f, "cells": cells(r),
                                      "cache": c, "loc": w(r, 0xFF0E98),
                                      "locword": "%04X" % w(r, 0xFF0E92),
                                      "twin_xy": twin_xy,
                                      "leader_xy": leader_xy,
                                      "cam": (w(r, 0xFF0E8E),
                                              w(r, 0xFF0E90)),
                                      "saved_xy": (w(r, 0xFF0E9A),
                                                   w(r, 0xFF0E9C))}
                shot("overworld")
                print(mode, "exit", snaps["post_exit"], flush=True)
            if phase == 2 and evict_at is None and not l(r, 0xFFA896 + 251 * 4):
                evict_at = f
                events.append({"frame": f, "event": "chunk251 evicted",
                               "twin_xy": twin_xy, "leader_xy": leader_xy,
                                       "combat_flags": "%04X" % w(r, 0xFF010E),
                                       "menu": int(r[0xA7F8])})
                print(mode, "evicted at", f, twin_xy, leader_xy, flush=True)
            if phase >= 6 and reentry_at is None:
                reentry_at = f
                snaps["pre_reentry_cells"] = None  # filled from prev frame below
                shot("reentry")
            if stage == "route":
                if phase >= 1:
                    stage, stage_f = "settle", 0
                    snaps["post_entry"] = {"frame": f, "cells": cells(r),
                                           "cache": c,
                                           "loc": w(r, 0xFF0E98),
                                           "twin_xy": twin_xy}
                    print(mode, "entry", snaps["post_entry"], flush=True)
                    shot("entry")
                else:
                    md.step(pads[f] if f < len(pads) else "")
                    continue
            stage_f += 1
            pad = ""
            if stage == "settle":
                if stage_f == 240:
                    snaps["pre_toggle"] = {"frame": f, "cells": cells(r),
                                           "cache": c}
                    print(mode, "pre_toggle", snaps["pre_toggle"],
                          flush=True)
                    # (3,1) is blocked; sensor 0 via leaf-path prefix
                    targets = [(2, 1), (2, 2), (3, 2), (4, 2), (4, 1)]
                    stage, stage_f, step_f = "to_sensor", 0, 0
            elif stage in ("to_sensor", "back"):
                if not targets:
                    if stage == "to_sensor":
                        snaps["post_toggle"] = {
                            "frame": f, "cells": cells(r), "cache": c,
                            "twin_xy": twin_xy}
                        print(mode, "post_toggle", snaps["post_toggle"],
                              flush=True)
                        shot("toggled")
                        targets = [(4, 2), (3, 2), (2, 2), (2, 1), (1, 1)]
                        stage, stage_f, step_f = "back", 0, 0
                    else:
                        snaps["pre_exit"] = {"frame": f, "cells": cells(r),
                                             "cache": c,
                                             "twin_xy": twin_xy}
                        print(mode, "pre_exit", snaps["pre_exit"],
                              flush=True)
                        stage, stage_f = "wait_exit", 0
                else:
                    target = targets[0]
                    if twin_xy == target:
                        targets.pop(0)
                        xy = target
                        step_f = 0
                        stage, stage_f = stage + "_idle", 0
                    elif twin_xy != xy:
                        stuck = "twin %s expected %s/%s" % (twin_xy, xy,
                                                            target)
                        break
                    else:
                        pad = [k for k, v in delta.items()
                               if (xy[0] + v[0], xy[1] + v[1]) == target][0]
                        step_f += 1
                        if step_f > 900:
                            stuck = "step to %s not taken" % (target,)
                            break
            elif stage in ("to_sensor_idle", "back_idle"):
                if stage_f > 30:
                    stage, stage_f, step_f = stage[:-5], 0, 0
            elif stage == "wait_exit":
                if exit_at is not None and stage_f > 240:
                    ow_start = leader_xy
                    xy = leader_xy
                    stage, stage_f, step_f = "overworld", 0, 0
                    print(mode, "overworld start twin", twin_xy,
                          "leader", leader_xy, "loc", w(r, 0xFF0E98),
                          flush=True)
                elif stage_f > 3000:
                    stuck = "no exit"
                    break
            elif stage == "overworld":
                if phase == 2 and w(r, 0xFF0E98) not in (0xFFFF, 174):
                    if not events or events[-1].get("battle_loc") != w(r, 0xFF0E98):
                        events.append({"frame": f, "event": "battle",
                                       "battle_loc": w(r, 0xFF0E98),
                                       "leader_xy": leader_xy,
                                       "combat_flags": "%04X" % w(r, 0xFF010E),
                                       "menu": int(r[0xA7F8])})
                        print(mode, "battle loc", w(r, 0xFF0E98),
                              "frame", f, flush=True)
                        blacklist.add(leader_xy)
                        shot("contact%d" % w(r, 0xFF0E98))
                    if w(r, 0xFF010E) & 1:
                        pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
                    else:
                        pad = "A" if f % 40 < 20 else ""
                elif reentry_at is not None:
                    snaps["post_reentry"] = {"frame": f,
                                             "cells": cells(r),
                                             "cache": c,
                                             "loc": w(r, 0xFF0E98),
                                             "twin_xy": twin_xy}
                    stage, stage_f = "settle2", 0
                elif mode == "short" and len(ow_steps) >= 4:
                    pad = ""  # idle to hook timeout re-entry
                else:
                    # Closed-loop cell walk. Short: D,D,U,U from the
                    # exit cell. Long: keep heading ow_dir, rotating
                    # R->D->L->U whenever a step is not taken in
                    # 150 frames; stop once chunk 251 is evicted.
                    if mode == "short":
                        want = "DDUU"[len(ow_steps)]
                    elif evict_at is not None:
                        want = None
                    else:
                        want = ow_dir
                        for _ in range(4):
                            dx, dy = delta[want]
                            if (xy[0] + dx, xy[1] + dy) not in blacklist:
                                break
                            want = "DLUR"[("DLUR".index(want) + 1) % 4]
                        ow_dir = want
                    if want is None:
                        pad = ""
                    else:
                        dx, dy = delta[want]
                        target = (xy[0] + dx, xy[1] + dy)
                        if leader_xy == target:
                            ow_steps.append({"dir": want, "xy": target,
                                             "frame": f})
                            xy = target
                            ow_dir = "D"  # south preference
                            step_f = 0
                            stage, stage_f = "overworld_idle", 0
                        elif leader_xy != xy:
                            # Overworld step landed elsewhere:
                            # adopt and log.
                            events.append({"frame": f,
                                           "event": "ow leader jump",
                                           "from": xy, "to": leader_xy,
                                           "want": want})
                            xy = leader_xy
                            ow_steps.append({"dir": want, "xy": xy,
                                             "frame": f})
                            step_f = 0
                            stage, stage_f = "overworld_idle", 0
                        else:
                            pad = want
                            step_f += 1
                            if step_f > 70:
                                if mode == "long":
                                    ow_dir = "DLUR"[("DLUR".index(ow_dir)
                                                     + 1) % 4]
                                    events.append(
                                        {"frame": f,
                                         "event": "ow rotate to " + ow_dir,
                                         "xy": xy})
                                else:
                                    stuck = "short ow step %s stuck" % want
                                    break
                                step_f = 0
            elif stage == "overworld_idle":
                if reentry_at is not None:
                    stage, stage_f = "overworld", 0
                elif stage_f > 8:
                    stage, stage_f, step_f = "overworld", 0, 0
            elif stage == "settle2":
                if stage_f == 600:
                    snaps["post_reentry_settled"] = {
                        "frame": f, "cells": cells(r), "cache": c,
                        "loc": w(r, 0xFF0E98), "twin_xy": twin_xy}
                    print(mode, "post_reentry",
                          snaps["post_reentry_settled"], flush=True)
                    shot("end")
                    break
            # Snapshot cells on the last overworld frame we see.
            if phase == 2:
                snaps["last_overworld"] = {"frame": f, "cells": cells(r),
                                           "cache": c, "twin_xy": twin_xy,
                                           "leader_xy": leader_xy,
                                           "loc": w(r, 0xFF0E98)}
            md.step(pad)
        r = md.ram()
        result = {"mode": mode, "frames": md.n, "phase": int(r[0xD800]),
                  "stuck": stuck, "stage": stage,
                  "exit_at": exit_at, "evict_at": evict_at,
                  "reentry_at": reentry_at, "ow_start": ow_start,
                  "ow_steps": ow_steps, "events": events,
                  "snaps": snaps, "cache_log": cache_log}
        print(mode, "done frames", md.n, "exit", exit_at, "evict",
              evict_at, "reentry", reentry_at, "ow_steps",
              len(ow_steps), "stuck", stuck, flush=True)
        return result

    results = [one_run("short"), one_run("long")]
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"results": results}, indent=1, default=str))
    for res in results:
        print(res["mode"], "exit", res["exit_at"], "evict",
              res["evict_at"], "reentry", res["reentry_at"],
              "ow_steps", len(res["ow_steps"]), "stuck", res["stuck"])
        for name in ("pre_toggle", "post_toggle", "pre_exit",
                     "post_exit", "last_overworld",
                     "post_reentry_settled"):
            snap = res["snaps"].get(name)
            if snap:
                print(" ", name, snap["frame"], snap["cells"],
                      snap["cache"])
    return results


# --darius-walk: forged entry to anchor 392 nibble 3 (dest 170,
# room 170 Fount of Heaven interior; $FF0E92=$3188) through the
# shipped transition, then real pads only. Template 424 (Darius,
# spawnlist [110,114,117,127,138,143]) is gated by event bit 144
# (init SET), so the plain run should spawn him at (15,9) and
# --clear-event-bit 144 is the absent-Darius control (labelled
# forged clear BEFORE entry; the shipped clearer is
# npc_attitude_adjust after beating him). Runner: closed-loop
# walk north from placement (15,30) to (15,10), C (TALK) facing
# Darius, A/B/C rotation to dismiss. Plain expectation from the
# static pinning: greeting 666 (rec570), case-7 monologue
# 667-679 ($1A520), op-0 ($1A588) combat_battle_end into battle.
# Control: walk north past Y=20 (step-event case 6, $FF013E=6,
# bit 144 clear) and log whatever fires (spell effect 9 / text
# 1121 per static pinning). --darius-victory additionally forges
# battle HP (leader twin 500, Darius-group type-4 chars 1;
# labelled), waits out the battle for the
# shipped return to loc 170, hook re-enters anchor 392, and the
# runner walks north past Y=20 again (post-victory room-170
# state: Darius respawn? step greeting?).
# Scratch: $FFD802 template-424 slot, $FFD806 twin (+2=110) slot,
# $FFD80C leader, $FFD80E twin via +$14, $FFD810 selector,
# $FFD812 timeout flag, $FFD814 template-424 slot at script
# end / after re-entry, $FFD81A twin portrait byte (+$16),
# $FFD81C selector +$27, $FFD81E twin +$27, $FFD8C0 twin
# x/y/+$20/+$22, $FFD8C8 twin slot after re-entry, $FFD8CA
# leader HP before forge, $FFD8CC enemies weakened count;
# bitmaps $FFD820 pre-entry, $FFD840 post-entry, $FFD860 at
# script start, $FFD880 at script end, $FFD8A0 after re-entry.
DARIUS_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        move.w  #$FFFF,-(a7)
        clr.w   -(a7)
        clr.w   -(a7)
        jsr     $01DA6C
        lea     6(a7),a7
@DOORBIT@@CLEARBIT@        move.w  #$3188,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #170,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next
        cmpi.w  #424,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found: move.w  d1,$FFD802
        move.w  $14(a0),$FFD80E
        lea     $FF02B4,a0
        moveq   #0,d1
.scan2: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.w   .next2
        cmpi.w  #110,2(a0)
        beq.w   .found2
.next2: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan2
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found2: move.w d1,$FFD806
        move.w  $C(a0),$FFD8C0
        move.w  $E(a0),$FFD8C2
        move.w  $20(a0),$FFD8C4
        move.w  $22(a0),$FFD8C6
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        move.w  $FFD810,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81C
        cmpi.w  #$FFFF,$FFD806
        beq.w   .nobit
        move.w  $FFD806,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $16(a0),d0
        move.w  d0,$FFD81A
        moveq   #0,d0
        move.b  $27(a0),d0
        move.w  d0,$FFD81E
.nobit:
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
@FORGE@        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitstart
        cmpi.b  #6,$FFD800
        beq.w   .reenter
        cmpi.b  #3,$FFD800
        beq.w   .waitend
        cmpi.b  #4,$FFD800
        beq.w   .waitdone
        bra.w   .out
.waitstart:
        cmpi.l  #$01A520,$FFC384
        bhs.w   .started
        addq.w  #1,$FFD80A
        cmpi.w  #30000,$FFD80A
        bgt.w   .timeout
        bra.w   .out
.timeout:
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.started:
        move.b  #3,$FFD800
        move.w  $FF02A2,$FFD808
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p2:    move.b  (a0)+,(a1)+
        dbra    d0,.p2
        bra.w   .out
.waitend:
        cmpi.l  #$01A590,$FFC384
        bhs.w   .ended
        addq.w  #1,$FFD816
        cmpi.w  #30000,$FFD816
        bgt.w   .timeout
        bra.w   .out
.ended:
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FF02B4,a0
        moveq   #0,d1
.escan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .enext
        cmpi.w  #424,2(a0)
        beq.w   .efound
.enext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .escan
        move.w  #$FFFF,d1
.efound: move.w d1,$FFD814
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #4,$FFD800
        bra.w   .out
.waitdone:
@WAITDONE@        bra.w   .out
.reenter:
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$3188,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #170,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .rnext
        cmpi.w  #424,2(a0)
        beq.w   .rfound
.rnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan
        move.w  #$FFFF,d1
.rfound: move.w d1,$FFD814
        lea     $FF02B4,a0
        moveq   #0,d1
.rscan2: move.w (a0),d0
        andi.w  #$F,d0
        cmpi.w  #4,d0
        bne.w   .rnext2
        cmpi.w  #110,2(a0)
        beq.w   .rfound2
.rnext2: lea    52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rscan2
        move.w  #$FFFF,d1
.rfound2: move.w d1,$FFD8C8
        lea     $FFC326,a0
        lea     $FFD8A0,a1
        moveq   #25,d0
.p4:    move.b  (a0)+,(a1)+
        dbra    d0,.p4
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #7,$FFD800
        bra.w   .out
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""


# Darius group is 6 chars; HP 140 / enemy 5 (Yoppa values) still
# loses (observed: killed in battle), so forge harder, labelled.
DARIUS_FORGE = YOPPA_FORGE.replace("#140", "#500")
DARIUS_WAITDONE_PLAIN = YOPPA_WAITDONE_PLAIN.replace("#120", "#300")
# Victory: phase 4 waits out the battle (loc 80) for the shipped
# return to loc 170, settles 900 frames, then phase 6 re-enters.
# Battle setup resets HP (leader twin entered battle at 140
# despite the 500 forge, observed), so the victory forge is
# continuous in phase 4: Darius-group type-4 chars (+$27 = 2,
# template slot) held at HP 1, leader twin held at HP 500.
DARIUS_HOLD = ("        movem.l d0-d1/a0,-(a7)\n"
               "        lea     $FF02B4,a0\n"
               "        moveq   #0,d1\n"
               ".hscan: move.w  (a0),d0\n"
               "        andi.w  #$F,d0\n"
               "        cmpi.w  #4,d0\n"
               "        bne.w   .hnext\n"
               "        cmp.b   #2,$27(a0)\n"
               "        bne.w   .hnext\n"
               "        move.w  #1,$1C(a0)\n"
               ".hnext: lea     52(a0),a0\n"
               "        addq.w  #1,d1\n"
               "        cmpi.w  #56,d1\n"
               "        blt.w   .hscan\n"
               "        move.w  $FFD810,d0\n"
               "        mulu.w  #52,d0\n"
               "        lea     $FF02B4,a0\n"
               "        adda.l  d0,a0\n"
               "        move.w  #500,$1C(a0)\n"
               "        movem.l (a7)+,d0-d1/a0\n")
DARIUS_WAITDONE_VICTORY = DARIUS_HOLD + YOPPA_WAITDONE_VICTORY.replace(
    "cmpi.w  #159,$FF0E98", "cmpi.w  #170,$FF0E98").replace(
    "#900,$FFD818", "#300,$FFD818").replace(
    "move.b  #6,$FFD800", "move.b  #5,$FFD800").replace(
    "#5,$1C(a0)", "#1,$1C(a0)").replace("#5,$20(a0)", "#1,$20(a0)")


def build_darius_walk_rom(rom_path, out_dir, clear_event_bit=None,
                          victory=False):
    stem = "probe_dariusvictory" if victory else "probe_dariuswalk"
    if clear_event_bit is not None and not victory:
        stem += f"_nobit{clear_event_bit}"
    # Bit 143 (Holy Seal door) is set before entry, as the shipped
    # gate leaves it, so the entry repaint paints tile 275 (road)
    # at (15,27) instead of 274 (closed door); labelled forged.
    # --clear-event-bit 143 skips the set and clears it instead:
    # the closed-door control.
    asm = DARIUS_ASM.replace(
        "@DOORBIT@",
        "" if clear_event_bit == 143 else
        "        ori.b   #$80,$FFC337\n")
    asm = asm.replace(
        "@CLEARBIT@",
        "" if clear_event_bit is None else
        "        andi.b  #$%02X,$%06X\n"
        % (~(1 << (clear_event_bit & 7)) & 0xFF,
           0xFFC326 + (clear_event_bit >> 3)))
    asm = asm.replace("@FORGE@", DARIUS_FORGE if victory else "")
    asm = asm.replace("@WAITDONE@", DARIUS_WAITDONE_VICTORY if victory
                      else DARIUS_WAITDONE_PLAIN)
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_darius_walk(probe_rom, out_dir, stem, max_frames=60000,
                    victory=False, clear_event_bit=None):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    def chars(r):
        return [{"slot": i, "mode": w(r, 0xFF02B4 + 52 * i) & 0xF,
                 "id": w(r, 0xFF02B4 + 52 * i + 2),
                 "xy": (w(r, 0xFF02B4 + 52 * i + 0xC),
                        w(r, 0xFF02B4 + 52 * i + 0xE)),
                 "hp": w(r, 0xFF02B4 + 52 * i + 0x1C),
                 "plus27": int(r[0x02B4 + 52 * i + 0x27]),
                 "plus16": int(r[0x02B4 + 52 * i + 0x16])}
                for i in range(56)
                if (w(r, 0xFF02B4 + 52 * i) & 0xF) != 0]

    control = clear_event_bit == 144
    # Closed-loop real-pad driver. Stages: settle, walk north to
    # target_y (10 = adjacent to Darius at (15,9); 5 in the
    # control / post-victory walk, past the Y<=20 step event),
    # select (C), dismiss (A/B/C rotation). Victory adds the
    # battle wait, hook re-entry (phase 7) and a second north
    # walk. A walk stage ends on target, on the script starting
    # (proximity selection), or after 600 frames without the
    # twin's y decreasing (blocked; recorded, not forced).
    log, last, entry_at, done_at, done_r = [], None, None, None, None
    entry_chars, reentry_chars = None, None
    stage, stage_f = "settle", 0
    last_y, last_y_f, select_tries = None, 0, 0
    # Column 15 is walled at rows 11-20 (tiles 504/508); the
    # Darius chamber (rows 5-10) is reached via the west column
    # x=10 (tile 510 at (10,11) is walkable floor, to verify).
    waypoints = [(15, 5)] if control else [(15, 26), (10, 26),
                                           (10, 10), (15, 10)]
    wp_i, wp_dist, wp_f = 0, None, 0
    battle_at, victory_at, reentry_at = None, None, None
    ending_at, ending_loc_at = None, None
    seen_texts = []
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            shot("entry")
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
        buf = s(r, 0xFFBB86)
        if buf and (not seen_texts or seen_texts[-1] != buf):
            seen_texts.append(buf)
        if ptr >= 0x1A520 and stage in ("settle", "walk1", "select"):
            shot("greeting")
            stage, stage_f = "dismiss", 0
        if w(r, 0xFF0E98) == 80 and battle_at is None and entry_at is not None:
            battle_at = f
            shot("battle")
        if victory and battle_at is not None and w(r, 0xFF0E98) == 170 \
                and victory_at is None:
            victory_at = f
            shot("victory")
        if w(r, 0xFF013C) == 9 and stage in ("walk1", "walk2",
                                             "dismiss") \
                and entry_at is not None:
            # Step-event case 6 fired: spell effect 9, then
            # scene_draw ($17B88) plays the ending (Book of Buc
            # scroll, pictures, credits) and play resumes at the
            # Academy. It waits for button presses at picture
            # stages; the ending stage taps A.
            if ending_at is None:
                ending_at = f
            ending_loc_at = None
            shot("ending0")
            stage, stage_f = "ending", 0
        if phase >= 7 and reentry_at is None:
            reentry_at = f
            reentry_chars = chars(r)
            shot("reentry")
            stage, stage_f, last_y, last_y_f = "settle2", 0, None, f
            waypoints, wp_i, wp_dist = [(15, 5)], 0, None
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        ltbase = 0xFF02B4 + 52 * (ltwin % 56) if ltwin < 56 else lbase
        dtwin = w(r, 0xFFD806)
        dtbase = 0xFF02B4 + 52 * dtwin if dtwin < 56 else lbase
        twin_xy = (w(r, ltbase + 0xC), w(r, ltbase + 0xE))
        state = (phase, stage, buf, idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF02A6),
                 w(r, 0xFF02A2), w(r, 0xFF0E98), w(r, 0xFF0E92), ptr,
                 w(r, 0xFF0110), int(r[0x02A5]), w(r, 0xFF02A0),
                 w(r, 0xFF00AE), w(r, 0xFF010E), leader,
                 int(r[lbase - 0xFF0000 + 0x29]), twin_xy,
                 (w(r, dtbase + 0xC), w(r, dtbase + 0xE)) if dtwin < 56 else (-1, -1),
                 w(r, ltbase + 0x1C),
                 w(r, dtbase + 0x1C) if dtwin < 56 else -1,
                 int(r[0xA7F8]), w(r, 0xFF013E), w(r, 0xFF0140),
                 w(r, 0xFF013C), w(r, 0xFFC41C),
                 bytes(r[0xC340:0xC340 + 5]).hex(), w(r, 0xFFC410),
                 w(r, 0xFFC40C), w(r, 0xFFC40E), w(r, 0xFFC40A),
                 bit(r, 143), bit(r, 144),
                 w(r, lbase + 0x2E), w(r, lbase + 0x1A),
                 w(r, lbase + 0x2A))
        if state != last:
            log.append({"frame": f, "phase": phase, "stage": stage,
                        "loc": state[9], "locword": "%04X" % state[10],
                        "ptr": "%06X" % ptr,
                        "FF0110": "%04X" % state[12],
                        "FF013E": state[24], "FF0140": "%04X" % state[25], "FF013C": state[26],
                        "FFC41C": state[27],
                        "FF02A5": state[13], "FF02A0": state[14],
                        "FF02A6": state[7], "FF02A2": "%04X" % state[8],
                        "bit143": state[33], "bit144": state[34],
                        "ring_idx": idx, "slot_arg0": "%04X" % state[4],
                        "mode": "%04X" % state[15],
                        "combat_flags": "%04X" % state[16],
                        "leader": state[17], "leader_plus29": state[18],
                        "leader_twin_xy": state[19],
                        "darius_twin_xy": state[20],
                        "leader_twin_hp": state[21],
                        "darius_twin_hp": state[22], "menu": state[23],
                        "items_bitmap": state[28],
                        "enemy_reward": state[29],
                        "battle_gold_total": state[30],
                        "battle_xp_total": state[31],
                        "battle_won_flag": state[32],
                        "leader_plus2e": "%04X" % state[35],
                        "leader_xp": state[36], "leader_gold": state[37],
                        "slot_text": state[5], "buf": buf,
                        "event_bitmap": state[6]})
            last = state
        if phase == 5 and done_at is None:
            done_at = f
            done_r = bytes(r)
        if done_at is not None and f > done_at + 300 \
                and (ending_at is None or ending_loc_at is not None):
            if ending_loc_at is not None:
                done_r = bytes(r)
            break
        if "killed in battle" in buf:
            done_r = bytes(r)
            break
        if entry_at is None:
            pad = pads[f] if f < len(pads) else ""
            md.step(pad)
            continue
        stage_f += 1
        pad = ""
        target_y = 5 if (control or stage in ("settle2", "walk2",
                                              "dismiss2")) else 10
        if stage in ("settle", "settle2"):
            if stage_f > 240:
                if stage == "settle":
                    entry_chars = chars(r)
                stage = "walk1" if stage == "settle" else "walk2"
                stage_f, last_y, last_y_f = 0, twin_xy[1], f
        elif stage in ("walk1", "walk2"):
            if wp_i >= len(waypoints):
                stage = "dismiss2" if stage == "walk2" else (
                    "dismiss" if control else "face")
                stage_f = 0
                shot("north")
            else:
                tx, ty = waypoints[wp_i]
                dist = abs(twin_xy[0] - tx) + abs(twin_xy[1] - ty)
                if wp_dist is None or dist < wp_dist:
                    wp_dist, wp_f = dist, f
                if twin_xy == (tx, ty):
                    wp_i += 1
                    wp_dist = None
                elif f - wp_f > 600:
                    # Blocked (wall / group member / step freeze).
                    log.append({"frame": f, "phase": phase,
                                "stage": stage,
                                "blocked_at": twin_xy,
                                "waypoint": (tx, ty), "buf": buf})
                    wp_i = len(waypoints)
                elif w(r, 0xFF0110) != 0:
                    pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
                elif twin_xy[0] != tx:
                    pad = "R" if tx > twin_xy[0] else "L"
                else:
                    pad = "D" if ty > twin_xy[1] else "U"
        elif stage == "face":
            # Last waypoint move is east; tap north (blocked by
            # Darius at (15,9)) so the scan-ahead faces him.
            pad = "U" if stage_f <= 20 else ""
            if stage_f > 80:
                stage, stage_f = "select", 0
        elif stage == "select":
            pad = "C" if stage_f <= 30 else ""
            if stage_f > 240:
                select_tries += 1
                if select_tries >= 3:
                    stage, stage_f = "dismiss", 0
                else:
                    stage_f = 0
        elif stage == "dismiss":
            # A/B/C dismisses messages; after the script ends it
            # would pick TALK-menu topics instead, so idle then
            # (except answering the battle in the victory run).
            if ptr >= 0x1A590 and w(r, 0xFF0E98) != 80:
                pad = ""
            else:
                pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
            if control and stage_f > 1200:
                done_r = bytes(r)
                break
            if victory and victory_at is not None:
                pad = ""  # idle through the post-battle settle
        elif stage == "ending":
            pad = "A" if stage_f % 300 < 20 else ""
            if stage_f and stage_f % 900 == 0:
                shot("ending%d" % stage_f)
            if w(r, 0xFF0E98) != 170 and ending_loc_at is None \
                    and stage_f > 600:
                ending_loc_at = f
                shot("ending_return")
            if ending_loc_at is not None and f - ending_loc_at > 600:
                done_r = bytes(r)
                break
            if stage_f > 30000:
                done_r = bytes(r)
                break
        elif stage == "dismiss2":
            pad = "ABC"[(f // 40) % 3] if f % 40 < 20 else ""
            if stage_f > 1200:
                done_r = bytes(r)
                break
        md.step(pad)
    shot("end")
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    bm_offs = [("pre_entry", 0xD820), ("post_entry", 0xD840),
               ("at_script_start", 0xD860), ("at_script_end", 0xD880)]
    if victory:
        bm_offs.append(("after_reentry", 0xD8A0))
    for name, off in bm_offs:
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bit143": (bm[17] >> 7) & 1,
                         "bit144": (bm[18] >> 0) & 1}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bit143": (bm[17] >> 7) & 1,
                        "bit144": bm[18] & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8), "text": s(r, slot + 10)})
    party = []
    for i in range(6):
        pidx = w(r, 0xFF0E82 + 2 * i)
        base = 0xFF02B4 + 52 * pidx
        party.append({"slot": i, "char": pidx, "id": w(r, base + 2),
                      "xp": w(r, base + 0x1A), "hp": w(r, base + 0x1C),
                      "gold": w(r, base + 0x2A)})
    final = {"frames": md.n, "phase": int(r[0xD800]), "stage": stage,
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "battle_at": battle_at, "victory_at": victory_at,
             "ending_at": ending_at, "ending_loc_at": ending_loc_at,
             "reentry_at": reentry_at, "select_tries": select_tries,
             "darius424_slot": w(r, 0xFFD802),
             "darius_twin_slot": w(r, 0xFFD806),
             "leader": w(r, 0xFFD80C),
             "darius_twin_via_plus14": w(r, 0xFFD80E),
             "selector": w(r, 0xFFD810),
             "twin_portrait_byte": w(r, 0xFFD81A),
             "selector_plus27": w(r, 0xFFD81C),
             "twin_plus27": w(r, 0xFFD81E),
             "twin_x": w(r, 0xFFD8C0), "twin_y": w(r, 0xFFD8C2),
             "twin_plus20": w(r, 0xFFD8C4), "twin_plus22": w(r, 0xFFD8C6),
             "FF02A2_at_script_start": "%04X" % w(r, 0xFFD808),
             "darius424_slot_at_end_or_reentry": w(r, 0xFFD814),
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16) | w(r, 0xFFC386)),
             "FF0110": "%04X" % w(r, 0xFF0110),
             "FF013E": w(r, 0xFF013E), "FF0140": "%04X" % w(r, 0xFF0140),
             "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "mode": "%04X" % w(r, 0xFF00AE),
             "combat_flags": "%04X" % w(r, 0xFF010E),
             "FF02A0": w(r, 0xFF02A0), "FF02A5": int(r[0x02A5]),
             "FF02A2": "%04X" % w(r, 0xFF02A2), "FF02A6": w(r, 0xFF02A6),
             "items_bitmap": bytes(r[0xC340:0xC340 + 5]).hex(),
             "enemy_reward": w(r, 0xFFC410),
             "battle_gold_total": w(r, 0xFFC40C),
             "battle_xp_total": w(r, 0xFFC40E),
             "battle_won_flag": w(r, 0xFFC40A),
             "bit143": bit(r, 143), "bit144": bit(r, 144),
             "darius_twin_slot_after_reentry": w(r, 0xFFD8C8),
             "leader_twin_hp_before_forge": w(r, 0xFFD8CA),
             "enemies_weakened": w(r, 0xFFD8CC),
             "leader_plus2e": "%04X" % w(r, 0xFF02B4 + 52 * (w(r, 0xFF02B2) % 56) + 0x2E),
             "seen_texts": seen_texts,
             "entry_chars": entry_chars, "reentry_chars": reentry_chars,
             "final_chars": chars(r)}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "party": party, "log": log}, indent=1))
    print(stem, {k: v for k, v in final.items()
                 if k not in ("seen_texts", "entry_chars",
                              "reentry_chars", "final_chars")})
    print("party", party)
    for name, bm in bitmaps.items():
        print(name, bm)
    print("entry_chars", entry_chars)
    if reentry_chars is not None:
        print("reentry_chars", reentry_chars)
    for t in seen_texts:
        print("text:", repr(t))
    for e in log:
        if e.get("phase", 0) >= 1 and (e.get("buf") or "blocked_at" in e
                                       or e.get("stage") not in
                                       ("walk1", "walk2")):
            print(e["frame"], "phase", e["phase"], e.get("stage"),
                  "ptr", e.get("ptr"), "lock", e.get("FF0110"),
                  "02A0", e.get("FF02A0"), "A5", e.get("FF02A5"),
                  "bit144", e.get("bit144"), "arg0", e.get("slot_arg0"),
                  "loc", e.get("loc"), "mode", e.get("mode"),
                  "flags", e.get("combat_flags"),
                  "leader+29", e.get("leader_plus29"),
                  e.get("leader_twin_xy"), e.get("darius_twin_xy"),
                  "hp", e.get("leader_twin_hp"), e.get("darius_twin_hp"),
                  "menu", e.get("menu"), "FF013E", e.get("FF013E"),
                  "FF0140", e.get("FF0140"),
                  "blocked", e.get("blocked_at"), "buf=", repr(e.get("buf")))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final



# --seal-use: forged entry to anchor 392 nibble 3 (dest 170)
# with bit 143 clear (closed door), forged code-861 grant
# and optional leader ring-bit forge, then real pads only:
# START > Inven > Items > H Seal (minor 29) > B (USE).
# Scratch: $FFD802 template-424 slot, $FFD806 twin slot,
# $FFD80C leader, $FFD810 selector, $FFD812 timeout flag,
# $FFD8C8/$FFD8CA seal count pre/post grant,
# $FFD8CC/$FFD8CE ring count pre/post forge,
# $FFD8D0/$FFD8D2 leader +$2E pre/post forge,
# bitmaps $FFD820 pre-entry, $FFD840 post-entry,
# items bitmap $FFD8E0 pre, $FFD8E8 post (8 bytes each).
SEAL_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        clr.w   $FFD80A
        clr.w   $FFD812
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        lea     $FFC340,a0
        lea     $FFD8E0,a1
        moveq   #7,d0
.prei:  move.b  (a0)+,(a1)+
        dbra    d0,.prei
        move.w  #861,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8C8
        clr.w   $FFD8D4
        clr.w   $FFD8D6
.ring1: move.w  $FFD8D4,d0
        add.w   #640,d0
        move.w  d0,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        add.w   d0,$FFD8D6
        addq.w  #1,$FFD8D4
        cmpi.w  #11,$FFD8D4
        blt.w   .ring1
        move.w  $FFD8D6,$FFD8CC
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $2E(a0),$FFD8D0
        move.w  #$FFFF,-(a7)
        clr.w   -(a7)
        clr.w   -(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        andi.b  #$7F,$FFC337
@GRANT@@RINGS@        move.w  #861,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CA
        clr.w   $FFD8D4
        clr.w   $FFD8D6
.ring2: move.w  $FFD8D4,d0
        add.w   #640,d0
        move.w  d0,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        add.w   d0,$FFD8D6
        addq.w  #1,$FFD8D4
        cmpi.w  #11,$FFD8D4
        blt.w   .ring2
        move.w  $FFD8D6,$FFD8CE
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $2E(a0),$FFD8D2
        lea     $FFC340,a0
        lea     $FFD8E8,a1
        moveq   #7,d0
.posti: move.b  (a0)+,(a1)+
        dbra    d0,.posti
        move.w  #$3188,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #170,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FF02B4,a0
        moveq   #0,d1
.scan:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .next
        cmpi.w  #424,2(a0)
        beq.w   .found
.next:  lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .scan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.found: move.w  d1,$FFD802
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        bne.w   .out
        addq.w  #1,$FFD80A
        cmpi.w  #30000,$FFD80A
        blt.w   .out
        move.w  #1,$FFD812
        move.b  #5,$FFD800
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

SEAL_GRANT = ("        move.w  #1,-(a7)\n"
              "        move.w  #1,-(a7)\n"
              "        move.w  #861,-(a7)\n"
              "        move.w  $FF02B2,-(a7)\n"
              "        jsr     $02BBD2\n"
              "        lea     8(a7),a7\n")


def build_seal_use_rom(rom_path, out_dir, rings=None, no_seal=False):
    stem = "probe_sealuse"
    if rings is not None:
        stem += f"_rings{rings}"
    if no_seal:
        stem += "_noseal"
    asm = SEAL_ASM.replace("@GRANT@", "" if no_seal else SEAL_GRANT)
    if rings is None:
        ring_asm = ""
    else:
        # Bitmap byte 0 is the +$2E word's HIGH byte (big-endian
        # RAM), byte 1 its low byte: N ring bits are word
        # ((mask & $FF) << 8) | (mask >> 8), e.g. 11 -> $FF07.
        bits = (1 << rings) - 1
        mask = ((bits & 0xFF) << 8) | (bits >> 8)
        ring_asm = ("        move.w  $FF02B2,d0\n"
                    "        mulu.w  #52,d0\n"
                    "        lea     $FF02B4,a0\n"
                    "        adda.l  d0,a0\n"
                    f"        ori.w   #${mask:04X},$2E(a0)\n")
    asm = asm.replace("@RINGS@", ring_asm)
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_seal_use(probe_rom, out_dir, stem, max_frames=60000,
                 rings=None, no_seal=False):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    def door_cell(r):
        buf = (w(r, 0xFFA896 + 4 * 247) << 16) | w(r, 0xFFA896 + 4 * 247 + 2)
        if 0xFF0000 <= buf < 0x1000000 - 2 * (27 * 32 + 15):
            return w(r, buf + 2 * (27 * 32 + 15))
        return -1

    def twin_xy(r):
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        if ltwin >= 56:
            return (-1, -1)
        ltbase = 0xFF02B4 + 52 * ltwin
        return (w(r, ltbase + 0xC), w(r, ltbase + 0xE))

    def menu_state(r):
        return {"A7F8": int(r[0xA7F8]), "BB6C": int(r[0xBB6C]),
                "BB6F": int(r[0xBB6F]), "BB70": int(r[0xBB70]),
                "BB72": "%04X" % w(r, 0xFFBB72),
                "BB82": "%06X" % ((w(r, 0xFFBB82) << 16) | w(r, 0xFFBB84)),
                "00AC": w(r, 0xFF00AC), "bit143": bit(r, 143),
                "door_tile": door_cell(r) & 0x1FF,
                "door_word": "%04X" % (door_cell(r) & 0xFFFF),
                "twin_xy": twin_xy(r), "buf": s(r, 0xFFBB86)}

    events = []

    def tap(btn, n=20, idle=120):
        for _ in range(n):
            yield btn
        for _ in range(idle):
            yield ""

    def menu_cycle(tag, pick=True):
        yield from tap("S", 20, 150)
        shot(tag + "_main")
        events.append({"event": tag + "_main", "frame": md.n,
                       **menu_state(md.ram())})
        yield from tap("B", 20, 150)          # Inven -> INVEN
        shot(tag + "_inven")
        events.append({"event": tag + "_inven", "frame": md.n,
                       **menu_state(md.ram())})
        yield from tap("D", 6, 90)            # highlight Items
        yield from tap("B", 20, 200)          # Items -> USE list
        shot(tag + "_uselist")
        r = md.ram()
        items = bytes(r[0xC340:0xC340 + 8])
        owned = [m for m in range(33)
                 if (items[m >> 3] >> (m & 7)) & 1]
        events.append({"event": tag + "_uselist", "frame": md.n,
                       "owned_minors": owned,
                       "items_bitmap": items.hex(), **menu_state(r)})
        if not pick:
            for i in range(5):                # try to reach past end
                yield from tap("D", 6, 60)
            shot(tag + "_uselist_down5")
            events.append({"event": tag + "_uselist_down5",
                           "frame": md.n, **menu_state(md.ram())})
        else:
            idx = len([m for m in owned if m < 29])
            for i in range(idx):
                yield from tap("D", 6, 90)
            shot(tag + "_uselist_seal")
            events.append({"event": tag + "_uselist_seal",
                           "frame": md.n, "seal_index": idx,
                           **menu_state(md.ram())})
            yield from tap("B", 20, 300)      # PICK H Seal = USE
            shot(tag + "_after_use")
            events.append({"event": tag + "_after_use", "frame": md.n,
                           **menu_state(md.ram())})
            for i in range(6):                # dismiss message
                yield from tap("A", 20, 60)
            events.append({"event": tag + "_dismissed", "frame": md.n,
                           **menu_state(md.ram())})
        for i in range(8):                    # C = QUIT, close menu
            if w(md.ram(), 0xFF00AC) == 0:
                break
            yield from tap("C", 20, 90)
        events.append({"event": tag + "_closed", "frame": md.n,
                       **menu_state(md.ram())})

    def walk(waypoints, tag):
        for tx, ty in waypoints:
            best, best_f = None, md.n
            while True:
                xy = twin_xy(md.ram())
                if xy == (tx, ty):
                    events.append({"event": tag + "_reached",
                                   "frame": md.n, "waypoint": (tx, ty),
                                   **menu_state(md.ram())})
                    break
                dist = abs(xy[0] - tx) + abs(xy[1] - ty)
                if best is None or dist < best:
                    best, best_f = dist, md.n
                if md.n - best_f > 600:
                    events.append({"event": tag + "_blocked",
                                   "frame": md.n, "waypoint": (tx, ty),
                                   **menu_state(md.ram())})
                    return False
                if w(md.ram(), 0xFF0110) != 0:
                    yield "A" if md.n % 60 < 20 else ""
                elif xy[0] != tx:
                    yield "R" if tx > xy[0] else "L"
                else:
                    yield "D" if ty > xy[1] else "U"
        return True

    def program():
        for _ in range(240):
            yield ""
        shot("entry")
        events.append({"event": "entry", "frame": md.n,
                       **menu_state(md.ram())})
        yield from menu_cycle("use1", pick=not no_seal)
        if rings == 11 and not no_seal:
            yield from menu_cycle("use2_repeat", pick=True)
        ok = yield from walk([(15, 26)], "door")
        if ok:
            yield from walk([(10, 26), (10, 10)], "north")
        shot("end")
        events.append({"event": "end", "frame": md.n,
                       **menu_state(md.ram())})

    log, last, entry_at, done_r = [], None, None, None
    seen_texts = []
    gen = None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            gen = program()
        buf = s(r, 0xFFBB86)
        if buf and (not seen_texts or seen_texts[-1] != buf):
            seen_texts.append(buf)
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        state = (phase, buf, idx, w(r, slot), s(r, slot + 10),
                 bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF0E98),
                 w(r, 0xFF0E92), int(r[0xA7F8]), int(r[0xBB6C]),
                 int(r[0xBB6F]), int(r[0xBB70]), w(r, 0xFFBB72),
                 w(r, 0xFF00AC), bit(r, 143), bit(r, 144),
                 door_cell(r), twin_xy(r),
                 bytes(r[0xC340:0xC340 + 8]).hex())
        if state != last:
            log.append({"frame": f, "phase": phase, "loc": state[6],
                        "locword": "%04X" % state[7],
                        "A7F8": state[8], "BB6C": state[9],
                        "BB6F": state[10], "BB70": state[11],
                        "BB72": "%04X" % state[12], "00AC": state[13],
                        "bit143": state[14], "bit144": state[15],
                        "door_tile": state[16] & 0x1FF,
                        "twin_xy": state[17],
                        "items_bitmap": state[18],
                        "ring_idx": idx,
                        "slot_arg0": "%04X" % state[3],
                        "slot_text": state[4], "buf": buf,
                        "event_bitmap": state[5]})
            last = state
        if entry_at is None:
            md.step(pads[f] if f < len(pads) else "")
            continue
        try:
            pad = next(gen)
        except StopIteration:
            done_r = bytes(r)
            break
        if phase == 5:
            done_r = bytes(r)
            break
        md.step(pad)
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    for name, off in (("pre_entry", 0xD820), ("post_entry", 0xD840)):
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bit143": (bm[17] >> 7) & 1,
                         "bit144": bm[18] & 1}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bit143": (bm[17] >> 7) & 1, "bit144": bm[18] & 1}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8),
                     "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "rings_forged": rings, "no_seal": no_seal,
             "darius424_slot": w(r, 0xFFD802),
             "leader": w(r, 0xFFD80C), "selector": w(r, 0xFFD810),
             "seal_count_pre": w(r, 0xFFD8C8),
             "seal_count_post": w(r, 0xFFD8CA),
             "ring_count_pre": w(r, 0xFFD8CC),
             "ring_count_post": w(r, 0xFFD8CE),
             "leader_plus2e_pre": "%04X" % w(r, 0xFFD8D0),
             "leader_plus2e_post": "%04X" % w(r, 0xFFD8D2),
             "items_bitmap_pre": bytes(r[0xD8E0:0xD8E8]).hex(),
             "items_bitmap_post": bytes(r[0xD8E8:0xD8F0]).hex(),
             "loc": w(r, 0xFF0E98), "locword": "%04X" % w(r, 0xFF0E92),
             "bit143": bit(r, 143), "bit144": bit(r, 144),
             "door_tile": door_cell(r) & 0x1FF,
             "twin_xy": twin_xy(r), "seen_texts": seen_texts}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "events": events, "log": log}, indent=1))
    print(stem, {k: v for k, v in final.items() if k != "seen_texts"})
    for name, b in bitmaps.items():
        print(name, b)
    for e in events:
        print("event", e)
    for t in seen_texts:
        print("text:", repr(t))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final


SEAL_CHEST_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        clr.w   $FFD80A
        clr.w   $FFD812
        clr.w   $FFD81A
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        lea     $FFC340,a0
        lea     $FFD8E0,a1
        moveq   #7,d0
.prei:  move.b  (a0)+,(a1)+
        dbra    d0,.prei
        move.w  #861,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8C8
        move.w  #1113,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CC
@GRANTID@@LENNY@        move.w  #861,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CA
        move.w  #1113,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CE
        lea     $FFC340,a0
        lea     $FFD8E8,a1
        moveq   #7,d0
.posti: move.b  (a0)+,(a1)+
        dbra    d0,.posti
        move.w  #$3141,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #164,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitbit
        cmpi.b  #6,$FFD800
        beq.w   .out
        bra.w   .out
.waitbit:
        btst    #2,$FFC336
        beq.w   .reenter
        addq.w  #1,$FFD80A
        cmpi.w  #30000,$FFD80A
        blt.w   .out
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.reenter:
        addq.w  #1,$FFD81A
        cmpi.w  #900,$FFD81A
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$30C3,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #159,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #$3141,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #164,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #6,$FFD800
.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

SEAL_ID_GRANT = ("        move.w  #1,-(a7)\n"
                 "        move.w  #1,-(a7)\n"
                 "        move.w  #1113,-(a7)\n"
                 "        move.w  $FF02B2,-(a7)\n"
                 "        jsr     $02BBD2\n"
                 "        lea     8(a7),a7\n")
# bit 132 = byte 16 of $FFC326, mask 1 << (132 & 7) = $10
SEAL_LENNY = "        ori.b   #$10,$FFC336\n"

# Chunk 241 passable grid (terrain type ($5EDC4 word >> 10) & $3F
# in {5,6,7,9,17,18,19,25,26,27,28} or >= $23, as --leaf-walk).
# D = door ev127 (21,17) / ev128 (25,24), passable only while its
# event bit is set (tile 275); C = chest ev129 (25,28), blocked.
SEAL_CHEST_GRID = (
    "##########.#######.#######.###.#",
    "###############.######.#########",
    ".###.###########################",
    "#.#.####.######...#######.####.#",
    ".#..##.......##.#######.....###.",
    "#..#.##########....######.#####.",
    "###..#.##..#.####.#####.....####",
    "#.#.##.##.####............######",
    ".....####.####.##.##........####",
    ".....#....#....##.##......######",
    "#.#..####.##...##.##.####...####",
    "##...####.##...##.##.##.....##..",
    "###..#.#.....#.......####..####.",
    "##...###...#####...###########.#",
    "###..###...#####...############.",
    "##..........###.....###.###.##..",
    "###..................#.......#.#",
    "##...................D......##.#",
    "###.........###.....##..###.###.",
    "##...###...####.....###.###.##..",
    "#.#..####.####.......##.###.###.",
    ".....#..#..#.#.......##.###.####",
    ".....#..#....##.....###.....###.",
    "#.#.#####....###...######..###.#",
    "###..#..#.###############D####..",
    "###..#..#.#####....######.#####.",
    "##...####....####...###.....##..",
    "#...###.###..####...###.....##..",
    "##...#..###..##....######C##.##.",
    "##############################..",
    "#######################......##.",
    "#######################..#......",
)


def build_seal_chest_rom(rom_path, out_dir, grant_id=False, lenny=False):
    stem = "probe_sealchest"
    if grant_id:
        stem += "_id"
    if lenny:
        stem += "_lenny"
    asm = SEAL_CHEST_ASM.replace("@GRANTID@",
                                 SEAL_ID_GRANT if grant_id else "")
    asm = asm.replace("@LENNY@", SEAL_LENNY if lenny else "")
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_seal_chest(probe_rom, out_dir, stem, max_frames=90000,
                   grant_id=False, lenny=False):
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from collections import deque
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    def cell_tile(r, x, y):
        buf = (w(r, 0xFFA896 + 4 * 241) << 16) | w(r, 0xFFA896 + 4 * 241 + 2)
        if 0xFF0000 <= buf < 0x1000000 - 2 * (y * 32 + x):
            return w(r, buf + 2 * (y * 32 + x)) & 0x1FF
        return -1

    def chars(r):
        out = []
        for i in range(56):
            base = 0xFF02B4 + 52 * i
            mode = w(r, base) & 0xF
            if mode:
                out.append({"slot": i, "mode": mode, "id": w(r, base + 2),
                            "xy": (w(r, base + 0xC), w(r, base + 0xE)),
                            "dir": w(r, base + 0xA)})
        return out

    def twin_xy(r):
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        if ltwin >= 56:
            return (-1, -1)
        ltbase = 0xFF02B4 + 52 * ltwin
        return (w(r, ltbase + 0xC), w(r, ltbase + 0xE))

    def state(r):
        return {"loc": w(r, 0xFF0E98),
                "locword": "%04X" % w(r, 0xFF0E92),
                "twin_xy": twin_xy(r),
                "bits127_132": [bit(r, n) for n in range(127, 133)],
                "door127_tile": cell_tile(r, 21, 17),
                "door128_tile": cell_tile(r, 25, 24),
                "chest_tile": cell_tile(r, 25, 28),
                "items_bitmap": bytes(r[0xC340:0xC340 + 8]).hex(),
                "menu": int(r[0xA7F8]), "menu_open": w(r, 0xFF00AC),
                "dialog_lock": "%04X" % w(r, 0xFF0110),
                "combat": "%04X" % w(r, 0xFF010E),
                "sel02a0": w(r, 0xFF02A0), "opt02a5": int(r[0x02A5]),
                "twin_dir": [c["dir"] for c in chars(r)
                             if c["slot"] == (w(r, 0xFF02B4 + 52 *
                                                (w(r, 0xFF02B2) % 56)
                                                + 0x14))],
                "flags02a2": "%04X" % w(r, 0xFF02A2),
             "buf": s(r, 0xFFBB86)}

    events = []

    def event(tag):
        events.append({"event": tag, "frame": md.n, **state(md.ram())})

    def tap(btn, n=20, idle=120):
        for _ in range(n):
            yield btn
        for _ in range(idle):
            yield ""

    def dismiss(tag):
        # A advances messages; C quits the TALK menu. Only press C
        # while a menu is actually open so it cannot re-select.
        for _ in range(10):
            r = md.ram()
            if w(r, 0xFF0110) == 0 and w(r, 0xFF00AC) == 0:
                break
            if w(r, 0xFF00AC) != 0 and w(r, 0xFF0110) == 0:
                yield from tap("C", 20, 90)
            else:
                yield from tap("A", 20, 60)
        event(tag)

    def passable(r, x, y, npc_cells):
        if not (0 <= x < 32 and 0 <= y < 32):
            return False
        if (x, y) in npc_cells:
            return False
        c = SEAL_CHEST_GRID[y][x]
        if c == ".":
            return True
        if c == "D":
            return bit(r, 127 if (x, y) == (21, 17) else 128) == 1
        return False

    def bfs(r, start, goals):
        npc_cells = {c["xy"] for c in chars(r) if c["mode"] == 4}
        npc_cells.discard(start)
        q = deque([start])
        prev = {start: None}
        while q:
            x, y = q.popleft()
            if (x, y) in goals:
                path = []
                cur = (x, y)
                while prev[cur] is not None:
                    path.append(cur)
                    cur = prev[cur]
                return list(reversed(path))
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                n = (x + dx, y + dy)
                if n not in prev and passable(r, n[0], n[1], npc_cells):
                    prev[n] = (x, y)
                    q.append(n)
        return None

    def walk_path(path, tag):
        # Closed-loop: hold the direction to each next cell until
        # the leader twin stands on it; idle-wait out NPC blocks.
        for target in path:
            waited = 0
            while twin_xy(md.ram()) != target:
                if w(md.ram(), 0xFF00AC) != 0:
                    # Proximity auto-greeting opened a TALK
                    # menu mid-walk (Sparta template 309);
                    # dismiss it and keep walking.
                    yield from dismiss(tag + "_menu_dismiss")
                    waited = 0
                    continue
                xy = twin_xy(md.ram())
                if abs(xy[0] - target[0]) + abs(xy[1] - target[1]) != 1:
                    event(tag + "_offpath")
                    return False
                if waited > 1800:
                    event(tag + "_blocked")
                    return False
                waited += 1
                if waited % 600 > 300:
                    yield ""
                elif target[0] != xy[0]:
                    yield "R" if target[0] > xy[0] else "L"
                else:
                    yield "D" if target[1] > xy[1] else "U"
            for _ in range(6):
                yield ""
        event(tag + "_reached")
        return True

    def walk_to(goal, tag):
        for attempt in range(6):
            r = md.ram()
            path = bfs(r, twin_xy(r), {goal})
            if path is None:
                event(tag + "_nopath")
                for _ in range(240):
                    yield ""
                continue
            if (yield from walk_path(path, tag)):
                return True
            for _ in range(240):
                yield ""
        return False

    def face(direction):
        # Tap until the leader twin's direction byte matches;
        # a fixed short tap does not reliably turn (scan-ahead
        # then selects whoever is in the old facing line).
        want = {"U": 0, "R": 1, "D": 2, "L": 3}[direction]
        for _ in range(60):
            r = md.ram()
            leader = w(r, 0xFF02B2)
            ltwin = w(r, 0xFF02B4 + 52 * (leader % 56) + 0x14)
            if ltwin < 56 and w(r, 0xFF02B4 + 52 * ltwin + 0xA) == want:
                break
            yield direction
            yield direction
            yield ""
            yield ""
        for _ in range(20):
            yield ""

    def talk(template, tag, success_bit=None):
        # Approach the template's mode-4 twin, face it, press C
        # (TALK select). Retry as the NPC wanders.
        for attempt in range(14):
            r = md.ram()
            twins = [c for c in chars(r)
                     if c["mode"] == 4 and c["id"] == template]
            if not twins:
                # mode-4 twin id is the spawn index, not the
                # template; fall back to the mode-1 char's twin.
                mains = [c for c in chars(r)
                         if c["mode"] == 1 and c["id"] == template]
                if not mains:
                    event(tag + "_absent")
                    return False
                sel = w(r, 0xFF02B4 + 52 * mains[0]["slot"] + 0x14)
                twins = [c for c in chars(r) if c["slot"] == sel]
                if not twins:
                    event(tag + "_notwin")
                    return False
            tx, ty = twins[0]["xy"]
            # Scan-ahead checks the facing line's centre and
            # +/- perpendicular cells for 10 steps, and the
            # direction byte only updates on a successful step.
            # Try stand cells (nearest first) from which the NPC
            # is a centre/perpendicular scan hit, arriving with
            # a final step in the facing direction. Lenny at
            # (26,23) has no facing-adjacent staging cell; he is
            # a perpendicular hit from row 22 facing east.
            candidates = []
            for dx, dy, facing in ((1, 0, "R"), (-1, 0, "L"),
                                   (0, 1, "D"), (0, -1, "U")):
                for k in range(1, 7):
                    for j in (-1, 0, 1):
                        stand = (tx - dx * k - dy * j,
                                 ty - dy * k + dx * j)
                        staging = (stand[0] - dx, stand[1] - dy)
                        candidates.append((k + abs(j), stand, staging,
                                           facing))
            candidates.sort()
            approached = False
            for _dist, stand, staging, facing in candidates:
                r = md.ram()
                npc_cells = {c["xy"] for c in chars(r)
                             if c["mode"] == 4}
                npc_cells.discard(twin_xy(r))
                if not (passable(r, stand[0], stand[1], npc_cells)
                        and passable(r, staging[0], staging[1],
                                     npc_cells)):
                    continue
                path = bfs(r, twin_xy(r), {staging})
                if path is None:
                    continue
                if not (yield from walk_path(path, tag + "_approach")):
                    continue
                if not (yield from walk_path([stand],
                                             tag + "_approach")):
                    continue
                approached = True
                break
            if not approached:
                for _ in range(240):
                    yield ""
                continue
            yield from face(facing)
            buf_before = s(md.ram(), 0xFFBB86)
            yield from tap("C", 20, 240)
            shot(tag)
            event(tag + "_talked")
            yield from dismiss(tag + "_dismissed")
            if success_bit is None or bit(md.ram(), success_bit):
                return True
            # Greeting seen but gate bit not set (plain control):
            # one clean talk is the evidence; do not loop forever.
            if s(md.ram(), 0xFFBB86) != buf_before:
                return False
        event(tag + "_failed")
        return False

    def face_and_b(goal_xy, facing, tag):
        ok = yield from walk_to(goal_xy, tag + "_walk")
        if not ok:
            return False
        yield from face(facing)
        yield from tap("B", 20, 240)
        shot(tag)
        event(tag + "_b")
        yield from dismiss(tag + "_dismissed")
        return True

    def program():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry")
        # Plain B control at the entry cell (no grant expected).
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        # Man 335 greeting: 662 without ID, 663 + bit 127 with it.
        yield from talk(335, "man", success_bit=127)
        if not grant_id:
            # B at door 127 from (20,17) facing east must fail,
            # and the walk through must block.
            yield from face_and_b((20, 17), "R", "door127")
            r = md.ram()
            path = bfs(r, twin_xy(r), {(22, 17)})
            event("door127_through_path_%s" % ("found" if path else "none"))
            shot("end")
            event("end")
            return
        # Through door 127 to Lenny's side of the HQ.
        yield from walk_to((23, 18), "through127")
        if not lenny:
            yield from face_and_b((25, 23), "D", "door128")
            r = md.ram()
            path = bfs(r, twin_xy(r), {(25, 25)})
            event("door128_through_path_%s" % ("found" if path else "none"))
            shot("end")
            event("end")
            return
        # Lenny 334 greeting: text 664, bits 128+131.
        yield from talk(334, "lenny", success_bit=128)
        # Treasury chest: B open (grant), B close, B reopen.
        yield from face_and_b((25, 27), "D", "chest_open")
        yield from face("D")
        yield from tap("B", 20, 240)
        event("chest_close_b")
        yield from dismiss("chest_close_dismissed")
        yield from face("D")
        yield from tap("B", 20, 240)
        shot("chest_reopen")
        event("chest_reopen_b")
        yield from dismiss("chest_reopen_dismissed")
        # Hook re-enters anchor 321 900f after bit 130 cleared.
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry")
        shot("end")
        event("end")

    log, last, entry_at, done_r = [], None, None, None
    seen_texts = []
    gen = None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            gen = program()
        buf = s(r, 0xFFBB86)
        if buf and (not seen_texts or seen_texts[-1] != buf):
            seen_texts.append(buf)
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        st = (phase, buf, idx, w(r, slot), s(r, slot + 10),
              bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF0E98),
              w(r, 0xFF0E92), twin_xy(r),
              tuple(bit(r, n) for n in range(127, 133)),
              cell_tile(r, 21, 17), cell_tile(r, 25, 24),
              cell_tile(r, 25, 28),
              bytes(r[0xC340:0xC340 + 8]).hex(), w(r, 0xFF00AC))
        if st != last:
            log.append({"frame": f, "phase": phase, "loc": st[6],
                        "locword": "%04X" % st[7], "twin_xy": st[8],
                        "bits127_132": list(st[9]),
                        "door127_tile": st[10], "door128_tile": st[11],
                        "chest_tile": st[12], "items_bitmap": st[13],
                        "ring_idx": idx, "slot_arg0": "%04X" % st[3],
                        "slot_text": st[4], "buf": buf,
                        "event_bitmap": st[5]})
            last = st
        if entry_at is None:
            md.step(pads[f] if f < len(pads) else "")
            continue
        try:
            pad = next(gen)
        except StopIteration:
            done_r = bytes(r)
            break
        if phase == 5:
            done_r = bytes(r)
            break
        md.step(pad)
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    for name, off in (("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("after_reentry", 0xD860)):
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bits127_132": [(bm[n >> 3] >> (n & 7)) & 1
                                         for n in range(127, 133)]}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bits127_132": [bit(r, n) for n in range(127, 133)]}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8),
                     "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "grant_id": grant_id, "lenny": lenny,
             "leader": w(r, 0xFFD80C), "selector": w(r, 0xFFD810),
             "seal_count_pre": w(r, 0xFFD8C8),
             "seal_count_post_forge": w(r, 0xFFD8CA),
             "id_count_pre": w(r, 0xFFD8CC),
             "id_count_post_forge": w(r, 0xFFD8CE),
             "items_bitmap_pre": bytes(r[0xD8E0:0xD8E8]).hex(),
             "items_bitmap_post_forge": bytes(r[0xD8E8:0xD8F0]).hex(),
             "loc": w(r, 0xFF0E98), "locword": "%04X" % w(r, 0xFF0E92),
             "bits127_132": [bit(r, n) for n in range(127, 133)],
             "door127_tile": cell_tile(r, 21, 17),
             "door128_tile": cell_tile(r, 25, 24),
             "chest_tile": cell_tile(r, 25, 28),
             "twin_xy": twin_xy(r), "chars": chars(r),
             "seen_texts": seen_texts}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "events": events, "log": log}, indent=1))
    print(stem, {k: v for k, v in final.items()
                 if k not in ("seen_texts", "chars")})
    for name, bm2 in bitmaps.items():
        print(name, bm2)
    for e in events:
        print("event", e)
    for t in seen_texts:
        print("text:", repr(t))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final

# --- Seal prerequisites: Bandit ID chest + Lenny rescue (#274) ---
# --id-chest: anchor 303 nibble 2 (dest 100, chunk 177, 11x11,
# entry (5,1)); chest ev135 (type 2, code 0 unlocked, cell (3,3))
# / ev136 (type 4, code 1113 Bandit ID, init SET). Plain run is
# the success run (nothing forged but arrival): B control at
# entry, B chest open (grant), close, reopen empty, hook
# re-entry (via anchor 90) repaint + B again (once-only).
# --lenny-rescue: anchor 90 nibble 3 (dest 68, chunk 145, 11x11,
# entry (5,9)); Lenny template 102 at (3,3), gate ev22 init SET.
# Plain run is the no-Flip-Stone control: TALK greeting rec145
# (text 241), TALK menu Show (topic 9) without code 900.
# --grant-flip additionally grants code 900 via shipped
# inv_apply_resource before entry (labelled forged; the Flip
# Stone's own ev23 mode-5 spawn at anchor 99 is static-pinned,
# not run live here): Show chains rec146-149 (texts 242-245,
# takes 900, gives code 1089 map paper, CLEAR bit 22, SET
# bit 132), then hook re-entry (via anchor 303) must show
# Lenny absent (bit 22 clear). Real pads inside both.
# --flip-stone: anchor 99 nibble 3 (dest 57, chunk 134, 11x11,
# entry (4,1)); ev23 kind 3 mode-5 spawn code 900 at (6,5),
# bit 23 init SET. Plain = success (arrival only forged):
# B facing the entity picks it up (world_step_tile mode-5
# arm $02A68C clears bit 23 via char +0x14), hook re-entry
# via anchor 90 shows no respawn. --clear-bit23 control:
# bit 23 cleared before entry (labelled), no spawn.
# --fezzik-walk: anchor 405 as --fezzik-ring, but C (TALK)
# select Fezzik (template 342, identity 108): record 540 is
# topic 10, so the greeting text 636 + case 6 run shipped.
# Plain = lacks-a-gem branch (text 637, abort, bit 100 clear);
# --grant-gems forges codes 859+860 before entry for the
# both-gems scene at 405 ending into battle (loc 80).
# --fezzik-ring: anchor 405 nibble 2 (dest 131, chunk 208,
# 11x11, entry (4,1)); ev100 kind 3 mode-5 spawn code 650
# (Ring of Perfctin) at (2,5), gated by bit 100, which case
# 6's op-11 sets (not init SET). Plain = control (no spawn);
# --set-bit100 forges the bit before entry (labelled) for
# the pickup + repeat + hook re-entry via anchor 90.
PREREQ_ASM = r"""
        org $FD400
probe:
        tst.b   $FFD800
        bne.w   .phase
        cmpi.w  #156,$FF0E98
        bne.w   .out
        tst.w   $FF0110
        bne.w   .out
        addq.w  #1,$FFD804
        cmpi.w  #200,$FFD804
        blt.w   .out
        clr.w   $FFD804
        clr.w   $FFD80A
        clr.w   $FFD812
        clr.w   $FFD81A
        move.b  #1,$FFD800
        movem.l d0-d7/a0-a6,-(a7)
        lea     $FFC326,a0
        lea     $FFD820,a1
        moveq   #25,d0
.pre:   move.b  (a0)+,(a1)+
        dbra    d0,.pre
        lea     $FFC33E,a0
        lea     $FFD8E0,a1
        moveq   #11,d0
.prei:  move.b  (a0)+,(a1)+
        dbra    d0,.prei
        move.w  #1113,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8C8
        move.w  #900,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CC
        move.w  #1089,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8D8
        move.w  #650,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8DC
        move.w  #859,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8A0
        move.w  #860,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8A6
        move.w  #858,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8F8
        move.w  #778,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8FA
        move.w  #1112,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8FC
        move.w  #1111,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD904
@GRANT@        move.w  #1113,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CA
        move.w  #900,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8CE
        move.w  #1089,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8DA
        move.w  #650,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8DE
        move.w  #859,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8A2
        move.w  #860,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8A8
        move.w  #858,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8FE
        move.w  #778,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD900
        move.w  #1112,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD902
        move.w  #1111,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD906
        lea     $FFC33E,a0
        lea     $FFD8EC,a1
        moveq   #11,d0
.posti: move.b  (a0)+,(a1)+
        dbra    d0,.posti
        move.w  #@LOCWORD@,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #@DEST@,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
@POSTENTRY@        move.w  $FF02B2,$FFD80C
        move.w  $FF02B2,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        move.w  $14(a0),$FFD810
        lea     $FFC326,a0
        lea     $FFD840,a1
        moveq   #25,d0
.post:  move.b  (a0)+,(a1)+
        dbra    d0,.post
        lea     $FF02B4,a0
        moveq   #0,d1
.fscan: move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .fnext
        cmpi.w  #342,2(a0)
        beq.w   .ffound
.fnext: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .fscan
        move.w  #$FFFF,d1
        lea     $FF02B4,a0
.ffound: move.w d1,$FFD8AC
        move.w  $14(a0),$FFD8AE
        cmpi.w  #$FFFF,$FFD8AE
        bhs.w   .noport
        move.w  $FFD8AE,d0
        mulu.w  #52,d0
        lea     $FF02B4,a0
        adda.l  d0,a0
        moveq   #0,d0
        move.b  $16(a0),d0
        move.w  d0,$FFD8B0
.noport:
        movem.l (a7)+,d0-d7/a0-a6
        bra.w   .out
.phase:
        cmpi.b  #1,$FFD800
        beq.w   .waitbit
@PHASE6@        bra.w   .out
.waitbit:
@HOLD@@WAITTEST@        addq.w  #1,$FFD80A
        cmpi.w  #30000,$FFD80A
        blt.w   .out
        move.w  #1,$FFD812
        move.b  #5,$FFD800
        bra.w   .out
.reenter:
        addq.w  #1,$FFD81A
        cmpi.w  #900,$FFD81A
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #@VIAWORD@,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #@VIADEST@,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #@LOCWORD@,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #@DEST@,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
@POSTENTRY@        lea     $FFC326,a0
        lea     $FFD860,a1
        moveq   #25,d0
.p3:    move.b  (a0)+,(a1)+
        dbra    d0,.p3
        move.w  #1113,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8D0
        move.w  #900,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8D2
        move.w  #1089,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8D4
        move.w  #650,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8D6
        move.w  #859,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8A4
        move.w  #860,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8AA
        lea     $FF02B4,a0
        moveq   #0,d1
.rfscan: move.w (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .rfnext
        cmpi.w  #342,2(a0)
        beq.w   .rffound
.rfnext: lea    52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .rfscan
        move.w  #$FFFF,d1
.rffound: move.w d1,$FFD8B2
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #6,$FFD800
@SECOND@.out:
        move.w  #0,$FF0016
        jmp     $127A
"""

PREREQ_CLEAR23 = "        bclr    #7,$FFC328\n"
# bit 102 = byte 12 of $FFC326 ($FFC332), mask bit 6.
PREREQ_CLEAR102 = "        bclr    #6,$FFC332\n"
# bit 100 = byte 12 of $FFC326 ($FFC332), mask bit 4.
PREREQ_SET100 = "        ori.b   #$10,$FFC332\n"
# bit 101 = byte 12 of $FFC326 ($FFC332), mask bit 5.
PREREQ_SET101 = "        ori.b   #$20,$FFC332\n"
# Sun-gem chest position forge (labelled): the chest cell
# (5,5) is ringed by terrain-33 lava/platform tiles 272/273,
# impassable on foot from the floor ring in this rig (B from
# (5,8) facing it grants nothing), so the leader twin is
# placed at (5,6) facing north after entry/re-entry. The
# chest grant itself then runs shipped with real pads.
PREREQ_SUN_POS = ("        move.w  $FF02B2,d0\n"
                  "        mulu.w  #52,d0\n"
                  "        lea     $FF02B4,a0\n"
                  "        adda.l  d0,a0\n"
                  "        move.w  $14(a0),d0\n"
                  "        mulu.w  #52,d0\n"
                  "        lea     $FF02B4,a0\n"
                  "        adda.l  d0,a0\n"
                  "        move.w  #5,$C(a0)\n"
                  "        move.w  #6,$E(a0)\n"
                  "        clr.w   $A(a0)\n")
PREREQ_KEY_GRANT = ("        move.w  #1,-(a7)\n"
                    "        move.w  #1,-(a7)\n"
                    "        move.w  #778,-(a7)\n"
                    "        move.w  $FF02B2,-(a7)\n"
                    "        jsr     $02BBD2\n"
                    "        lea     8(a7),a7\n")

PREREQ_GEMS_GRANT = ("        move.w  #1,-(a7)\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #859,-(a7)\n"
                     "        move.w  $FF02B2,-(a7)\n"
                     "        jsr     $02BBD2\n"
                     "        lea     8(a7),a7\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #860,-(a7)\n"
                     "        move.w  $FF02B2,-(a7)\n"
                     "        jsr     $02BBD2\n"
                     "        lea     8(a7),a7\n")

# --fezzik-victory battle hold (Darius pattern, continuous in
# phase 1 while loc 80): Fezzik-group type-4 chars (+$27 =
# template-342 slot low byte at $FFD8AD) held at HP 1, leader
# twin (selector $FFD810) held at HP 500. Labelled forged.
FEZZIK_HOLD = ("        cmpi.w  #80,$FF0E98\n"
               "        bne.w   .fvnohold\n"
               "        movem.l d0-d1/a0,-(a7)\n"
               "        lea     $FF02B4,a0\n"
               "        moveq   #0,d1\n"
               ".fvscan: move.w (a0),d0\n"
               "        andi.w  #$F,d0\n"
               "        cmpi.w  #4,d0\n"
               "        bne.w   .fvnext\n"
               "        move.b  $27(a0),d0\n"
               "        cmp.b   $FFD8AD,d0\n"
               "        bne.w   .fvnext\n"
               "        move.w  #1,$1C(a0)\n"
               ".fvnext: lea    52(a0),a0\n"
               "        addq.w  #1,d1\n"
               "        cmpi.w  #56,d1\n"
               "        blt.w   .fvscan\n"
               "        move.w  $FFD810,d0\n"
               "        mulu.w  #52,d0\n"
               "        lea     $FF02B4,a0\n"
               "        adda.l  d0,a0\n"
               "        move.w  #500,$1C(a0)\n"
               "        movem.l (a7)+,d0-d1/a0\n"
               ".fvnohold:\n")
# Victory wait: once battle (loc 80) has been seen and play is
# back at loc 131, count 16000 frames (runner pickup/talk
# attempts) then hook re-entry via anchor 90 (.reenter).
FEZZIK_WAIT = ("        cmpi.w  #80,$FF0E98\n"
               "        bne.w   .fvnotbattle\n"
               "        move.w  #1,$FFD81C\n"
               ".fvnotbattle:\n"
               "        tst.w   $FFD81C\n"
               "        beq.w   .fvwait\n"
               "        cmpi.w  #131,$FF0E98\n"
               "        bne.w   .fvwait\n"
               "        addq.w  #1,$FFD818\n"
               "        cmpi.w  #16000,$FFD818\n"
               "        bhs.w   .reenter\n"
               ".fvwait:\n")
FEZZIK_PHASE6 = ("        cmpi.b  #6,$FFD800\n"
                 "        beq.w   .fvsecond\n")
# Second hook re-entry (phase 6 -> 7) 16000 frames after the
# first, for the no-respawn check; snapshots bitmap $FFD880,
# template-342 slot $FFD8B4, ring/gem counts $FFD8B6/$B8/$BA.
FEZZIK_SECOND = r""".fvsecond:
        addq.w  #1,$FFD81E
        cmpi.w  #16000,$FFD81E
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #@VIAWORD@,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #@VIADEST@,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        move.w  #@LOCWORD@,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #@DEST@,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.fvp3:  move.b  (a0)+,(a1)+
        dbra    d0,.fvp3
        move.w  #650,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8B6
        move.w  #859,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8B8
        move.w  #860,-(a7)
        move.w  $FF02B2,-(a7)
        jsr     $02C8F2
        addq.w  #4,a7
        move.w  d0,$FFD8BA
        lea     $FF02B4,a0
        moveq   #0,d1
.fvrf:  move.w  (a0),d0
        andi.w  #$F,d0
        cmpi.w  #1,d0
        bne.w   .fvrfn
        cmpi.w  #342,2(a0)
        beq.w   .fvrff
.fvrfn: lea     52(a0),a0
        addq.w  #1,d1
        cmpi.w  #56,d1
        blt.w   .fvrf
        move.w  #$FFFF,d1
.fvrff: move.w  d1,$FFD8B4
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #7,$FFD800
        bra.w   .out
"""

PREREQ_MEDSUP_GRANT = ("        move.w  #1,-(a7)\n"
                       "        move.w  #1,-(a7)\n"
                       "        move.w  #858,-(a7)\n"
                       "        move.w  $FF02B2,-(a7)\n"
                       "        jsr     $02BBD2\n"
                       "        lea     8(a7),a7\n")
# bit 183 = byte 22 of $FFC326 ($FFC33C), mask bit 7.
PREREQ_SET183 = "        ori.b   #$80,$FFC33C\n"
PREREQ_PASS_GRANT = ("        move.w  #1,-(a7)\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #1111,-(a7)\n"
                     "        move.w  $FF02B2,-(a7)\n"
                     "        jsr     $02BBD2\n"
                     "        lea     8(a7),a7\n")
# Priest spawn time gates (labelled forged): Sun temple
# placements need $FF0E16>=558, Moon temple <=557.
PREREQ_SUN_TIME = "        move.w  #600,$FF0E16\n"
PREREQ_MOON_TIME = "        clr.w   $FF0E16\n"

PREREQ_FLIP_GRANT = ("        move.w  #1,-(a7)\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #900,-(a7)\n"
                     "        move.w  $FF02B2,-(a7)\n"
                     "        jsr     $02BBD2\n"
                     "        lea     8(a7),a7\n")

# --pass-pickup --chain-guard second hook transition
# (phase 6 -> 7) 16000 frames after the anchor-298
# re-entry: labelled forged arrival at anchor 114 nibble 2
# (locword $2072, dest 76, as --medsup) carrying the
# genuinely obtained pass; snapshots event bitmap
# $FFD880 as FEZZIK_SECOND does.
PASS_CHAIN_PHASE6 = ("        cmpi.b  #6,$FFD800\n"
                     "        beq.w   .pcsecond\n")
PASS_CHAIN_SECOND = r""".pcsecond:
        addq.w  #1,$FFD81E
        cmpi.w  #16000,$FFD81E
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$2072,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #76,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.pc3:   move.b  (a0)+,(a1)+
        dbra    d0,.pc3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #7,$FFD800
"""

PREREQ_NOTE_GRANT = ("        move.w  #1,-(a7)\n"
                     "        move.w  #1,-(a7)\n"
                     "        move.w  #1112,-(a7)\n"
                     "        move.w  $FF02B2,-(a7)\n"
                     "        jsr     $02BBD2\n"
                     "        lea     8(a7),a7\n")
# --sparta battle hold (continuous in phase 1 while loc 80):
# every type-4 char except the leader twin (selector
# $FFD810) held at HP 1, leader twin at HP 500. Labelled
# forged, as FEZZIK_HOLD.
SPARTA_HOLD = ("        cmpi.w  #80,$FF0E98\n"
               "        bne.w   .spnohold\n"
               "        movem.l d0-d1/a0,-(a7)\n"
               "        lea     $FF02B4,a0\n"
               "        moveq   #0,d1\n"
               ".spscan: move.w (a0),d0\n"
               "        andi.w  #$F,d0\n"
               "        cmpi.w  #4,d0\n"
               "        bne.w   .spnext\n"
               "        cmp.w   $FFD810,d1\n"
               "        beq.w   .spnext\n"
               "        move.w  #1,$1C(a0)\n"
               ".spnext: lea    52(a0),a0\n"
               "        addq.w  #1,d1\n"
               "        cmpi.w  #56,d1\n"
               "        blt.w   .spscan\n"
               "        move.w  $FFD810,d0\n"
               "        mulu.w  #52,d0\n"
               "        lea     $FF02B4,a0\n"
               "        adda.l  d0,a0\n"
               "        move.w  #500,$1C(a0)\n"
               "        movem.l (a7)+,d0-d1/a0\n"
               ".spnohold:\n")
# Sparta wait: once bit 183 is set and play is at loc 166,
# count 6000 frames (runner repeat-talk checks) then hook
# re-entry via anchor 90 (.reenter). Plain control never
# sets bit 183: no re-entry.
SPARTA_WAIT = ("        clr.w   $FFD80A\n"
               "        btst    #7,$FFC33C\n"
               "        beq.w   .spwait\n"
               "        cmpi.w  #166,$FF0E98\n"
               "        bne.w   .spwait\n"
               "        addq.w  #1,$FFD818\n"
               "        cmpi.w  #6000,$FFD818\n"
               "        bhs.w   .reenter\n"
               ".spwait:\n")
SPARTA_PHASE6 = ("        cmpi.b  #6,$FFD800\n"
                 "        beq.w   .spsecond\n")
# --sparta chain (phase 6 -> 7) 6000 frames after the
# anchor-322 re-entry: labelled forged arrival at the Moon
# Priest anchor 158 nibble 2 (locword $209E, dest 109, as
# --moon-priest, spawn time gate clr.w $FF0E16) carrying
# the genuinely set bit 183; snapshots bitmap $FFD880.
SPARTA_SECOND = r""".spsecond:
        addq.w  #1,$FFD81E
        cmpi.w  #6000,$FFD81E
        blt.w   .out
        movem.l d0-d7/a0-a6,-(a7)
        move.w  #$305A,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #68,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        clr.w   $FF0E16
        move.w  #$209E,$FF0E92
        move.w  #$FFFF,-(a7)
        move.w  #109,-(a7)
        move.w  #1,-(a7)
        jsr     $01DA6C
        lea     6(a7),a7
        lea     $FFC326,a0
        lea     $FFD880,a1
        moveq   #25,d0
.sp3:   move.b  (a0)+,(a1)+
        dbra    d0,.sp3
        movem.l (a7)+,d0-d7/a0-a6
        move.b  #7,$FFD800
"""

def sunplatform_static_sweep(rom, check_md5=True):
    """Exhaustive static sweep for the Sun temple platform.

    Decodes anchors ($D1D00, 455x10), song entries ($D63E4,
    175x4), chunks 182-187 ($43850 $DD5C archive, 11x11),
    location events ($D601E, 161x6), placement templates
    ($CF1AC, 462x24), terrain properties ($5EDC4, 512
    words), the class-handler table ($1D73E, 35 word
    offsets from $1D794) and the goods USE table ($2E828,
    21 word offsets from $2E864) from ROM bytes and asserts
    the --sun-platform pins. Negative claims are scoped to
    exactly these tables plus the handler/USE code bytes
    asserted below.
    """
    import hashlib, struct
    assert len(rom) == 1048576, len(rom)
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"
    sys.path.insert(0, str(REPO / "tools"))
    from extract_text import dd5c_decompress

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    def s16(a):
        v = w(a)
        return v - 0x10000 if v >= 0x8000 else v

    # Anchors entering the dest 105-110 temple stack: only
    # the Sun (164 -> dest 107) and Moon (158 -> dest 110)
    # entrances. No anchor lands on dest 105/106/108/109,
    # so those floors are stair-only and their song entries
    # are never used as party placement.
    stack_anchors = [(i, w(0xD1D00 + 10 * i),
                      w(0xD1D00 + 10 * i + 2),
                      rom[0xD1D00 + 10 * i + 4])
                     for i in range(455)
                     if 105 <= rom[0xD1D00 + 10 * i + 4] <= 110]
    assert stack_anchors == [(158, 258, 152, 110),
                             (164, 268, 154, 107)], stack_anchors
    song = {d: list(rom[0xD63E4 + 4 * d:0xD63E4 + 4 * d + 4])
            for d in range(105, 111)}
    assert song == {105: [5, 5, 0, 11], 106: [5, 5, 0, 11],
                    107: [1, 4, 1, 11], 108: [5, 5, 0, 11],
                    109: [5, 5, 0, 11], 110: [1, 4, 1, 11]}, song

    props = [w(0x5EDC4 + 2 * t) for t in range(512)]

    def terrain(t):
        return (props[t & 0x1FF] >> 10) & 0x3F

    assert {t: terrain(t) for t in (263, 264, 272, 273, 282,
                                    283, 287)} == \
        {263: 32, 264: 32, 272: 33, 273: 33, 282: 34,
         283: 34, 287: 9}

    chunks = {}
    for dest in range(105, 111):
        chunk = dest + 77
        off, size, _typ = struct.unpack_from(
            ">IIH", rom, 0x43850 + 10 * chunk)
        data, _ = dd5c_decompress(rom, 0x44228 + off)
        assert len(data) == size == 242, (chunk, size)
        words = struct.unpack(">121H", data)
        grid = [[words[y * 11 + x] & 0x1FF for x in range(11)]
                for y in range(11)]
        stairs = [(x, y, grid[y][x]) for y in range(11)
                  for x in range(11) if grid[y][x] in (282, 283)]
        c33 = [(x, y) for y in range(11) for x in range(11)
               if terrain(grid[y][x]) == 33]
        chunks[dest] = {"chunk": chunk, "grid": grid,
                        "stairs": stairs, "class33": c33}
    # Stair graph (282 = dest+1, 283 = dest-1, B-activated
    # in world_step_tile $02AB0A, landing cell = the
    # player's own cell): {105,106,107} and {108,109,110}
    # are disconnected; no stair lands on the platform.
    assert {d: chunks[d]["stairs"] for d in chunks} == {
        105: [(1, 1, 282)],
        106: [(1, 1, 283), (9, 9, 282)],
        107: [(9, 9, 283)],
        108: [(1, 1, 282)],
        109: [(1, 1, 283), (9, 9, 282)],
        110: [(9, 9, 283)]}
    grid = chunks[107]["grid"]
    # Platform: the solid 5x5 class-33 block x/y 3..7 plus
    # seven scattered class-33 cells; every other cell is
    # class-9 floor except the class-34 stair at (9,9).
    platform = [(x, y) for y in range(3, 8) for x in range(3, 8)]
    assert all(terrain(grid[y][x]) == 33 for x, y in platform)
    assert chunks[107]["class33"] == sorted(
        platform + [(1, 1), (5, 1), (9, 1), (1, 5), (9, 5),
                    (1, 9), (5, 9)],
        key=lambda c: (c[1], c[0]))
    assert all(terrain(grid[y][x]) == 9
               for y in range(11) for x in range(11)
               if (x, y) not in chunks[107]["class33"]
               and (x, y) != (9, 9))
    assert grid[5][5] == 273 and grid[9][9] == 283
    # Nearest floor-ring cell to the chest (5,5) is 3 cells
    # away on every side; B acts on the facing cell only
    # (world_step_tile $02A562), so no B from the ring can
    # reach the chest.
    ring = [(x, y) for y in range(11) for x in range(11)
            if terrain(grid[y][x]) == 9]
    assert min(abs(x - 5) + abs(y - 5) for x, y in ring) == 3

    # Location events keyed to the temple anchors: only
    # ev97 (kind 2 locked chest, anchor 164 nibble 1 (5,5))
    # and ev101 (Moon pool pickup). No kind-1 door paint,
    # no sensor/tile-change event for chunk 184. ev98 is
    # the kind-4 contents record linked from ev97 (w1=97).
    events = []
    for i in range(161):
        w0 = w(0xD601E + 6 * i)
        w1 = w(0xD601E + 6 * i + 2)
        kind = ((((w0 << 5) | (w0 >> 11)) & 0xFFFF) & 0xF)
        events.append((i, kind, w0 & 0x7FF, w1,
                       rom[0xD601E + 6 * i + 4],
                       rom[0xD601E + 6 * i + 5]))
    assert [e for e in events if (e[3] & 0x3FF) == 164] == \
        [(97, 2, 110, 0x10A4, 5, 5)]
    assert [e for e in events if (e[3] & 0x3FF) == 158] == \
        [(101, 6, 860, 0x309E, 5, 5)]
    assert events[98] == (98, 4, 859, 97, 1, 0), events[98]

    # Placement templates at anchor 164: nibble 1 has only
    # template 365 (Woman, spawn 183) at floor cell (5,2);
    # nothing spawns on the platform.
    tmpls = []
    for i in range(462):
        a = 0xCF1AC + 24 * i
        key = w(a + 20)
        if (key & 0x3FF) == 164:
            tmpls.append((i, key >> 12, rom[a + 22],
                          rom[a + 23]))
    assert tmpls == [(362, 3, 1, 3), (363, 2, 2, 5),
                     (364, 2, 7, 3), (365, 1, 5, 2),
                     (366, 2, 5, 9)], tmpls

    # Terrain-class handlers (move_cost_calc $1C892 dispatch
    # $1D784 via $1D73E): classes 31/32/33 pass only travel
    # mode 7, or mode 6 with $FF010E bit 0 (combat) set;
    # class 34 passes only mode 7. Handler heads asserted
    # by address and first bytes (clr.w -$a(a6); cmpi.w #7).
    handlers = {c: 0x1D794 + s16(0x1D73E + 2 * c)
                for c in (31, 32, 33, 34)}
    assert handlers == {31: 0x1D68E, 32: 0x1D6C0,
                        33: 0x1D6F2, 34: 0x1D722}, handlers
    for c in (31, 32, 33, 34):
        a = handlers[c]
        assert rom[a:a + 10].hex() == \
            "426efff60c6e0007ffe4", (c, rom[a:a + 10].hex())
    # Mode 6 is the interior leader-twin travel mode
    # (+0x06 high byte 1; live-logged by --sun-platform);
    # mode 7 (+0x06 high byte 3, spawn-type-6 transient)
    # and combat bit 0 (set only on battle entry at
    # $035AA2, cleared $00D292/$036658) are not available
    # to the party walking a location. Dragon/Boat/Ship/
    # Dino (modes 4/2/3/1) also fail the class-33 handler,
    # and vessels are released on location entry anyway.

    # USE dispatch (sys_dispatch_action_2dcce $02DCCE):
    # goods minors 22/23 (DragSt/BoatSt statues) and 24
    # (BrigSt bridge) land on $02E4B4/$02E64A, minors 4
    # (FlipSt) and 11 (GateSt) on $02E116/$02E1B0; every
    # one heads with cmpi.w #1,ram_location_mode
    # (0c79 0001 00ff00ae) -- overworld only, refused
    # in-location. Items USE arms are minors 6/7/15/29
    # only (Map/Sxtnt overworld, Finger anchor 188,
    # H Seal anchor 392; $02E00A subtract chain).
    goods = {m: 0x2E864 + s16(0x2E828 + 2 * (m - 4))
             for m in (4, 11, 22, 23, 24)}
    assert goods == {4: 0x2E116, 11: 0x2E1B0, 22: 0x2E4B4,
                     23: 0x2E4B4, 24: 0x2E64A}, goods
    for m, a in goods.items():
        assert rom[a:a + 8].hex() == "0c79000100ff00ae", \
            (m, rom[a:a + 8].hex())
    # Stair B-arm bytes: cmp.w #$11a / #$11b at $02AB14/
    # $02AB24, delta +1 for 282 at $02AB3C.
    assert rom[0x2AB14:0x2AB18].hex() == "b07c011a"
    assert rom[0x2AB24:0x2AB28].hex() == "b07c011b"
    assert rom[0x2AB3C:0x2AB42].hex() == "3d7c0001fff4"

    return {
        "stack_anchors": [list(a) for a in stack_anchors],
        "song_entries": {str(d): song[d] for d in song},
        "stairs": {str(d): [list(s) for s in chunks[d]["stairs"]]
                   for d in chunks},
        "chunk184_class33_cells": len(chunks[107]["class33"]),
        "platform_block": "x3-7,y3-7 solid class 33",
        "chest_cell_tile": grid[5][5],
        "nearest_floor_distance_to_chest": 3,
        "events_anchor164": [[97, 2, 110, "10A4", 5, 5]],
        "events_anchor158": [[101, 6, 860, "309E", 5, 5]],
        "templates_anchor164": [list(t) for t in tmpls],
        "class_handlers": {str(c): "%06X" % handlers[c]
                           for c in handlers},
        "use_movement_arms": {str(m): "%06X" % goods[m]
                              for m in goods},
        "use_gate": "ram_location_mode==1 (overworld only)",
    }


def overland_static_sweep(rom, check_md5=True):
    """Exhaustive static sweep for on-foot overland arrival.

    Decodes overworld chunks 0-76 ($43850 $DD5C archive,
    11x7 chunks of 32x32 = 352x224), terrain props $5EDC4,
    bit-12 remap $1A5C0, class-handler table $1D73E and
    anchors $D1D00 from ROM bytes and asserts the
    --overland195 pins. Negative claims are scoped to
    movement modes 0 (foot) and 1 (Dino) under the handler
    rules asserted below; boat/ship/dragon modes 2/3/4 are
    not modelled here.
    """
    import hashlib, struct
    from collections import deque
    assert len(rom) == 1048576, len(rom)
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"
    sys.path.insert(0, str(REPO / "tools"))
    from extract_text import dd5c_decompress

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    def s16(a):
        v = w(a)
        return v - 0x10000 if v >= 0x8000 else v

    world = [[0] * 352 for _ in range(224)]
    for cy in range(7):
        for cx in range(11):
            chunk = cy * 11 + cx
            off, size, _typ = struct.unpack_from(
                ">IIH", rom, 0x43850 + 10 * chunk)
            data, _ = dd5c_decompress(rom, 0x44228 + off)
            assert len(data) == size == 2048, (chunk, size)
            words = struct.unpack(">1024H", data)
            for r in range(32):
                for c in range(32):
                    world[cy * 32 + r][cx * 32 + c] = \
                        words[r * 32 + c]
    props = [w(0x5EDC4 + 2 * t) for t in range(512)]
    remap = [w(0x1A5C0 + 2 * t) for t in range(64)]

    def cell(x, y):
        t = world[y][x]
        pr = props[t & 0x1FF]
        cls = (pr >> 10) & 0x3F
        if t & 0x1000:
            cls = remap[cls] & 0x3F
        h = 2 * (((t >> 13) & 7) + ((pr >> 7) & 1)) \
            + ((pr >> 8) & 1)
        return t, pr, cls, h

    # Handler addresses for the classes the mode rules turn
    # on (dispatch $01D784 via $1D73E, offsets rel $1D794).
    handlers = {c: 0x1D794 + s16(0x1D73E + 2 * c)
                for c in (8, 10, 11, 17, 25, 26, 27, 28)}
    assert handlers == {8: 0x1D0F4, 10: 0x1D16A, 11: 0x1D1DC,
                        17: 0x1D2BC, 25: 0x1D4CA, 26: 0x1D52E,
                        27: 0x1D592, 28: 0x1D5F6}, handlers

    def class_ok(cls, dx, dy, mode):
        # Mode 1 (Dino): the long-standing passability.py
        # model. Mode 0 (foot): class 8 passes, quadrant
        # classes 25-28 pass only toward their open
        # quadrant. Both: 10 E/W, 11 N/S, >=35 always.
        if mode == 1:
            if cls in (5, 6, 7, 9, 17, 18, 19, 25, 26, 27,
                       28) or cls >= 35:
                return True
        else:
            if cls in (5, 6, 7, 8, 9, 17, 18, 19) \
                    or cls >= 35:
                return True
            if cls == 25:
                return dx <= 0 and dy <= 0
            if cls == 26:
                return dx <= 0 and dy >= 0
            if cls == 27:
                return dx >= 0 and dy >= 0
            if cls == 28:
                return dx >= 0 and dy <= 0
        if cls == 10:
            return dy == 0
        if cls == 11:
            return dx == 0
        return False

    def edge(x, y, dx, dy, mode, blocked=frozenset()):
        nx, ny = x + dx, y + dy
        if not (0 <= nx < 352 and 0 <= ny < 224) \
                or (nx, ny) in blocked:
            return False
        _t2, p2, c2, h2 = cell(nx, ny)
        if not class_ok(c2, dx, dy, mode):
            return False
        _t1, p1, _c1, h1 = cell(x, y)
        d = abs(h1 - h2)
        if (p1 >> 8) & 1 and (p2 >> 8) & 1:
            d -= 1
        thresh = 5 if c2 in (10, 11) else 10 if c2 == 17 \
            else 4
        return d < thresh

    def bfs(src, mode, blocked=frozenset()):
        dist = {src: 0}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n not in dist and edge(x, y, dx, dy, mode,
                                          blocked):
                    dist[n] = dist[(x, y)] + 1
                    dq.append(n)
        return dist

    d0 = bfs((111, 125), 0)
    d0s = bfs((109, 130), 0)
    d1 = bfs((111, 125), 1)
    d1s = bfs((109, 130), 1)
    assert len(d0) == len(d0s) == 359, (len(d0), len(d0s))
    assert set(d0) == set(d0s)
    assert len(d1) == len(d1s) == 9068, (len(d1), len(d1s))
    assert (min(x for x, y in d0), max(x for x, y in d0),
            min(y for x, y in d0), max(y for x, y in d0)) \
        == (97, 127, 105, 134)
    assert d0[(117, 113)] == 18 and d0[(124, 112)] == 26
    assert d0[(98, 121)] == 17 and (97, 121) not in d0
    assert d1[(53, 84)] == 99 and d1[(52, 83)] == 101
    assert d1s[(53, 84)] == 102
    # Choke: (97,121) class 27 is the sole mode-1 connection
    # west; removing it strands the party in 304 cells, and
    # the mode-0 west step into it is refused (dx<0).
    assert cell(98, 121)[2] == 25 and cell(97, 121)[2] == 27
    assert cell(96, 121)[2] == 19 and cell(97, 122)[2] == 1
    assert not edge(98, 121, -1, 0, 0)
    assert edge(98, 121, -1, 0, 1)
    d1x = bfs((111, 125), 1, blocked={(97, 121)})
    assert len(d1x) == 304 and (53, 84) not in d1x

    anchors = {}
    for a in (30, 33, 195, 249, 308, 391, 392, 401, 405):
        x, y = w(0xD1D00 + 10 * a), w(0xD1D00 + 10 * a + 2)
        apps = {}
        for dx, dy, name in ((0, -1, "N"), (1, 0, "E"),
                             (0, 1, "S"), (-1, 0, "W")):
            ax, ay = x + dx, y + dy
            apps[name] = {"cell": [ax, ay],
                          "class": cell(ax, ay)[2],
                          "foot": (ax, ay) in d0,
                          "dino_dist": d1.get((ax, ay))}
        anchors[a] = {"key": [x, y],
                      "dest": rom[0xD1D00 + 10 * a + 4],
                      "msg": rom[0xD1D00 + 10 * a + 5],
                      "class": cell(x, y)[2],
                      "approaches": apps}
    assert anchors[30]["key"] == [116, 113] \
        and anchors[30]["dest"] == 156 \
        and anchors[30]["msg"] == 29 \
        and anchors[30]["class"] == 15
    assert anchors[33]["key"] == [123, 112] \
        and anchors[33]["dest"] == 53 \
        and anchors[33]["msg"] == 27 \
        and anchors[33]["class"] == 15
    assert anchors[195]["key"] == [52, 84] \
        and anchors[195]["dest"] == 159 \
        and anchors[195]["msg"] == 25 \
        and anchors[195]["class"] == 16
    # No remainder anchor is foot-reachable; only 195 is
    # Dino-reachable from the start component.
    for a in (195, 249, 308, 391, 392, 401, 405):
        assert not any(v["foot"] for v in
                       anchors[a]["approaches"].values()), a
    for a in (249, 308, 391, 392, 401, 405):
        assert all(v["dino_dist"] is None for v in
                   anchors[a]["approaches"].values()), a
    assert anchors[195]["approaches"]["E"]["dino_dist"] == 99
    # Mind Vehicle Depot merchant: anchor 33 branch-2 byte
    # 13 -> template 445 (spawn 27, key $300D, placed
    # (5,9)); w14 $FE00 leaves twin +0x25 = 0, so the
    # shopkeeper test (+0x17 code match and +0x25 > 0,
    # $02A454) never registers a category for her.
    assert rom[0xD1CFC + 10 * 33] == 13
    t445 = [w(0xCF1AC + 24 * 445 + 2 * j) for j in range(12)]
    assert t445[0] == 0x1B and t445[7] == 0xFE00 \
        and t445[10] == 0x300D and t445[11] == 0x509, t445
    t443 = [w(0xCF1AC + 24 * 443 + 2 * j) for j in range(12)]
    assert t443[7] == 0x0201, t443

    return {
        "foot_reachable_from_111_125": len(d0),
        "foot_reachable_from_spawn_109_130": len(d0s),
        "foot_bbox": [97, 127, 105, 134],
        "dino_reachable_from_111_125": len(d1),
        "dino_dist_111_125_to_53_84": d1[(53, 84)],
        "dino_dist_spawn_to_53_84": d1s[(53, 84)],
        "choke_cell": [97, 121], "choke_class": 27,
        "dino_reachable_without_choke": len(d1x),
        "handlers": {str(c): "%06X" % handlers[c]
                     for c in handlers},
        "anchors": {str(a): anchors[a] for a in anchors},
        "template445_w14": "FE00",
        "template443_w14": "0201",
    }


def run_overland195(rom_path, out_dir, variant=None):
    """Plain-ROM overland probe; see module docstring.

    With variant None, re-invokes itself once per variant
    (stable-retro allows one emulator per process) and
    merges the three logs. No probe ROM, no hook, no
    forge: the original ROM runs as-is.
    """
    if variant is None:
        merged = {"static_sweep": overland_static_sweep(
            Path(rom_path).read_bytes()), "runs": {}}
        for v in ("choke", "academy", "shop"):
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()),
                 "--overland195", "--overland-variant", v,
                 "--rom", str(rom_path), "--out", str(out_dir)],
                check=True)
            merged["runs"][v] = json.loads(
                (out_dir / f"probe_overland195_{v}_log.json")
                .read_text())
        out = out_dir / "probe_overland195_log.json"
        out.write_text(json.dumps(merged, indent=2))
        print(json.dumps(merged, indent=2))
        print("wrote", out)
        return merged

    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from md_run import MD, parse_route
    import passability as P
    from collections import deque

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def leader_state(r):
        lead = w(r, 0xFF02B2)
        lb = 0xFF02B4 + 52 * lead
        twin = w(r, lb + 0x14)
        tb = 0xFF02B4 + 52 * twin if twin < 56 else lb
        return (lead, lb, twin, tb,
                (w(r, lb + 0xC), w(r, lb + 0xE)),
                (w(r, tb + 0xC), w(r, tb + 0xE)))

    def snapshot(md, frame):
        r = md.ram()
        lead, lb, twin, tb, pos, txy = leader_state(r)
        return {"frame": frame, "loc": w(r, 0xFF0E98),
                "locword": "%04X" % w(r, 0xFF0E92),
                "pos": list(pos), "twinxy": list(txy),
                "leader_mode6": "%04X" % w(r, lb + 6),
                "hp": w(r, tb + 0x1C),
                "gold": w(r, lb + 0x2A),
                "saved": [w(r, 0xFF0E9A), w(r, 0xFF0E9C)],
                "shop_category": "%04X" % w(r, 0xFF02A8),
                "msg": s(r, 0xFFBB86)}

    def bfs_path(src, goal):
        prev = {src: None}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n not in prev and P.edge_ok(x, y, dx, dy,
                                               mode=0):
                    prev[n] = (x, y)
                    dq.append(n)
        assert goal in prev, (src, goal)
        path, cur = [], goal
        while cur:
            path.append(cur)
            cur = prev[cur]
        return path[::-1]

    md = MD(str(rom_path))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n
    frame = 0
    while frame < 4000:
        r = md.ram()
        lead, lb, twin, tb, pos, txy = leader_state(r)
        if w(r, 0xFF00AE) == 1 and pos[0] != 0 and frame > 3200:
            break
        md.step(pads[frame] if frame < len(pads) else "")
        frame += 1
    last, stable = None, 0
    for _ in range(900):
        r = md.ram()
        pos = leader_state(r)[4]
        stable = stable + 1 if pos == last else 0
        last = pos
        if stable >= 60:
            break
        md.step("")
        frame += 1
    log = {"variant": variant, "start": snapshot(md, frame),
           "loc_changes": []}
    assert tuple(log["start"]["pos"]) == (111, 125), log["start"]

    dirs = {(0, -1): "U", (1, 0): "R", (0, 1): "D",
            (-1, 0): "L"}

    def walk_to(goal, target_loc=None, face="L",
                max_frames=60000):
        nonlocal frame
        r = md.ram()
        path = bfs_path(leader_state(r)[4], goal)
        step_i, battles, inbattle = 0, 0, False
        start_frame = frame
        while frame - start_frame < max_frames:
            r = md.ram()
            pos = leader_state(r)[4]
            loc = w(r, 0xFF0E98)
            if not log["loc_changes"] \
                    or log["loc_changes"][-1][1] != loc:
                log["loc_changes"].append([frame, loc,
                                           list(pos)])
            if target_loc is not None and loc == target_loc:
                break
            if target_loc is None and pos == goal \
                    and loc == 0xFFFF \
                    and step_i >= len(path) - 1:
                break
            if loc in (8, 80):
                if loc == 80 and not inbattle:
                    battles += 1
                    inbattle = True
                md.step("ABC"[(frame // 40) % 3]
                        if frame % 40 < 20 else "")
                frame += 1
                continue
            inbattle = False
            if loc != 0xFFFF:
                md.step("CA"[(frame // 40) % 2]
                        if frame % 40 < 20 else "")
                frame += 1
                continue
            if step_i < len(path) - 1 \
                    and pos == path[step_i + 1]:
                step_i += 1
                continue
            if step_i >= len(path) - 1:
                phase = frame % 200
                md.step(face if phase < 40 else
                        "B" if phase < 70 else "")
                frame += 1
                continue
            if pos != path[step_i]:
                path = bfs_path(pos, goal)
                step_i = 0
                continue
            dx = path[step_i + 1][0] - pos[0]
            dy = path[step_i + 1][1] - pos[1]
            md.step(dirs[(dx, dy)])
            frame += 1
        snap = snapshot(md, frame)
        snap["battles"] = battles
        snap["walk_frames"] = frame - start_frame
        return snap

    def shot(name):
        from PIL import Image
        Image.fromarray(md.screen()).save(
            out_dir / f"probe_overland195_{name}.png")

    def tap(pad, n=20, idle=200):
        nonlocal frame
        for _ in range(n):
            md.step(pad)
            frame += 1
        for _ in range(idle):
            md.step("")
            frame += 1
        return snapshot(md, frame)

    if variant == "choke":
        log["arrive_choke_east"] = walk_to((98, 121))
        shot("choke")
        first_contact = None
        positions = []
        for i in range(3000):
            md.step("L")
            frame += 1
            r = md.ram()
            pos = leader_state(r)[4]
            if pos != (98, 121):
                positions.append([frame, list(pos)])
            if first_contact is None \
                    and w(r, 0xFF0E98) != 0xFFFF:
                first_contact = snapshot(md, frame)
        log["hold_west_3000"] = snapshot(md, frame)
        log["first_contact"] = first_contact
        log["positions_off_choke_east"] = positions[:20]
        shot("choke_end")
    elif variant == "academy":
        log["enter"] = walk_to((117, 113), target_loc=156)
        for _ in range(300):
            md.step("")
            frame += 1
        log["settle"] = snapshot(md, frame)
        shot("academy")
    elif variant == "shop":
        log["enter"] = walk_to((124, 112), target_loc=53)
        for _ in range(300):
            md.step("")
            frame += 1
        log["settle"] = snapshot(md, frame)
        r = md.ram()
        chars = []
        for i in range(6):
            b = 0xFF02B4 + 52 * i
            chars.append({
                "slot": i, "mode": w(r, b) & 0xF,
                "id": w(r, b + 2),
                "xy": [w(r, b + 0xC), w(r, b + 0xE)],
                "plus16": "%04X" % w(r, b + 0x16),
                "plus25": int(r[b - 0xFF0000 + 0x25])})
        log["chars_at_entry"] = chars
        shot("shop_entry")
        # Twin (8,5) -> (5,7), face south, C talk, A dismiss,
        # Down x5 to Buy (menu index 5), B pick.
        def twinpos():
            return leader_state(md.ram())[5]

        def hold_until(pad, axis, val, maxf=2000):
            nonlocal frame
            for _ in range(maxf):
                if twinpos()[axis] == val:
                    break
                md.step(pad)
                frame += 1
            for _ in range(30):
                md.step("")
                frame += 1
        hold_until("D", 1, 7)
        hold_until("L", 0, 5)
        log["face_south"] = tap("D", 20, 60)
        log["talk"] = tap("C", 20, 300)
        log["talk_dismiss"] = tap("A", 20, 200)
        for _ in range(8):
            if int(md.ram()[0xBB72]) == 5:
                break
            tap("D", 6, 90)
        log["buy"] = tap("B", 20, 400)
        shot("shop_buy")
    out = out_dir / f"probe_overland195_{variant}_log.json"
    out.write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))
    print("wrote", out)
    return log


def vessel_static_sweep(rom, check_md5=True):
    """Exhaustive static sweep for vessel-mode arrival.

    All-mode (0 foot, 1 Dino, 2 Boat, 3 Ship, 4 Dragon)
    passability from the $1D73E handler table, shop
    w14-window sellability for every goods/crafts
    template, stone sellers, roaming pool, statue gate
    and remainder-anchor approaches. Negative claims
    scoped to the handler rules asserted here.
    """
    import hashlib, struct
    from collections import deque
    assert len(rom) == 1048576
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"
    sys.path.insert(0, str(REPO / "tools"))
    from extract_text import dd5c_decompress

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    def s16(a):
        v = w(a)
        return v - 0x10000 if v >= 0x8000 else v

    world = [[0] * 352 for _ in range(224)]
    for cy in range(7):
        for cx in range(11):
            off, size, _t = struct.unpack_from(
                ">IIH", rom, 0x43850 + 10 * (cy * 11 + cx))
            data, _ = dd5c_decompress(rom, 0x44228 + off)
            assert len(data) == size == 2048
            words = struct.unpack(">1024H", data)
            for r in range(32):
                for c in range(32):
                    world[cy * 32 + r][cx * 32 + c] = \
                        words[r * 32 + c]
    props = [w(0x5EDC4 + 2 * t) for t in range(512)]
    remap = [w(0x1A5C0 + 2 * t) for t in range(64)]

    def cell(x, y):
        t = world[y][x]
        pr = props[t & 0x1FF]
        cls = (pr >> 10) & 0x3F
        if t & 0x1000:
            cls = remap[cls] & 0x3F
        h = 2 * (((t >> 13) & 7) + ((pr >> 7) & 1)) \
            + ((pr >> 8) & 1)
        return t, pr, cls, h

    handlers = {c: 0x1D794 + s16(0x1D73E + 2 * c)
                for c in range(35)}
    assert handlers[0] == 0x1CF82 and handlers[29] == 0x1D65A
    assert handlers[12] == 0x1D24E and handlers[16] == 0x1D2AE

    def class_ok(cls, dx, dy, mode):
        if mode == 4:
            return cls != 29
        if mode == 0:
            if cls in (5, 6, 7, 8, 9, 17, 18, 19) or cls >= 35:
                return True
            if cls == 25:
                return dx <= 0 and dy <= 0
            if cls == 26:
                return dx <= 0 and dy >= 0
            if cls == 27:
                return dx >= 0 and dy >= 0
            if cls == 28:
                return dx >= 0 and dy <= 0
        elif mode == 1:
            if cls in (5, 6, 7, 9, 17, 18, 19, 25, 26, 27,
                       28) or cls >= 35:
                return True
        elif mode == 2:
            if cls in (0, 1, 17, 20) or cls >= 35:
                return True
            if cls == 2:
                return dx == 0
            if cls == 3:
                return dy == 0
            if cls in (21, 25):
                return dx >= 0 and dy >= 0
            if cls in (22, 26):
                return dx >= 0 and dy <= 0
            if cls in (23, 27):
                return dx <= 0 and dy <= 0
            if cls in (24, 28):
                return dx <= 0 and dy >= 0
            return False
        elif mode == 3:
            return cls in (0, 20) or cls >= 35
        if cls == 10:
            return dy == 0
        if cls == 11:
            return dx == 0
        return False

    def edges(x, y, mode):
        out = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < 352 and 0 <= ny < 224):
                continue
            c2 = cell(nx, ny)[2]
            if mode == 2 and c2 in (10, 11):
                if (c2 == 10 and dy != 0) or \
                        (c2 == 11 and dx != 0):
                    mx, my = nx + dx, ny + dy
                    if 0 <= mx < 352 and 0 <= my < 224 and \
                            class_ok(cell(mx, my)[2], dx, dy, 2):
                        out.append(((mx, my), 2))
                continue
            if not class_ok(c2, dx, dy, mode):
                continue
            if mode != 4:
                _t1, p1, _c1, h1 = cell(x, y)
                _t2, p2, _c2, h2 = cell(nx, ny)
                d = abs(h1 - h2)
                if (p1 >> 8) & 1 and (p2 >> 8) & 1:
                    d -= 1
                thresh = 5 if c2 in (10, 11) else \
                    10 if c2 == 17 and mode == 0 else 4
                if d >= thresh:
                    continue
            out.append(((nx, ny), 1))
        return out

    def bfs(src, mode):
        import heapq
        dist = {src: 0}
        pq = [(0, src)]
        while pq:
            d, (x, y) = heapq.heappop(pq)
            if d != dist[(x, y)]:
                continue
            for n, c in edges(x, y, mode):
                nd = d + c
                if n not in dist or nd < dist[n]:
                    dist[n] = nd
                    heapq.heappush(pq, (nd, n))
        return dist

    comps = {m: bfs((111, 125), m) for m in range(5)}
    sizes = {m: len(comps[m]) for m in range(5)}
    assert sizes == {0: 359, 1: 9068, 2: 1, 3: 1, 4: 78848}, sizes

    anchors = []
    for a in range(455):
        base = 0xD1D00 + 10 * a
        anchors.append({"idx": a, "key": [w(base), w(base + 2)],
                        "dest": rom[base + 4],
                        "msg": rom[base + 5],
                        "b2": rom[0xD1CFC + 10 * a]})
    tmpls = []
    for i in range(462):
        base = 0xCF1AC + 24 * i
        words = [w(base + 2 * j) for j in range(12)]
        tmpls.append({"idx": i, "spawns": words[:6],
                      "w12": words[6], "w14": words[7],
                      "anchor": words[10] & 0x3FF,
                      "nibble": words[10] >> 12})
    spawns = [(w(0xCECF0 + 6 * i), rom[0xCECF0 + 6 * i + 2],
               rom[0xCECF0 + 6 * i + 3])
              for i in range(202)]

    def window(t):
        return (t["w14"] >> 8, t["w14"] & 0xFF)

    # Crafts templates 440-445 (spawn +3 = 27..30 ->
    # category 15); branch-2 anchors are those whose b2
    # equals the template key low10.
    crafts = {}
    for i in range(440, 446):
        t = tmpls[i]
        off, cnt = window(t)
        real = [a["idx"] for a in anchors
                if a["b2"] == t["anchor"] and a["idx"] > 29]
        crafts[i] = {"spawn3": spawns[t["spawns"][0]][2],
                     "w14": "%04X" % t["w14"],
                     "window": [off, cnt],
                     "items": ["Ship", "Boat", "Dino",
                               "Dragon"][off:off + cnt],
                     "anchors": real}
    assert crafts[440]["items"] == ["Ship", "Boat"]
    assert crafts[441]["items"] == [] and \
        crafts[445]["items"] == []
    assert crafts[442]["items"] == ["Boat"]
    assert crafts[443]["items"] == ["Dino"]
    assert crafts[444]["items"] == ["Dragon"] and \
        crafts[444]["anchors"] == []
    assert crafts[445]["anchors"] == [33]
    # No selling crafts anchor is foot-reachable.
    for i in (440, 442, 443):
        for a in crafts[i]["anchors"]:
            kx, ky = anchors[a]["key"]
            assert not any((kx + dx, ky + dy) in comps[0]
                           for dx, dy in ((0, -1), (1, 0),
                                          (0, 1), (-1, 0))), (i, a)

    # Stone sellers: goods window covering idx 22-24.
    stone = []
    for t in tmpls:
        if not t["spawns"][0] or t["spawns"][0] >= 202:
            continue
        if spawns[t["spawns"][0]][2] != 27:
            continue
        off, cnt = window(t)
        if off <= 22 and off + cnt >= 25:
            stone.append(t["idx"])
    assert stone == [31, 396], stone
    assert tmpls[31]["anchor"] == 2 and \
        tmpls[31]["w14"] == 0x1603 and tmpls[31]["w12"] == 32
    assert tmpls[396]["anchor"] == 348
    kx, ky = anchors[348]["key"]
    assert (kx, ky) == (243, 139)
    assert not any((kx + dx, ky + dy) in comps[m]
                   for m in (0, 1, 2, 3)
                   for dx, dy in ((0, -1), (1, 0), (0, 1),
                                  (-1, 0)))
    # Mind general store windows exclude stones.
    assert window(tmpls[17]) == (0, 3)
    assert window(tmpls[446]) == (0, 2)
    # Roaming pool templates 30-35 on placeholder anchor 2.
    assert all(tmpls[i]["anchor"] == 2 for i in range(30, 36))
    # Prices: raw 101/80/50 -> scaled 500/320/170, m20=32
    # doubles, attitude 52 -> 986/631/336.
    def price(raw):
        v = (raw - 16) * 5 if 20 < raw <= 100 else \
            (raw - 96) * 100 if raw > 100 else raw
        v *= 2
        return v - ((52 - 50) * v) // 140
    assert (price(101), price(80), price(50)) == (986, 631, 336)
    # Statue gate bytes: bne at $02E4D2 after bitmap test.
    assert rom[0x2E4D2:0x2E4D6].hex() == "6600011e"
    # Thalmus-death script clears bit 0 at $1A1D8.
    assert rom[0x1A1D8:0x1A1E0].hex() == "f500000000000000"

    rem = {}
    for a in (195, 249, 308, 391, 392, 401, 405):
        kx, ky = anchors[a]["key"]
        apps = {}
        for name, dx, dy in (("N", 0, -1), ("E", 1, 0),
                             ("S", 0, 1), ("W", -1, 0)):
            apps[name] = {
                "cell": [kx + dx, ky + dy],
                "class": cell(kx + dx, ky + dy)[2],
                "dragon_dist": comps[4].get((kx + dx, ky + dy)),
                "dino_dist": comps[1].get((kx + dx, ky + dy)),
                "foot": (kx + dx, ky + dy) in comps[0]}
        rem[a] = {"key": [kx, ky], "dest": anchors[a]["dest"],
                  "msg": anchors[a]["msg"],
                  "class": cell(kx, ky)[2], "approaches": apps}
    assert rem[195]["approaches"]["E"]["dragon_dist"] == 99
    assert rem[249]["approaches"]["S"]["dragon_dist"] == 146
    assert rem[308]["approaches"]["E"]["dragon_dist"] == 188
    assert rem[391]["approaches"]["S"]["dragon_dist"] == 253
    assert rem[392]["approaches"]["E"]["dragon_dist"] == 157
    assert rem[401]["approaches"]["E"]["dragon_dist"] == 170
    assert rem[401]["approaches"]["S"]["class"] == 5
    # 405 key class 19: B facing the key fails the
    # class-16/dir+12 test at $0267CA, but entry is
    # stand-on via the dir-4 recursion at $026906
    # (see anchor405_static_sweep); the south approach
    # cell is Dragon-reachable regardless.
    assert rem[405]["class"] == 19
    assert rem[405]["approaches"]["S"]["dragon_dist"] == 278
    assert bfs((117, 112), 4)[(53, 84)] == 92

    return {"component_sizes_from_111_125": sizes,
            "crafts": {str(k): v for k, v in crafts.items()},
            "stone_sellers": stone,
            "template31_w14": "1603",
            "prices_drag_boat_brig": [986, 631, 336],
            "remainders": {str(k): v for k, v in rem.items()},
            "dragon_117_112_to_53_84": 92}


def run_vessel(rom_path, out_dir, variant=None):
    """Vessel-arrival probe; see module docstring.

    Variants: plain (original ROM: chase roaming
    template 31, buy DragSt, Academy intro, USE control
    refused by bit-0 gate) and gateforge (labelled ROM
    patch NOPing only the statue-gate bne at $02E4D2,
    checksums refixed; same pads, then summon/board/
    fly/dismount/enter anchor 195). No other forge.
    """
    if variant is None:
        merged = {"static_sweep": vessel_static_sweep(
            Path(rom_path).read_bytes()), "runs": {}}
        for v in ("plain", "gateforge"):
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()),
                 "--vessel", "--vessel-variant", v,
                 "--rom", str(rom_path), "--out", str(out_dir)],
                check=True)
            merged["runs"][v] = json.loads(
                (out_dir / f"probe_vessel_{v}_log.json")
                .read_text())
        out = out_dir / "probe_vessel_log.json"
        out.write_text(json.dumps(merged, indent=1))
        print(out)
        return
    sys.path.insert(0, str(REPO / "tools"))
    from md_run import MD, parse_route, save_png
    import passability as P
    from collections import deque
    rom = rom_path
    if variant == "gateforge":
        data = bytearray(Path(rom_path).read_bytes())
        assert data[0x2E4D2:0x2E4D6].hex() == "6600011e"
        data[0x2E4D2:0x2E4D6] = bytes.fromhex("4e714e71")
        raw = out_dir / "probe_vessel_gateforge_raw.gen"
        raw.write_bytes(bytes(data))
        rom = str(out_dir / "probe_vessel_gateforge.gen")
        subprocess.run([sys.executable,
                        str(REPO / "tools/checksum.py"),
                        "fix-all", str(raw), rom], check=True,
                       capture_output=True)
    md = MD(rom)
    log = {"variant": variant, "forge": (
        "statue-gate bne $02E4D2 NOPed only"
        if variant == "gateforge" else "none"),
        "snaps": []}
    frame = [0]

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def leader(r):
        lead = w(r, 0xFF02B2)
        lb = 0xFF02B4 + 52 * lead
        twin = w(r, lb + 0x14)
        tb = 0xFF02B4 + 52 * twin if twin < 56 else lb
        return lb, tb, (w(r, lb + 0xC), w(r, lb + 0xE)), \
            (w(r, tb + 0xC), w(r, tb + 0xE))

    def snap(label):
        r = md.ram()
        lb, tb, pos, txy = leader(r)
        d = {"label": label, "frame": frame[0],
             "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "pos": list(pos), "twinxy": list(txy),
             "mode6": "%04X" % w(r, lb + 6),
             "hp": w(r, tb + 0x1C), "gold": w(r, lb + 0x2A),
             "saved": [w(r, 0xFF0E9A), w(r, 0xFF0E9C)],
             "a2": "%04X" % w(r, 0xFF02A2),
             "a4": int(r[0x2A4]), "a5": int(r[0x2A5]),
             "shopcat": "%04X" % w(r, 0xFF02A8),
             "shopoff": w(r, 0xFF02AA),
             "menu_idx": int(r[0xBB72]),
             "bit0": int(r[0xC326]) & 1,
             "goods22": int(r[0xC34A + 22])}
        log["snaps"].append(d)
        print(json.dumps(d))
        return d

    def shot(name):
        save_png(md.screen(),
                 str(out_dir / f"probe_vessel_{variant}_{name}.png"))

    def tap(pad, n=20, idle=200, label=""):
        for _ in range(n):
            md.step(pad)
            frame[0] += 1
        for _ in range(idle):
            md.step("")
            frame[0] += 1
        return snap(label or ("tap " + pad))

    pads = []
    for n, pad in parse_route(
            str(REPO / "tools/playtest_route_buc_orig.txt")):
        pads += [pad] * n
    while frame[0] < 4000:
        r = md.ram()
        if w(r, 0xFF00AE) == 1 and leader(r)[2][0] and \
                frame[0] > 3200:
            break
        md.step(pads[frame[0]] if frame[0] < len(pads) else "")
        frame[0] += 1
    last, stable = None, 0
    for _ in range(900):
        pos = leader(md.ram())[2]
        stable = stable + 1 if pos == last else 0
        last = pos
        if stable >= 60:
            break
        md.step("")
        frame[0] += 1
    for _ in range(120):
        md.step("")
        frame[0] += 1
    snap("start")
    dirs = {(0, -1): "U", (1, 0): "R", (0, 1): "D",
            (-1, 0): "L"}

    def path(src, goal):
        # Avoid the Doggon tax-post cell south of the
        # Academy: stepping on it opens the 150-gold
        # ANSWER menu, which C does not quit.
        avoid = {(117, 120)} - {goal, src}
        prev = {src: None}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            for dx, dy in dirs:
                n = (x + dx, y + dy)
                if n not in prev and n not in avoid \
                        and P.edge_ok(
                            x, y, dx, dy, mode=0):
                    prev[n] = (x, y)
                    dq.append(n)
        if goal not in prev:
            raise KeyError(goal)
        p, cur = [], goal
        while cur:
            p.append(cur)
            cur = prev[cur]
        return p[::-1]

    foot = set(path((111, 125), (111, 125)))
    dq = deque([(111, 125)])
    foot = {(111, 125)}
    while dq:
        x, y = dq.popleft()
        for dx, dy in dirs:
            n = (x + dx, y + dy)
            if n not in foot and P.edge_ok(x, y, dx, dy, mode=0):
                foot.add(n)
                dq.append(n)
    assert len(foot) == 359

    def parties():
        r = md.ram()
        out = []
        for i in range(2, 24):
            b = 0xFF02B4 + 52 * i
            if w(r, b) & 0xF == 1 and w(r, b + 2):
                att = w(r, b + 0x22)
                if att >= 32768:
                    att -= 65536
                out.append((w(r, b + 2),
                            (w(r, b + 0xC), w(r, b + 0xE)), att))
        return out

    # Chase roaming template 31 into adjacency.
    result = "timeout"
    for _k in range(90000):
        r = md.ram()
        pos = leader(r)[2]
        loc = w(r, 0xFF0E98)
        f = None
        for tid, xy, att in parties():
            if tid == 31:
                f = xy
        if loc not in (0xFFFF, 27):
            result = f"loc{loc}@{frame[0]}"
            break
        pad = ""
        if f and (f in foot or any(
                (f[0] + dx, f[1] + dy) in foot for dx, dy in dirs)):
            if abs(pos[0] - f[0]) + abs(pos[1] - f[1]) <= 1:
                result = f"adjacent@{frame[0]} pos{pos} tmpl{f}"
                break
            best = None
            for c in [f] + [(f[0] + dx, f[1] + dy)
                            for dx, dy in dirs]:
                try:
                    q = path(pos, c)
                except Exception:
                    continue
                if best is None or len(q) < len(best):
                    best = q
            if best and len(best) > 1:
                pad = dirs[(best[1][0] - pos[0],
                            best[1][1] - pos[1])]
        else:
            threats = [xy for tid, xy, att in parties()
                       if (att < 0 or tid == 43) and
                       abs(pos[0] - xy[0]) +
                       abs(pos[1] - xy[1]) <= 5]
            if threats:
                best = None
                for c in foot:
                    if abs(c[0] - pos[0]) + \
                            abs(c[1] - pos[1]) > 6:
                        continue
                    score = min(abs(c[0] - t[0]) +
                                abs(c[1] - t[1])
                                for t in threats)
                    if best is None or score > best[0]:
                        best = (score, c)
                if best and best[1] != pos:
                    try:
                        q = path(pos, best[1])
                        if len(q) > 1:
                            pad = dirs[(q[1][0] - pos[0],
                                        q[1][1] - pos[1])]
                    except Exception:
                        pass
        md.step(pad)
        frame[0] += 1
    log["chase"] = result
    snap("chase end")
    assert result.startswith("adjacent@"), result
    tap("BL", 40, 600, "enter chunk")
    tap("U", 6, 30, "face north")
    tap("C", 20, 600, "talk merchant")
    tap("A", 20, 300, "dismiss")
    for kk in range(8):
        if int(md.ram()[0xBB72]) == 5:
            break
        tap("D", 6, 120, f"down{kk}")
    tap("B", 20, 600, "buy list")
    shot("buy_list")
    d = tap("B", 20, 600, "buy DragSt")
    shot("bought")
    assert d["gold"] == 14 and d["goods22"] == 1, d
    for btn in ("A", "A", "C", "S", "C"):
        tap(btn, 20, 400, "back " + btn)
    tap("S", 20, 600, "menu")
    for kk in range(5):
        tap("D", 6, 120, f"campdown{kk}")
    d = tap("B", 20, 900, "camp exit")
    assert d["loc"] == 0xFFFF and d["pos"] == [104, 128], d

    def walk_to(goal, maxf=60000):
        start = frame[0]
        while frame[0] - start < maxf:
            r = md.ram()
            pos = leader(r)[2]
            loc = w(r, 0xFF0E98)
            if pos == goal and loc == 0xFFFF:
                break
            if loc != 0xFFFF:
                md.step("CA"[(frame[0] // 40) % 2]
                        if frame[0] % 40 < 20 else "")
                frame[0] += 1
                continue
            threats = [xy for tid, xy, att in parties()
                       if (att < 0 or tid == 43) and
                       abs(pos[0] - xy[0]) +
                       abs(pos[1] - xy[1]) <= 2]
            stepped = False
            if threats and pos != goal:
                best = None
                for c in foot:
                    if abs(c[0] - pos[0]) + \
                            abs(c[1] - pos[1]) > 4:
                        continue
                    score = min(abs(c[0] - t[0]) +
                                abs(c[1] - t[1])
                                for t in threats)
                    if best is None or score > best[0]:
                        best = (score, c)
                if best and best[1] != pos:
                    try:
                        q = path(pos, best[1])
                        if len(q) > 1:
                            md.step(dirs[(q[1][0] - pos[0],
                                          q[1][1] - pos[1])])
                            frame[0] += 1
                            stepped = True
                    except Exception:
                        pass
            if stepped:
                continue
            q = path(pos, goal)
            if len(q) < 2:
                break
            md.step(dirs[(q[1][0] - pos[0], q[1][1] - pos[1])])
            frame[0] += 1
        return snap(f"walk_to {goal}")

    def walk_twin(goal, maxf=30000):
        start = frame[0]
        best, bestf = None, frame[0]
        while frame[0] - start < maxf:
            r = md.ram()
            xy = leader(r)[3]
            if xy == goal:
                break
            dist = abs(xy[0] - goal[0]) + abs(xy[1] - goal[1])
            if best is None or dist < best:
                best, bestf = dist, frame[0]
            if frame[0] - bestf > 1500:
                break
            if w(r, 0xFF0110) != 0:
                pad = "A" if frame[0] % 60 < 20 else ""
            elif xy[0] != goal[0]:
                pad = "R" if goal[0] > xy[0] else "L"
            else:
                pad = "D" if goal[1] > xy[1] else "U"
            md.step(pad)
            frame[0] += 1
        return snap(f"walk_twin {goal}")

    walk_to((117, 113))
    tap("L", 6, 30, "face academy")
    d = tap("B", 20, 900, "enter academy")
    assert d["loc"] == 156 and d["locword"] == "301E", d
    for wp in [(24, 16), (24, 8), (23, 7), (7, 7), (7, 11),
               (9, 12), (9, 16)]:
        walk_twin(wp)
    tap("D", 6, 30, "face thalmus")
    tap("C", 20, 900, "talk thalmus")
    for kk in range(12):
        tap("A", 20, 400, f"intro dismiss{kk}")
    d = snap("after intro")
    assert d["loc"] == 0xFFFF and d["bit0"] == 1, d
    tap("S", 20, 600, "menu")
    tap("B", 20, 600, "inven")
    tap("B", 20, 600, "goods")
    tap("D", 6, 180, "goods down0")
    tap("D", 6, 180, "goods down1")
    shot("goods")
    d = tap("B", 20, 900, "use DragSt")
    shot("use_dragst")
    if variant == "plain":
        assert d["goods22"] == 1 and d["mode6"] == "0000", d
        log["verdict"] = ("DragSt bought plain-ROM for 986; "
                          "USE refused, bit0 gate set, "
                          "statue kept")
    else:
        assert d["goods22"] == 0, d
        r = md.ram()
        dragons = []
        for i in range(24):
            b = 0xFF02B4 + 52 * i
            if w(r, b) & 0xF == 2 and w(r, b + 6) == 4:
                dragons.append([i, w(r, b + 0xC),
                                w(r, b + 0xE)])
        log["dragons"] = dragons
        assert dragons and dragons[0][1:] == [117, 112], dragons
        d = tap("BU", 40, 600, "board dragon")
        shot("board")
        assert d["mode6"] == "0004" and d["pos"] == [117, 112], d
        # Fly mode-4 BFS to anchor 195 east approach.
        sweep = vessel_static_sweep(
            Path(rom_path).read_bytes(), check_md5=False)
        log["static_sweep"] = sweep
        # Recompute dragon distances via sweep geometry:
        # greedy descent on Manhattan with class-29 avoid
        # is replaced by exact BFS in the sweep; here use
        # closed-loop descent on a fresh BFS.
        dist = _vessel_dragon_dist(rom_path, (53, 84))
        steps = 0
        while leader(md.ram())[2] != (53, 84) and steps < 900:
            pos = leader(md.ram())[2]
            cands = sorted(
                (dist.get((pos[0] + dx, pos[1] + dy), 9999),
                 dirs[(dx, dy)]) for dx, dy in dirs
                if (pos[0] + dx, pos[1] + dy) in dist)
            for _ in range(60):
                md.step(cands[0][1])
                frame[0] += 1
                if leader(md.ram())[2] != pos:
                    break
            steps += 1
            assert w(md.ram(), 0xFF0E98) == 0xFFFF
        log["fly_steps"] = steps
        d = snap("195 approach")
        shot("195_approach")
        assert d["pos"] == [53, 84] and d["mode6"] == "0004", d
        d = tap("C", 20, 600, "dismount")
        shot("195_dismount")
        assert d["mode6"] == "0000", d
        d = tap("BL", 40, 900, "enter195")
        shot("195_in")
        assert d["loc"] == 159 and d["locword"] == "30C3" and \
            d["saved"] == [53, 84], d
        log["verdict"] = ("gate-forged summon/board/fly/"
                          "dismount/enter anchor 195 "
                          "loc 159; DragSt itself bought "
                          "plain-ROM in-run")
    out = out_dir / f"probe_vessel_{variant}_log.json"
    out.write_text(json.dumps(log, indent=1))
    print(out)


def topic38_static_sweep(rom, check_md5=True):
    """Static sweep for topic 38's caller origin.

    Topic 38 is the Job follow-up: TALK -> Job
    dispatches topic 22, npc_attitude_positive
    stores 22+16=38 in $FF02A4 (topics 14-29), and
    the tick bark arm dispatches topic $FF02A4
    with a negated char (mode 5). Algoro rec98
    (topic 38, identity 97, b5 FD bit163 set)
    therefore fires in shipped play; Fight is not
    its only trigger. Scoped negatives: call-site
    lists are the jsr sites in the generated
    disasm/src/rop.s, each byte-verified here;
    $FF02A4/$FF02A5 occurrence lists are raw
    absolute-long encodings in the ROM (pointer/
    offset writes are not excluded by that sweep
    alone -- the menu system writes the C-code to
    $FFBB6C, not $FF02A5, and no other writer was
    found in rop.s).
    """
    import hashlib, struct, collections
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"
    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]
    def rec(i):
        r = rom[0xD3102 + 12 * i:0xD3102 + 12 * i + 12]
        return {"topic": r[1], "id": w(0xD3102 + 12 * i + 2),
                "b4": r[4], "b5": "%02X" % r[5],
                "w8": "%04X" % w(0xD3102 + 12 * i + 8),
                "w10": "%04X" % w(0xD3102 + 12 * i + 10),
                "text": i + 96}
    counts = collections.Counter(
        rom[0xD3102 + 12 * i + 1] for i in range(1005))
    assert {t: counts[t] for t in (22, 23, 24, 25,
            38, 39, 40, 41)} == {22: 53, 23: 40,
            24: 72, 25: 99, 38: 51, 39: 40,
            40: 37, 41: 38}, counts
    # Algoro identity 97: greeting / Job / Job
    # follow-up chain / follow-up battle arm.
    assert rec(94)["topic"] == 10 and rec(94)["id"] == 97
    assert rec(95) == {"topic": 22, "id": 97, "b4": 0,
                       "b5": "00", "w8": "F000",
                       "w10": "F000", "text": 191}
    assert rec(96) == {"topic": 38, "id": 97, "b4": 0,
                       "b5": "00", "w8": "0061",
                       "w10": "F000", "text": 192}
    assert rec(98) == {"topic": 38, "id": 97, "b4": 2,
                       "b5": "FD", "w8": "D102",
                       "w10": "3001", "text": 194}
    id97_t38 = [i for i in range(1005)
                if rec(i)["topic"] == 38
                and rec(i)["id"] == 97]
    assert id97_t38 == [96, 98], id97_t38
    # Verb table: 26 menus, $CCDB8..$CD430 exact.
    menus = []
    p = 0xCCDB8
    for _m in range(26):
        name = rom[p:p + 10].split(b"\0")[0].decode()
        n = rom[p + 11]
        entries = []
        p += 12
        for _e in range(n):
            entries.append({
                "name": rom[p:p + 11].split(b"\0")[0]
                        .decode(),
                "sub": rom[p + 11], "C": rom[p + 12],
                "kind": rom[p + 13]})
            p += 14
        menus.append({"name": name, "entries": entries})
    assert p == 0xCD430, hex(p)
    talk = menus[23]
    assert talk["name"] == "TALK"
    assert [(e["name"], e["C"], e["sub"])
            for e in talk["entries"][:4]] == [
        ("Job", 50, 0), ("Class", 51, 0),
        ("City", 52, 0), ("Quest", 53, 0)]
    assert talk["entries"][10] == {
        "name": "Fight", "sub": 1, "C": 16, "kind": 1}
    assert [(e["name"], e["C"]) for e in
            menus[1]["entries"]] == [
        ("Flee", 6), ("------", 0), ("Berzrk", 1),
        ("Advnce", 2), ("Hold", 3), ("Wary", 4)]
    # Job arm: move.w #$16,-$8(a6) at $0204EC, topic
    # pushed from -$8 at $0204F2, call $020508.
    assert rom[0x204EC:0x204F2].hex() == "3d7c0016fff8"
    assert rom[0x20508:0x2050E].hex() == "4eb9000298d2"
    # $FF02A4 store: cmpi #14 / #29 on topic $a(a6),
    # add #16, move.b to $FF02A4 ($02995E-$02997C).
    assert rom[0x2995E:0x2997C].hex() == (
        "0c6e000e000a6d160c6e001d000a6e0e"
        "302e000ad07c001013c000ff02a4")
    # Mode select: char<0 -> mode 5, else mode 3
    # ($02997C-$029990).
    assert rom[0x2997C:0x29990].hex() == (
        "4a6e00086c081d7c0005ffeb60061d7c0003ffeb")
    # Tick dispatch on $FF02A5 ($022052) and the
    # 14..45 passthrough arm ($0221EE: cmp #14,
    # cmp #45, push d4, call npc_attitude_positive).
    assert rom[0x22052:0x22062].hex() == (
        "7000103900ff02a5380042673f3900ff")
    assert rom[0x221EE:0x22206].hex() == (
        "b87c000e6d12b87c002d6e0c3f043f05"
        "4eb9000298d2584f")
    # Bark arm $022240: load $FF02A4, gates (bit 2,
    # $FF010A>1, lock $FF0110, $FF0112, $FF02A4!=0),
    # push d4 / negated char, call at $0222B0; the
    # $FF02A4==0 arm pushes topic 2 at $0222BA.
    assert rom[0x22240:0x222D0].hex() == (
        "7000103900ff02a4380042673f3900ff02a0"
        "4eb90002a22a584f3a0041f900ff02a23010"
        "e448c07c0001671a0c79000100ff010a6f0e"
        "3f3c002e3f054eb9000298d2584f60460c79"
        "000100ff010a6f3c4a7900ff011066344a79"
        "00ff0112662c4a3900ff02a467123f043005"
        "44403f004eb9000298d2584f60123f3c0002"
        "300544403f004eb9000298d2584f4cdf0070")
    # $FF02A5 writers: combat_select_unit #10
    # ($02A3F2) and npc_attitude_positive topic copy
    # ($029956, inside the $029948 block); raw
    # absolute-long occurrences are exactly these
    # plus the tick read ($022056). $FF02A4 raw
    # occurrences: bark read/test, store, and
    # shop_merchant_setup clr.b ($02A47E).
    assert rom[0x2A3F2:0x2A3FA].hex() == \
        "13fc000a00ff02a5"
    assert rom[0x2A47E:0x2A484].hex() == "423900ff02a4"
    def occ(addr):
        pat = addr.to_bytes(4, "big")
        out, i = [], 0
        while True:
            i = rom.find(pat, i)
            if i < 0:
                return out
            out.append(i)
            i += 1
    assert occ(0xFF02A5) == [0x22056, 0x2995A, 0x2A3F6]
    assert occ(0xFF02A4) == [0x22244, 0x222A2,
                              0x29978, 0x2A480]
    # All 36 npc_attitude_positive jsr sites
    # (generated rop.s), byte-verified as jsr
    # $0298D2 (absolute) or jsr pc-relative; topic
    # literals at each site (None = variable:
    # $020508 etc. are Job/Class/City/Quest
    # 22/23/24/25 via -$8(a6), $0221FE is the
    # $FF02A5 14..45 passthrough, $0222B0 is the
    # $FF02A4 bark topic).
    sites = {
        0x1F68E: 13, 0x1F6C4: 52, 0x1F74E: 13,
        0x1F784: 55, 0x202B4: 47, 0x202E2: 48,
        0x20310: 1, 0x20456: 9, 0x204BE: 8,
        0x20508: 22, 0x20540: 23, 0x20578: 24,
        0x205B0: 25, 0x2060A: 58, 0x22020: 13,
        0x22096: 46, 0x220BE: 12, 0x220DC: 10,
        0x220EE: 1, 0x22100: 8, 0x22112: 9,
        0x22134: 49, 0x2214E: -1, 0x22170: 49,
        0x2218A: -2, 0x221AC: 49, 0x221D4: -1,
        0x221E4: -2, 0x221FE: None, 0x2227C: 46,
        0x222B0: None, 0x222C4: 2, 0x29D46: 57,
        0x29D5E: 56, 0x35A12: 54, 0x35A5A: 53}
    assert len(sites) == 36
    for a in sites:
        assert rom[a:a + 6].hex() == "4eb9000298d2" \
            or rom[a:a + 2].hex() == "4eba", hex(a)
    assert 38 not in [v for v in sites.values()
                      if v is not None]
    # All 13 text_event_resolve jsr sites; only
    # $0299F6 (npc_attitude_positive) passes a
    # scorer topic -- the rest push topic 11
    # (direct record), 59, or 0 with mode 1/2/4.
    resolve_sites = [0x25030, 0x2508C, 0x29928,
                     0x299F6, 0x29E56, 0x29EB2,
                     0x29F56, 0x2A004, 0x2D6F6,
                     0x2D9CA, 0x2DED2, 0x30226,
                     0x35630]
    for a in resolve_sites:
        assert rom[a:a + 6].hex() == "4eb900032d4c" \
            or rom[a:a + 2].hex() == "4eba", hex(a)
    # shop_record_score callers: text_event_resolve
    # mode 3/5 arm ($032E66; mode 5 sets flag 1 at
    # $032E34) and its own topic-51 ($33) fallback
    # recursion ($0336F6 push, $0336FA call).
    assert rom[0x32E34:0x32E3A].hex() == "3d7c0001fff8"
    assert rom[0x336F6:0x336FA].hex() == "3f3c0033"
    # Scorer condition dispatch table $0334CA
    # (b5 $FA..$FF: bit clear/set, bit+161
    # clear/set, holding/not-holding item) and the
    # mode-5 seen bitmap $FFB00A test/mark sites.
    assert rom[0x334CA:0x334D6].hex() == \
        "feaafedcff0eff44ff7affac"
    assert rom[0x3367C:0x33682].hex() == "487900ffb00a"
    assert rom[0x3372A:0x33730].hex() == "487900ffb00a"
    # Dispatch tables: w10 nibble ($029F8A; rec98
    # nibble 3 -> subdispatch $029DA0 operand 1 =
    # combat_battle_end $029CD6) and w8 nibble
    # ($02A1EE; rec98 nibble 13 -> event_apply
    # clear, operand $102-95 = bit 163).
    assert rom[0x29F8A:0x29FA8].hex() == (
        "ff7afc960002fcdc0002fc5cfb54fc00"
        "0002ff54fe72fcb8fb22fb3cfe12")
    assert rom[0x29DA0:0x29DB4].hex() == \
        "fef4ff120002ff52ff52ff52ff52ff52fee4ff72"
    assert rom[0x2A1EE:0x2A20A].hex() == (
        "fdc6fe1affccff80ff62ffccffccff00"
        "fed6feaaffccfe42fe6cfe8c")
    # Scorer bound, topic 38 / identity 97 / bit
    # 163 set: rec98 scores topic $10000 + identity
    # $4000 + condition $8000 = $1C000 minimum
    # (flags only add), threshold exactly $1C000,
    # attitude range b6/b7 $91/$6F. Every other
    # topic-38 record scores at most topic $10000
    # + condition $8000 + flags $2000 = $1A000
    # (identity bonus only for id 97, i.e. rec96
    # at $14000), plus RNG jitter < $400 -- rec98
    # wins outright, no tie possible. With bit 163
    # clear rec98 is ineligible (b5 $FD arm
    # $033430) and rec96 is the identity-97 record.
    r98 = rom[0xD3102 + 12 * 98:0xD3102 + 12 * 98 + 12]
    assert (r98[6], r98[7]) == (0x91, 0x6F)
    return {"topic_counts": {str(t): counts[t] for t
                             in (22, 23, 24, 25, 38,
                                 39, 40, 41)},
            "algoro": {str(i): rec(i)
                       for i in (94, 95, 96, 98)},
            "id97_topic38": id97_t38,
            "talk_menu": talk["entries"],
            "fight_menu": menus[1]["entries"],
            "npc_attitude_positive_sites":
                {hex(a): v for a, v in sites.items()},
            "text_event_resolve_sites":
                [hex(a) for a in resolve_sites],
            "ff02a4_occurrences":
                [hex(a) for a in occ(0xFF02A4)],
            "ff02a5_occurrences":
                [hex(a) for a in occ(0xFF02A5)],
            "scorer_bound": {"rec98_min": 0x1C000,
                             "other_max": 0x1A000,
                             "rec96": 0x14000,
                             "rng_jitter_max": 0x400}}


def bit0_static_sweep(rom, check_md5=True):
    """Static sweep for un-forged bit-0 story progression.

    Pins the dialogue chain that arms menu_select_screen
    cases 1 and 0, the $D601E events behind the key/chest/
    Eye, and the three anchors, all inside the 359-cell
    foot component. No menu option yields case 0/1: both
    are topic-10 greeting chains (records 103->104 and
    111->112->113), gated by bits 161/162/163 and the
    So Eye item 848 respectively.
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"
    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]
    def rec(i):
        r = rom[0xD3102 + 12 * i:0xD3102 + 12 * i + 12]
        return {"topic": r[1], "id": w(0xD3102 + 12 * i + 2),
                "b4": r[4], "b5": "%02X" % r[5],
                "w8": "%04X" % w(0xD3102 + 12 * i + 8),
                "w10": "%04X" % w(0xD3102 + 12 * i + 10),
                "text": i + 96}
    # Exactly 8 dialogue records arm a cutscene case
    # (w8 nibble 4); case 1 = rec104, case 0 = rec113,
    # both topic 50 chain records for identity 94
    # (Thalmus), reached only by chaining, never by a
    # menu pick (no caller passes topic 50).
    cases = {}
    for i in range(1005):
        w8 = w(0xD3102 + 12 * i + 8)
        if w8 >> 12 == 4:
            cases[w8 & 0xFFF] = i
    assert cases == {0: 113, 1: 104, 2: 365, 3: 401,
                     4: 406, 5: 468, 6: 540, 7: 570}, cases
    chain = {i: rec(i) for i in
             (94, 95, 96, 97, 98, 99, 103, 104, 105, 106,
              107, 108, 109, 110, 111, 112, 113,
              604, 605, 606)}
    # STUN lesson: greeting rec103 (b5 FC = bit161 clear,
    # scorer $0333FA) SETs bit161 (w10 C100, operand
    # 256-95) and chains (w8 0068) to rec104 case 1.
    assert chain[103] == {"topic": 10, "id": 94, "b4": 0,
                          "b5": "FC", "w8": "0068",
                          "w10": "C100", "text": 199}
    assert chain[104]["w8"] == "4001" \
        and chain[104]["w10"] == "3008"
    # Ak Thul (identity 2069-2048=21): greeting rec604
    # (b5 FF = NOT holding paper 1094) chains 605 (SET
    # bit161) -> 606 (SET bit162, grant paper 1094).
    assert chain[604]["topic"] == 10 \
        and chain[604]["id"] == 2069 \
        and chain[604]["b5"] == "FF" \
        and chain[604]["w8"] == "F446" \
        and chain[604]["w10"] == "025D"
    assert chain[605]["w10"] == "C100" \
        and chain[606]["w8"] == "C101" \
        and chain[606]["w10"] == "6446"
    # Assignment: greeting rec106 (b5 FD = bit162 set,
    # scorer $033430) CLEARs bit162 (w10 D101), chains
    # 107 (SET bit163) -> 108 -> 109 -> 110 (texts
    # 202-206: key/chest/Map, hermit, Eye).
    assert chain[106]["b5"] == "FD" and chain[106]["b4"] == 1 \
        and chain[106]["w8"] == "006B" \
        and chain[106]["w10"] == "D101"
    assert chain[107]["w10"] == "C102" \
        and chain[108]["w10"] == "006D" \
        and chain[109]["w10"] == "006E"
    # Hermit Algoro (identity 97): greeting rec94
    # attitude-5; rec98 (topic 38, b5 FD bit163 set)
    # CLEARs bit163 and battle-ends -- the shipped
    # fight trigger is TALK -> Fight, victory reward
    # is $D601E ev8 below.
    assert chain[94]["id"] == 97 \
        and chain[94]["w10"] == "B005"
    assert chain[98]["topic"] == 38 \
        and chain[98]["b5"] == "FD" \
        and chain[98]["b4"] == 2 \
        and chain[98]["w8"] == "D102" \
        and chain[98]["w10"] == "3001"
    # Death scene: greeting rec111 (b5 FE = holding
    # item 848 So Eye) chains 112 (grant CLUE code 65,
    # w10 6041) -> 113 case 0 (SET bit164, w10 C103).
    assert chain[111]["b5"] == "FE" \
        and chain[111]["w8"] == "F350" \
        and chain[111]["w10"] == "0070"
    assert chain[112]["w8"] == "0071" \
        and chain[112]["w10"] == "6041"
    assert chain[113]["w8"] == "4000" \
        and chain[113]["w10"] == "C103"
    # $D601E events: ev7 Algoro spawn gate (template
    # 20), ev8 kind-5 battle reward So Eye 848 for
    # template 20, ev9 Sorc Key 768 ground item at
    # anchor 30 (4,3), ev11 chest (code 100) at (7,3),
    # ev12 chest contents Map 838.
    def ev(i):
        r = rom[0xD601E + 6 * i:0xD601E + 6 * i + 6]
        return r.hex(), w(0xD601E + 6 * i) & 0x7FF, \
            w(0xD601E + 6 * i + 2), w(0xD601E + 6 * i + 4)
    assert ev(7) == ("800000140000", 0, 20, 0)
    assert ev(8) == ("ab5000140100", 848, 20, 0x100)
    assert ev(9) == ("9b00301e0403", 768, 0x301E, 0x403)
    assert ev(11) == ("1064301e0703", 100, 0x301E, 0x703)
    assert ev(12) == ("a346000b0100", 838, 11, 0x100)
    # Anchors 30 Academy / 43 Temple / 46 hermit shack,
    # all with foot-component approaches (vessel sweep
    # geometry): keys/dests/msgs verbatim.
    anchors = {}
    for a in (30, 43, 46):
        anchors[a] = {"key": [w(0xD1D00 + 10 * a),
                              w(0xD1D00 + 10 * a + 2)],
                      "dest": rom[0xD1D00 + 10 * a + 4],
                      "msg": rom[0xD1D00 + 10 * a + 5]}
    assert anchors == {30: {"key": [116, 113], "dest": 156,
                            "msg": 29},
                       43: {"key": [120, 107], "dest": 52,
                            "msg": 25},
                       46: {"key": [118, 119], "dest": 66,
                            "msg": 26}}, anchors
    # Case-0 script tail: op-9 stage (164,122), op-11
    # clear bits 0-5 / set bit 6, op-0 grant 65 XP.
    tail = [rom[a:a + 8].hex()
            for a in range(0x1A1D0, 0x1A228, 8)]
    assert tail[1] == "f500000000000000"  # $1A1D8 bit0
    assert tail[3] == "f500000100060000"  # bit6 set
    assert tail[-1] == "0000000000000041"
    # Statue USE gate bytes (vessel batch): bne at
    # $02E4D2 is the bit-0 test's branch.
    assert rom[0x2E4D2:0x2E4D6].hex() == "6600011e"
    return {"cases": {str(k): v for k, v in cases.items()},
            "chain": {str(k): v for k, v in chain.items()},
            "events": {str(i): ev(i)[0]
                       for i in (7, 8, 9, 11, 12)},
            "anchors": {str(k): v
                        for k, v in anchors.items()},
            "case0_tail": tail}


def run_bit0_story(rom_path, out_dir, dragon_target=None,
                   topic38=False, knight_symbol=False,
                   spell_buy=False, spell_assign=False,
                   feather_join=False):
    """Un-forged story progression to the bit-0 clear.

    Plain original ROM, real pads only, no hook, no
    forge of any kind, one continuous run: buy DragSt
    from roaming template 31 (986), USE control refused
    (bit 0 set), Academy STUN lesson (case 1), Temple
    Ak Thul (bit 162), Academy assignment (bit 163) +
    Sorc Key + chest Map, hermit Algoro TALK -> Fight
    victory (So Eye 848), Academy return (CLUE grant,
    case 0 Thalmus death, bits 0-5 clear / 6 set,
    dispersal to (164,122) loc 15), CAMP to overworld,
    USE DragSt with NO gate forge: summon + board.
    Writes probe_bit0story_log.json plus shots.
    """
    sys.path.insert(0, str(REPO / "tools"))
    from md_run import MD, parse_route, save_png
    import passability as P
    from collections import deque
    md = MD(rom_path)
    log = {"forge": "none", "snaps": [], "messages": []}
    frame = [0]
    lastbuf = [""]

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | \
            int(r[a - 0xFF0000 + 1])

    def s(r, a):
        b = bytes(r[a - 0xFF0000:a - 0xFF0000 + 220])
        return b.split(b"\0")[0].decode("latin1")

    def leader(r):
        lead = w(r, 0xFF02B2)
        lb = 0xFF02B4 + 52 * lead
        twin = w(r, lb + 0x14)
        tb = 0xFF02B4 + 52 * twin if twin < 56 else lb
        return lb, tb, (w(r, lb + 0xC), w(r, lb + 0xE)), \
            (w(r, tb + 0xC), w(r, tb + 0xE))

    def bit(r, n):
        return (int(r[0xC326 + n // 8]) >> (n % 8)) & 1

    def snap(label):
        r = md.ram()
        lb, tb, pos, txy = leader(r)
        d = {"label": label, "frame": frame[0],
             "loc": w(r, 0xFF0E98),
             "locword": "%04X" % w(r, 0xFF0E92),
             "pos": list(pos), "twinxy": list(txy),
             "mode6": "%04X" % w(r, lb + 6),
             "hp": w(r, tb + 0x1C), "gold": w(r, lb + 0x2A),
             "xp": w(r, tb + 0x1A),
             "bits": {str(n): bit(r, n) for n in
                      list(range(9)) + [161, 162, 163, 164]},
             "bitmap": bytes(r[0xC326:0xC326 + 26]).hex(),
             "script": "%04X%04X" % (w(r, 0xFFC384),
                                     w(r, 0xFFC386)),
             "lock": "%04X" % w(r, 0xFF0110),
             "menu_idx": int(r[0xBB72]),
             "menuopen": "%04X" % w(r, 0xFF00AC),
             "target": int(r[0x2A0]),
             "goods22": int(r[0xC34A + 22]),
             "goods2": int(r[0xC34A + 2]),
             "goods4": int(r[0xC34A + 4]),
             "goods8": int(r[0xC34A + 8]),
             "clock": w(r, 0xFF0E16),
            "food": w(r, 0xFFC364), "water": w(r, 0xFFC366),
             "merchant": w(r, 0xFF02A0),
             "m20": (w(r, 0xFF02B4 + 52 * w(r, 0xFF02A0)
                       + 0x20) if w(r, 0xFF02A0) < 56
                     else None),
             "attitude": ((lambda v: v - 65536
                           if v >= 32768 else v)(
                 w(r, 0xFF02B4 + 52 * w(r, 0xFF02A0)
                   + 0x22)) if w(r, 0xFF02A0) < 56
                 else None),
             "keys": bytes(r[0xC33E:0xC340]).hex(),
             "items": bytes(r[0xC340:0xC345]).hex(),
             "papers": bytes(r[0xC345:0xC34A]).hex(),
             "a2": "%04X" % w(r, 0xFF02A2),
             "a4": int(r[0x2A4]), "a5": int(r[0x2A5]),
             "shopcat": "%04X" % w(r, 0xFF02A8),
             "shopoff": w(r, 0xFF02AA),
             "saved": [w(r, 0xFF0E9A), w(r, 0xFF0E9C)],
             "persist_att": bytes(r[0xC0:0xC0 + 72]).hex(),
             "mstruct": (bytes(r[0x2B4 + 52 * w(r, 0xFF02A0):
                                  0x2B4 + 52 * w(r, 0xFF02A0)
                                  + 52]).hex()
                         if w(r, 0xFF02A0) < 56 else None),
             "buf": s(r, 0xFFBB86)}
        log["snaps"].append(d)
        print(json.dumps(d))
        return d

    def step(pad=""):
        md.step(pad)
        frame[0] += 1
        b = s(md.ram(), 0xFFBB86)
        if b and b != lastbuf[0]:
            lastbuf[0] = b
            log["messages"].append(
                {"frame": frame[0], "text": b.strip()})

    def tap(pad, n=20, idle=200, label=""):
        for _ in range(n):
            step(pad)
        for _ in range(idle):
            step("")
        return snap(label or ("tap " + pad))

    def shot(name):
        save_png(md.screen(),
                 str(out_dir / f"probe_bit0story_{name}.png"))

    pads = []
    for n, pad in parse_route(
            str(REPO / "tools/playtest_route_buc_orig.txt")):
        pads += [pad] * n
    while frame[0] < 4000:
        r = md.ram()
        if w(r, 0xFF00AE) == 1 and leader(r)[2][0] and \
                frame[0] > 3200:
            break
        step(pads[frame[0]] if frame[0] < len(pads) else "")
    last, stable = None, 0
    for _ in range(900):
        pos = leader(md.ram())[2]
        stable = stable + 1 if pos == last else 0
        last = pos
        if stable >= 60:
            break
        step("")
    for _ in range(120):
        step("")
    d = snap("start")
    assert d["bits"]["0"] == 1 and d["gold"] == 1000, d
    dirs = {(0, -1): "U", (1, 0): "R", (0, 1): "D",
            (-1, 0): "L"}

    def path(src, goal, extra_avoid=()):
        # Avoid the Doggon tax-post cell south of the
        # Academy: stepping on it opens the 150-gold
        # ANSWER menu, which C does not quit.
        avoid = ({(117, 120)} | set(extra_avoid)) \
            - {goal, src}
        prev = {src: None}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            for dx, dy in dirs:
                n = (x + dx, y + dy)
                if n not in prev and n not in avoid \
                        and P.edge_ok(
                            x, y, dx, dy, mode=0):
                    prev[n] = (x, y)
                    dq.append(n)
        if goal not in prev:
            raise KeyError(goal)
        p, cur = [], goal
        while cur:
            p.append(cur)
            cur = prev[cur]
        return p[::-1]

    foot = {(111, 125)}
    dq = deque([(111, 125)])
    while dq:
        x, y = dq.popleft()
        for dx, dy in dirs:
            n = (x + dx, y + dy)
            if n not in foot and P.edge_ok(
                    x, y, dx, dy, mode=0):
                foot.add(n)
                dq.append(n)
    assert len(foot) == 359

    def parties():
        r = md.ram()
        out = []
        for i in range(2, 24):
            b = 0xFF02B4 + 52 * i
            if w(r, b) & 0xF == 1 and w(r, b + 2):
                att = w(r, b + 0x22)
                if att >= 32768:
                    att -= 65536
                out.append((w(r, b + 2),
                            (w(r, b + 0xC), w(r, b + 0xE)),
                            att))
        return out

    def walk_to(goal, maxf=90000, extra_avoid=()):
        start = frame[0]
        stuck_pos, stuck_f = None, frame[0]
        loc_since = None
        while frame[0] - start < maxf:
            r = md.ram()
            lb, tb, pos, _txy = leader(r)
            assert w(r, tb + 0x1C) > 0, \
                ("died walking", goal, frame[0])
            loc = w(r, 0xFF0E98)
            if pos == goal and loc == 0xFFFF:
                break
            if loc != 0xFFFF:
                if loc_since is None:
                    loc_since = frame[0]
                if loc == 80:
                    # Battle: B picks STUN/attack.
                    step("B" if frame[0] % 60 < 20
                         else "")
                elif frame[0] - loc_since > 600:
                    # Roaming-party chunk: quit talk,
                    # walk the twin to the south door
                    # and exit the chunk.
                    tap("A", 20, 300,
                        f"walk {goal} chunk more")
                    tap("C", 20, 300,
                        f"walk {goal} chunk quit")
                    walk_twin((5, 9))
                    tap("D", 40, 300,
                        f"walk {goal} chunk door")
                    tap("B", 20, 600,
                        f"walk {goal} chunk exit")
                    loc_since = frame[0]
                else:
                    # Tax post / roaming-party chunk:
                    # C quits the talk/answer menu.
                    step("C" if frame[0] % 60 < 20
                         else "")
                continue
            loc_since = None
            threats = [xy for tid, xy, att in parties()
                       if (att < 0 or tid == 43) and
                       abs(pos[0] - xy[0]) +
                       abs(pos[1] - xy[1]) <= 2]
            stepped = False
            if threats and pos != goal:
                best = None
                for c in foot:
                    if abs(c[0] - pos[0]) + \
                            abs(c[1] - pos[1]) > 4:
                        continue
                    score = min(
                        abs(c[0] - t[0]) + abs(c[1] - t[1])
                        for t in threats)
                    if best is None or score > best[0]:
                        best = (score, c)
                if best and best[1] != pos:
                    try:
                        q = path(pos, best[1])
                        if len(q) > 1:
                            step(dirs[(q[1][0] - pos[0],
                                       q[1][1] - pos[1])])
                            stepped = True
                    except Exception:
                        pass
            if stepped:
                continue
            if pos != stuck_pos:
                stuck_pos, stuck_f = pos, frame[0]
            if frame[0] - stuck_f > 400:
                # Blocked (roaming party on the next
                # cell): sidestep in a rotating
                # direction until free.
                step("RDLU"[(frame[0] // 60) % 4])
                continue
            if frame[0] % 2000 == 0:
                snap(f"walk {goal} tick")
            try:
                q = path(pos, goal, extra_avoid)
            except KeyError:
                snap(f"walk {goal} FAIL pos={pos}")
                raise
            if len(q) < 2:
                break
            if q[1] in [xy for tid, xy, att
                        in parties()]:
                # Roaming party (e.g. Doggon tax post)
                # on the next cell: stepping into it
                # enters its chunk/tax menu. Wait for
                # it to move on instead.
                step("")
                continue
            step(dirs[(q[1][0] - pos[0],
                       q[1][1] - pos[1])])
        return snap(f"walk_to {goal}")

    def walk_twin(goal, maxf=30000):
        start = frame[0]
        best, bestf = None, frame[0]
        while frame[0] - start < maxf:
            r = md.ram()
            xy = leader(r)[3]
            if xy == goal:
                break
            dist = abs(xy[0] - goal[0]) + \
                abs(xy[1] - goal[1])
            if best is None or dist < best:
                best, bestf = dist, frame[0]
            if frame[0] - bestf > 1500:
                break
            if w(r, 0xFF0110) != 0:
                pad = "A" if frame[0] % 60 < 20 else ""
            elif xy[0] != goal[0]:
                pad = "R" if goal[0] > xy[0] else "L"
            else:
                pad = "D" if goal[1] > xy[1] else "U"
            step(pad)
        return snap(f"walk_twin {goal}")

    def dismiss(na, label):
        # A = MORE advances queued messages, then
        # C = QUIT closes the TALK menu.
        for kk in range(na):
            tap("A", 20, 300, f"{label} more{kk}")
        tap("C", 20, 300, label + " quit")
        return snap(label)

    dream_pending = [False]

    def camp(label="camp"):
        tap("S", 20, 600, label + " menu")
        for kk in range(5):
            tap("D", 6, 120, f"{label} down{kk}")
        d = tap("B", 20, 900, label + " exit")
        # CAMP queues a Nexus dream message ($FFBE46)
        # blocking movement/menus until A/MORE; the
        # next walk/menu dismisses it exactly once
        # (A otherwise engages auto-walk).
        dream_pending[0] = True
        for kk in range(40):
            if d["loc"] != 80:
                break
            d = tap("B", 20, 600, f"{label} battle{kk}")
        return d

    def dismiss_dream(tag):
        if dream_pending[0]:
            dream_pending[0] = False
            d = tap("A", 20, 300, tag + " dream")
            # CAMP to dusk can drop straight into a
            # roaming battle on the dream dismiss;
            # fight it out with B before continuing.
            for kk in range(60):
                if d["loc"] != 80:
                    break
                d = tap("B", 20, 600,
                        f"{tag} dream battle{kk}")


    def goto_menu(idx, tag):
        for kk in range(24):
            cur = int(md.ram()[0xBB72])
            if cur == idx:
                return snap(f"{tag} at {idx}")
            tap("D" if cur < idx else "U", 6, 120,
                f"{tag} move{kk}")
        raise AssertionError((tag, idx,
                              int(md.ram()[0xBB72])))

    def find_char(template):
        r = md.ram()
        inside = w(r, 0xFF0E98) != 0xFFFF
        best = (None, None)
        for i in range(56):
            b = 0xFF02B4 + 52 * i
            if w(r, b + 2) == template:
                xy = (w(r, b + 0xC), w(r, b + 0xE))
                if inside and xy[0] < 32 and xy[1] < 32 \
                        and xy != (0, 0):
                    return i, xy
                if best[0] is None:
                    best = (i, xy)
        return best

    def talk_template(template, tag):
        slot, xy = find_char(template)
        assert slot is not None, (tag, template)
        cur = leader(md.ram())[3]
        cands = sorted(
            [(xy[0] + dx, xy[1] + dy) for dx, dy in dirs],
            key=lambda c: abs(c[0] - cur[0])
            + abs(c[1] - cur[1]))
        for c in cands:
            walk_twin(c)
            if leader(md.ram())[3] == c:
                break
        pos = leader(md.ram())[3]
        slot, xy = find_char(template)
        dxy = (xy[0] - pos[0], xy[1] - pos[1])
        if dxy not in dirs:
            r = md.ram()
            chars = [(i, w(r, 0xFF02B4 + 52 * i + 2),
                      w(r, 0xFF02B4 + 52 * i + 0xC),
                      w(r, 0xFF02B4 + 52 * i + 0xE))
                     for i in range(56)
                     if w(r, 0xFF02B4 + 52 * i + 2)]
            raise AssertionError((tag, pos, xy, chars))
        tap(dirs[dxy], 6, 60, tag + " face")
        d = tap("C", 20, 900, tag + " talk")
        tap("A", 20, 300, tag + " dismiss")
        return d

    def bribe_twice(tag):
        for n in range(2):
            goto_menu(8, f"{tag} bribe{n} menu")
            d = tap("B", 20, 900, f"{tag} bribe{n}")
            shot(f"{tag}_bribe{n}")
            tap("A", 20, 300, f"{tag} bribe{n} dismiss")
        return snap(tag + " bribed")

    def buy_gems():
        # Gem trade funds the flight. Bribe
        # Bribe on template 31 itself is
        # counterproductive: attitude 100 makes
        # DragSt cost 1110 (the $2EA92 muls.w+ext.l
        # at $02EB68 truncates (att-50)*v to int16;
        # see dragon_arrival_static_sweep). Instead
        # Bribe the Mind shopkeeper at anchor 44
        # (template 17, m20=2 halving slot 2), buy
        # Gems there and sell them to template 31
        # (m20=32 doubling slot 2).
        walk_to((121, 111))
        tap("D", 6, 30, "face shop35")
        d = tap("B", 20, 900, "enter shop35")
        assert d["loc"] == 48 and d["locword"] == "302C", d
        d = talk_template(31, "shop35")
        assert d["m20"] == 2, d
        if d["attitude"] < 100:
            goto_menu(8, "shop35 bribe menu")
            d = tap("B", 20, 600, "shop35 bribe")
            tap("A", 20, 300, "shop35 bribe dismiss")
            d = snap("shop35 after bribe")
        assert d["attitude"] == 100, d
        log["shop35_bribe"] = {"gold": d["gold"],
                               "attitude": d["attitude"],
                               "m20": d["m20"]}
        goto_menu(5, "shop35 buy menu")
        tap("B", 20, 600, "shop35 buy list")
        shot("shop35_buy_list")
        tap("D", 6, 300, "shop35 gems down1")
        tap("D", 6, 300, "shop35 gems down2")
        shot("shop35_gems")
        for n in range(8):
            d = tap("B", 20, 300, f"buy gem{n}")
        shot("shop35_gems_bought")
        assert d["goods2"] == 8, d
        log["gems_bought"] = {"gold": d["gold"],
                              "goods2": d["goods2"]}
        for btn in ("C", "C"):
            tap(btn, 20, 300, "shop35 back " + btn)
        # Wait inside until night (clock 100-500),
        # then CAMP sets clock 540 = dawn: exiting
        # Mind at dusk meets sorcerer hunters/tax
        # parties that kill solo Buc.
        for _ in range(45000):
            if 100 <= w(md.ram(), 0xFF0E16) <= 500:
                break
            step("")
        snap("shop44 night wait done")
        d = camp("camp shop35")
        assert d["loc"] == 0xFFFF, d
        dismiss_dream("shop44 exit")

    def use_dragst(label):
        dismiss_dream(label)
        tap("S", 20, 250, label + " menu")
        tap("B", 20, 250, label + " inven")
        tap("B", 20, 250, label + " goods")
        tap("D", 6, 90, label + " down0")
        tap("D", 6, 90, label + " down1")
        shot(label)
        return tap("B", 20, 400, label + " use")


    def chase_sell_buy():
        # 1. Chase roaming template 31, buy DragSt.
        result = "timeout"
        chase_stuck = [None, frame[0]]
        for _k in range(90000):
            if _k % 20000 == 0:
                d = snap(f"chase tick {_k}")
                shot(f"chase_tick_{_k}")
                log.setdefault("chase_ticks", []).append(
                    {"k": _k, "pos": d["pos"],
                     "parties": parties()})
            r = md.ram()
            pos = leader(r)[2]
            loc = w(r, 0xFF0E98)
            f = None
            for tid, xy, att in parties():
                if tid == 31:
                    f = xy
            if loc == 80:
                tap("B", 20, 600, "chase battle")
                continue
            if loc in (17, 27, 30):
                # Roaming-party chunk (tax/beggar):
                # quit talk and exit south door.
                tap("A", 20, 300, "chase chunk more")
                tap("C", 20, 300, "chase chunk quit")
                walk_twin((5, 9))
                tap("D", 40, 300, "chase chunk door")
                tap("B", 20, 600, "chase chunk exit")
                continue
            if loc != 0xFFFF:
                result = f"loc{loc}@{frame[0]}"
                break
            pad = ""
            if f and not (f in foot or any(
                    (f[0] + dx, f[1] + dy) in foot
                    for dx, dy in dirs)):
                # Merchant roamed out of the foot
                # component: head for its home cell.
                try:
                    q = path(pos, (104, 128))
                    if len(q) > 1:
                        pad = dirs[(q[1][0] - pos[0],
                                    q[1][1] - pos[1])]
                except Exception:
                    pass
            if f and (f in foot or any(
                    (f[0] + dx, f[1] + dy) in foot
                    for dx, dy in dirs)):
                if abs(pos[0] - f[0]) + \
                        abs(pos[1] - f[1]) <= 1 and not (
                        dragon_target is not None
                        and 100 <= pos[0] <= 130
                        and 100 <= pos[1] <= 120):
                    result = f"adjacent@{frame[0]}"
                    break
                best = None
                goals = [(104, 128)] if (
                    dragon_target is not None
                    and 100 <= pos[0] <= 130
                    and 100 <= pos[1] <= 120) else \
                    [f] + [(f[0] + dx, f[1] + dy)
                           for dx, dy in dirs]
                for c in goals:
                    try:
                        q = path(pos, c)
                    except Exception:
                        continue
                    if best is None or len(q) < len(best):
                        best = q
                if best and len(best) > 1:
                    pad = dirs[(best[1][0] - pos[0],
                                best[1][1] - pos[1])]
            else:
                threats = [xy for tid, xy, att in parties()
                           if (att < 0 or tid == 43) and
                           abs(pos[0] - xy[0]) +
                           abs(pos[1] - xy[1]) <= 5]
                if threats:
                    best = None
                    for c in foot:
                        if abs(c[0] - pos[0]) + \
                                abs(c[1] - pos[1]) > 6:
                            continue
                        score = min(
                            abs(c[0] - t[0]) + abs(c[1] - t[1])
                            for t in threats)
                        if best is None or score > best[0]:
                            best = (score, c)
                    if best and best[1] != pos:
                        try:
                            q = path(pos, best[1])
                            if len(q) > 1:
                                pad = dirs[(q[1][0] - pos[0],
                                            q[1][1] - pos[1])]
                        except Exception:
                            pass
            if pos != chase_stuck[0]:
                chase_stuck = [pos, frame[0]]
            elif frame[0] - chase_stuck[1] > 400:
                pass
            step(pad)
        log["chase"] = result
        snap("chase end")
        assert result.startswith("adjacent@"), result
        # Merchant may be met anywhere it roamed
        # to, not only at (103,128): enter its
        # chunk facing it, then talk generically.
        # (The old bit0-only BL+U entry assumed the
        # merchant west of the party at its home
        # cell; the refactored chase meets it
        # elsewhere, e.g. (101,126).)
        pos = leader(md.ram())[2]
        if w(md.ram(), 0xFF0E98) != 17:
            # Nearest template-31 party (the chase
            # loop takes the last one; parties()
            # order is slot order, so re-pick by
            # distance). Step toward an adjacent
            # foot cell, re-reading the merchant
            # each step -- never walk_to the
            # merchant's own cell, which may be
            # outside the foot component.
            dxy = None
            for _try in range(4000):
                pos = leader(md.ram())[2]
                cand = [xy for tid, xy, att
                        in parties() if tid == 31]
                assert cand, pos
                mxy = min(cand, key=lambda xy:
                          abs(xy[0] - pos[0])
                          + abs(xy[1] - pos[1]))
                dxy = (mxy[0] - pos[0],
                       mxy[1] - pos[1])
                if dxy in dirs:
                    break
                best = None
                for c in [mxy] + [
                        (mxy[0] + dx, mxy[1] + dy)
                        for dx, dy in dirs]:
                    if c not in foot:
                        continue
                    try:
                        q = path(pos, c)
                    except Exception:
                        continue
                    if best is None or \
                            len(q) < len(best):
                        best = q
                if best and len(best) > 1:
                    step(dirs[(best[1][0] - pos[0],
                               best[1][1] - pos[1])])
                else:
                    step("")
            assert dxy in dirs, (pos, mxy)
            d = tap("B" + dirs[dxy], 40, 600,
                    "enter chunk")
            # Terrain chunk loc varies with the
            # cell the merchant roamed to (15/17
            # near its home, 27 observed at
            # (105,124)); the m20==32 assert after
            # TALK pins it as template 31's chunk.
            assert d["loc"] not in (0xFFFF, 80), d
        shot("merchant_chunk")
        r = md.ram()
        d = tap("C", 20, 900, "talk merchant")
        for kk in range(20):
            if d["loc"] != 80:
                break
            d = tap("B", 20, 600,
                    f"merchant battle{kk}")
        tap("A", 20, 300, "merchant dismiss")
        d = snap("merchant talked")
        assert d["m20"] == 32, d
        log["merchant31"] = {
            "loc": d["loc"], "attitude": d["attitude"],
            "m20": d["m20"], "gold": d["gold"]}


        if dragon_target is not None:
            # Sell the 8 Gems (TALK index 6): template 31
            # m20=32 doubles slot 2, sell = price/2.
            goto_menu(6, "sell menu")
            tap("B", 20, 600, "sell list")
            tap("D", 6, 300, "sell down0")
            tap("D", 6, 300, "sell down1")
            shot("sell_list")
            for n in range(8):
                d = tap("B", 20, 300, f"sell gem{n}")
                shot(f"sell_gem{n}")
            log["gems_sold"] = {"gold": d["gold"],
                                "goods2": d["goods2"]}
            assert d["goods2"] == 0, d
            tap("C", 20, 300, "sell back")
        goto_menu(5, "buy menu")
        tap("B", 20, 600, "buy list")
        shot("buy_list")
        d = tap("B", 20, 600, "buy DragSt")
        shot("bought")
        if dragon_target is not None:
            assert d["goods22"] == 1 and d["gold"] > 500, d
            log["dragst"] = {"gold_after": d["gold"]}
        else:
            assert d["gold"] == 14 and d["goods22"] == 1, d
        for btn in ("A", "A", "C", "S", "C"):
            tap(btn, 20, 400, "back " + btn)
        if dragon_target is not None:
            # Exit by the south door in daylight:
            # CAMP from this chunk (dusk or dawn)
            # drops solo Buc into a roaming beast
            # battle with no flee option, which he
            # loses (live-observed both ways).
            walk_twin((5, 9))
            tap("D", 40, 300, "merchant door south")
            d = tap("B", 20, 600, "merchant door exit")
            if d["loc"] != 0xFFFF:
                d = camp("camp merchant")
        else:
            # Door exit proper (the dragon sequence
            # above re-enters and camps, which is
            # timing-proven there; camping here at
            # this earlier clock meets a beast).
            walk_twin((5, 9))
            d = snap("merchant door")
            if d["loc"] != 0xFFFF:
                d = tap("D", 40, 300,
                        "merchant door south")
                if d["loc"] != 0xFFFF:
                    d = tap("B", 20, 600,
                            "merchant door exit")
            if d["loc"] != 0xFFFF:
                d = camp("camp merchant")
        assert d["loc"] == 0xFFFF, d

        # 2. Plain control: USE refused while bit 0 set.
        d = use_dragst("use_before")
        shot("use_before")
        assert d["bits"]["0"] == 1 and d["goods22"] == 1 \
            and d["mode6"] == "0000", d
        assert "can't use" in d["buf"], d
        for btn in ("C", "C", "C"):
            tap(btn, 20, 120, "use back " + btn)


    if dragon_target is None and not topic38:
        # topic38 uses the dragon runs' ordering
        # (story first, no DragSt chase): the
        # standalone ordering dies deterministically
        # to the camp-temple battle at frame 41163
        # before Algoro (recorded 2026-12-26).
        chase_sell_buy()

    def academy_talk(tag):
        walk_to((117, 113))
        tap("L", 6, 30, "face academy " + tag)
        d = tap("B", 20, 900, "enter academy " + tag)
        assert d["loc"] == 156 \
            and d["locword"] == "301E", d
        for wp in [(24, 16), (24, 8), (23, 7), (7, 7),
                   (7, 11), (9, 12)]:
            walk_twin(wp)
        tap("D", 6, 30, "face thalmus " + tag)
        return tap("C", 20, 900, "talk thalmus " + tag)

    # 3. STUN lesson (case 1).
    d = academy_talk("case1")
    assert d["script"] == "0001A228" \
        and d["bits"]["161"] == 1 \
        and d["bits"]["0"] == 1, d
    shot("case1")
    for kk in range(14):
        d = tap("A", 20, 400, f"case1 more{kk}")
        if d["loc"] == 0xFFFF and d["lock"] == "0000" \
                and kk > 5:
            break
    d = snap("after case1")
    assert d["loc"] == 0xFFFF and d["xp"] == 25 \
        and d["bits"]["0"] == 1, d

    # 4. Temple: Ak Thul sets bit 162, grants paper.
    walk_to((120, 108))
    tap("U", 6, 30, "face temple")
    d = tap("B", 20, 900, "enter temple")
    assert d["loc"] == 52 and d["locword"] == "302B", d
    walk_twin((5, 5))
    tap("U", 6, 30, "face ak thul")
    d = tap("C", 20, 900, "talk ak thul")
    assert d["bits"]["162"] == 1, d
    shot("akthul")
    dismiss(3, "ak done")
    # Exit by the door, not CAMP: camping to dusk
    # puts a night beast on the temple approach and
    # solo Buc loses that battle in the plain run.
    walk_twin((5, 9))
    tap("D", 40, 300, "temple door south")
    d = tap("B", 20, 600, "temple door exit")
    if d["loc"] != 0xFFFF:
        for _ in range(6000):
            if 100 <= w(md.ram(), 0xFF0E16) <= 500:
                break
            step("")
        d = camp("camp temple")
    assert d["loc"] == 0xFFFF, d

    # 5. Assignment (bit 163), key, chest Map.
    d = academy_talk("assign")
    assert d["bits"]["162"] == 0 \
        and d["bits"]["163"] == 1, d
    shot("assign")
    dismiss(6, "assign done")
    for wp in [(7, 7), (7, 4), (5, 3)]:
        walk_twin(wp)
    tap("L", 6, 60, "face key")
    d = tap("B", 20, 600, "pick sorc key")
    assert d["keys"] == "0100", d
    walk_twin((6, 3))
    tap("R", 6, 60, "face chest")
    d = tap("B", 20, 600, "open chest")
    shot("chest")
    # Map = items bit 6 (code 838, minor 6).
    assert int(d["items"][0:2], 16) & 0x40, d
    dismiss(2, "chest done")
    for _ in range(6000):
        if 600 <= w(md.ram(), 0xFF0E16) <= 2000:
            break
        step("")
    d = camp("camp academy")
    assert d["loc"] == 0xFFFF, d

    # 6. Hermit Algoro: TALK -> Fight, victory, Eye.
    # Wait for roaming parties (Doggon tax post) to
    # clear the hermit approach before walking it.
    for _wait in range(400):
        near = [(tid, xy) for tid, xy, att in parties()
                if abs(xy[0] - 118) + abs(xy[1] - 120)
                <= 6]
        if not near:
            break
        for _ in range(60):
            step("")
    snap("hermit approach clear")
    walk_to((118, 120))
    tap("U", 6, 30, "face shack")
    d = tap("B", 20, 900, "enter hermit")
    assert d["loc"] == 66 and d["locword"] == "302E", d
    tap("U", 2, 30, "face algoro")
    d = tap("C", 20, 900, "talk algoro")
    assert "HATE Sorcerers" in d["buf"], d
    shot("algoro")
    if topic38:
        # TALK -> Job (index 0, C 50): topic 22
        # rec95, $FF02A4 = 38, then the tick bark
        # arm dispatches topic 38 rec98 (text 194,
        # CLEAR bit 163, battle-end). No Fight pick.
        d = snap("job index")
        assert d["menu_idx"] == 0, d
        assert d["bits"]["163"] == 1, d
        d = tap("B", 20, 900, "pick job")
        log["topic38_job"] = d
        for kk in range(80):
            r = md.ram()
            if w(r, 0xFF0E98) == 80:
                break
            d = tap("A", 20, 300, f"job bark{kk}")
            if d["loc"] == 80:
                break
        d = snap("after job bark")
        shot("topic38")
        log["topic38_bark"] = d
        assert any("Time to die" in m["text"]
                   for m in log["messages"]), \
            log["messages"][-8:]
        assert d["bits"]["163"] == 0, d
        assert d["loc"] == 80, d
    else:
        for kk in range(10):
            tap("D", 6, 120, f"talk down{kk}")
        d = snap("fight index")
        assert d["menu_idx"] == 10, d
        tap("B", 20, 900, "pick fight")
    for kk in range(40):
        d = tap("B", 20, 900, f"battle{kk}")
        if d["loc"] != 80:
            break
    d = snap("after battle")
    shot("battle")
    # So Eye = items bit 16; ev7 spawn gate cleared.
    assert d["loc"] == 66 and d["bits"]["7"] == 0, d
    assert int(d["items"][4:6], 16) & 0x01, d
    assert d["hp"] > 0, d
    # Door exit again: CAMP to dusk at HP ~14 loses
    # to the night beast on the Academy leg.
    walk_twin((5, 10))
    d = tap("D", 40, 300, "hermit door south")
    if topic38 and d["loc"] == 0xFFFF:
        # Job ordering exits on the door step
        # itself; B here would re-enter the terrain
        # chunk (loc 16) and the camp battle then
        # kills the HP-8 party (observed).
        pass
    else:
        d = tap("B", 20, 600, "hermit door exit")
        if d["loc"] != 0xFFFF:
            for _ in range(3000):
                step("")
            d = camp("camp hermit")
    assert d["loc"] == 0xFFFF, d

    if dragon_target is not None:
        # Gem arbitrage, then stock supplies at the
        # Mind shop for the flight: 38/38 per step.
        buy_gems()
        chase_sell_buy()
        walk_to((121, 111))
        tap("D", 6, 30, "face shop44 supplies")
        d = tap("B", 20, 900, "enter shop44 supplies")
        assert d["loc"] == 48 and d["locword"] == "302C", d
        talk_template(31, "supplies")
        goto_menu(5, "supplies buy menu")
        tap("B", 20, 600, "supplies buy list")
        shot("supplies_buy_list")
        need = {57: 1200, 249: 4332, 308: 5244, 391: 7486,
                392: 8094, 401: 8588,
                405: 8588}[dragon_target] + \
            (800 if dragon_target in (249, 308)
             else 1200) + (2400 if knight_symbol
                           else 0) + (14000
                                      if feather_join
                                      else 0)
        d = snap("supplies before")
        food_units = max(0, (need - d["food"] + 99) // 100)
        water_units = max(0, (need - d["water"] + 99) // 100)
        for n in range(food_units):
            d = tap("B", 20, 150, f"buy food{n}")
        tap("D", 6, 300, "supplies water down")
        for n in range(water_units):
            d = tap("B", 20, 150, f"buy water{n}")
        shot("supplies_bought")
        log["supplies"] = {"need_each": need,
                           "food_units": food_units,
                           "water_units": water_units,
                           "gold": d["gold"],
                           "food": d["food"],
                           "water": d["water"]}
        assert d["food"] >= need and d["water"] >= need, d
        for btn in ("C", "C"):
            tap(btn, 20, 300, "supplies back " + btn)
        for wp in [(8, 7), (8, 9)]:
            walk_twin(wp)
        tap("D", 40, 300, "supplies door south")
        d = tap("B", 20, 600, "supplies door exit")
        if d["loc"] != 0xFFFF:
            d = camp("camp supplies")
            for kk in range(3):
                tap("A", 20, 300, f"dream2 dismiss{kk}")
        assert d["loc"] == 0xFFFF, d

    # 7. Return: CLUE + case 0, bit-0 clear, dispersal.
    pre = snap("pre case0")
    d = academy_talk("eye")
    assert d["script"] == "00019F90" \
        and d["bits"]["164"] == 1 \
        and d["bits"]["0"] == 1, d
    shot("case0")
    for kk in range(24):
        d = tap("A", 20, 200, f"case0 more{kk}")
        if d["pos"] == [164, 122] \
                and d["bits"]["0"] == 0 \
                and d["loc"] in (15, 0xFFFF):
            break
    d = snap("after case0")
    shot("dispersal")
    # Dispersal lands loc 15 (164,122); a roaming
    # beast/tax encounter may already be open (loc 80
    # battle or ANSWER menu) by the time the script
    # lock clears.
    assert d["pos"] == [164, 122] \
        and d["loc"] in (15, 80, 0xFFFF), d
    if d["loc"] == 80:
        for kk in range(40):
            d = tap("B", 20, 900, f"dispersal battle{kk}")
            if d["loc"] != 80:
                break
        assert d["hp"] > 0, d
    assert [d["bits"][str(n)] for n in range(7)] == \
        [0, 0, 0, 0, 0, 0, 1], d
    log["bitmap_diff"] = {
        "pre_case0_talk": pre["bitmap"],
        "after_case0": d["bitmap"]}
    # Tax ANSWER menu at the dispersal cell: C quits.
    for btn in ("C", "C", "A", "C"):
        tap(btn, 20, 400, "tax back " + btn)
        if w(md.ram(), 0xFF00AC) == 0:
            break
    if w(md.ram(), 0xFF0E98) != 0xFFFF:
        d = camp("camp dispersal")
    else:
        d = snap("dispersal overworld")
    assert d["loc"] == 0xFFFF and d["pos"] == [164, 122], d

    if topic38:
        # Stop at dispersal: no DragSt was bought in
        # this ordering, and the USE/board half is
        # already live-proven by the dragon runs.
        log["verdict"] = (
            "topic 38 = Job follow-up: TALK -> Job "
            "at Algoro (bit 163 set) fired rec98 "
            "text 194, cleared bit 163, battle-end "
            "into loc 80, victory Eye, case 0 "
            "dispersal; plain ROM, no forge, no "
            "Fight pick")
        log["static_sweep"] = topic38_static_sweep(
            Path(rom_path).read_bytes())
        out = out_dir / "probe_topic38_log.json"
        out.write_text(json.dumps(log, indent=1))
        print(out)
        print(log["verdict"])
        return

    # 8. USE DragSt, no forge: summon + board.
    d = use_dragst("use_after")
    shot("use_after")
    assert d["bits"]["0"] == 0 and d["goods22"] == 0, d
    r = md.ram()
    dragons = []
    for i in range(24):
        b = 0xFF02B4 + 52 * i
        if w(r, b) & 0xF == 2 and w(r, b + 6) == 4:
            dragons.append([i, w(r, b + 0xC),
                            w(r, b + 0xE)])
    log["dragons"] = dragons
    assert dragons, dragons
    for btn in ("C", "C", "C"):
        tap(btn, 20, 120, "summon back " + btn)
    pos = leader(md.ram())[2]
    dx = dragons[0][1] - pos[0]
    dy = dragons[0][2] - pos[1]
    pad = dirs.get((dx, dy))
    if pad is None:
        # Walk adjacent first (closed loop, foot BFS
        # may not cover the dispersal component; use
        # greedy steps toward the dragon).
        for _ in range(40):
            pos = leader(md.ram())[2]
            dx = dragons[0][1] - pos[0]
            dy = dragons[0][2] - pos[1]
            if abs(dx) + abs(dy) <= 1:
                break
            step("R" if dx > 0 else "L" if dx < 0
                 else "D" if dy > 0 else "U")
            for _ in range(50):
                step("")
        pos = leader(md.ram())[2]
        pad = dirs[(dragons[0][1] - pos[0],
                    dragons[0][2] - pos[1])]
    d = tap("B" + pad, 40, 600, "board dragon")
    shot("board")
    assert d["mode6"] == "0004", d
    if dragon_target is not None:
        targets = {57: ((170, 109), "U", 157),
                   249: ((152, 20), "U", 69),
                   308: ((244, 180), "L", 104),
                   391: ((331, 92), "U", 122),
                   392: ((13, 184), "L", 170),
                   401: ((8, 192), "L", 174),
                   405: ((329, 184), "U", 131)}
        approach, enter_dir, dest = targets[dragon_target]
        board = leader(md.ram())[2]
        dist = _vessel_dragon_dist(rom_path, approach)
        # Stride-aware flight (2026-12-26): the Dragon
        # moves exactly 2 cells per world tick, so only
        # same-parity cells as the boarding cell are
        # reachable mounted. The old greedy controller
        # oscillated at opposite-parity turns (391:
        # 330<->332 around x=331) until supplies ran
        # out -- a probe limitation, not momentum.
        # Fly cardinal legs to a parity-matched
        # dismountable cell, C-dismount, walk on foot
        # (stride 1) to the approach, B-enter.
        dismount, foot_steps = _dragon_dismount_cell(
            approach, board)
        ddist = _vessel_dragon_dist(rom_path, dismount)
        # Leg order from greedy BFS descent to the
        # dismount cell (clean 2-leg paths for every
        # target; both legs even-length by parity).
        pos, seq = board, ""
        while pos != dismount:
            cands = sorted(
                (ddist.get((pos[0] + dx, pos[1] + dy),
                           9999), dirs[(dx, dy)],
                 (pos[0] + dx, pos[1] + dy))
                for dx, dy in dirs
                if (pos[0] + dx, pos[1] + dy) in ddist)
            seq += cands[0][1]
            pos = cands[0][2]
        legs = []
        for ch in seq:
            if legs and legs[-1][0] == ch:
                legs[-1][1] += 1
            else:
                legs.append([ch, 1])
        assert all(n % 2 == 0 for _d, n in legs), legs
        log["flight"] = {"target": dragon_target,
                         "approach": list(approach),
                         "board": list(board),
                         "dismount": list(dismount),
                         "dismount_foot_steps": foot_steps,
                         "bfs_steps": dist[board],
                         "legs": legs, "trace": []}
        steps = 0
        for leg_dir, leg_len in legs:
            axis = 0 if leg_dir in "LR" else 1
            sign = 1 if leg_dir in "RD" else -1
            goal = leader(md.ram())[2][axis] \
                + sign * leg_len
            guard = 0
            while (goal - leader(md.ram())[2][axis]) \
                    * sign > 0 and guard < 30000:
                step(leg_dir)
                guard += 1
                if w(md.ram(), 0xFF0E98) != 0xFFFF:
                    d = snap("flight interrupted")
                    raise AssertionError(d)
            # Settle: no glide is expected on release
            # (live-measured); assert exact leg end.
            last, stable = leader(md.ram())[2], 0
            for _ in range(900):
                step("")
                pp = leader(md.ram())[2]
                stable = stable + 1 if pp == last else 0
                last = pp
                if stable >= 60:
                    break
            steps += leg_len
            d = snap(f"fly leg {leg_dir}{leg_len}")
            log["flight"]["trace"].append(
                {"leg": leg_dir, "len": leg_len,
                 "pos": d["pos"], "hp": d["hp"],
                 "food": d["food"], "water": d["water"],
                 "gold": d["gold"], "frame": d["frame"]})
            assert d["hp"] > 0 and d["mode6"] == "0004", d
        log["flight"]["steps"] = steps
        d = snap("dismount cell")
        shot("approach")
        assert d["pos"] == list(dismount) \
            and d["mode6"] == "0004" and d["hp"] > 0, d
        log["flight"]["arrival"] = {
            "hp": d["hp"], "food": d["food"],
            "water": d["water"], "gold": d["gold"]}
        d = tap("C", 20, 600, "dismount")
        assert d["mode6"] == "0000" \
            and d["pos"] == list(dismount), d
        log["flight"]["dismount_pos"] = d["pos"]
        if dragon_target == 405:
            # Stand-on entry (see docstring): facing
            # the class-19 key from the south approach
            # must NOT enter (negative control); then
            # step onto the key and B-enter standing
            # on it via the dir-4 recursion.
            d = walk_to((329, 185))
            # B+U facing the key: the facing test
            # fails and the dir-4 recursion finds no
            # anchor at (329,185), so no entry. (A
            # plain face tap steps onto the key --
            # live-observed 2026-12-26 -- so the
            # control presses B with the direction;
            # the held U may still step onto the key
            # afterwards, which is fine: entry must
            # not happen until B is pressed standing
            # on it.)
            r = md.ram()
            near = []
            for i in range(56):
                b = 0xFF02B4 + 52 * i
                if w(r, b + 0xC) > 300:
                    near.append([i, w(r, b), w(r, b + 2),
                                 w(r, b + 6),
                                 w(r, b + 0xC),
                                 w(r, b + 0xE)])
            log["flight"]["near_key_chars"] = near
            d = tap("BU", 6, 120, "405 facing control")
            shot("facing_control")
            # Facing B must not enter anchor 405. It
            # may enter the terrain chunk instead
            # (entity arm, loc 22 live-observed
            # 2026-12-26); CAMP back out if so.
            assert d["loc"] != 131 and \
                d["pos"] in ([329, 185], [329, 184]), d
            log["flight"]["facing_control"] = {
                "pos": d["pos"], "loc": d["loc"],
                "frame": d["frame"]}
            if d["loc"] != 0xFFFF:
                d = camp("camp 405 control")
                dismiss_dream("405 control")
                assert d["loc"] == 0xFFFF, d
            if d["pos"] != list(approach):
                d = walk_to(approach)
            assert d["pos"] == list(approach) \
                and d["mode6"] == "0000", d
            tap("U", 6, 30, "405 face north on key")
            d = tap("B", 20, 900, "enter anchor 405")
        else:
            if d["pos"] != list(approach):
                d = walk_to(approach)
            assert d["pos"] == list(approach) \
                and d["mode6"] == "0000", d
            d = tap("B" + enter_dir, 40, 900,
                    "enter anchor")
        shot("entered")
        assert d["loc"] == dest and d["locword"] == \
            "%04X" % (0x3000 | dragon_target) and \
            d["saved"] == list(approach), d
        log["flight"]["entered"] = {
            "loc": d["loc"], "locword": d["locword"],
            "saved": d["saved"], "frame": d["frame"],
            "hp": d["hp"], "food": d["food"],
            "water": d["water"], "gold": d["gold"]}
        if dragon_target == 405:
            # Trap-room occupants on un-forged entry.
            # Fezzik (template 342) spawn is not
            # asserted: entry lands at clock 113
            # after the CAMP control and his spawn
            # is time-gated (live-proven under forged
            # arrival 2026-12-20); record, don't claim.
            r = md.ram()
            chars = []
            for i in range(56):
                b = 0xFF02B4 + 52 * i
                if w(r, b + 2):
                    chars.append(
                        [i, w(r, b + 2),
                         w(r, b + 0xC), w(r, b + 0xE)])
            log["flight"]["inside_chars"] = chars
            log["flight"]["fezzik_spawned"] = \
                any(c[1] == 342 for c in chars)
        if dragon_target == 57:
            # Recruitment leg 1 (un-forged victory
            # prerequisite): Hack's greeting chain at
            # anchor 57, plain ROM. Party array and
            # bits 13/165 before/after; Show without
            # the Knight symbol 833 must not join.
            def party_array():
                r = md.ram()
                return [w(r, 0xFF0E82 + 2 * i)
                        for i in range(6)]

            def bit_now(n):
                return bit(md.ram(), n)

            log["recruit"] = {
                "party_before": party_array(),
                "bit13_before": bit_now(13),
                "bit165_before": bit_now(165),
                "slash_slot": find_char(75)[0],
                "hack_slot": find_char(74)[0],
                "entry_twinxy": snap("recruit entry")
                ["twinxy"]}
            assert log["recruit"]["slash_slot"] is not None
            assert log["recruit"]["hack_slot"] is not None
            assert log["recruit"]["party_before"][1] == 0
            # Interior BFS (chunk 234, 32x32) to a cell
            # adjacent to Hack's twin (slot +2 = 115 at
            # (23,8)); greedy walk_twin stalls on the
            # guild-hall walls (live-observed (23,15)).
            rom_bytes = Path(rom_path).read_bytes()
            terrain = [((rom_bytes[0x5EDC4 + 2 * tt] << 8
                         | rom_bytes[0x5EDC4 + 2 * tt + 1])
                        >> 10) & 0x3F for tt in range(512)]
            walk_terrain = {1, 5, 6, 7, 9, 17, 18, 19,
                            25, 26, 27, 28}

            def cell_tile(r, x, y):
                buf = (w(r, 0xFFA896 + 4 * 234) << 16) | \
                    w(r, 0xFFA896 + 4 * 234 + 2)
                if 0xFF0000 <= buf < 0x1000000 - 2048:
                    return w(r, buf + 2 * (y * 32 + x)) \
                        & 0x1FF
                return -1

            r = md.ram()
            npc_cells = set()
            for i in range(56):
                b = 0xFF02B4 + 52 * i
                if w(r, b) & 0xF in (4, 5):
                    npc_cells.add((w(r, b + 0xC),
                                   w(r, b + 0xE)))
            start = leader(r)[3]
            npc_cells.discard(start)
            goals = {(23, 9), (22, 8), (24, 8), (23, 7)}
            goals -= npc_cells
            from collections import deque as _dq
            q = _dq([start])
            prev = {start: None}
            while q:
                x, y = q.popleft()
                if (x, y) in goals:
                    break
                for dx, dy in ((0, -1), (1, 0), (0, 1),
                               (-1, 0)):
                    n = (x + dx, y + dy)
                    if n in prev or n in npc_cells:
                        continue
                    if not (0 <= n[0] < 32
                            and 0 <= n[1] < 32):
                        continue
                    tt = cell_tile(r, n[0], n[1])
                    if tt >= 0 and (terrain[tt]
                                    in walk_terrain
                                    or terrain[tt] >= 0x23
                                    and tt not in (263, 264)):
                        prev[n] = (x, y)
                        q.append(n)
            goal = next((g for g in goals if g in prev),
                        None)
            assert goal is not None, (start, goals)
            hpath = []
            cur = goal
            while prev[cur] is not None:
                hpath.append(cur)
                cur = prev[cur]
            hpath.reverse()
            log["recruit"]["hack_path"] = [list(p)
                                           for p in hpath]
            for target in hpath:
                guard = 0
                while leader(md.ram())[3] != target:
                    guard += 1
                    assert guard < 3000, target
                    xy = leader(md.ram())[3]
                    if w(md.ram(), 0xFF00AC) != 0:
                        tap("A", 20, 300, "hack walk menu")
                        continue
                    pad = dirs[(target[0] - xy[0],
                                target[1] - xy[1])]
                    step(pad)
                for _ in range(6):
                    step("")
            pos = leader(md.ram())[3]
            dxy = (23 - pos[0], 8 - pos[1])
            assert dxy in dirs, (pos, dxy)
            tap(dirs[dxy], 6, 60, "hack face")
            d = tap("C", 20, 900, "hack talk")
            tap("A", 20, 300, "hack dismiss")
            shot("hack_greeting")
            for kk in range(6):
                d = tap("A", 20, 400,
                        f"hack more{kk}")
                shot(f"hack_more{kk}")
            log["recruit"]["after_greeting"] = {
                "party": party_array(),
                "bit13": bit_now(13),
                "bit165": bit_now(165),
                "buf": d["buf"], "frame": d["frame"]}
            assert bit_now(165) == 1, log["recruit"]
            assert party_array()[1] == 0, log["recruit"]
            assert any("Scourge" in m["text"]
                       for m in log["messages"]), \
                log["messages"][-8:]
            # TALK > Show (index 7) without symbol 833:
            # generic response, no join, bit 13 stays.
            goto_menu(7, "hack show menu")
            d = tap("B", 20, 900, "hack show")
            shot("hack_show")
            for kk in range(3):
                d = tap("A", 20, 400,
                        f"hack show more{kk}")
            log["recruit"]["after_show_no_symbol"] = {
                "party": party_array(),
                "bit13": bit_now(13),
                "bit165": bit_now(165),
                "buf": d["buf"], "frame": d["frame"]}
            assert party_array()[1] == 0, log["recruit"]
            assert bit_now(13) == 1, log["recruit"]
            log["recruit_sweep"] = recruit_static_sweep(
                Path(rom_path).read_bytes())
            if knight_symbol:
                # Knight symbol + Slash join, same plain
                # run, no forge: guard Show-without-key
                # control, exit guild, foot to anchor 50
                # (stand-on entry), Fight template 91
                # (Scourge; ev15 battle reward Kngt Key
                # 769), re-entry no-second-key control,
                # back to anchor 57, Show key to guard
                # (rec175, SET bit 16, treasury door
                # ev16), locked chest ev17/ev18 (Kn Sym
                # 833), close/reopen control, Show 833
                # to Hack (rec171-174: Slash joins party
                # slot 1, bit 13 clear, 833 taken, +50
                # XP), repeat-Show and re-entry controls.
                # Static chain: knight_static_sweep.
                log["knight"] = {}
                K = log["knight"]

                def kstate(tag):
                    r = md.ram()
                    lb, tb, pos, txy = leader(r)
                    d = {"tag": tag, "frame": frame[0],
                         "loc": w(r, 0xFF0E98),
                         "locword": "%04X" % w(r, 0xFF0E92),
                         "pos": list(pos),
                         "twinxy": list(txy),
                         "hp": w(r, tb + 0x1C),
                         "gold": w(r, lb + 0x2A),
                         "xp": w(r, tb + 0x1A),
                         "party": party_array(),
                         "bits": {str(n): bit_now(n) for n
                                  in (13, 14, 15, 16, 17,
                                      18, 19, 20, 21, 22,
                                      23, 41, 132, 165,
                                      166, 168, 170,
                                      173)},
                         "goods4": int(
                             r[0xC34A + 4]),
                         "goods8": int(
                             r[0xC34A + 8]),
                         "papers": bytes(
                             r[0xC345:0xC34A]).hex(),
                         "keys": bytes(
                             r[0xC33E:0xC340]).hex(),
                         "items": bytes(
                             r[0xC340:0xC345]).hex(),
                         "food": w(r, 0xFFC364),
                         "water": w(r, 0xFFC366),
                         "clock": w(r, 0xFF0E16),
                         "buf": s(r, 0xFFBB86)}
                    K.setdefault("states", []).append(d)
                    print(json.dumps({"knight": d}))
                    return d

                def cell_tile_g(chunk, grid, x, y):
                    r = md.ram()
                    buf = (w(r, 0xFFA896 + 4 * chunk)
                           << 16) | w(
                               r, 0xFFA896 + 4 * chunk + 2)
                    if 0xFF0000 <= buf < \
                            0x1000000 - 2 * (y * grid + x):
                        return w(r, buf
                                 + 2 * (y * grid + x)) \
                            & 0x1FF
                    return -1

                def walk_interior(chunk, grid, goals, tag,
                                  avoid=(), _depth=0):
                    # BFS over the live chunk buffer,
                    # then step cell by cell (as the
                    # Hack walk above). Door tile 274
                    # is BFS-walkable and B-opened on
                    # approach, except cells in avoid
                    # (the treasury door before the
                    # guard opens it); chest/stair
                    # tiles are never stepped on.
                    rom_b = Path(rom_path).read_bytes()
                    terrain = [
                        ((rom_b[0x5EDC4 + 2 * tt] << 8
                          | rom_b[0x5EDC4 + 2 * tt + 1])
                         >> 10) & 0x3F
                        for tt in range(512)]
                    walk_t = {1, 5, 6, 7, 9, 17, 18, 19,
                              25, 26, 27, 28}
                    from collections import deque as _dq
                    # NPC cells are avoided first; if
                    # wandering NPCs seal the only
                    # corridor (guard control at the
                    # feather run's later clock,
                    # 2026-12-28), wait and retry,
                    # then BFS through NPC cells --
                    # the twin can step onto them.
                    goal = None
                    for attempt in range(8):
                        r = md.ram()
                        lead = w(r, 0xFF02B2)
                        twin = w(r, 0xFF02B4
                                 + 52 * lead + 0x14)
                        npc = set()
                        for i in range(56):
                            if i in (lead, twin):
                                continue
                            b = 0xFF02B4 + 52 * i
                            if w(r, b) & 0xF in (4, 5):
                                npc.add((w(r, b + 0xC),
                                         w(r, b + 0xE)))
                        start = leader(r)[3]
                        npc.discard(start)
                        goals_try = {g for g in goals
                                     if g not in npc}
                        if attempt >= 6:
                            npc = set()
                            goals_try = set(goals)
                        if not goals_try:
                            for _ in range(600):
                                step("")
                            continue
                        q = _dq([start])
                        prev = {start: None}
                        while q:
                            x, y = q.popleft()
                            if (x, y) in goals_try:
                                break
                            for dx, dy in (
                                    (0, -1), (1, 0),
                                    (0, 1), (-1, 0)):
                                n = (x + dx, y + dy)
                                if n in prev \
                                        or n in npc \
                                        or n in avoid:
                                    continue
                                if not (
                                        0 <= n[0] < grid
                                        and 0 <= n[1]
                                        < grid):
                                    continue
                                tt = cell_tile_g(
                                    chunk, grid,
                                    n[0], n[1])
                                if tt == 274 or (
                                        tt >= 0
                                        and tt not in (
                                            263, 264,
                                            282, 283)
                                        and (terrain[tt]
                                             in walk_t
                                             or terrain[tt]
                                             >= 0x23)):
                                    prev[n] = (x, y)
                                    q.append(n)
                        # Nearest reachable goal
                        # (set order sent the
                        # gatekeeper search through
                        # the locked bit-20 door,
                        # run71).
                        def _dist(g):
                            n, cur = 0, g
                            while prev[cur] is not None:
                                cur = prev[cur]
                                n += 1
                            return n
                        goal = min(
                            (g for g in goals_try
                             if g in prev),
                            key=_dist, default=None)
                        if goal is not None:
                            break
                        for _ in range(600):
                            step("")
                    assert goal is not None, \
                        (tag, start, goals)
                    ipath = []
                    cur = goal
                    while prev[cur] is not None:
                        ipath.append(cur)
                        cur = prev[cur]
                    ipath.reverse()
                    K.setdefault("paths", {})[tag] = \
                        [list(p) for p in ipath]
                    for target in ipath:
                        guard = 0
                        while leader(md.ram())[3] \
                                != target:
                            guard += 1
                            xy = leader(md.ram())[3]
                            if guard > 600 or abs(
                                    target[0] - xy[0]) \
                                    + abs(target[1]
                                          - xy[1]) != 1:
                                # Battle teleport or a
                                # wandering NPC sealed
                                # the step: replan BFS
                                # from the current cell.
                                assert _depth < 40, \
                                    (tag, target, xy)
                                # Victory MORE box
                                # blocks movement after
                                # a battle (live-observed
                                # Mines, 2026-12-28).
                                tap("A", 20, 300,
                                    tag + " more")
                                for _ in range(300):
                                    step("")
                                return walk_interior(
                                    chunk, grid, goals,
                                    tag, avoid=avoid,
                                    _depth=_depth + 1)
                            if w(md.ram(),
                                 0xFF0E98) == 80:
                                # Hostile interior NPC
                                # (Mines bandits) auto-
                                # attacked mid-walk.
                                # Combat PICK auto-opens
                                # for the actor
                                # (--spell-assign): Buc
                                # Stun (list 0); Slash
                                # Stab (list 0). Dismiss
                                # the victory MORE box,
                                # keep walking.
                                if int(md.ram()
                                       [0xA7F8]) == 25:
                                    goto_menu(
                                        0, tag
                                        + " pick")
                                tap("B", 20, 150,
                                    tag + " battle")
                                if w(md.ram(),
                                     0xFF0E98) != 80:
                                    tap("A", 20, 300,
                                        tag + " more")
                                continue
                            if w(md.ram(),
                                 0xFF00AC) != 0:
                                tap("C", 20, 300,
                                    tag + " menu quit")
                                continue
                            pad = dirs[(target[0] - xy[0],
                                        target[1] - xy[1])]
                            if cell_tile_g(
                                    chunk, grid,
                                    target[0],
                                    target[1]) == 274:
                                # Locked door (bit-20
                                # door (2,6) before the
                                # gatekeeper Show,
                                # run71: B only prints
                                # "locked", the step
                                # never moves, and the
                                # guard/replan loop
                                # burned 2.4M frames):
                                # 3 B tries, then
                                # replan around it.
                                door_tries = getattr(
                                    walk_interior,
                                    "_door", {})
                                key = (tag, target)
                                door_tries[key] = \
                                    door_tries.get(
                                        key, 0) + 1
                                walk_interior._door = \
                                    door_tries
                                tap("B" + pad, 20, 300,
                                    tag + " door")
                                if door_tries[key] >= 3 \
                                        and leader(
                                            md.ram()
                                        )[3] != target:
                                    tap("A", 20, 300,
                                        tag + " door "
                                        "locked")
                                    assert _depth < 40, \
                                        (tag, target)
                                    return walk_interior(
                                        chunk, grid,
                                        goals, tag,
                                        avoid=tuple(
                                            set(avoid)
                                            | {target}),
                                        _depth=_depth + 1)
                            step(pad)
                        for _ in range(6):
                            step("")
                    return leader(md.ram())[3]

                def find_npc(template, alt=None):
                    # Mode-1 char (+2 = template) or its
                    # mode-4 twin (+2 = spawn id), with
                    # a valid interior cell. find_char
                    # can return a stale (0,0) match.
                    r = md.ram()
                    cands = []
                    for i in range(56):
                        b = 0xFF02B4 + 52 * i
                        if w(r, b) & 0xF and \
                                w(r, b + 2) in (template,
                                                alt):
                            xy = (w(r, b + 0xC),
                                  w(r, b + 0xE))
                            cands.append(
                                [i, w(r, b) & 0xF,
                                 w(r, b + 2), list(xy)])
                    K.setdefault("npc_cands", {})[
                        str(template)] = cands
                    for c in cands:
                        if c[2] == template and \
                                c[3] != [0, 0] and \
                                c[3][0] < 32 and \
                                c[3][1] < 32:
                            return c[0], tuple(c[3])
                    for c in cands:
                        if c[3] != [0, 0] and \
                                c[3][0] < 32 and \
                                c[3][1] < 32:
                            return c[0], tuple(c[3])
                    return None, None

                def open_talk(template, chunk, grid, tag,
                              avoid=(), alt=None):
                    slot, xy = find_npc(template, alt)
                    assert slot is not None, \
                        (tag, template,
                         K.get("npc_cands"))
                    goals = {(xy[0] + dx, xy[1] + dy)
                             for dx, dy in dirs}
                    pos = walk_interior(chunk, grid,
                                        goals, tag,
                                        avoid=avoid)
                    slot, xy = find_npc(template, alt)
                    assert xy is not None, (tag, template)
                    dxy = (xy[0] - pos[0],
                           xy[1] - pos[1])
                    assert dxy in dirs, (tag, pos, xy)
                    # B+dir faces without stepping onto
                    # the NPC cell (plain dir tap walks
                    # onto it and C then selects
                    # nothing: guard, live-observed).
                    tap("B" + dirs[dxy], 6, 60,
                        tag + " face")
                    tap("C", 20, 900, tag + " talk")
                    tap("A", 20, 300, tag + " dismiss")
                    return kstate(tag + " talk")

                def ensure_menu(tag):
                    # Greeting boxes queue ahead of the
                    # TALK menu; A = MORE until the menu
                    # is open (extra A is a no-op once
                    # it is, as in the Hack sequence).
                    for kk in range(10):
                        buf = s(md.ram(), 0xFFBB86)
                        if "answer the question" in buf \
                                or "truly perfect" \
                                in buf:
                            tap("B", 20, 600,
                                f"{tag} answer{kk}")
                            continue
                        if w(md.ram(), 0xFF00AC) != 0:
                            # One D probe: cursor must
                            # move, else a box is still up.
                            cur = int(md.ram()[0xBB72])
                            tap("D", 6, 120,
                                f"{tag} menu probe{kk}")
                            if int(md.ram()[0xBB72]) \
                                    != cur:
                                tap("U", 6, 120,
                                    f"{tag} menu back")
                                return
                        tap("A", 20, 300,
                            f"{tag} menu more{kk}")
                    # Greeting may close the talk
                    # outright; C again opens the menu.
                    tap("C", 20, 900, tag + " re-talk")
                    for kk in range(10):
                        if w(md.ram(), 0xFF00AC) != 0:
                            cur = int(md.ram()[0xBB72])
                            tap("D", 6, 120,
                                f"{tag} menu probe2-{kk}")
                            if int(md.ram()[0xBB72]) \
                                    != cur:
                                tap("U", 6, 120,
                                    f"{tag} menu back2")
                                return
                        tap("A", 20, 300,
                            f"{tag} menu more2-{kk}")
                    raise AssertionError(
                        (tag, kstate(tag + " no menu")))

                def quit_menu(tag):
                    for kk in range(6):
                        if w(md.ram(), 0xFF00AC) == 0:
                            break
                        tap("C", 20, 300,
                            f"{tag} quit{kk}")
                    tap("A", 20, 200, tag + " quit A")

                def exit_guild(tag):
                    # East-edge door from the entry
                    # cell (28,15); CAMP fallback.
                    quit_menu(tag)
                    walk_interior(234, 32, {(31, 15)},
                                  tag + " exit walk")
                    for pad in ("R", "BR", "R"):
                        d = tap(pad, 40, 600,
                                tag + " exit " + pad)
                        if d["loc"] == 0xFFFF:
                            break
                    if w(md.ram(), 0xFF0E98) != 0xFFFF:
                        d = camp(tag + " camp exit")
                        dismiss_dream(tag + " camp")
                    assert w(md.ram(), 0xFF0E98) \
                        == 0xFFFF, kstate(tag + " exit")
                    return kstate(tag + " outside")

                def exit_anchor50(tag):
                    quit_menu(tag)
                    walk_interior(115, 11, {(5, 9)},
                                  tag + " door walk")
                    tap("D", 40, 300, tag + " door south")
                    d = snap(tag + " door")
                    if d["loc"] != 0xFFFF:
                        d = tap("B", 20, 600,
                                tag + " door exit")
                    if d["loc"] != 0xFFFF:
                        d = camp(tag + " camp exit")
                        dismiss_dream(tag + " camp")
                    assert w(md.ram(), 0xFF0E98) \
                        == 0xFFFF, kstate(tag + " exit")
                    return kstate(tag + " outside")

                def stair50(tag):
                    # B facing the stair tile (5,2):
                    # 283 in chunk 115 (dest 38) goes
                    # dest-1 to dest 37 / locword
                    # $2032, where template 91
                    # (nibble 2) spawns; 282 in chunk
                    # 114 returns. Cell kept.
                    loc = w(md.ram(), 0xFF0E98)
                    chunk = 115 if loc == 38 else 114
                    walk_interior(chunk, 11, {(5, 3)},
                                  tag + " stair walk")
                    for kk in range(4):
                        tap("BU", 6, 60,
                            tag + " stair face")
                        d = tap("B", 20, 900,
                                tag + " stair")
                        if d["loc"] != loc:
                            break
                        tap("U", 6, 60,
                            tag + " stair face2")
                        d = tap("B", 20, 900,
                                tag + " stair2")
                        if d["loc"] != loc:
                            break
                    return kstate(tag + " stair")

                def battle_b(tag):
                    d = snap(tag + " battle start")
                    for kk in range(60):
                        if d["loc"] != 80:
                            break
                        d = tap("B", 20, 900,
                                f"{tag} battle{kk}")
                    return d

                # Control: guard Show without the key.
                quit_menu("knight guard control")
                open_talk(76, 234, 32, "guard control",
                          avoid={(15, 24)}, alt=64)
                ensure_menu("guard control")
                goto_menu(7, "guard control show menu")
                msg0 = len(log["messages"])
                tap("B", 20, 900, "guard control show")
                for kk in range(3):
                    tap("A", 20, 300,
                        f"guard control more{kk}")
                K["guard_no_key"] = kstate(
                    "guard show no key")
                K["guard_no_key_msgs"] = \
                    log["messages"][msg0:]
                assert bit_now(16) == 0, K
                assert cell_tile_g(234, 32, 15, 24) \
                    == 274, K
                assert party_array()[1] == 0, K
                shot("knight_guard_no_key")

                # Foot to anchor 50, stand-on entry.
                exit_guild("knight guild1")
                walk_to((171, 114))
                # Facing control: B facing the key
                # (class 9) must not enter anchor 50.
                d = tap("BR", 6, 120,
                        "anchor50 facing control")
                K["anchor50_facing"] = {
                    "pos": d["pos"], "loc": d["loc"],
                    "frame": d["frame"]}
                assert d["loc"] != 38, d
                if d["loc"] != 0xFFFF:
                    d = camp("camp anchor50 control")
                    dismiss_dream("anchor50 control")
                    assert d["loc"] == 0xFFFF, d
                if leader(md.ram())[2] != (172, 114):
                    walk_to((172, 114))
                d = tap("B", 20, 900, "enter anchor50")
                shot("knight_anchor50")
                K["anchor50_entry"] = kstate(
                    "anchor50 entry")
                assert d["loc"] == 38 and \
                    d["locword"] == "3032" and \
                    d["saved"] == [172, 114], d
                assert bit_now(14) == 1 and \
                    bit_now(15) == 1, K
                # Scourge is nibble 2: not on the
                # entry floor (locword $3032).
                K["scourge_entry_floor"] = \
                    find_npc(91, 44)
                K["stair_down"] = stair50("knight")
                # Scourge auto-attacks on the stair
                # landing ("Die Sssorcerer sscum!"):
                # loc may already be 80 (battle).
                assert K["stair_down"]["loc"] in \
                    (37, 80) and \
                    K["stair_down"]["locword"] \
                    == "2032", K
                slot91, xy91 = find_npc(91, 44)
                K["scourge_slot_xy"] = [slot91,
                                        list(xy91)
                                        if xy91 else None]
                assert slot91 is not None or \
                    K["stair_down"]["loc"] == 80, K

                # Fight Scourge (TALK -> Fight idx 10,
                # or battle already open on entry).
                msg0 = len(log["messages"])
                if w(md.ram(), 0xFF0E98) == 80:
                    d = battle_b("scourge auto")
                else:
                    open_talk(91, 114, 11, "scourge", alt=44)
                    if w(md.ram(), 0xFF0E98) == 80:
                        d = battle_b("scourge talk")
                    else:
                        ensure_menu("scourge")
                        goto_menu(10,
                                  "scourge fight menu")
                        tap("B", 20, 900,
                            "scourge pick fight")
                        d = battle_b("scourge")
                shot("knight_scourge_after")
                K["after_scourge"] = kstate(
                    "after scourge")
                K["scourge_msgs"] = \
                    log["messages"][msg0:]
                assert d["loc"] == 37 and d["hp"] > 0, d
                # Kngt Key 769 = keys byte0 bit1;
                # ev14 spawn gate + ev15 reward clear.
                assert K["after_scourge"]["keys"] \
                    == "0300", K
                assert bit_now(14) == 0 and \
                    bit_now(15) == 0, K

                # Re-entry control: no Scourge, no
                # second key.
                K["stair_up"] = stair50("knight up")
                assert K["stair_up"]["loc"] == 38, K
                exit_anchor50("knight anchor50")
                walk_to((172, 114))
                d = tap("B", 20, 900,
                        "re-enter anchor50")
                assert d["loc"] == 38, d
                K["anchor50_reentry"] = kstate(
                    "anchor50 reentry")
                K["stair_down2"] = stair50(
                    "knight down2")
                assert K["stair_down2"]["loc"] == 37, K
                K["scourge_reentry_slot"] = \
                    find_npc(91, 44)[0]
                assert K["scourge_reentry_slot"] \
                    is None, K
                assert K["anchor50_reentry"]["keys"] \
                    == "0300", K
                K["stair_up2"] = stair50("knight up2")
                assert K["stair_up2"]["loc"] == 38, K
                exit_anchor50("knight anchor50b")

                # Back to the guild; Show key to guard.
                walk_to((170, 109))
                d = tap("BU", 40, 900,
                        "re-enter anchor57")
                assert d["loc"] == 157 and \
                    d["locword"] == "3039", d
                K["guild_reentry"] = kstate(
                    "guild reentry")
                open_talk(76, 234, 32, "guard key",
                          avoid={(15, 24)}, alt=64)
                ensure_menu("guard key")
                goto_menu(7, "guard key show menu")
                msg0 = len(log["messages"])
                tap("B", 20, 900, "guard show key")
                for kk in range(4):
                    tap("A", 20, 300,
                        f"guard key more{kk}")
                shot("knight_guard_key")
                K["guard_key"] = kstate("guard show key")
                K["guard_key_msgs"] = \
                    log["messages"][msg0:]
                assert any("My apologies" in m["text"]
                           for m in K["guard_key_msgs"]), K
                assert bit_now(16) == 1, K
                assert cell_tile_g(234, 32, 15, 24) \
                    == 275, K
                quit_menu("knight guard key")

                # Locked chest ev17 (19,22): key used,
                # Kn Sym 833 granted once.
                pos = walk_interior(234, 32, {(19, 23)},
                                    "chest walk")
                assert pos == (19, 23), pos
                tap("U", 6, 60, "chest face")
                msg0 = len(log["messages"])
                tap("B", 20, 900, "chest open")
                for kk in range(4):
                    tap("A", 20, 300,
                        f"chest more{kk}")
                shot("knight_chest")
                K["chest_open"] = kstate("chest open")
                K["chest_msgs"] = log["messages"][msg0:]
                # Kn Sym 833 = items byte0 bit1.
                assert int(K["chest_open"]["items"]
                           [0:2], 16) & 0x02, K
                assert bit_now(17) == 1 and \
                    bit_now(18) == 0, K
                assert cell_tile_g(234, 32, 19, 22) \
                    == 264, K
                # Close / reopen: nothing second.
                tap("U", 6, 60, "chest face close")
                tap("B", 20, 900, "chest close")
                for kk in range(3):
                    tap("A", 20, 300,
                        f"chest close more{kk}")
                assert cell_tile_g(234, 32, 19, 22) \
                    == 263 and bit_now(17) == 0, K
                tap("U", 6, 60, "chest face reopen")
                msg0 = len(log["messages"])
                tap("B", 20, 900, "chest reopen")
                for kk in range(3):
                    tap("A", 20, 300,
                        f"chest reopen more{kk}")
                K["chest_reopen"] = kstate(
                    "chest reopen")
                K["chest_reopen_msgs"] = \
                    log["messages"][msg0:]
                assert K["chest_reopen"]["items"] == \
                    K["chest_open"]["items"], K
                assert bit_now(18) == 0, K

                # Show 833 to Hack: Slash joins.
                xp_before = kstate("before hack show")[
                    "xp"]
                open_talk(74, 234, 32, "hack join", alt=115)
                ensure_menu("hack join")
                goto_menu(7, "hack join show menu")
                msg0 = len(log["messages"])
                tap("B", 20, 900, "hack show symbol")
                for kk in range(10):
                    tap("A", 20, 300,
                        f"hack join more{kk}")
                shot("knight_slash_joined")
                K["after_join"] = kstate("after join")
                K["join_msgs"] = log["messages"][msg0:]
                assert any("Good job" in m["text"]
                           for m in K["join_msgs"]), K
                assert party_array()[1] != 0, K
                assert bit_now(13) == 0, K
                assert not int(K["after_join"]["items"]
                               [0:2], 16) & 0x02, K
                assert K["after_join"]["xp"] == \
                    xp_before + 50, K
                K["xp_before_join"] = xp_before
                K["xp_after_join"] = \
                    K["after_join"]["xp"]
                r = md.ram()
                slash_slot = party_array()[1]
                sb = 0xFF02B4 + 52 * slash_slot
                K["slash_char"] = {
                    "slot": slash_slot,
                    "mode": w(r, sb) & 0xF,
                    "id": w(r, sb + 2),
                    "xy": [w(r, sb + 0xC),
                           w(r, sb + 0xE)],
                    "sel25": int(r[sb - 0xFF0000
                                   + 0x25]),
                    "hp": w(r, sb + 0x1C)}
                # Repeat Show: no second join.
                ensure_menu("hack repeat")
                goto_menu(7, "hack repeat show menu")
                tap("B", 20, 900, "hack repeat show")
                for kk in range(3):
                    tap("A", 20, 300,
                        f"hack repeat more{kk}")
                K["repeat_show"] = kstate(
                    "hack repeat show")
                assert party_array()[1] == slash_slot, K
                quit_menu("knight join done")

                # Re-entry: placement Slash gone (bit
                # 13 clear), party slot persists.
                exit_guild("knight guild2")
                walk_to((170, 109))
                d = tap("BU", 40, 900,
                        "re-enter anchor57 join")
                assert d["loc"] == 157, d
                K["join_reentry"] = kstate(
                    "join reentry")
                K["slash_placement_reentry"] = \
                    find_npc(75, 116)
                assert party_array()[1] != 0, K
                if feather_join:
                    # Feather join, same plain run, no
                    # forge: exit guild, re-board the
                    # Dragon left at the dismount cell,
                    # fly west to the Mines of Misery
                    # (anchor 100) for the Quill
                    # Show-without-symbol control, foot
                    # to Lenny (anchor 90, Show-without-
                    # Flip control), Flip Stone ground
                    # item (anchor 99 ev23), Lenny map
                    # 1089, Arrow (anchor 85: Flower
                    # gatekeeper, Show map -> Ar Sym
                    # 834), back to Quill: Show 834,
                    # Feather joins party slot 2.
                    # Flower 904 is bought at anchor 145
                    # (template 151) on the way west.
                    # Static chain: feather_static_sweep.
                    log["feather"] = {}
                    F = log["feather"]

                    def chars_all(tag):
                        r = md.ram()
                        out = [[i, w(r, 0xFF02B4 + 52 * i)
                                & 0xF,
                                w(r, 0xFF02B4 + 52 * i + 2),
                                w(r, 0xFF02B4 + 52 * i + 6),
                                w(r, 0xFF02B4 + 52 * i
                                  + 0xC),
                                w(r, 0xFF02B4 + 52 * i
                                  + 0xE),
                                w(r, 0xFF02B4 + 52 * i
                                  + 0x1C)]
                               for i in range(56)
                               if w(r, 0xFF02B4 + 52 * i)
                               & 0xF]
                        F.setdefault("chars", {})[tag] = out
                        return out

                    def battle_cast(tag):
                        # Explicit casting, no Berzerk
                        # (B taps wipe the party vs
                        # hostile groups, runs
                        # 24/25/27/32/33): combat PICK
                        # auto-opens for the actor
                        # (--spell-assign); Buc casts
                        # Stun (list 0), Slash Stab
                        # (list 0; Cleave/Knives are
                        # level-gated, see below).
                        rounds = []
                        for kk in range(60):
                            if w(md.ram(),
                                 0xFF0E98) != 80:
                                break
                            actor = w(md.ram(),
                                      0xFF0EAA)
                            menu = int(
                                md.ram()[0xA7F8])
                            d = snap(
                                f"{tag} round{kk}")
                            rounds.append({
                                "round": kk,
                                "actor": actor,
                                "menu": menu,
                                "hp": d["hp"],
                                "gold": d["gold"],
                                "xp": d["xp"],
                                "frame": d["frame"]})
                            chars_all(
                                f"{tag}_round{kk}")
                            if menu == 25:
                                # Slot-0 spells only:
                                # Buc Stun, Slash Stab.
                                # Cleave/Knives (slots
                                # 1/2) are refused at
                                # Slash level 0
                                # (spell_can_cast level
                                # nibble; run43 stall:
                                # PICK stayed open, Buc
                                # never got a turn).
                                idx = 0
                                goto_menu(
                                    idx,
                                    f"{tag} pick{kk}")
                                tap("B", 20, 300,
                                    f"{tag} cast{kk}")
                            else:
                                tap("B", 20, 120,
                                    f"{tag} battle{kk}")
                            for jj in range(2):
                                if w(md.ram(),
                                     0xFF0E98) != 80:
                                    break
                                tap("A", 20, 150,
                                    f"{tag} more"
                                    f"{kk}-{jj}")
                        F.setdefault("battles", {})[tag] \
                            = rounds
                        d = snap(tag + " battle end")
                        assert d["loc"] != 80 \
                            and d["hp"] > 0, d
                        return d

                    def safe_camp(label):
                        # camp() without its B-Berzerk
                        # battle loop (lethal vs
                        # hostile groups: run73 CAMP
                        # exit from Arrow dropped
                        # into a battle and B taps
                        # wiped the party hp26 -> 0
                        # before battle_cast ran).
                        tap("S", 20, 600,
                            label + " menu")
                        for kk in range(5):
                            tap("D", 6, 120,
                                f"{label} down{kk}")
                        d = tap("B", 20, 900,
                                label + " exit")
                        dream_pending[0] = True
                        return d

                    def safe_dismiss(tag):
                        if dream_pending[0]:
                            dream_pending[0] = False
                            tap("A", 20, 300,
                                tag + " dream")
                        if w(md.ram(),
                             0xFF0E98) == 80:
                            battle_cast(tag + " dream")

                    def camp_exit(tag):
                        quit_menu(tag)
                        for kk in range(5):
                            if w(md.ram(), 0xFF0E98) \
                                    == 0xFFFF:
                                break
                            d = safe_camp(
                                f"{tag} camp exit{kk}")
                            if w(md.ram(),
                                 0xFF0E98) == 80:
                                battle_cast(
                                    tag + " exit")
                            safe_dismiss(tag + " camp")
                            if w(md.ram(),
                                 0xFF0E98) == 80:
                                battle_cast(
                                    tag + " exit")
                        assert w(md.ram(), 0xFF0E98) \
                            == 0xFFFF, kstate(
                                tag + " exit")
                        return kstate(tag + " outside")

                    def enter_anchor(tag, approach, pad,
                                     dest, anchor):
                        for _try in range(4):
                            if leader(md.ram())[2] \
                                    != approach:
                                walk_to(approach)
                            d = tap(pad, 40, 900,
                                    tag + " enter")
                            shot(tag + "_entered")
                            if d["loc"] == 80:
                                # Hostile occupant auto-
                                # attacks on entry (Mines
                                # bandits, "Die
                                # Sorcerer!"), or a roaming
                                # battle at the approach
                                # (run56: animal battle on
                                # Mines re-entry, victory
                                # returns to a terrain
                                # chunk loc 0, not dest).
                                d = battle_cast(
                                    tag + " entry")
                            if d["loc"] == dest:
                                break
                            camp_exit(tag + " retry")
                        assert d["loc"] == dest and \
                            d["locword"] == "%04X" % (
                                0x3000 | anchor) and \
                            d["saved"] == list(
                                approach), d
                        F[tag + "_entry"] = kstate(
                            tag + " entry")
                        chars_all(tag + "_entry")
                        return d

                    def npc_slots(template, alt):
                        r = md.ram()
                        return {i for i in range(56)
                                if w(r, 0xFF02B4
                                     + 52 * i) & 0xF
                                and w(r, 0xFF02B4
                                      + 52 * i + 2)
                                in (template, alt)}

                    def talk_show(template, chunk, grid,
                                  tag, alt=None,
                                  avoid=()):
                        try:
                            open_talk(template, chunk,
                                      grid, tag,
                                      avoid=avoid,
                                      alt=alt)
                            # C can select a different
                            # NPC in the facing line
                            # (run72: Mayor template
                            # 100 instead of Lenny,
                            # merchant slot 2 vs 8):
                            # verify identity, else
                            # fall through to search.
                            if w(md.ram(), 0xFF02A0) \
                                    not in npc_slots(
                                        template, alt):
                                quit_menu(
                                    tag + " wrong npc")
                                raise AssertionError(
                                    (tag, "wrong npc"))
                        except AssertionError:
                            # Adjacent cell unreachable
                            # in the BFS model (Lenny
                            # behind the chunk-145 wall
                            # column; gatekeeper in the
                            # chunk-141 booth column
                            # x=5 behind counter tile
                            # 253 at x=4, run71):
                            # scan-ahead talk search.
                            # Re-find the NPC every
                            # round (it wanders its
                            # column), walk to the
                            # nearest aligned stand,
                            # wait for it to wander
                            # into the facing line,
                            # then C. Stands behind a
                            # locked door are avoided
                            # via `avoid`.
                            talked = False
                            tried = set()
                            tries = F.setdefault(
                                tag + "_talk_tries", [])
                            for _round in range(24):
                                slot, xy = find_npc(
                                    template, alt)
                                assert xy is not None, \
                                    tag
                                stands = []
                                for dx, dy in dirs:
                                    for k in range(2, 6):
                                        for j in (-1, 0, 1):
                                            stand = (
                                                xy[0]
                                                - dx * k
                                                - dy * j,
                                                xy[1]
                                                - dy * k
                                                + dx * j)
                                            if 0 <= stand[0] \
                                                    < grid \
                                                    and 0 <= \
                                                    stand[1] \
                                                    < grid \
                                                    and \
                                                    stand \
                                                    not in \
                                                    avoid:
                                                twin = leader(
                                                    md.ram()
                                                )[3]
                                                stands.append(
                                                    (abs(j),
                                                     abs(
                                                        stand[0]
                                                        - twin[0])
                                                     + abs(
                                                        stand[1]
                                                        - twin[1]),
                                                     k,
                                                     stand,
                                                     (dx, dy)))
                                stands.sort()
                                progressed = False
                                for _j, _d, _k, \
                                        stand, face \
                                        in stands:
                                    if (stand, face) \
                                            in tried:
                                        continue
                                    tried.add(
                                        (stand, face))
                                    try:
                                        pos = \
                                            walk_interior(
                                                chunk,
                                                grid,
                                                {stand},
                                                tag
                                                + " search",
                                                avoid=avoid)
                                    except AssertionError:
                                        continue
                                    progressed = True
                                    # Wait for the NPC
                                    # to wander into
                                    # the facing line.
                                    aligned = False
                                    for _wait in range(
                                            3000):
                                        _s2, xy2 = \
                                            find_npc(
                                                template,
                                                alt)
                                        if xy2 is None:
                                            break
                                        rel = (
                                            xy2[0]
                                            - pos[0],
                                            xy2[1]
                                            - pos[1])
                                        dist = \
                                            rel[0] \
                                            * face[0] \
                                            + rel[1] \
                                            * face[1]
                                        perp = \
                                            rel[0] \
                                            * face[1] \
                                            - rel[1] \
                                            * face[0]
                                        if perp == 0 \
                                                and 1 <= \
                                                dist <= 6:
                                            aligned = \
                                                True
                                            break
                                        step("")
                                    if not aligned:
                                        tries.append({
                                            "round": _round,
                                            "npc": list(xy),
                                            "stand":
                                            list(pos),
                                            "face":
                                            dirs[face],
                                            "aligned":
                                            False,
                                            "skipped": True})
                                        continue
                                    tap("B" + dirs[face],
                                        6, 60,
                                        tag
                                        + " search face")
                                    tap("C", 20, 900,
                                        tag
                                        + " search talk")
                                    tap("A", 20, 300,
                                        tag
                                        + " search dis")
                                    tries.append({
                                        "round": _round,
                                        "npc": list(xy),
                                        "stand": list(pos),
                                        "face": dirs[face],
                                        "aligned": aligned,
                                        "menuopen":
                                        "%04X" % w(
                                            md.ram(),
                                            0xFF00AC),
                                        "buf": s(
                                            md.ram(),
                                            0xFFBB86)[:80]})
                                    if w(md.ram(),
                                         0xFF00AC) != 0 \
                                            and w(
                                                md.ram(),
                                                0xFF02A0) \
                                            in npc_slots(
                                                template,
                                                alt):
                                        F[tag + "_stand"] \
                                            = list(pos)
                                        talked = True
                                        break
                                    if w(md.ram(),
                                         0xFF00AC) != 0:
                                        quit_menu(
                                            tag
                                            + " wrong npc")
                                        continue
                                    # Greeting box may
                                    # need more A taps
                                    # before the menu.
                                    for _kk in range(4):
                                        tap("A", 20, 300,
                                            tag
                                            + " search "
                                            "more")
                                        if w(md.ram(),
                                             0xFF00AC) \
                                                != 0:
                                            break
                                    if w(md.ram(),
                                         0xFF00AC) != 0 \
                                            and w(
                                                md.ram(),
                                                0xFF02A0) \
                                            in npc_slots(
                                                template,
                                                alt):
                                        F[tag + "_stand"] \
                                            = list(pos)
                                        talked = True
                                        break
                                    if w(md.ram(),
                                         0xFF00AC) != 0:
                                        quit_menu(
                                            tag
                                            + " wrong npc")
                                if talked:
                                    break
                                if not progressed:
                                    # All stands tried
                                    # or unreachable:
                                    # clear and retry
                                    # (NPC has moved).
                                    tried = set()
                                    for _ in range(600):
                                        step("")
                            shot(tag + "_talksearch")
                            assert talked, (tag, tries)
                        ensure_menu(tag)
                        goto_menu(7, tag + " show menu")
                        msg0 = len(log["messages"])
                        tap("B", 20, 900, tag + " show")
                        for kk in range(10):
                            tap("A", 20, 300,
                                f"{tag} more{kk}")
                        shot(tag + "_show")
                        F[tag + "_state"] = kstate(
                            tag + " after show")
                        F[tag + "_msgs"] = \
                            log["messages"][msg0:]
                        return F[tag + "_msgs"]

                    def stair(tag, chunk, cell, want_loc,
                              want_word=None, avoid=()):
                        goals = {(cell[0] + dx,
                                  cell[1] + dy)
                                 for dx, dy in dirs}
                        pos = walk_interior(
                            chunk, 11, goals,
                            tag + " stair walk",
                            avoid=avoid)
                        dxy = (cell[0] - pos[0],
                               cell[1] - pos[1])
                        assert dxy in dirs, (tag, pos)
                        for kk in range(8):
                            if w(md.ram(), 0xFF0E98) \
                                    == want_loc:
                                break
                            if w(md.ram(), 0xFF0E98) \
                                    == 80:
                                battle_cast(tag + " stair")
                                continue
                            # B+dir facing may itself
                            # take the stair (live-
                            # observed Mines 61->60);
                            # check after every tap and
                            # never B again on the new
                            # floor (that goes back).
                            tap("B" + dirs[dxy], 6, 60,
                                tag + " stair face")
                            if w(md.ram(), 0xFF0E98) \
                                    == want_loc:
                                break
                            tap("B", 20, 900,
                                tag + " stair")
                        if w(md.ram(), 0xFF0E98) \
                                != want_loc:
                            # 282 up-stair at anchor 137
                            # (7,1) ignores B facing;
                            # step onto it plainly
                            # (2026-12-29).
                            for kk in range(8):
                                if w(md.ram(),
                                     0xFF0E98) == \
                                        want_loc:
                                    break
                                tap(dirs[dxy], 40, 300,
                                    tag + " stair step")
                        if w(md.ram(), 0xFF0E98) == 80:
                            battle_cast(tag + " stair")
                        F[tag + "_stair"] = kstate(
                            tag + " stair")
                        chars_all(tag + "_stair")
                        assert F[tag + "_stair"]["loc"] \
                            == want_loc, F[tag + "_stair"]
                        if want_word:
                            assert F[tag + "_stair"][
                                "locword"] == want_word, \
                                F[tag + "_stair"]
                        return F[tag + "_stair"]

                    def heal_wait(tag):
                        # HP regenerates while idle
                        # on the overworld (knight51
                        # heal wait: Buc 25 -> 35 in
                        # ~2700 frames); interior idle
                        # does not regen (run42: 90k
                        # frames at dest 61, HP
                        # unchanged). Fight if a
                        # roaming battle interrupts.
                        assert w(md.ram(),
                                 0xFF0E98) == 0xFFFF, tag
                        for _ in range(30000):
                            r = md.ram()
                            if w(r, 0xFF0E98) == 80:
                                battle_cast(
                                    tag + " heal")
                                continue
                            full = True
                            for slot in party_array():
                                if not slot:
                                    continue
                                b = 0xFF02B4 \
                                    + 52 * slot
                                if w(r, b + 0x1C) < \
                                        w(r, b + 0x20):
                                    full = False
                            if full:
                                break
                            step("")
                        F[tag + "_heal"] = kstate(
                            tag + " heal wait")
                        chars_all(tag + "_heal")

                    def party_full():
                        r = md.ram()
                        for slot in party_array():
                            if not slot:
                                continue
                            b = 0xFF02B4 + 52 * slot
                            if w(r, b + 0x1C) < \
                                    w(r, b + 0x20):
                                return False
                        return True

                    def heal_camp(tag, sleep=False):
                        # Idle overworld regen (stage
                        # trips, run58 timing) or
                        # CAMP-sleep heal (sleep=True,
                        # after the Quill control: idle
                        # at the Mines approach drew a
                        # lethal roaming group, run59).
                        def healed():
                            r = md.ram()
                            for slot in party_array():
                                if not slot:
                                    continue
                                b = 0xFF02B4 + 52 * slot
                                if w(r, b + 0x1C) < \
                                        w(r, b + 0x20) - \
                                        (5 if sleep else 3):
                                    return False
                            return True

                        if sleep:
                            for kk in range(8):
                                if healed():
                                    break
                                loc = w(md.ram(),
                                        0xFF0E98)
                                if loc == 80:
                                    battle_cast(
                                        tag + " heal")
                                    continue
                                if loc != 0xFFFF:
                                    camp_exit(
                                        tag + " heal")
                                    continue
                                safe_camp(
                                    f"{tag} heal "
                                    f"camp{kk}")
                                if w(md.ram(),
                                     0xFF0E98) == 80:
                                    battle_cast(
                                        tag + " heal")
                                safe_dismiss(
                                    tag + " heal")
                                if w(md.ram(),
                                     0xFF0E98) == 80:
                                    battle_cast(
                                        tag + " heal")
                        else:
                            for _ in range(60000):
                                if healed():
                                    break
                                loc = w(md.ram(),
                                        0xFF0E98)
                                if loc == 80:
                                    battle_cast(
                                        tag + " heal")
                                    continue
                                if loc != 0xFFFF:
                                    tap("A", 20, 300,
                                        tag + " heal dis")
                                    if w(md.ram(),
                                         0xFF0E98) == 80:
                                        battle_cast(
                                            tag + " heal")
                                    if w(md.ram(),
                                         0xFF0E98) \
                                            != 0xFFFF:
                                        camp_exit(
                                            tag + " heal")
                                    continue
                                step("")
                        assert healed(), \
                            kstate(tag + " heal fail")
                        F[tag + "_heal"] = kstate(
                            tag + " heal")
                        chars_all(tag + "_heal")

                    def mines_down(tag):
                        # dest 61 -> 60 -> 59 -> 58,
                        # chunks 138 -> 137 -> 136 ->
                        # 135 (feather_static_sweep).
                        stair(tag + " mines61", 138,
                              (6, 4), 60, "2064")
                        stair(tag + " mines60", 137,
                              (1, 8), 59, "1064")
                        stair(tag + " mines59", 136,
                              (1, 1), 58, "0064")

                    def mines_up(tag):
                        stair(tag + " mines58", 135,
                              (1, 1), 59, "1064")
                        stair(tag + " mines59u", 136,
                              (1, 8), 60, "2064")
                        stair(tag + " mines60u", 137,
                              (6, 4), 61, "3064")

                    def board_dragon(tag):
                        r = md.ram()
                        dragons = [[i,
                                    w(r, 0xFF02B4
                                      + 52 * i + 0xC),
                                    w(r, 0xFF02B4
                                      + 52 * i + 0xE)]
                                   for i in range(56)
                                   if w(r, 0xFF02B4
                                        + 52 * i)
                                   & 0xF == 2
                                   and w(r, 0xFF02B4
                                         + 52 * i + 6)
                                   == 4]
                        F.setdefault("dragons", {})[tag] \
                            = dragons
                        if not dragons:
                            return False
                        cell = (dragons[0][1],
                                dragons[0][2])
                        adj = [(cell[0] + dx,
                                cell[1] + dy)
                               for dx, dy in dirs]
                        pos = leader(md.ram())[2]
                        if pos not in adj:
                            walk_to(min(
                                adj,
                                key=lambda c: abs(
                                    c[0] - pos[0])
                                + abs(c[1] - pos[1])))
                        pos = leader(md.ram())[2]
                        dxy = (cell[0] - pos[0],
                               cell[1] - pos[1])
                        assert dxy in dirs, (pos, cell)
                        d = tap("B" + dirs[dxy], 40,
                                600, tag + " board")
                        shot(tag + "_board")
                        F[tag + "_board"] = kstate(
                            tag + " board")
                        assert d["mode6"] == "0004", d
                        return True

                    def fly_to(tag, approach):
                        # Stride-2 leg flight, same
                        # controller as the anchor-57
                        # arrival; foot fallback if no
                        # Dragon entity is present.
                        if not board_dragon(tag):
                            F[tag + "_flight"] = {
                                "board": None,
                                "note": "no dragon "
                                "entity; foot"}
                            walk_to(approach)
                            return
                        # Board parity determines the
                        # dismount lattice (stride 2);
                        # some approaches have no
                        # lattice on one parity (fire155
                        # y-odd, run29/30). Leader pos
                        # can drift a cell after
                        # boarding (run27 flower board
                        # snap y109, dismount y142), so
                        # settle, and on failure
                        # dismount/idle/reboard retry.
                        dismount = None
                        for _try in range(8):
                            board = leader(
                                md.ram())[2]
                            snap(tag + " board parity"
                                 f" try{_try}")
                            try:
                                dismount, foot_steps = \
                                    _dragon_dismount_cell(
                                        approach, board)
                                break
                            except AssertionError:
                                # Flip board parity:
                                # Dragon moves 1 cell
                                # per frame in pairs
                                # (LEGSTEP trace run35),
                                # so step south frame
                                # by frame until y
                                # parity flips, settle,
                                # retry candidate.
                                # Pair movement is
                                # atomic (+2, runs
                                # 36/38), but dismount
                                # mid-pair lands the
                                # Dragon on the flipped
                                # cell: step 2 north,
                                # step south until y
                                # parity flips (44,142
                                # class 9), tap C.
                                y0 = board[1]
                                for _ in range(400):
                                    step("U")
                                    if leader(
                                            md.ram()
                                            )[2][1] <= \
                                            y0 - 2:
                                        break
                                for _ in range(900):
                                    step("")
                                for _ in range(400):
                                    step("D")
                                    if leader(
                                            md.ram()
                                            )[2][1] % 2 \
                                            != y0 % 2:
                                        break
                                for _ in range(400):
                                    step("C")
                                    r = md.ram()
                                    lb = 0xFF02B4 + \
                                        52 * w(
                                            r, 0xFF02B2)
                                    if w(r, lb + 6) \
                                            == 0:
                                        break
                                d = snap(tag + " parity"
                                         " land")
                                assert d["mode6"] == \
                                    "0000", d
                                assert board_dragon(
                                    tag + " parity"
                                    " reboard")
                                snap(tag + " parity"
                                     f" flip{_try}")
                        assert dismount is not None, \
                            (tag, approach, board)
                        ddist = _vessel_dragon_dist(
                            rom_path, dismount)
                        for _attempt in range(8):
                            board = leader(
                                md.ram())[2]
                            if board == dismount:
                                break
                            # Re-parity dismount after
                            # a blocked leg.
                            dismount, foot_steps = \
                                _dragon_dismount_cell(
                                    approach, board)
                            ddist = \
                                _vessel_dragon_dist(
                                    rom_path, dismount)
                            pos, seq = board, ""
                            while pos != dismount:
                                cands = sorted(
                                    (ddist.get(
                                        (pos[0] + dx,
                                         pos[1] + dy),
                                        9999),
                                     dirs[(dx, dy)],
                                     (pos[0] + dx,
                                      pos[1] + dy))
                                    for dx, dy in dirs
                                    if (pos[0] + dx,
                                        pos[1] + dy)
                                    in ddist)
                                seq += cands[0][1]
                                pos = cands[0][2]
                            legs = []
                            for ch in seq:
                                if legs and \
                                        legs[-1][0] == ch:
                                    legs[-1][1] += 1
                                else:
                                    legs.append([ch, 1])
                            assert all(n % 2 == 0
                                       for _d, n in legs), \
                                legs
                            F[tag + "_flight"] = {
                                "board": list(board),
                                "dismount": list(dismount),
                                "foot_steps": foot_steps,
                                "legs": legs, "trace": []}
                            for leg_dir, leg_len in legs:
                                axis = 0 if leg_dir in "LR" \
                                    else 1
                                sign = 1 if leg_dir in "RD" \
                                    else -1
                                goal = leader(
                                    md.ram())[2][axis] \
                                    + sign * leg_len
                                guard = 0
                                stuck_pos = leader(
                                    md.ram())[2]
                                stuck_f = 0
                                while (goal - leader(
                                        md.ram())[2][axis]) \
                                        * sign > 0 \
                                        and guard < 60000:
                                    step(leg_dir)
                                    guard += 1
                                    pp = leader(
                                        md.ram())[2]
                                    if pp == stuck_pos:
                                        stuck_f += 1
                                        if stuck_f > 3000:
                                            break
                                    else:
                                        stuck_pos = pp
                                        stuck_f = 0
                                    assert w(md.ram(),
                                             0xFF0E98) \
                                        == 0xFFFF, \
                                        snap(tag + " flight"
                                             " interrupted")
                                last = leader(md.ram())[2]
                                stable = 0
                                for _ in range(900):
                                    step("")
                                    pp = leader(
                                        md.ram())[2]
                                    stable = stable + 1 \
                                        if pp == last else 0
                                    last = pp
                                    if stable >= 60:
                                        break
                                d = snap(
                                    f"{tag} fly "
                                    f"{leg_dir}{leg_len}")
                                F[tag + "_flight"][
                                    "trace"].append(
                                    {"leg": leg_dir,
                                     "len": leg_len,
                                     "pos": d["pos"],
                                     "hp": d["hp"],
                                     "food": d["food"],
                                     "water": d["water"],
                                     "frame": d["frame"]})
                                assert d["hp"] > 0 and \
                                    d["mode6"] == "0004", d
                            if leader(md.ram())[2] \
                                    == dismount:
                                break
                            # Blocked leg (roaming
                            # party parked at
                            # (58,139), 2026-12-29):
                            # detour 10 cells north
                            # (even, parity kept),
                            # then replan around it.
                            # Detour perpendicular to
                            # the blocked leg.
                            axis = 0 if leg_dir in "UD" \
                                else 1
                            p0 = leader(
                                md.ram())[2][axis]
                            guard = 0
                            while leader(
                                    md.ram())[2][axis] \
                                    < p0 + 10 and \
                                    guard < 20000:
                                step("R" if axis == 0
                                     else "D")
                                guard += 1
                            for _ in range(900):
                                step("")
                        d = snap(tag + " dismount cell")
                        assert d["pos"] == list(
                            dismount), d
                        # No day-wait mounted: idle
                        # waiting starved the party
                        # (food 6511 -> 1, 2026-12-29).
                        d = tap("C", 20, 600,
                                tag + " dismount")
                        if d["loc"] == 80:
                            d = battle_cast(
                                tag + " dismount")
                            tap("A", 20, 300,
                                tag + " dismount more")
                        assert d["mode6"] == "0000" \
                            and d["pos"] == list(
                                dismount), d
                        F[tag + "_dismount"] = kstate(
                            tag + " dismount")
                        if leader(md.ram())[2] \
                                != approach:
                            walk_to(approach)

                    # Exit guild, fly to the Flower
                    # merchant (anchor 145, template
                    # 151 window offset 8/count 1),
                    # buy Flower 904, fly on to the
                    # Mines approach (anchor 100).
                    exit_guild("feather guild exit")
                    F["start"] = kstate("feather start")
                    chars_all("start")
                    approach100 = (37, 80)
                    # Power-up: Slash Cleave/Knives
                    # at Knight merchant anchor 51
                    # (level-1 party wipes vs Fire
                    # Key keeper template 175 even
                    # bribed, runs 24/25/27/32/33).
                    # Heal first: walking at HP 25
                    # died to a roaming battle
                    # (run28).
                    for _ in range(90000):
                        r = md.ram()
                        lb = 0xFF02B4 + 52 * \
                            party_array()[0]
                        if w(r, lb + 0x1C) >= \
                                w(r, lb + 0x20):
                            break
                        step("")
                    F["knight51_heal"] = kstate(
                        "knight51 heal wait")
                    enter_anchor("knight51",
                                 (169, 117), "BL",
                                 45, 51)
                    for _ in range(90000):
                        if w(md.ram(),
                             0xFF0E16) >= 600:
                            break
                        step("")
                    talked = False
                    for _round in range(3):
                        slot, xy = find_npc(79, 111)
                        assert xy is not None
                        cells = sorted(
                            [(xy[0] + dx, xy[1] + dy)
                             for dx in range(-3, 4)
                             for dy in range(-3, 4)
                             if 0 < abs(dx) + abs(dy)
                             <= 3],
                            key=lambda c: abs(
                                c[0] - xy[0]) + abs(
                                c[1] - xy[1]))
                        for goal in cells:
                            try:
                                pos = walk_interior(
                                    122, 11, {goal},
                                    "knight51 walk")
                            except AssertionError:
                                continue
                            if pos != goal:
                                continue
                            dx = xy[0] - pos[0]
                            dy = xy[1] - pos[1]
                            if abs(dx) >= abs(dy) \
                                    and dx:
                                face = (1 if dx > 0
                                        else -1, 0)
                            elif dy:
                                face = (0, 1 if dy > 0
                                        else -1)
                            else:
                                continue
                            tap(dirs[face], 2, 60,
                                "knight51 face")
                            tap("C", 20, 900,
                                "knight51 talk")
                            tap("A", 20, 300,
                                "knight51 dismiss")
                            if w(md.ram(),
                                 0xFF02A8) != 0x7530:
                                talked = True
                                break
                        if talked:
                            break
                    assert talked, snap(
                        "knight51 no talk")
                    ensure_menu("knight51")
                    goto_menu(5, "knight51 buy menu")
                    tap("B", 20, 600,
                        "knight51 buy list")
                    shot("knight51_buy_list")
                    F["knight51_buys"] = []
                    for n, downs in enumerate(
                            (0, 1)):
                        for kk in range(downs):
                            tap("D", 6, 300,
                                f"knight51 down{n}")
                        gold0 = snap(
                            f"knight51 prebuy{n}")["gold"]
                        tap("B", 20, 600,
                            f"knight51 buy{n}")
                        for kk in range(3):
                            tap("A", 20, 300,
                                f"knight51 buy{n} "
                                f"more{kk}")
                        d = snap(f"knight51 bought{n}")
                        F["knight51_buys"].append(
                            [gold0, d["gold"]])
                    assert [a - b for a, b in
                            F["knight51_buys"]] == \
                        [65, 65], F
                    r = md.ram()
                    sb = 0xFF02B4 + 52 * \
                        party_array()[1]
                    F["slash_bitmap2e"] = bytes(
                        r[sb - 0xFF0000 + 0x2E:
                          sb - 0xFF0000 + 0x32]).hex()
                    assert F["slash_bitmap2e"] == \
                        "07000000", F
                    quit_menu("knight51")
                    camp_exit("knight51")
                    # No XP grind: roaming human groups
                    # near the guild are lethal at this
                    # level and random battles have no
                    # flee (run54: "Die Sorcerer!" group
                    # at (164,121) dealt 29 in round 0,
                    # Buc 35 -> 6 -> 0; run52 camp-heal
                    # battle likewise). The Mines are
                    # staged instead (below): bandits
                    # do not respawn (run46), so exit +
                    # idle-heal before the dest-58 group
                    # and fight it at full HP.
                    # Return to the Dragon at
                    # (172,109) for the flower
                    # flight.
                    walk_to((170, 109))
                    fly_to("flower145", (43, 143))
                    enter_anchor("flower145", (43, 143),
                                 "BD", 48, 145)
                    # Wait for day before talking
                    # (spell-merchant night selection
                    # never worked, 2026-12-27).
                    for _ in range(90000):
                        clk = w(md.ram(), 0xFF0E16)
                        if 600 <= clk <= 1700:
                            break
                        step("")
                    F["flower_talk_clock"] = w(
                        md.ram(), 0xFF0E16)
                    open_talk(151, 125, 11,
                              "flower_merchant", alt=31)
                    # Greeting is an ANSWER Yes/No
                    # menu ("Are you truly perfect?",
                    # City of Perfection), not the
                    # TALK menu: B = Yes first.
                    tap("B", 20, 600, "flower answer yes")
                    for kk in range(3):
                        tap("A", 20, 300,
                            f"flower answer more{kk}")
                    ensure_menu("flower_merchant")
                    shot("flower_talk_menu")
                    goto_menu(5, "flower buy menu")
                    tap("B", 20, 600, "flower buy list")
                    shot("flower_buy_list")
                    F["flower_list"] = snap(
                        "flower list")
                    gold0 = F["flower_list"]["gold"]
                    d = tap("B", 20, 600, "buy flower")
                    shot("flower_bought")
                    F["flower_buy"] = {
                        "gold_before": gold0,
                        "gold_after": d["gold"],
                        "goods8": d["goods8"],
                        "buf": d["buf"]}
                    assert d["goods8"] == 1, d
                    camp_exit("flower145")
                    # Direct to the Mines (2026-12-29
                    # correction): the Alexi-first
                    # detour added earlier today is a
                    # dead end -- its Fire Key keeper
                    # (template 175, spawn 151 level
                    # 4 rank 6) is far harder than the
                    # Mines bandits (spawn 50 level 0
                    # rank 2; dest-58 group 51/50/44),
                    # anchor 157's F Wood chest is
                    # boat-entry only (key (54,108)
                    # class 12, south approach
                    # (54,109) class 1 water, no foot
                    # edge into the key from any
                    # side), and the flower->fire155
                    # flight has no parity-matched
                    # dismount (board (44,143) mixed
                    # parity, fire island dismount
                    # cells unmixed; runs 29/30/36/38/
                    # 39). With Slash's Cleave/Knives
                    # bought above and explicit
                    # casting (battle_cast), the
                    # 2-person party descends the
                    # Mines directly. Board (44,143)
                    # -> mines approach (37,80) has a
                    # parity-matched dismount
                    # (36,75).
                    fly_to("mines100", approach100)
                    # Staged descent (below): the
                    # dest-58 group killed the
                    # level-1 party at HP 15
                    # (run41), interior idle does
                    # not regen (run42), and Mines
                    # bandits do not respawn on
                    # re-entry (run46: XP unchanged
                    # on re-entry cycles).
                    heal_camp("mines100")
                    # Quill control: descend the Mines
                    # and Show without 834 -- refused,
                    # no join, bits 19/21 stay set.
                    # Staged: clear dest 61/60/59
                    # bandits (run41: HP 35 -> 15 by
                    # dest 58, group then lethal),
                    # exit + heal to full (bandits do
                    # not respawn, run46), re-descend
                    # and fight the dest-58 group at
                    # full HP.
                    def mines_exit_heal(tag, loc):
                        ups = {58: [(135, (1, 1), 59,
                                     "1064"),
                                    (136, (1, 8), 60,
                                     "2064"),
                                    (137, (6, 4), 61,
                                     "3064")],
                               59: [(136, (1, 8), 60,
                                     "2064"),
                                    (137, (6, 4), 61,
                                     "3064")],
                               60: [(137, (6, 4), 61,
                                     "3064")],
                               61: []}[loc]
                        for chunk, cell, dest, word \
                                in ups:
                            stair(tag + f" up{dest}",
                                  chunk, cell, dest,
                                  word)
                        camp_exit(tag)
                        heal_camp(tag)
                        F[tag + "_heal"] = kstate(
                            tag + " heal")

                    # Trip 1: entry + dest-60 bandit.
                    enter_anchor("mines100",
                                 approach100, "BL",
                                 61, 100)
                    stair("stage mines61", 138,
                          (6, 4), 60, "2064")
                    walk_interior(
                        137, 11,
                        {(0, 8), (2, 8), (1, 7),
                         (1, 9)}, "stage60 walk")
                    mines_exit_heal("stage60", 60)
                    # Trip 2: dest-59 bandit.
                    enter_anchor("mines100t2",
                                 approach100, "BL",
                                 61, 100)
                    stair("stage2 mines61", 138,
                          (6, 4), 60, "2064")
                    stair("stage2 mines60", 137,
                          (1, 8), 59, "1064")
                    walk_interior(
                        136, 11,
                        {(0, 1), (2, 1), (1, 0),
                         (1, 2)}, "stage59 walk")
                    mines_exit_heal("stage59", 59)
                    # Trip 3: dest-58 group + Quill.
                    enter_anchor("mines100s",
                                 approach100, "BL",
                                 61, 100)
                    mines_down("control")
                    F["feather_placement_control"] = \
                        find_npc(115, 124)
                    xp_ctrl = kstate(
                        "before quill control")["xp"]
                    msgs = talk_show(114, 135, 11,
                                     "quill_control",
                                     alt=118)
                    assert not any(
                        "present Feather" in m["text"]
                        for m in msgs), msgs
                    assert party_array()[2] == 0, F
                    assert bit_now(19) == 1, F
                    assert bit_now(21) == 1, F
                    # XP may rise en route (dest-58
                    # group battle during the walk to
                    # Quill, run58: 177 -> 185); the
                    # Show itself grants none.
                    assert F["quill_control_state"][
                        "xp"] >= xp_ctrl, F
                    F["quill_control_xp"] = [
                        xp_ctrl,
                        F["quill_control_state"]["xp"]]
                    quit_menu("quill control")
                    mines_up("control")
                    camp_exit("mines100 control")
                    heal_camp("mines100 control", sleep=True)

                    # Lenny control: Show without 900.
                    enter_anchor("lenny90", (18, 82),
                                 "BU", 68, 90)
                    msgs = talk_show(102, 145, 11,
                                     "lenny_control",
                                     alt=125)
                    assert F["lenny_control_state"][
                        "goods4"] == 0, F
                    assert bit_now(22) == 1, F
                    quit_menu("lenny control")
                    # Wait inside before exiting: the
                    # roaming group on the Lenny->Flip
                    # walk killed the party at HP 26
                    # (run68); let it move on.
                    for _ in range(6000):
                        step("")
                    camp_exit("lenny90 control")

                    # Flip Stone ground item, anchor 99
                    # stand-on entry (key class 8).
                    enter_anchor("flip99", (16, 93),
                                 "B", 57, 99)
                    pos = walk_interior(
                        134, 11, {(6, 6), (5, 5),
                                  (7, 5), (6, 4)},
                        "flip walk")
                    dxy = (6 - pos[0], 5 - pos[1])
                    assert dxy in dirs, pos
                    tap("B" + dirs[dxy], 6, 60,
                        "flip face")
                    msg0 = len(log["messages"])
                    tap("B", 20, 900, "flip pickup")
                    for kk in range(4):
                        tap("A", 20, 300,
                            f"flip more{kk}")
                    shot("feather_flip")
                    F["flip_state"] = kstate(
                        "flip pickup")
                    F["flip_msgs"] = \
                        log["messages"][msg0:]
                    assert F["flip_state"]["goods4"] \
                        == 1, F
                    assert bit_now(23) == 0, F
                    # Repeat B: no second stone.
                    tap("B" + dirs[dxy], 6, 60,
                        "flip face2")
                    tap("B", 20, 900, "flip repeat")
                    for kk in range(3):
                        tap("A", 20, 300,
                            f"flip repeat more{kk}")
                    assert kstate("flip repeat")[
                        "goods4"] == 1, F
                    camp_exit("flip99")

                    # Lenny: Show 900 -> map 1089.
                    enter_anchor("lenny90b", (18, 82),
                                 "BU", 68, 90)
                    msgs = talk_show(102, 145, 11,
                                     "lenny_map", alt=125)
                    assert any("Mines of Misery" in
                               m["text"] for m in msgs), \
                        msgs
                    st = F["lenny_map_state"]
                    assert st["goods4"] == 0, st
                    assert int(st["papers"][0:2], 16) \
                        & 0x02, st
                    assert bit_now(22) == 0, F
                    assert bit_now(132) == 1, F
                    quit_menu("lenny map")
                    F["lenny_after_slot"] = \
                        find_npc(102, 125)[0]
                    # Wait inside: roaming group on
                    # the Lenny->Arrow walk killed
                    # the party at HP 26 (run70).
                    for _ in range(6000):
                        step("")
                    camp_exit("lenny90 map")

                    # Arrow: Flower gatekeeper, then
                    # Show map -> Ar Sym 834.
                    enter_anchor("arrow85", (11, 90),
                                 "BU", 64, 85)
                    F["door20_before"] = cell_tile_g(
                        141, 11, 2, 6)
                    assert bit_now(20) == 0, F
                    msgs = talk_show(105, 141, 11,
                                     "gatekeeper",
                                     alt=119,
                                     avoid={(2, 6)})
                    assert any("Guildmistress Arrow"
                               in m["text"]
                               for m in msgs), msgs
                    assert bit_now(20) == 1, F
                    assert F["gatekeeper_state"][
                        "goods8"] == 0, F
                    F["door20_after"] = cell_tile_g(
                        141, 11, 2, 6)
                    quit_menu("gatekeeper")
                    stair("arrow85", 141, (5, 1), 65,
                          "4055")
                    xp_before = kstate(
                        "before arrow show")["xp"]
                    msgs = talk_show(104, 142, 11,
                                     "arrow_symbol",
                                     alt=123)
                    assert any("Quill" in m["text"]
                               for m in msgs), msgs
                    st = F["arrow_symbol_state"]
                    # Ar Sym 834 = items byte0 bit2;
                    # map 1089 papers bit taken.
                    assert int(st["items"][0:2], 16) \
                        & 0x04, st
                    assert not int(st["papers"][0:2],
                                   16) & 0x02, st
                    assert bit_now(166) == 1, F
                    quit_menu("arrow symbol")
                    # Repeat Show: no second symbol
                    # (map already taken).
                    msgs = talk_show(104, 142, 11,
                                     "arrow_repeat",
                                     alt=123)
                    assert int(F["arrow_repeat_state"]
                               ["items"][0:2], 16) \
                        & 0x04, F
                    quit_menu("arrow repeat")
                    # Wait inside: the roaming group
                    # at the Arrow approach killed
                    # the party on CAMP wake before
                    # any input (run74, hp 26 -> 0);
                    # let it move on, then exit on
                    # foot and walk straight to the
                    # Mines (bandits already cleared
                    # in the Quill control descent,
                    # no heal camp needed).
                    for _ in range(6000):
                        step("")
                    # Exit on foot (run73: CAMP exit
                    # from upstairs dropped into a
                    # lethal roaming battle): stair
                    # down through the opened door
                    # room to the entry cell (2,10),
                    # step south out; CAMP fallback.
                    stair("arrow85 down", 142, (5, 1),
                          64, "3055")
                    walk_interior(
                        141, 11, {(2, 10)},
                        "arrow85 exit walk")
                    for pad in ("D", "BD", "D", "B"):
                        d = tap(pad, 40, 900,
                                "arrow85 exit " + pad)
                        if d["loc"] == 0xFFFF:
                            break
                        if d["loc"] == 80:
                            battle_cast(
                                "arrow85 exit")
                            break
                    if w(md.ram(), 0xFF0E98) != 0xFFFF:
                        camp_exit("arrow85")
                    F["arrow85_outside"] = kstate(
                        "arrow85 outside")

                    F["pre_mines"] = kstate("pre-mines")

                    # Quill: Show 834 -> Feather joins.
                    enter_anchor("mines100b",
                                 approach100, "BL",
                                 61, 100)
                    mines_down("join")
                    F["feather_placement"] = \
                        find_npc(115, 124)
                    xp_before = kstate(
                        "before quill show")["xp"]
                    msgs = talk_show(114, 135, 11,
                                     "quill_join",
                                     alt=118)
                    shot("feather_joined")
                    assert any("present Feather" in
                               m["text"] for m in msgs), \
                        msgs
                    st = F["quill_join_state"]
                    assert party_array()[2] != 0, F
                    assert bit_now(19) == 0, F
                    assert bit_now(21) == 0, F
                    assert not int(st["items"][0:2],
                                   16) & 0x04, st
                    assert st["xp"] == xp_before + 100, \
                        (xp_before, st)
                    F["xp_before_join"] = xp_before
                    F["xp_after_join"] = st["xp"]
                    r = md.ram()
                    fslot = party_array()[2]
                    fb = 0xFF02B4 + 52 * fslot
                    F["feather_char"] = {
                        "slot": fslot,
                        "mode": w(r, fb) & 0xF,
                        "id": w(r, fb + 2),
                        "xy": [w(r, fb + 0xC),
                               w(r, fb + 0xE)],
                        "sel25": int(r[fb - 0xFF0000
                                       + 0x25]),
                        "hp": w(r, fb + 0x1C)}
                    # Repeat Show: no second join.
                    msgs = talk_show(114, 135, 11,
                                     "quill_repeat",
                                     alt=118)
                    assert party_array()[2] == fslot, F
                    quit_menu("quill repeat")
                    F["end"] = kstate("feather end")
                    chars_all("end")
                    log["feather_sweep"] = \
                        feather_static_sweep(
                            Path(rom_path)
                            .read_bytes())
                    log["verdict"] = (
                        "plain-ROM continuous run, no "
                        "forge: Knight-symbol chain "
                        "through Slash joining, Dragon "
                        "re-board + flight west, Flower "
                        "merchant anchor 145, Mines "
                        "descent + Quill Show-without-"
                        "834 control, Lenny Show-"
                        "without-Flip control (anchor "
                        "90), Flip Stone ev23 ground "
                        "item (anchor 99 stand-on), "
                        "Lenny map 1089, Flower "
                        "gatekeeper (bit 20) + Arrow "
                        "Show map -> Ar Sym 834 "
                        "(anchor 85), Quill Show 834 "
                        "Feather joins party slot 2 "
                        "(+100 XP, bits 19/21 clear), "
                        "repeat-Show controls; see "
                        "log['feather']")
                    out = out_dir / \
                        "probe_feather_log.json"
                    out.write_text(json.dumps(
                        log, indent=1))
                    print(out)
                    print(log["verdict"])
                    return
                if spell_buy:
                    # Spell buying live, same plain run:
                    # Slash has joined, so the Knight
                    # discipline gate ($01FD86: party
                    # array[cat-1] nonzero for cat<=6)
                    # is open; Archer (no Feather) is
                    # the refusal control. Merchants:
                    # template 79 anchor 51 (Knight,
                    # window offset1/count2 = Cleave/
                    # Knives), 82 anchor 54 (Archer,
                    # offset3/count2), 81 anchor 53
                    # (Sorc, offset3/count2 = Inform/
                    # Jolt). Entry classes: 51/53 key
                    # class 15 = approach east B+L,
                    # 54 class 12 = approach south B+U;
                    # (163,114) serves both 53 and 54.
                    log["spell"] = {}
                    SP = log["spell"]

                    def party_chars(tag):
                        r = md.ram()
                        out = []
                        for i, slot in enumerate(
                                party_array()):
                            if not slot:
                                out.append(None)
                                continue
                            b = 0xFF02B4 + 52 * slot
                            out.append({
                                "slot": slot,
                                "id": w(r, b + 2),
                                "order": "%04X" % w(
                                    r, b + 0x18),
                                "hp": w(r, b + 0x1C),
                                "maxhp": w(r, b + 0x20),
                                "power": w(r, b + 0x1E),
                                "maxpower": w(r, b + 0x22),
                                "sel24": int(r[
                                    b - 0xFF0000 + 0x24]),
                                "sel25": int(r[
                                    b - 0xFF0000 + 0x25]),
                                "bitmap2e": bytes(r[
                                    b - 0xFF0000 + 0x2E:
                                    b - 0xFF0000
                                    + 0x32]).hex()})
                        SP.setdefault("party", {})[tag] \
                            = out
                        return out

                    def exit_shop(tag):
                        quit_menu(tag)
                        # CAMP exit can land in a
                        # roaming battle and return to
                        # a terrain chunk (loc 30,
                        # anchor 51, 2026-12-27):
                        # camp again until overworld.
                        for kk in range(4):
                            if w(md.ram(), 0xFF0E98) \
                                    == 0xFFFF:
                                break
                            d = camp(
                                f"{tag} camp exit{kk}")
                            dismiss_dream(
                                tag + " camp")
                            for jj in range(40):
                                if w(md.ram(),
                                     0xFF0E98) != 80:
                                    break
                                tap("B", 20, 600,
                                    f"{tag} exit "
                                    f"battle{jj}")
                        assert w(md.ram(), 0xFF0E98) \
                            == 0xFFFF, kstate(
                                tag + " exit")
                        return kstate(tag + " outside")

                    def spell_shop(tag, approach, pad,
                                   dest, anchor, template,
                                   chunk, alt, buys):
                        # buys: list of list-index
                        # steps (D taps from list top
                        # cumulative is caller's job:
                        # each entry = D taps before B)
                        walk_to(approach)
                        d = tap(pad, 40, 900,
                                tag + " enter")
                        shot(tag + "_entered")
                        assert d["loc"] == dest and \
                            d["locword"] == "%04X" % (
                                0x3000 | anchor) and \
                            d["saved"] == list(
                                approach), d
                        SP[tag + "_entry"] = kstate(
                            tag + " entry")
                        party_chars(tag + "_before")
                        r = md.ram()
                        SP[tag + "_chars"] = [
                            [i, w(r, 0xFF02B4 + 52 * i)
                             & 0xF,
                             w(r, 0xFF02B4 + 52 * i + 2),
                             w(r, 0xFF02B4 + 52 * i
                               + 0xC),
                             w(r, 0xFF02B4 + 52 * i
                               + 0xE),
                             w(r, 0xFF02B4 + 52 * i
                               + 0x14),
                             int(r[0x2B4 + 52 * i
                                   + 0x17]),
                             int(r[0x2B4 + 52 * i
                                   + 0x24]),
                             int(r[0x2B4 + 52 * i
                                   + 0x25]),
                             int(r[0x2B4 + 52 * i
                                   + 0x27])]
                            for i in range(56)
                            if w(r, 0xFF02B4 + 52 * i)
                            & 0xF]
                        # Talk search (deterministic
                        # order that selected the
                        # anchor-51 merchant at cell
                        # (5,4), 2026-12-27; adjacent
                        # C alone never did): try
                        # reachable cells within
                        # distance 3 by distance,
                        # facing the merchant, C each.
                        # Night entry (archer54 clock
                        # ~100, 2026-12-27) never
                        # selected: wait for day.
                        for _ in range(90000):
                            if w(md.ram(),
                                 0xFF0E16) >= 600:
                                break
                            step("")
                        SP[tag + "_talk_clock"] = w(
                            md.ram(), 0xFF0E16)
                        for _round in range(3):
                            slot, xy = find_npc(template,
                                                alt)
                            assert xy is not None, tag
                            cells = sorted(
                                [(xy[0] + dx, xy[1] + dy)
                                 for dx in range(-3, 4)
                                 for dy in range(-3, 4)
                                 if 0 < abs(dx) + abs(dy)
                                 <= 3],
                                key=lambda c: abs(
                                    c[0] - xy[0]) + abs(
                                    c[1] - xy[1]))
                            for goal in cells:
                                try:
                                    pos = walk_interior(
                                        chunk, 11, {goal},
                                        tag + " talk walk")
                                except AssertionError:
                                    continue
                                if pos != goal:
                                    continue
                                dx = xy[0] - pos[0]
                                dy = xy[1] - pos[1]
                                if abs(dx) >= abs(dy) \
                                        and dx:
                                    face = (1 if dx > 0
                                            else -1, 0)
                                elif dy:
                                    face = (0, 1 if dy > 0
                                            else -1)
                                else:
                                    continue
                                tap(dirs[face], 2, 60,
                                    tag + " face")
                                tap("C", 20, 900,
                                    tag + " talk")
                                tap("A", 20, 300,
                                    tag + " dismiss")
                                if w(md.ram(),
                                     0xFF02A8) != 0x7530:
                                    SP[tag + "_talk_cell"] \
                                        = list(pos)
                                    break
                            if w(md.ram(),
                                 0xFF02A8) != 0x7530:
                                break
                        assert w(md.ram(), 0xFF02A8) \
                            != 0x7530, (
                                tag, SP[tag + "_chars"],
                                snap(tag + " no talk"))
                        ensure_menu(tag)
                        d = snap(tag + " talk")
                        SP[tag + "_merchant"] = {
                            "shopcat": d["shopcat"],
                            "shopoff": d["shopoff"],
                            "m20": d["m20"],
                            "attitude": d["attitude"],
                            "gold": d["gold"]}
                        goto_menu(5, tag + " buy menu")
                        tap("B", 20, 600,
                            tag + " buy list")
                        shot(tag + "_buy_list")
                        SP[tag + "_list"] = snap(
                            tag + " list")
                        for n, downs in enumerate(buys):
                            for kk in range(downs):
                                tap("D", 6, 300,
                                    f"{tag} down{n}-{kk}")
                            msg0 = len(log["messages"])
                            gold0 = snap(
                                f"{tag} prebuy{n}")["gold"]
                            d = tap("B", 20, 600,
                                    f"{tag} buy{n}")
                            shot(f"{tag}_buy{n}")
                            for kk in range(3):
                                tap("A", 20, 300,
                                    f"{tag} buy{n} "
                                    f"more{kk}")
                            d = snap(f"{tag} bought{n}")
                            SP.setdefault(
                                tag + "_buys", []).append({
                                "gold_before": gold0,
                                "gold_after": d["gold"],
                                "msgs": log["messages"][
                                    msg0:]})
                            party_chars(
                                f"{tag}_buy{n}")
                        return exit_shop(tag)

                    exit_guild("spell guild exit")
                    SP["gold_start"] = kstate(
                        "spell start")["gold"]
                    party_chars("start")
                    # Knight spells for Slash.
                    spell_shop("knight51", (169, 117),
                               "BL", 45, 51, 79, 122,
                               111, [0, 1, 0])
                    # Archer refusal: no Feather.
                    spell_shop("archer54", (163, 114),
                               "BU", 46, 54, 82, 123,
                               117, [0])
                    # Sorc spells for Buc.
                    spell_shop("sorc53", (163, 114),
                               "BL", 47, 53, 81, 124,
                               98, [0, 1, 0])
                    # Exact outcomes (2026-12-27):
                    # Cleave/Knives 65 each, Slash
                    # bitmap bits 1/2; Archer refused
                    # verbatim, no charge; Inform/
                    # Jolt 129 each, Buc bits 3/4;
                    # repeat buys charge nothing.
                    assert [b["gold_before"]
                            - b["gold_after"]
                            for b in SP["knight51_buys"]] \
                        == [65, 65, 0], SP
                    assert [b["gold_before"]
                            - b["gold_after"]
                            for b in SP["archer54_buys"]] \
                        == [0], SP
                    assert any(
                        "can't get that spell"
                        in m["text"] for m in
                        SP["archer54_buys"][0]["msgs"]), SP
                    assert [b["gold_before"]
                            - b["gold_after"]
                            for b in SP["sorc53_buys"]] \
                        == [129, 129, 0], SP
                    assert SP["party"]["start"][1][
                        "bitmap2e"] == "01000000"
                    assert SP["party"]["knight51_buy0"][
                        1]["bitmap2e"] == "03000000"
                    assert SP["party"]["knight51_buy1"][
                        1]["bitmap2e"] == "07000000"
                    assert SP["party"]["sorc53_buy0"][
                        0]["bitmap2e"] == "0b000000"
                    assert SP["party"]["sorc53_buy2"][0][
                        "bitmap2e"] == "1b000000"
                    assert SP["party"]["sorc53_buy2"][1][
                        "bitmap2e"] == "07000000"
                    SP["gold_end"] = kstate(
                        "spell end")["gold"]
                    party_chars("end")
                    if spell_assign:
                        # SPELLS-menu assignment, same
                        # plain run, real pads only.
                        # Static prediction to test
                        # (spell_assign_static_sweep):
                        # START -> Spells (MAIN idx 1)
                        # -> discipline (menu 24,
                        # $FFBB6F = 1..6) -> PICK
                        # (menu 25, known spells only,
                        # cursor = list index). Out of
                        # combat verb_exec ($01F36C)
                        # bypasses the generic arm that
                        # sets $FFBB6C=8 / $FFBB70=slot
                        # ($01F3BC/$01F410), so a PICK
                        # selection there is predicted
                        # to leave +0x25 unchanged; in
                        # combat spell_menu_cast
                        # ($03C2F4) plus the C=8
                        # dispatch to spell_assign_by_
                        # rank ($037A9A) writes it.
                        SA = log["assign"] = {
                            "states": [], "msgs": {}}

                        def mstate(tag):
                            r = md.ram()
                            lb, tb, pos, txy = leader(r)
                            d = {
                                "tag": tag,
                                "frame": frame[0],
                                "loc": w(r, 0xFF0E98),
                                "locword": "%04X" % w(
                                    r, 0xFF0E92),
                                "pos": list(pos),
                                "twinxy": list(txy),
                                "menu_a7f8": int(
                                    r[0xA7F8]),
                                "bb6c": int(r[0xBB6C]),
                                "bb6d": int(r[0xBB6D]),
                                "bb6e": int(r[0xBB6E]),
                                "bb6f": int(r[0xBB6F]),
                                "bb70": int(r[0xBB70]),
                                "cursor_bb72": int(
                                    r[0xBB72]),
                                "depth_bb80": int(
                                    r[0xBB80]),
                                "record_bb82": "%06X" % (
                                    (w(r, 0xFFBB82)
                                     << 16)
                                    | w(r, 0xFFBB84)),
                                "menuopen_00ac": "%04X"
                                % w(r, 0xFF00AC),
                                "combat_010e": "%04X"
                                % w(r, 0xFF010E),
                                "actor_0eaa": w(
                                    r, 0xFF0EAA),
                                "c382": w(r, 0xFFC382),
                                "gold": w(r, lb + 0x2A),
                                "clock": w(r, 0xFF0E16),
                                "leader": w(r, 0xFF02B2),
                                "leader_members": [
                                    w(r, lb + 0x14
                                      + 2 * i)
                                    for i in range(6)],
                                "party": party_chars(
                                    "assign_" + tag),
                                "buf": s(r, 0xFFBB86)}
                            SA["states"].append(d)
                            print(json.dumps(
                                {"assign": d}))
                            return d

                        def close_menu(tag):
                            for kk in range(10):
                                if w(md.ram(),
                                     0xFF00AC) == 0:
                                    break
                                tap("C", 20, 300,
                                    f"{tag} close{kk}")
                                mstate(
                                    f"{tag}_close{kk}")
                            tap("A", 20, 200,
                                tag + " close A")
                            return mstate(tag + "_closed")

                        def open_pick(disc, tag):
                            tap("S", 20, 600,
                                tag + " main")
                            mstate(tag + "_main")
                            shot("assign_" + tag
                                 + "_main")
                            goto_menu(
                                1, tag + " spells idx")
                            mstate(tag + "_main_spells")
                            tap("B", 20, 600,
                                tag + " spells")
                            mstate(tag + "_spells")
                            shot("assign_" + tag
                                 + "_spells")
                            goto_menu(
                                disc, tag + " disc idx")
                            mstate(tag + "_disc")
                            tap("B", 20, 600,
                                tag + " pick list")
                            d = mstate(tag + "_pick")
                            shot("assign_" + tag
                                 + "_pick")
                            return d

                        def pick_at(idx, tag):
                            if int(md.ram()[0xA7F8]) \
                                    != 25:
                                return mstate(
                                    tag + "_not_pick")
                            goto_menu(
                                idx, tag + " list idx")
                            mstate(tag + "_pre")
                            shot("assign_" + tag
                                 + "_pre")
                            msg0 = len(log["messages"])
                            tap("B", 20, 900,
                                tag + " pick")
                            d = mstate(tag + "_post")
                            shot("assign_" + tag
                                 + "_post")
                            for kk in range(2):
                                tap("A", 20, 300,
                                    f"{tag} more{kk}")
                            SA["msgs"][tag] = \
                                log["messages"][msg0:]
                            mstate(tag + "_dismissed")
                            return d

                        start_state = mstate("start")
                        # Out of combat: SPELLS is
                        # "Choose party member below"
                        # -- only present members are
                        # offered (Buc cursor 0, Slash
                        # cursor 1; no Feather, so no
                        # Archer entry at all). Sorc
                        # PICK list is Stun/Clue/
                        # Inform/Jolt (slots 0/1/3/4,
                        # bitmap 1b000000); Knight
                        # list Stab/Cleave/Knives
                        # (slots 0/1/2, bitmap
                        # 07000000). Every out-of-
                        # combat PICK selection below
                        # is a no-op (2026-12-28):
                        # menu stays 25, $FFBB6C stays
                        # 0, $FFBB70 stays stale, both
                        # +0x25 stay 0, gold/bitmaps
                        # unchanged.
                        open_pick(0, "sorc")
                        pick_at(2, "sorc_inform")
                        pick_at(3, "sorc_jolt")
                        pick_at(0, "sorc_stun")
                        close_menu("sorc")
                        open_pick(1, "knight")
                        pick_at(1, "knight_cleave")
                        pick_at(2, "knight_knives")
                        pick_at(0, "knight_stab")
                        close_menu("knight")
                        for tag in ("sorc_inform_post",
                                    "sorc_jolt_post",
                                    "knight_cleave_post",
                                    "knight_knives_post"):
                            d = [x for x in
                                 SA["states"]
                                 if x["tag"] == tag][0]
                            assert d["menu_a7f8"] == 25 \
                                and d["bb6c"] == 0 \
                                and d["bb70"] == \
                                start_state["bb70"] \
                                and d["gold"] == \
                                start_state["gold"] \
                                and [p["sel25"] for p
                                     in d["party"][:2]] \
                                == [0, 0] \
                                and [p["bitmap2e"]
                                     for p in
                                     d["party"][:2]] == \
                                ["1b000000",
                                 "07000000"], d
                        # Absent-member control: the
                        # SPELLS cursor wraps over the
                        # two present members and can
                        # never reach index 2.
                        tap("S", 20, 600, "archer main")
                        goto_menu(1, "archer spells idx")
                        tap("B", 20, 600, "archer spells")
                        mstate("archer_spells")
                        shot("assign_archer_spells")
                        cursors = []
                        for kk in range(4):
                            tap("D", 6, 300,
                                f"archer down{kk}")
                            cursors.append(mstate(
                                f"archer_down{kk}")
                                ["cursor_bb72"])
                        SA["archer_cursors"] = cursors
                        assert max(cursors) <= 1, cursors
                        close_menu("archer")
                        # Persistence: close fully and
                        # reopen the Sorc PICK list.
                        open_pick(0, "sorc_reopen")
                        close_menu("sorc_reopen")
                        # Combat leg: wander the
                        # overworld until a roaming
                        # battle (loc 80), then
                        # START -> Spells, which in
                        # combat redirects menu 24 to
                        # PICK for the actor's own
                        # discipline ($01F5A4).
                        goals = [(150, 110), (180, 120)]
                        gi = 0
                        # Avoid anchor key cells: stepping
                        # on / facing them enters interiors
                        # instead of roaming.
                        anchor_keys = {
                            ((rom_bytes[0xD1D00
                                        + 10 * i] << 8)
                             | rom_bytes[0xD1D01
                                         + 10 * i],
                             (rom_bytes[0xD1D02
                                        + 10 * i] << 8)
                             | rom_bytes[0xD1D03
                                         + 10 * i])
                            for i in range(455)}
                        wander_start = frame[0]
                        last_snap = frame[0]
                        stuck_pos, stuck_f = None, frame[0]
                        route = []
                        while frame[0] - wander_start \
                                < 150000:
                            r = md.ram()
                            if w(r, 0xFF0E98) == 80:
                                break
                            if frame[0] - last_snap \
                                    >= 10000:
                                last_snap = frame[0]
                                mstate("wander_tick")
                            if w(r, 0xFF0E98) \
                                    != 0xFFFF:
                                # Roaming-party chunk entry
                                # can turn into a battle
                                # (loc 80) after its
                                # greeting: give it time
                                # and A/MORE before CAMP,
                                # else camp() menu taps
                                # run through the battle
                                # and exit past it
                                # (2026-12-28, frame
                                # 301715).
                                mstate("wander_chunk")
                                for _ in range(2400):
                                    if w(md.ram(),
                                         0xFF0E98) \
                                            == 80:
                                        break
                                    step("A" if
                                         frame[0] % 60
                                         < 20 else "")
                                if w(md.ram(),
                                     0xFF0E98) == 80:
                                    break
                                if w(md.ram(),
                                     0xFF0E98) \
                                        == 0xFFFF:
                                    route = []
                                    continue
                                # Interior: CAMP back to
                                # the overworld (may
                                # itself drop into a
                                # roaming battle).
                                d = camp("wander camp")
                                # Dismiss the Nexus dream
                                # with A only: dismiss_
                                # dream would B-fight a
                                # camp-dropped battle,
                                # which is the battle this
                                # leg wants to assign in.
                                dream_pending[0] = False
                                tap("A", 20, 300,
                                    "wander dream")
                                route = []
                                if w(md.ram(),
                                     0xFF0E98) == 80:
                                    break
                                continue
                            pos = leader(r)[2]
                            if pos != stuck_pos:
                                stuck_pos, stuck_f = \
                                    pos, frame[0]
                            elif frame[0] - stuck_f \
                                    > 2000:
                                route = []
                                step("RDLU"[(
                                    frame[0] // 60) % 4])
                                continue
                            # Cached route: BFS path()
                            # per frame is far too slow
                            # at wander scale.
                            while route and \
                                    route[0] == pos:
                                route.pop(0)
                            if pos == goals[gi]:
                                gi = 1 - gi
                                route = []
                            if not route:
                                try:
                                    route = path(
                                        pos, goals[gi],
                                        extra_avoid=
                                        anchor_keys)[1:]
                                except KeyError:
                                    step("R")
                                    continue
                                if not route:
                                    gi = 1 - gi
                                    continue
                            nxt = route[0]
                            if abs(nxt[0] - pos[0]) \
                                    + abs(nxt[1]
                                          - pos[1]) != 1:
                                route = []
                                continue
                            step(dirs[(
                                nxt[0] - pos[0],
                                nxt[1] - pos[1])])
                        mstate("battle_start")
                        shot("assign_battle_start")
                        for kk in range(10):
                            tap("", 20, 300,
                                f"battle idle{kk}")
                            d = mstate(
                                f"battle_idle{kk}")
                            if d["menuopen_00ac"] \
                                    != "0000":
                                break
                        if w(md.ram(), 0xFF0E98) == 80:
                            tap("S", 20, 600,
                                "battle main")
                            d = mstate("battle_main")
                            shot("assign_battle_main")
                            if d["menu_a7f8"] not in \
                                    (0, 24, 25):
                                tap("C", 20, 600,
                                    "battle menu back")
                                mstate("battle_menu_back")
                                tap("S", 20, 600,
                                    "battle main2")
                                d = mstate("battle_main2")
                            if w(md.ram(),
                                 0xFF00AC) != 0 and \
                                    d["menu_a7f8"] == 0:
                                goto_menu(
                                    1, "battle spells"
                                    " idx")
                                mstate(
                                    "battle_main_spells")
                                tap("B", 20, 600,
                                    "battle spells")
                                mstate("battle_pick")
                                shot("assign_battle"
                                     "_pick")
                            # Battle auto-opens PICK for
                            # the actor (Buc, bb6f=1;
                            # 2026-12-28 frame 301464):
                            # START there is a no-op.
                            # Picks: Inform (list 2,
                            # slot 3, w0 bit15 set but
                            # can_cast fails on level:
                            # +0x25 written, no cast,
                            # stays in PICK), Jolt
                            # (list 3, slot 4, bit15
                            # clear, can_cast fails: no
                            # write), Clue (list 1,
                            # slot 1: cast goes through,
                            # bb70=1, combat bit 10,
                            # $FFC382=1, Power drops,
                            # +0x25 reset to 0 by the
                            # turn machinery, PICK
                            # reopens for Buc), Inform
                            # again (+0x25 back to 3),
                            # close/reopen persistence,
                            # then Stun (list 0, slot 0)
                            # to finish the battle.
                            for idx, tag in (
                                    (2, "battle_pick2"),
                                    (3, "battle_pick3"),
                                    (1, "battle_pick1"),
                                    (2, "battle_reinform")):
                                if w(md.ram(),
                                     0xFF0E98) != 80:
                                    break
                                pick_at(idx, tag)
                                mstate(
                                    "battle_after_"
                                    + tag)
                                shot("assign_"
                                     + tag)
                            if w(md.ram(),
                                 0xFF0E98) == 80:
                                close_menu(
                                    "battle_reopen")
                                tap("S", 20, 600,
                                    "battle reopen main")
                                d = mstate(
                                    "battle_reopen_main")
                                if d["menu_a7f8"] == 0:
                                    goto_menu(
                                        1, "battle reopen"
                                        " spells idx")
                                    tap("B", 20, 600,
                                        "battle reopen"
                                        " spells")
                                    d = mstate(
                                        "battle_reopen"
                                        "_spells")
                                if d["menu_a7f8"] == 24:
                                    goto_menu(
                                        0, "battle reopen"
                                        " disc idx")
                                    tap("B", 20, 600,
                                        "battle reopen"
                                        " pick")
                                mstate(
                                    "battle_reopened")
                                shot("assign_battle"
                                     "_reopened")
                                pick_at(
                                    0, "battle_pick0")
                                mstate(
                                    "battle_after_pick0")
                            for kk in range(40):
                                d = mstate(
                                    f"battle_turn{kk}")
                                if d["loc"] != 80:
                                    break
                                tap("B", 20, 600,
                                    f"battle B{kk}")
                            mstate("battle_end")
                            shot("assign_battle_end")
                            for kk in range(4):
                                tap("A", 20, 300,
                                    f"battle end A{kk}")
                            close_menu("battle_end")
                        # Post-battle persistence: exit
                        # the terrain chunk (loc 30) to
                        # the overworld, then reopen
                        # both PICK lists.
                        if w(md.ram(), 0xFF0E98) \
                                != 0xFFFF:
                            exit_shop("post_battle")
                        if w(md.ram(), 0xFF0E98) \
                                == 0xFFFF:
                            open_pick(0, "post_sorc")
                            close_menu("post_sorc")
                            open_pick(1, "post_knight")
                            close_menu("post_knight")
                        mstate("end")
                        # Exact live outcomes
                        # (2026-12-28, deterministic
                        # plain-ROM run, frame 325726).
                        def state(tag):
                            return [x for x in
                                    SA["states"]
                                    if x["tag"] == tag][0]

                        def sel25(tag):
                            return [p["sel25"] for p in
                                    state(tag)["party"][:2]]

                        assert state("battle_idle0")[
                            "menu_a7f8"] == 25
                        assert state("battle_idle0")[
                            "bb6f"] == 1
                        assert state("battle_idle0")[
                            "actor_0eaa"] == 1
                        # Inform: +0x25 0 -> 3, no cast,
                        # stays in PICK, bb70 stale.
                        assert sel25(
                            "battle_pick2_post") == [3, 0]
                        assert state(
                            "battle_pick2_post")[
                            "menu_a7f8"] == 25
                        assert state(
                            "battle_pick2_post")[
                            "bb70"] == start_state["bb70"]
                        assert state(
                            "battle_pick2_post")[
                            "party"][0]["power"] == 2000
                        # Jolt: refused, +0x25 stays 3.
                        assert sel25(
                            "battle_pick3_post") == [3, 0]
                        # Clue: cast through, bb70=1,
                        # combat bit 10, c382=1, Power
                        # 2000 -> 1820, +0x25 reset 0,
                        # PICK reopens for Buc.
                        d = state("battle_pick1_post")
                        assert d["bb70"] == 1, d
                        assert d["combat_010e"] == "0401", d
                        assert d["c382"] == 1, d
                        assert d["party"][0][
                            "power"] == 1820, d
                        assert sel25(
                            "battle_pick1_post") == [0, 0]
                        assert state(
                            "battle_pick1_dismissed")[
                            "menu_a7f8"] == 25
                        # Re-Inform + C/START cannot
                        # close combat PICK: +0x25=3
                        # persists across all of it.
                        assert sel25(
                            "battle_reinform_post") \
                            == [3, 0]
                        assert sel25("battle_reopened") \
                            == [3, 0]
                        assert state("battle_reopened")[
                            "menu_a7f8"] == 25
                        # Stun: bb70=0, battle won,
                        # gold 1854 -> 1900, +0x25 0.
                        d = state("battle_pick0_post")
                        assert d["bb70"] == 0, d
                        assert d["loc"] == 30, d
                        assert d["gold"] == 1900, d
                        assert sel25(
                            "battle_pick0_post") == [0, 0]
                        # Post-battle world PICK lists
                        # reopen with bitmaps intact.
                        assert state("post_sorc_pick")[
                            "bb6f"] == 1
                        assert state("post_knight_pick")[
                            "bb6f"] == 2
                        assert [p["bitmap2e"] for p in
                                state("end")["party"][:2]] \
                            == ["1b000000", "07000000"]
                        log["assign_sweep"] = \
                            spell_assign_static_sweep(
                                Path(rom_path)
                                .read_bytes())
                        log["verdict"] = (
                            "plain-ROM continuous run, "
                            "no forge: SPELLS/PICK "
                            "selection out of combat is "
                            "a no-op (no assignment); "
                            "in a roaming battle PICK "
                            "is the cast menu -- Inform "
                            "writes Buc +0x25=3 without "
                            "casting, Jolt refused, Clue "
                            "and Stun cast through "
                            "spell_assign_by_rank "
                            "(bb70=1/0); see "
                            "log['assign'] for menu "
                            "state and party +0x25 "
                            "before/after")
                        out = out_dir / \
                            "probe_spellassign_log.json"
                        out.write_text(json.dumps(
                            log, indent=1))
                        print(out)
                        print(log["verdict"])
                        return
                    log["spell_sweep"] = \
                        spell_static_sweep(
                            Path(rom_path).read_bytes())
                    log["verdict"] = (
                        "plain-ROM continuous run, no "
                        "forge: Knight-symbol chain "
                        "through Slash joining, then "
                        "spell buying live -- Knight "
                        "merchant anchor 51, Archer "
                        "merchant anchor 54 refusal "
                        "control (no Feather), Sorc "
                        "merchant anchor 53; see "
                        "log['spell'] for gold, "
                        "messages and party bitmaps")
                    out = out_dir / \
                        "probe_spellbuy_log.json"
                    out.write_text(json.dumps(log,
                                              indent=1))
                    print(out)
                    print(log["verdict"])
                    return
                log["knight_sweep"] = \
                    knight_static_sweep(
                        Path(rom_path).read_bytes())
                log["verdict"] = (
                    "plain-ROM continuous run, no "
                    "forge: bit-0 story, gem "
                    "arbitrage, DragSt, Dragon to "
                    "anchor 57, Hack greeting + "
                    "Show-without-symbol control, "
                    "guard Show-without-key control, "
                    "foot to anchor 50 stand-on "
                    "entry, Fight template 91 "
                    "(Scourge) for Kngt Key 769 "
                    "(ev15), re-entry no second "
                    "key, Show key to guard "
                    "(rec175, bit 16, treasury door "
                    "ev16), locked chest ev17/ev18 "
                    "Kn Sym 833, close/reopen "
                    "control, Show 833 to Hack "
                    "(rec171-174) Slash joins party "
                    "slot 1, repeat/re-entry "
                    "controls")
                out = out_dir / "probe_knight_log.json"
                out.write_text(json.dumps(log,
                                          indent=1))
                print(out)
                print(log["verdict"])
                return
        log["verdict"] = (
            "plain-ROM continuous run: bit-0 story "
            "through Algoro, Bribe Mind shopkeeper "
            "anchor 44 (10 gold, attitude to 100), "
            "buy 8 Gems, sell to template 31, DragSt "
            "986, supplies at anchor 44, case 0, USE "
            "un-forged, Dragon stride-2 leg flight "
            f"{steps} cells to dismount {dismount}, "
            f"foot {foot_steps} to {approach}, "
            f"B-enter anchor {dragon_target} "
            f"loc {dest}; no forge")
        log["static_sweep"] = dragon_arrival_static_sweep(
            Path(rom_path).read_bytes())
        if dragon_target == 405:
            log["anchor405_sweep"] = \
                anchor405_static_sweep(
                    Path(rom_path).read_bytes())
        out = out_dir / f"probe_dragon{dragon_target}_log.json"
        out.write_text(json.dumps(log, indent=1))
        print(out)
        print(log["verdict"])
        return
    log["verdict"] = (
        "plain-ROM continuous run: DragSt bought 986, "
        "USE refused (bit 0 set), case 1 STUN lesson, "
        "Ak Thul bit 162, assignment bit 163 + key + "
        "Map, Algoro victory So Eye, case 0 Thalmus "
        "death bits 0-5 clear/6 set, dispersal "
        "(164,122) overworld, USE DragSt un-forged "
        "summon + board (mode 4)")
    if topic38:
        log["static_sweep"] = topic38_static_sweep(
            Path(rom_path).read_bytes())
        out = out_dir / "probe_topic38_log.json"
    else:
        log["static_sweep"] = bit0_static_sweep(
            Path(rom_path).read_bytes())
        out = out_dir / "probe_bit0story_log.json"
    out.write_text(json.dumps(log, indent=1))
    print(out)
    print(log["verdict"])

def _vessel_dragon_dist(rom_path, target):
    """Mode-4 BFS distances to target (probe helper)."""
    import struct
    rom = Path(rom_path).read_bytes()
    sys.path.insert(0, str(REPO / "tools"))
    from extract_text import dd5c_decompress

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    world = [[0] * 352 for _ in range(224)]
    for cy in range(7):
        for cx in range(11):
            off, size, _t = struct.unpack_from(
                ">IIH", rom, 0x43850 + 10 * (cy * 11 + cx))
            data, _ = dd5c_decompress(rom, 0x44228 + off)
            words = struct.unpack(">1024H", data)
            for r in range(32):
                for c in range(32):
                    world[cy * 32 + r][cx * 32 + c] = \
                        words[r * 32 + c]
    props = [w(0x5EDC4 + 2 * t) for t in range(512)]
    remap = [w(0x1A5C0 + 2 * t) for t in range(64)]

    def cls(x, y):
        t = world[y][x]
        c = (props[t & 0x1FF] >> 10) & 0x3F
        if t & 0x1000:
            c = remap[c] & 0x3F
        return c

    from collections import deque
    dist = {target: 0}
    dq = deque([target])
    while dq:
        x, y = dq.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if 0 <= n[0] < 352 and 0 <= n[1] < 224 and \
                    n not in dist and cls(*n) != 29:
                dist[n] = dist[(x, y)] + 1
                dq.append(n)
    return dist


def _dragon_dismount_cell(approach, board):
    """Pick the Dragon flight target near an approach.

    Live-measured 2026-12-26: the Dragon moves exactly
    2 cells per world tick (cell changes come in pairs
    ~20-26 frames apart, no glide on release), so from
    the boarding cell only same-parity cells are
    reachable mounted -- the old greedy controller
    oscillated 330<->332 at the 391 turn (x=331 is
    opposite parity to boarding x=164) and burned all
    supplies. C-dismount also needs terrain 5/9/18.
    So fly to a parity-matched dismountable cell near
    the approach, dismount, and walk the last cells
    on foot (stride 1). Returns (cell, foot_steps);
    minimises foot steps, then flight cells.
    """
    sys.path.insert(0, str(REPO / "tools"))
    import passability as P
    from collections import deque

    def foot_steps(src):
        prev = {src: 0}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            if (x, y) == approach:
                return prev[(x, y)]
            for dx, dy in ((1, 0), (-1, 0), (0, 1),
                           (0, -1)):
                n = (x + dx, y + dy)
                if n not in prev and P.edge_ok(
                        x, y, dx, dy, mode=0):
                    prev[n] = prev[(x, y)] + 1
                    dq.append(n)
        return None

    cands = []
    for y in range(approach[1] - 8, approach[1] + 9):
        for x in range(approach[0] - 8, approach[0] + 9):
            if (x - board[0]) % 2 or (y - board[1]) % 2:
                continue
            if P.cell(x, y)[2] not in (5, 9, 18):
                continue
            foot = foot_steps((x, y))
            if foot is None:
                continue
            cands.append((foot,
                          abs(x - board[0])
                          + abs(y - board[1]), (x, y)))
    assert cands, (approach, board)
    cands.sort()
    return cands[0][2], cands[0][0]


def anchor405_static_sweep(rom, check_md5=True):
    """Static sweep for anchor-405 stand-on entry.

    Plain verdict: anchor 405 is entered by standing
    ON its key cell (329,184) and pressing B, not by
    facing it. sys_struct52_flag_test ($0265BE, the
    B handler) computes the facing cell, looks up an
    anchor there (world_location_lookup $026B08 scans
    all 455 $D1D00 records for an exact key match,
    returns the index or 0), and enters it only if
    the facing class is 16 or dir+12 ($0267CA) --
    or if dir == 4 and an anchor exists at the
    target cell ($0267F4: cmpi.w #4,dir / tst.w d6).
    When the facing test fails and no entity stands
    on the facing cell, the handler recurses with
    dir 4 ($0268F6-$026906), and
    world_get_step_delta(4) is (0,0) ($01E076, dir
    >= 4 arm), so the recursion targets the leader's
    own cell with the class test bypassed. Mode must
    be 0 or 2 ($026800); locword is $3000|anchor
    ($026822), transition(1, dest, -1), msg byte
    enqueued. Anchor 405's key is class 19
    (foot-passable), neighbours N/E class 1, S/W
    class 18, so every facing direction fails the
    facing test and falls through to the stand-on
    recursion. This corrects the 2026-12-24 claim
    that shipped B-entry to 405 is impossible: that
    scoped only B facing the key.

    Classification of all 455 anchors by key class:
    398 facing-class (16 or 12-15), 23 stand-on-only
    (foot-passable key, incl. 405 and 403 class 19),
    4 impassable-key (398/452 class 0, 453/454
    class 1), 30 placeholder keys (999,999).
    Anchor 405 is the only anchor with dest 131, and
    the only location event naming anchor 405 is
    ev100 (the Ring ground item); no teleport/event
    entry is needed or present in those tables.
    """
    import hashlib, struct
    assert len(rom) == 1048576
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    # Handler byte pins (verbatim ROM).
    # $0267CA: facing class == 16 or == dir+12, else
    # dir==4 with anchor present bypasses.
    assert rom[0x267CA:0x26800].hex() == (
        "41eefff23010ed58c07c003fb07c00106724"
        "41eefff23010ed58c07c003f322e000ad27c"
        "000cb041670c0c6e0004000a667a4a466776")
    # $0268F0: no entity + dir != 4 -> recurse dir 4.
    assert rom[0x268F0:0x26914].hex() == (
        "ba7cffff661e0c6e0004000a67163f3c0004"
        "3f2e00084ebafcb6584f4cdf18f04e5e4e75")
    # $01E076: step delta (0,0) for dir >= 4.
    assert rom[0x1E076:0x1E084].hex() == \
        "206e000a4250206e000a42680002"
    assert rom[0x1E08E:0x1E0A4].hex() == (
        "b0bc0000000464e0e380303b00ec4efb0000"
        "4e5e4e75")
    # $026B08: lookup scans 455 records ($1C7).
    assert b"\xb8\x7c\x01\xc7" in rom[0x26B08:0x26B58]
    # $026800: mode 0/2, locword $3000|anchor, dest
    # byte at $D1D04+10*anchor, msg at $D1D05+10*.
    assert rom[0x26822:0x2682A].hex() == "02500fff00503000"

    sys.path.insert(0, str(REPO / "tools"))
    import passability as P
    anchors = []
    for i in range(455):
        ab = 0xD1D00 + 10 * i
        anchors.append((i, w(ab), w(ab + 2),
                        rom[ab + 4], rom[ab + 5]))
    assert anchors[405] == (405, 329, 184, 131, 16)
    assert [a[0] for a in anchors if a[3] == 131] == [405]
    classes = {(329, 184): 19, (329, 183): 1,
               (330, 184): 1, (329, 185): 18,
               (328, 184): 18, (328, 185): 18}
    for xy, cls in classes.items():
        assert P.cell(*xy)[2] == cls, (xy, P.cell(*xy))
    # Key is foot-passable from S and W (mode 0).
    assert P.edge_ok(329, 185, 0, -1, mode=0)
    assert P.edge_ok(328, 184, 1, 0, mode=0)
    facing, stand, impassable, placeholder = [], [], [], []
    for i, x, y, dest, msg in anchors:
        if (x, y) == (999, 999):
            placeholder.append(i)
            continue
        assert 0 <= x < 352 and 0 <= y < 224, (i, x, y)
        cls = P.cell(x, y)[2]
        if cls == 16 or 12 <= cls <= 15:
            facing.append(i)
        elif cls in P.PASS_ALWAYS_FOOT or cls >= 0x23 \
                or cls in (25, 26, 27, 28):
            stand.append([i, x, y, dest, msg, cls])
        else:
            impassable.append([i, x, y, dest, msg, cls])
    assert len(facing) == 398, len(facing)
    assert len(stand) == 23, stand
    assert impassable == [[398, 185, 40, 132, 5, 0],
                          [452, 150, 17, 133, 86, 0],
                          [453, 131, 108, 133, 86, 1],
                          [454, 304, 178, 133, 86, 1]]
    assert len(placeholder) == 30
    assert 405 in [r[0] for r in stand]
    # Location events naming anchor 405: ev100 only.
    evs = []
    for i in range(161):
        w0, w1 = struct.unpack_from(">HH", rom,
                                    0xD601E + 6 * i)
        if (w1 & 0x3FF) == 405:
            evs.append([i, "%04X" % w0, "%04X" % w1])
    assert evs == [[100, "1A8A", "2195"]], evs
    dm, foot = _dragon_dismount_cell((329, 184),
                                     (164, 123))
    assert dm == (328, 185) and foot == 2
    return {"anchor405": {"key": [329, 184], "dest": 131,
                          "msg": 16, "key_class": 19,
                          "neighbour_classes":
                              {"N": 1, "E": 1, "S": 18,
                               "W": 18},
                          "locword": "3195",
                          "dismount": list(dm),
                          "foot_steps": foot,
                          "flight_cells": 226},
            "anchor_classification":
                {"facing_class": len(facing),
                 "stand_on_only": stand,
                 "impassable_key": impassable,
                 "placeholder_999": len(placeholder)},
            "events_naming_405": evs,
            "dest131_anchors": [405]}

def recruit_static_sweep(rom, check_md5=True):
    """Static sweep for party recruitment (#274 remainder).

    Plain verdict: joining is dialogue, not a menu verb.
    Exactly five $D3102 records carry first-dispatch
    (w10) key 3 with low 3-7, which subdispatches
    ($029C94 -> $029DB4 table $029DA0) to $029D16:
    npc_spawn_party_member(low-3) ($02EE6C). That spawns
    a mode-4 char from spawn record arg+2, writes it to
    party array $FF0E82[arg+1], sets its spell-selector
    byte +0x25 = arg+1 and links it from the leader.
    Spawn records 2-6 are Slash/Feather/Mortimer/
    Obliky/Alexi, so the party slots are fixed:
    1 Slash, 2 Feather, 3 Mortimer, 4 Obliky, 5 Alexi.

    Each join is gated by a guild symbol (833 Knight,
    834 Archer, 835 Necromancer, 836 Enchanter, 837
    Conjurer; category 13 minors 1-5, price
    recs 154-158):
    - Slash: Show 833 to Hack (id 115, template 74,
      anchor 57) rec171 -> rec172 spawns him, rec173
      CLEARs his spawn gate ev13, rec174 takes 833 and
      grants 50 XP to the party. 833 itself is the
      ev17/ev18 chest pair at anchor 57 (19,22); no
      dialogue record grants it. Hack's first greeting
      rec167 (bit 165 clear) chains rec168 SET bit 165
      / rec169; topic 2 rec170 (b4 13, b5 $FB) is the
      not-yet-have-symbol reminder.
    - Feather: Arrow (id 123, template 104, anchor 85
      nibble 4) greeting rec131 SETs bit 166; Show map
      1089 rec137 -> rec138 grants 834, rec139 takes
      the map. Show 834 to Quill (id 2162 = template
      114, anchor 100 nibble 0) rec153 -> rec154 spawns
      Feather, rec155 CLEARs ev19, rec156 CLEARs her
      spawn gate ev21, rec157 takes 834, +100 XP.
    - Mortimer: Flemm (id 132, template 120, anchor
      104 nibble 2) first greeting rec194 (bit 168
      clear) SETs bit 168 and chains rec196 granting
      835. Show 836 to Flemm rec199 -> rec200 SETs
      bit 167 and takes 836. Mortimer himself
      (id 2167 = template 119, anchor 103) greeting
      rec201 requires bit 167 set (b4 6, b5 $FD) and
      spawns him; rec202 CLEARs gate ev29, +150 XP.
    - Obliky: Xylotyl (id 142, template 148, anchor
      123 nibble 6, night-only, ev32-gated) greeting
      rec236 (bit 172 clear) SETs bit 172, chains
      rec237 granting 836. Show 837 to Xylotyl rec240
      -> rec241 SETs bit 169, takes 837. Obliky
      (id 2197 = template 149, anchor 112 nibble 4)
      greeting rec232 requires bit 169, spawns him;
      rec233 CLEARs gate ev31, +150 XP.
    - Alexi: Haze (id 148, template 163, anchor 137
      nibble 5) greeting rec261 (bit 173 clear) SETs
      bit 173, chains rec263 granting 837. Show 835
      to Haze rec266 -> rec267 SETs bit 170, takes
      835. Alexi (id 2207 = template 159, anchor 137)
      greeting rec257 requires bit 170, spawns her;
      rec258 grants code 862, rec259 CLEARs gate
      ev41, +150 XP.

    Scorer gates: b5 $FC/$FD test event bit 161+b4
    clear/set; b5 $FE requires carrying item w8&$FFF
    (topic 9 = TALK > Show). SET/CLEAR operands
    >= 256 map to bit operand-95 in
    npc_attitude_event_apply ($02B6E0); operands
    < 256 are the event index itself. Repeat greetings
    (Slash rec165, Feather rec150, Mortimer rec203,
    Obliky rec234, Alexi rec260) carry no spawn arm,
    and the cleared spawn gates stop the placement
    copies respawning. What remains live: obtaining
    833 (Scourge's key -> treasury chest), the map
    1089 for Arrow, Xylotyl's ev32 restoration, and
    each Show/join run itself; the Hack greeting leg
    is live-proven by --dragon249 --dragon-target 57.
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]

    def rec(i):
        a = 0xD3102 + 12 * i
        r = rom[a:a + 12]
        return (r[1], w(a + 2), r[4], r[5],
                "%04X" % w(a + 8), "%04X" % w(a + 10))

    # Exactly five spawn-party records in the table.
    spawn_recs = [i for i in range(1005)
                  if (w(0xD3102 + 12 * i + 10) >> 12) == 3
                  and 3 <= (w(0xD3102 + 12 * i + 10)
                            & 0xFFF) <= 7]
    assert spawn_recs == [154, 172, 201, 232, 257], \
        spawn_recs
    # First-dispatch table $029F8A arm 3 -> $029C94,
    # subdispatch table $029DA0 lows 3-7 -> $029D16,
    # $029D16 calls npc_spawn_party_member(low-3).
    assert rom[0x29C94:0x29CA4].hex() == (
        "41eefffc3010c07c0fff320070003001")
    assert rom[0x29D16:0x29D32].hex() == (
        "41eefffc3010c07c0fff57403d40ffee"
        "3f2effee4eb90002ee6c544f")
    assert rom[0x29DA0:0x29DB4].hex() == (
        "fef4ff120002ff52ff52ff52ff52ff52fee4ff72")
    # npc_spawn_party_member: entity_spawn mode 4,
    # spawn arg+2; party array [arg+1]; +0x25 = arg+1.
    assert rom[0x2EE7A:0x2EE8C].hex() == (
        "302e000854403f003f3c00013f3c00044eb9")
    assert rom[0x2EF0C:0x2EF20].hex() == (
        "302e0008524048c0e38041f900ff0e8231aefffe")
    # Spawn records 1-6: Buc..Alexi name indices.
    assert [w(0xCECF0 + 6 * s) for s in range(1, 7)] == \
        [57, 58, 61, 59, 60, 62]
    # Symbol grants: only 834-837 by dialogue; 833 chest.
    grants = [i for i in range(1005)
              if (w(0xD3102 + 12 * i + 10) >> 12) == 6
              and 833 <= (w(0xD3102 + 12 * i + 10)
                          & 0xFFF) <= 837]
    assert grants == [138, 196, 237, 263], grants
    assert rom[0xD601E + 6 * 18:0xD601E + 6 * 19].hex() \
        == "a34100110100"
    # Chain records, verbatim fields.
    expect = {
        131: (10, 123, 5, 0xFC, "F000", "C105"),
        137: (9, 123, 0, 0xFE, "F441", "008A"),
        138: (50, 123, 0, 0, "008B", "6342"),
        139: (50, 123, 0, 0, "3008", "7441"),
        151: (10, 2162, 0, 0, "1000", "0098"),
        153: (9, 2162, 0, 0xFE, "F342", "009A"),
        154: (50, 2162, 0, 0, "009B", "3004"),
        155: (50, 2162, 0, 0, "009C", "D013"),
        156: (50, 2162, 0, 0, "009D", "D015"),
        157: (50, 2162, 0, 0, "7342", "E064"),
        165: (10, 116, 0, 0, "F000", "1003"),
        167: (10, 115, 4, 0xFC, "00A8", "3008"),
        168: (50, 115, 0, 0, "00A9", "C104"),
        169: (50, 115, 0, 0, "00AA", "F000"),
        171: (9, 115, 0, 0xFE, "F341", "00AC"),
        172: (50, 115, 0, 0, "00AD", "3003"),
        173: (50, 115, 0, 0, "00AE", "D00D"),
        174: (50, 115, 0, 0, "7341", "E032"),
        194: (10, 132, 7, 0xFC, "00C4", "C107"),
        196: (50, 132, 0, 0, "00C5", "6343"),
        199: (9, 132, 0, 0xFE, "F344", "00C8"),
        200: (50, 132, 0, 0, "C106", "7344"),
        201: (10, 2167, 6, 0xFD, "00CA", "3005"),
        202: (50, 2167, 0, 0, "D01D", "E096"),
        236: (10, 142, 11, 0xFC, "00ED", "C10B"),
        237: (50, 142, 0, 0, "00EE", "6344"),
        240: (9, 142, 0, 0xFE, "F345", "00F1"),
        241: (50, 142, 0, 0, "C108", "7345"),
        232: (10, 2197, 8, 0xFD, "00E9", "3006"),
        233: (50, 2197, 0, 0, "D01F", "E096"),
        261: (10, 148, 12, 0xFC, "0107", "C10C"),
        263: (50, 148, 0, 0, "0108", "6345"),
        266: (9, 148, 0, 0xFE, "F343", "010B"),
        267: (50, 148, 0, 0, "C109", "7343"),
        257: (10, 2207, 9, 0xFD, "0102", "3007"),
        258: (50, 2207, 0, 0, "0103", "635E"),
        259: (50, 2207, 0, 0, "D029", "E096"),
    }
    for i, want in expect.items():
        assert rec(i) == want, (i, rec(i), want)
    # Placement templates: anchor/nibble/xy/spawnlist.
    tmpl = {}
    for t in (74, 75, 104, 114, 115, 119, 120, 148,
              149, 159, 163):
        a = 0xCF1AC + 24 * t
        tmpl[t] = {"spawn": [w(a + 2 * j)
                             for j in range(6) if w(a + 2 * j)],
                   "anchor": w(a + 20) & 0x3FF,
                   "nibble": w(a + 20) >> 12,
                   "xy": [rom[a + 22], rom[a + 23]],
                   "time": "%04X" % w(a + 14)}
    assert tmpl[74]["anchor"] == 57 and \
        tmpl[74]["spawn"] == [115, 73]
    assert tmpl[75]["anchor"] == 57 and \
        tmpl[75]["spawn"] == [116]
    assert tmpl[104]["anchor"] == 85 and \
        tmpl[115]["anchor"] == 100
    assert tmpl[119]["anchor"] == 103 and \
        tmpl[120]["anchor"] == 104 and \
        tmpl[120]["nibble"] == 2
    assert tmpl[148]["anchor"] == 123 and \
        tmpl[148]["nibble"] == 6 and \
        tmpl[148]["time"] == "FF00"
    assert tmpl[149]["anchor"] == 112 and \
        tmpl[149]["nibble"] == 4
    assert tmpl[159]["anchor"] == 137 and \
        tmpl[163]["anchor"] == 137 and \
        tmpl[163]["nibble"] == 5
    # Spawn-gate events start SET (top bit of w0).
    for ev in (13, 21, 29, 31, 41):
        assert w(0xD601E + 6 * ev) & 0x8000, ev
    assert not w(0xD601E + 6 * 32) & 0x8000
    return {"spawn_party_records": spawn_recs,
            "party_slots": {1: "Slash", 2: "Feather",
                            3: "Mortimer", 4: "Obliky",
                            5: "Alexi"},
            "symbols": {833: "Knight chest ev18 anchor57",
                        834: "Archer from Arrow rec138",
                        835: "Necromancer from Flemm rec196",
                        836: "Enchanter from Xylotyl rec237",
                        837: "Conjurer from Haze rec263"},
            "join_bits": {"Mortimer": 167, "Obliky": 169,
                          "Alexi": 170},
            "templates": {str(k): v
                          for k, v in tmpl.items()}}


def feather_static_sweep(rom, check_md5=True):
    """Static sweep for Feather's join (#274 remainder).

    Plain verdict: Feather (party slot 2, spawn record 3,
    name 61) joins by dialogue, gated by the Archer
    symbol 834 (cat 13 minor 2, price rec 155 Ar Sym),
    and the whole prerequisite chain is shipped data:
    Flower 904 -> gatekeeper -> Arrow -> map 1089 ->
    Lenny -> Flip Stone 900, in reverse dependency
    order. No forge is needed anywhere.

    Chain, verbatim records (text = rec + 96):
    - Gatekeeper template 105 (spawn 119 Nobody, anchor
      85 nibble 3, (5,9), id 2153): greeting rec141
      (bit 20 clear, b4 20 b5 $FA, texts 237/238 "Sorry,
      I can't let you into the upper chambers... If you
      bring me a bouquet of the flowers...") chains
      rec142; Show Flower 904 (cat 14 minor 8, price
      rec 194, goods slot 8) rec143 (text 239) ->
      rec144 (text 240 "Go on in -- Guildmistress Arrow
      is upstairs") SETs bit 20 and takes 904. Bit 20's
      only dialogue setter is rec144. Door ev20 (kind 1
      code 99, anchor 85, cell (2,6), init CLEAR) is
      that bit; stair tile 282 at chunk 141 (5,1) goes
      dest 64 -> 65 (locword $3055 -> $4055), where
      Arrow stands. 904 occurs in no event and in
      dialogue only at rec143/144, so it is bought:
      goods merchants (cat 14, merchant-kind byte
      $1B) sell it in a window (template byte +14 =
      offset, +15 = count); the only offset-8 window
      is template 151 (spawn 31, anchor 145 (43,144)
      class 14, approach north B+D, dest 48), whose
      buy list is Flower alone. The anchor-44
      supplies merchant's window is offset 0/count 3
      (Food/Water/Gems only, live-observed).
    - Arrow template 104 (spawn 123, anchor 85 nibble
      4, (8,7), id 123): first greeting rec131 (bit 166
      clear) SETs bit 166 (its only setter), chains
      rec132/133 (texts 227/228/230/231, "...bring me
      a map to the Mines of Misery..."); topic 2 rec134
      is the reminder (Show-834 test, texts 230/231);
      Show map 1089 (cat 17 minor 1, papers, price
      rec 159 Map) rec137 (text 233) -> rec138 grants
      834 (text 234) -> rec139 takes 1089 (text 235
      "Go to the Mines of Misery... give this Symbol
      to Quill... She'll allow Feather to join you");
      Show 834 again rec140 is the reminder (text 236).
      834's only dialogue grant is rec138; it is in no
      event and cat 13 is not shop-buyable (merchant
      key B = 0, knight sweep).
    - Lenny template 102 (spawn 125, anchor 90 nibble
      3, (3,3), id 2150, gate ev22 init SET): greeting
      rec145 (text 241 "get me a Flip Stone... I'll
      tell you where the Mines of Misery are"); Show
      Flip Stone 900 (cat 14 minor 4, price rec 190,
      goods slot 4) rec146 (text 242) -> rec147 takes
      900 (text 243) -> rec148 grants map 1089 (text
      244) -> rec149 CLEARs bit 22 (Lenny's spawn
      gate) and SETs bit 132 (text 245 "<Lenny Flips
      Out>"). 1089 occurs in dialogue only at
      rec137/139/148 and in no event: Lenny is its
      only source. Bits 22/132 move in dialogue only
      at rec149.
    - Flip Stone 900 itself: ev23 (kind 3, w0 $9B84,
      anchor 99, cell (6,5), init SET) is the ground
      item at anchor 99 (key (16,93) class 8 =
      stand-on entry, dest 57, chunk 134); B facing
      the mode-5 entity grants 900 and clears bit 23
      (live-proven under forged arrival by
      --flip-stone). 900 is also buy-list slot 4 at
      goods merchants; the ground stone is the free
      source and the one this run uses. No dialogue
      record sets/clears bit 23.
    - Quill template 114 (spawn 118, anchor 100
      nibble 0, (7,2), id 2162) and Feather placement
      template 115 (spawn 124, nibble 0, (8,2), gate
      ev21 init SET) sit at the bottom of the Mines
      of Misery: anchor 100 (key (36,80) class 15,
      approach east B+L, dest 61, chunk 138, door
      ev19 (8,4) init SET/open) -> stair 283 (6,4)
      dest 60 chunk 137 -> stair 283 (1,8) dest 59
      chunk 136 -> stair 283 (1,1) dest 58 chunk 135.
      (The other 137/136 stairs are decoys: 137 (9,2)
      lands in 136's east pocket whose only stair
      leads back up; (9,6)/(9,8) are unreachable.)
      Quill greeting rec151/152 (texts 247/248 "show
      me the Archers' symbol"); Show 834 rec153 (text
      249 "I'm pleased to present Feather") -> rec154
      spawn-party Feather (slot 2) -> rec155 CLEARs
      ev19 (the door above seals, text 253) -> rec156
      CLEARs ev21 -> rec157 takes 834, +100 XP
      (texts 250-253). Bits 19/21 clear in dialogue
      only at rec155/156. Repeat greeting rec150 is
      Feather herself (id 124, text 246), no spawn arm.
    Anchors: 85 (11,89) dest 64 class 12 (approach
    south B+U), 90 (18,81) dest 68 class 12, 99
    (16,93) dest 57 class 8 (stand-on B), 100 (36,80)
    dest 61 class 15 (approach east B+L). Foot BFS
    (mode 0) between approaches: 100->90 29, 90->99
    13, 99->90 13, 90->85 15, 85->100 38; guild
    approach (170,109) is in the same foot component
    (320 to anchor 85) but the run re-boards the
    Dragon left at the dismount cell and flies west.
    Live proof: --feather-join (plain ROM).
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return struct.unpack_from(">H", rom, a)[0]

    def kind(v):
        return ((((v << 5) | (v >> 11)) & 0xFFFF) & 0xF)

    def name(ni):
        a = 0xCD430 + ni * 16
        return rom[a + 1:a + 16].split(b"\0")[0] \
            .decode()

    def rec(i):
        a = 0xD3102 + 12 * i
        r = rom[a:a + 12]
        return (r[1], w(a + 2), r[4], r[5],
                "%04X" % w(a + 8), "%04X" % w(a + 10))

    expect = {
        131: (10, 123, 5, 0xFC, "F000", "C105"),
        132: (10, 123, 0, 0, "F000", "1003"),
        133: (10, 123, 19, 0xFA, "F000", "F000"),
        134: (2, 123, 0, 0xFF, "F342", "0087"),
        137: (9, 123, 0, 0xFE, "F441", "008A"),
        138: (50, 123, 0, 0, "008B", "6342"),
        139: (50, 123, 0, 0, "3008", "7441"),
        140: (9, 123, 0, 0xFE, "F342", "F000"),
        141: (10, 2153, 20, 0xFA, "F000", "008E"),
        142: (50, 2153, 20, 0xFA, "F000", "F000"),
        143: (9, 2153, 0, 0xFE, "F388", "0090"),
        144: (50, 2153, 0, 0, "C014", "7388"),
        145: (10, 2150, 0, 0, "F000", "F000"),
        146: (9, 2150, 0, 0xFE, "F384", "0093"),
        147: (50, 2150, 0, 0, "0094", "7384"),
        148: (50, 2150, 0, 0, "0095", "6441"),
        149: (50, 2150, 0, 0, "D016", "C084"),
        150: (10, 124, 0, 0, "F000", "1003"),
        151: (10, 2162, 0, 0, "1000", "0098"),
        152: (50, 2162, 0, 0, "F000", "F000"),
        153: (9, 2162, 0, 0xFE, "F342", "009A"),
        154: (50, 2162, 0, 0, "009B", "3004"),
        155: (50, 2162, 0, 0, "009C", "D013"),
        156: (50, 2162, 0, 0, "009D", "D015"),
        157: (50, 2162, 0, 0, "7342", "E064"),
    }
    for i, want in expect.items():
        assert rec(i) == want, (i, rec(i), want)
    # Events 19-23 verbatim + kind/code/init.
    ev_expect = {
        19: ("886330640804", 1, 99, 0x3064, (8, 4)),
        20: ("086330550206", 1, 99, 0x3055, (2, 6)),
        21: ("800000730000", 0, 0, 115, (0, 0)),
        22: ("800000660000", 0, 0, 102, (0, 0)),
        23: ("9B8430630605", 3, 900, 0x3063, (6, 5))}
    for i, (hx, k, code, w1, xy) in ev_expect.items():
        a = 0xD601E + 6 * i
        assert rom[a:a + 6].hex().upper() == hx, i
        assert kind(w(a)) == k, i
        assert (w(a) & 0x7FF) == code, i
        assert w(a + 2) == w1, i
        assert (rom[a + 4], rom[a + 5]) == xy, i
    # Init bits: 19/21/22/23 SET, 20 CLEAR.
    for i, init in ((19, 1), (20, 0), (21, 1),
                    (22, 1), (23, 1)):
        assert (w(0xD601E + 6 * i) >> 15) == init, i
    # Exhaustive code occurrence: dialogue + events.
    for code, want_dlg, want_ev in (
            (834, [(134, 8), (138, 10), (140, 8),
                   (153, 8), (157, 8)], []),
            (900, [(146, 8), (147, 10)], [23]),
            (904, [(143, 8), (144, 10)], []),
            (1089, [(137, 8), (139, 10), (148, 10)],
             [])):
        hits = [(i, off) for i in range(1005)
                for off in (8, 10)
                if (w(0xD3102 + 12 * i + off)
                    & 0xFFF) == code]
        assert hits == want_dlg, (code, hits)
        evs = [i for i in range(161)
               if (w(0xD601E + 6 * i) & 0x7FF) == code]
        assert evs == want_ev, (code, evs)
    # Bit setters/clearers in dialogue, exhaustive.
    for target, want in (
            (19, [(155, 10, 0xD013)]),
            (20, [(144, 8, 0xC014)]),
            (21, [(156, 10, 0xD015)]),
            (22, [(149, 8, 0xD016)]),
            (23, []),
            (132, [(149, 10, 0xC084)]),
            (166, [(131, 10, 0xC105)])):
        hits = []
        for i in range(1005):
            for off in (8, 10):
                v = w(0xD3102 + 12 * i + off)
                if v >> 12 in (0xC, 0xD):
                    low = v & 0xFFF
                    bit = low - 95 if low >= 256 \
                        else low
                    if bit == target:
                        hits.append((i, off, v))
        assert hits == want, (target, hits)
    # Anchors + key classes + foot distances.
    sys.path.insert(0, str(REPO / "tools"))
    import passability as P
    anchors = {85: (11, 89, 64, 83, 12),
               90: (18, 81, 68, 83, 12),
               99: (16, 93, 57, 16, 8),
               100: (36, 80, 61, 33, 15)}
    for anc, (x, y, dest, msg, cls) in anchors.items():
        ab = 0xD1D00 + 10 * anc
        assert (w(ab), w(ab + 2), rom[ab + 4],
                rom[ab + 5]) == (x, y, dest, msg), anc
        assert P.cell(x, y)[2] == cls, anc
    from collections import deque

    def foot_dist(src, goal):
        prev = {src: 0}
        dq = deque([src])
        while dq:
            x, y = dq.popleft()
            if (x, y) == goal:
                return prev[(x, y)]
            for dx, dy in ((1, 0), (-1, 0),
                           (0, 1), (0, -1)):
                n = (x + dx, y + dy)
                if n not in prev and P.edge_ok(
                        x, y, dx, dy, mode=0):
                    prev[n] = prev[(x, y)] + 1
                    dq.append(n)
        return None

    dists = {(37, 80): {(18, 82): 29},
             (18, 82): {(16, 93): 13, (11, 90): 15},
             (11, 90): {(37, 80): 38},
             (170, 109): {(11, 90): 320}}
    for src, goals in dists.items():
        for goal, want in goals.items():
            assert foot_dist(src, goal) == want, \
                (src, goal)
    # Templates: spawn/anchor/nibble/xy.
    tmpl = {}
    for t in (102, 104, 105, 114, 115):
        a = 0xCF1AC + 24 * t
        tmpl[t] = {"spawn": [w(a + 2 * j)
                             for j in range(6)
                             if w(a + 2 * j)],
                   "anchor": w(a + 20) & 0x3FF,
                   "nibble": w(a + 20) >> 12,
                   "xy": [rom[a + 22], rom[a + 23]]}
    assert tmpl[102] == {"spawn": [125], "anchor": 90,
                         "nibble": 3, "xy": [3, 3]}
    assert tmpl[104] == {"spawn": [123, 73],
                         "anchor": 85, "nibble": 4,
                         "xy": [8, 7]}
    assert tmpl[105] == {"spawn": [119], "anchor": 85,
                         "nibble": 3, "xy": [5, 9]}
    assert tmpl[114] == {"spawn": [118],
                         "anchor": 100, "nibble": 0,
                         "xy": [7, 2]}
    assert tmpl[115] == {"spawn": [124],
                         "anchor": 100, "nibble": 0,
                         "xy": [8, 2]}
    # Spawn 3 = Feather (name 61); placement spawn
    # 124 is the same name; Quill/Arrow/Lenny names.
    assert name(w(0xCECF0 + 6 * 3)) == "Feather"
    assert name(w(0xCECF0 + 6 * 124)) == "Feather"
    assert name(w(0xCECF0 + 6 * 118)) == "Quill"
    assert name(w(0xCECF0 + 6 * 123)) == "Arrow"
    assert name(w(0xCECF0 + 6 * 125)) == "Lenny"
    # Price records / categories: 834 cat13 (B=0, not
    # buyable), 900/904 cat14 goods slots 4/8 (B=$1B),
    # 1089 cat17 papers minor 1.
    assert name(w(0xD6768 + 4 * 155)) == "Ar Sym"
    assert name(w(0xD6768 + 4 * 159)) == "Map"
    assert name(w(0xD6768 + 4 * 190)) == "FlipSt"
    assert name(w(0xD6768 + 4 * 194)) == "Flower"
    assert rom[0xD66A0 + 10 * 13 + 2] == 0
    assert rom[0xD66A0 + 10 * 14 + 2] == 0x1B
    # Flower window: only template with offset 8
    # among goods-merchant (spawn +3 byte $1B)
    # templates is 151 at anchor 145.
    goods_tmpl = []
    for t in range(462):
        a = 0xCF1AC + 24 * t
        sp = [w(a + 2 * j) for j in range(6)
              if w(a + 2 * j)]
        if any(rom[0xCECF0 + 6 * x + 3] == 0x1B
               for x in sp):
            goods_tmpl.append(
                (t, rom[a + 14], rom[a + 15],
                 w(a + 20) & 0x3FF))
    assert [g for g in goods_tmpl if g[1] == 8] == \
        [(151, 8, 1, 145)], goods_tmpl
    ab = 0xD1D00 + 10 * 145
    assert (w(ab), w(ab + 2), rom[ab + 4],
            rom[ab + 5]) == (43, 144, 48, 18)
    assert P.cell(43, 144)[2] == 14
    # Interior stairs/doors, chunks dest+77.
    from extract_text import dd5c_decompress
    special = {}
    for chunk in (134, 135, 136, 137, 138, 141, 142,
                  145):
        off, _size, _t = struct.unpack_from(
            ">IIH", rom, 0x43850 + 10 * chunk)
        data, _ = dd5c_decompress(rom, 0x44228 + off)
        words = struct.unpack(
            ">%dH" % (len(data) // 2), data)
        special[chunk] = sorted(
            (i % 11, i // 11, v & 0x1FF)
            for i, v in enumerate(words[:121])
            if (v & 0x1FF) in (263, 264, 274, 275,
                               282, 283))
    assert special[138] == [(6, 4, 283), (8, 4, 275)]
    assert special[137] == [(1, 8, 283), (6, 4, 282),
                            (9, 2, 283), (9, 6, 282),
                            (9, 8, 283)]
    assert special[136] == [(1, 1, 283), (1, 8, 282),
                            (9, 2, 282), (9, 6, 283),
                            (9, 8, 282)]
    assert special[135] == [(1, 1, 282), (7, 1, 263),
                            (9, 6, 282)]
    assert special[141] == [(2, 6, 274), (5, 1, 282)]
    assert special[142] == [(1, 2, 263), (2, 1, 263),
                            (5, 1, 283)]
    assert special[145] == [(8, 6, 274)]
    return {"chain": "Flower 904 -> gatekeeper "
            "(bit 20) -> Arrow Show map 1089 -> "
            "Ar Sym 834 -> Quill Show -> Feather "
            "slot 2; map from Lenny for FlipSt 900 "
            "(ev23 anchor 99)",
            "anchors": {str(k): list(v) for k, v
                        in anchors.items()},
            "templates": {str(k): v for k, v
                          in tmpl.items()},
            "special_tiles": {str(k): v for k, v
                              in special.items()}}


def knight_static_sweep(rom, check_md5=True):
    """Static sweep for the Knight symbol + Slash join.

    Plain verdict: the whole chain is shipped dialogue /
    event data, no forge needed. Kngt Key 769 (cat 12
    minor 1, price rec 139) is the kind-5 battle reward
    ev15 (w1 = template 91, init SET, amount 1);
    template 91 (spawn 44, level 1 rank 8, HP 35) is the
    only branch-1 template at anchor 50 (key (172,114)
    class 9 = stand-on entry, dest 38, chunk 115,
    nibble 2, at (2,3)), gated by kind-0 ev14 (init
    SET). Entry lands dest 38 / locword $3032
    (nibble 3, Scourge absent); B facing stair tile
    283 at (5,2) in chunk 115 goes dest-1 to dest 37
    / locword $2032 (chunk 114, stair 282 back),
    where template 91 spawns. No dialogue record grants 769 (31 key-6 give
    codes checked, none 769; the only 769 operand in
    all 1,005 records is rec175's holds-test) and no
    other $D601E event carries it (161 events, kinds
    0:49 1:31 2:10 3:16 4:10 5:23 6:22). Winning the
    template-91 battle grants 769 once and clears bits
    14/15 (same kind-5 reader as Algoro ev8).

    Treasury: door ev16 (kind 1, code 99, anchor 57
    nibble 3, cell (15,24), init CLEAR) and locked
    chest ev17 (kind 2, code 101, cell (19,22), init
    CLEAR) + contents ev18 (kind 4, code 833 Kn Sym,
    w1 = 17, init SET). Code 101 needs key 101+668 =
    769. The five locked chests carry codes
    100/101/104/108/110 (ev11/17/48/86/97). Guard
    template 76 (spawn 64, anchor 57 (14,25)) identity
    2124: rec175 topic 9 Show holds 769 (w8 $F301,
    text 271) SETs bit 16 (w10 $C010), painting door
    tile 275; rec176 topic 8 Bribe (b4 16, b5 $FA =
    bit 16 clear, text 272) SETs bit 16 the same way
    -- the door can be bribed, the chest cannot.
    No dialogue record sets/clears bits 14/15/17/18
    (full SET/CLEAR sweep; bit 16's only setters are
    rec175/176, bit 13's only clearer rec173).

    Join: rec171 topic 9 Show holds 833 (text 267)
    chains rec172 spawn-party Slash (slot 1), rec173
    CLEAR bit 13, rec174 takes 833 + 50 XP (texts
    268-270). Symbols 833-837 are cat 13 minors 1-5
    (price recs 154-158 Kn/Ar/Ne/En/Co Sym) --
    correcting the recruit sweep's "minors 65-69".
    Cat 12/13 merchant key B = 0, so neither 769 nor
    833 is shop-buyable (same exclusion as 859/861).
    Quest hints: rec185-187 (identity 111, topic 25,
    texts 281-283) point at Rashiid / Guild of Pieces.
    Live proof: --knight-symbol (plain ROM).
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]

    def kind(v):
        return ((((v << 5) | (v >> 11)) & 0xFFFF) & 0xF)

    def name(ni):
        a = 0xCD430 + ni * 16
        return rom[a + 1:a + 16].split(b"\0")[0] \
            .decode()

    # Events 13-18 verbatim + kind/code/init decode.
    ev_expect = {
        13: ("8000004b0000", 0, 0, 75),
        14: ("8000005b0000", 0, 0, 91),
        15: ("ab01005b0100", 5, 769, 91),
        16: ("086330390f18", 1, 99, 0x3039),
        17: ("106530391316", 2, 101, 0x3039),
        18: ("a34100110100", 4, 833, 17)}
    for i, (hx, k, code, w1) in ev_expect.items():
        a = 0xD601E + 6 * i
        assert rom[a:a + 6].hex() == hx, i
        assert kind(w(a)) == k, i
        assert (w(a) & 0x7FF) == code, i
        assert w(a + 2) == w1, i
    assert (rom[0xD601E + 6 * 16 + 4],
            rom[0xD601E + 6 * 16 + 5]) == (15, 24)
    assert (rom[0xD601E + 6 * 17 + 4],
            rom[0xD601E + 6 * 17 + 5]) == (19, 22)
    # Exhaustive: 769/833 in events + dialogue.
    from collections import Counter
    kinds = Counter(kind(w(0xD601E + 6 * i))
                    for i in range(161))
    assert kinds == {0: 49, 1: 31, 2: 10, 3: 16,
                     4: 10, 5: 23, 6: 22}, kinds
    assert [i for i in range(161)
            if (w(0xD601E + 6 * i) & 0x7FF) == 769] \
        == [15]
    assert [i for i in range(161)
            if (w(0xD601E + 6 * i) & 0x7FF) == 833] \
        == [18]
    locked = [(i, w(0xD601E + 6 * i) & 0x7FF)
              for i in range(161)
              if kind(w(0xD601E + 6 * i)) == 2
              and (w(0xD601E + 6 * i) & 0x7FF)]
    assert locked == [(11, 100), (17, 101), (48, 104),
                      (86, 108), (97, 110)], locked
    for code, want in ((769, [(175, 8)]),
                       (833, [(171, 8), (174, 8)])):
        hits = [(i, off) for i in range(1005)
                for off in (8, 10)
                if (w(0xD3102 + 12 * i + off)
                    & 0xFFF) == code]
        assert hits == want, (code, hits)
    gives = sorted({w(0xD3102 + 12 * i + off) & 0xFFF
                    for i in range(1005)
                    for off in (8, 10)
                    if w(0xD3102 + 12 * i + off) >> 12
                    == 6})
    assert 769 not in gives and 833 not in gives
    assert len(gives) == 31, gives
    # Bit setters/clearers in dialogue (SET key $C,
    # CLEAR key $D; operand >= 256 maps to bit -95).
    for target, want in ((13, [(173, 10, 0xD00D)]),
                         (14, []), (15, []),
                         (16, [(175, 10, 0xC010),
                               (176, 10, 0xC010)]),
                         (17, []), (18, [])):
        hits = []
        for i in range(1005):
            for off in (8, 10):
                v = w(0xD3102 + 12 * i + off)
                if v >> 12 in (0xC, 0xD):
                    low = v & 0xFFF
                    bit = low - 95 if low >= 256 \
                        else low
                    if bit == target:
                        hits.append((i, off, v))
        assert hits == want, (target, hits)
    # Guard + join + hint records verbatim fields.
    def rec(i):
        a = 0xD3102 + 12 * i
        r = rom[a:a + 12]
        return (r[1], w(a + 2), r[4], r[5],
                "%04X" % w(a + 8), "%04X" % w(a + 10))
    expect = {
        171: (9, 115, 0, 0xFE, "F341", "00AC"),
        172: (50, 115, 0, 0, "00AD", "3003"),
        173: (50, 115, 0, 0, "00AE", "D00D"),
        174: (50, 115, 0, 0, "7341", "E032"),
        175: (9, 2124, 0, 0xFE, "F301", "C010"),
        176: (8, 2124, 16, 0xFA, "3008", "C010"),
        185: (25, 111, 9, 3, "00BA", "F000"),
        186: (50, 111, 9, 3, "00BB", "F000"),
        187: (50, 111, 9, 3, "F000", "F000")}
    for i, want in expect.items():
        assert rec(i) == want, (i, rec(i), want)
    # Anchors 50/57 + templates 74-78/91.
    assert (w(0xD1D00 + 500), w(0xD1D00 + 502),
            rom[0xD1D00 + 504], rom[0xD1D00 + 505]) \
        == (172, 114, 38, 16)
    assert (w(0xD1D00 + 570), w(0xD1D00 + 572),
            rom[0xD1D00 + 574], rom[0xD1D00 + 575]) \
        == (170, 108, 157, 24)
    tmpl = {}
    for t in (74, 75, 76, 91):
        a = 0xCF1AC + 24 * t
        tmpl[t] = {"spawn": [w(a + 2 * j)
                             for j in range(6)
                             if w(a + 2 * j)],
                   "anchor": w(a + 20) & 0x3FF,
                   "nibble": w(a + 20) >> 12,
                   "xy": [rom[a + 22], rom[a + 23]]}
    assert tmpl[91] == {"spawn": [44], "anchor": 50,
                        "nibble": 2, "xy": [2, 3]}
    assert tmpl[76] == {"spawn": [64], "anchor": 57,
                        "nibble": 3, "xy": [14, 25]}
    assert [t for t in range(462)
            if (w(0xCF1AC + 24 * t + 20) & 0x3FF)
            == 50] == [91]
    # Spawn 44: level 1 rank 8 (HP 35); names/prices.
    a = 0xCECF0 + 6 * 44
    assert rom[a:a + 6].hex() == "000054250801"
    assert name(w(0xD6768 + 4 * 139)) == "Kngt Key"
    assert name(w(0xD6768 + 4 * 154)) == "Kn Sym"
    assert [name(w(0xD6768 + 4 * r))
            for r in range(154, 159)] == \
        ["Kn Sym", "Ar Sym", "Ne Sym", "En Sym",
         "Co Sym"]
    # Cat 12/13 merchant key B = 0: not shop-buyable.
    assert rom[0xD66A0 + 10 * 12 + 2] == 0
    assert rom[0xD66A0 + 10 * 13 + 2] == 0
    # Anchor 50 key class 9 (stand-on), foot distance
    # from the guild approach (170,109).
    sys.path.insert(0, str(REPO / "tools"))
    import passability as P
    assert P.cell(172, 114)[2] == 9
    assert P.cell(170, 108)[2] == 16
    from collections import deque
    prev = {(170, 109): 0}
    dq = deque([(170, 109)])
    while dq:
        x, y = dq.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1),
                       (0, -1)):
            n = (x + dx, y + dy)
            if n not in prev and P.edge_ok(
                    x, y, dx, dy, mode=0):
                prev[n] = prev[(x, y)] + 1
                dq.append(n)
    assert prev[(171, 114)] == 6, prev.get((171, 114))
    assert prev[(172, 114)] == 7
    # Stair tiles: chunk 115 (dest 38) 283 at (5,2),
    # chunk 114 (dest 37) 282 at (5,2); no other
    # stair/chest/door tiles in either chunk.
    from extract_text import dd5c_decompress
    for chunk, tile in ((114, 282), (115, 283)):
        off, size, _t = struct.unpack_from(
            ">IIH", rom, 0x43850 + 10 * chunk)
        data, _ = dd5c_decompress(rom, 0x44228 + off)
        words = struct.unpack(">121H", data)
        assert [(i % 11, i // 11, t & 0x1FF)
                for i, t in enumerate(words)
                if (t & 0x1FF) in (263, 264, 274, 275,
                                   282, 283)] == \
            [(5, 2, tile)], chunk
    return {"key": {"code": 769, "name": "Kngt Key",
                    "event": 15, "template": 91,
                    "anchor": 50},
            "symbol": {"code": 833, "name": "Kn Sym",
                       "chest_ev": 17,
                       "contents_ev": 18,
                       "anchor": 57, "cell": [19, 22]},
            "door_ev": 16, "door_cell": [15, 24],
            "guard_records": [175, 176],
            "join_records": [171, 172, 173, 174],
            "locked_chests": locked,
            "event_kinds": {str(k): v
                            for k, v in kinds.items()},
            "templates": {str(k): v
                          for k, v in tmpl.items()},
            "foot_guild_to_anchor50_key": 7}


def spell_static_sweep(rom, check_md5=True):
    """Static sweep for spell buying (#274 remainder).

    Plain verdict: spells are bought from discipline
    merchants through the ordinary shop Buy path, and
    the discipline gate is party membership. Category
    table $D66A0 (20x10): categories 1-6 are the spell
    blocks (price bases 1/21/41/61/81/101, count 20,
    cap 1), merchant-kind byte B = 8..13 in order.
    shop_merchant_setup ($02A454) matches the talked-to
    char's +0x17 against B (last match wins, requires
    +0x25 count > 0) and copies +0x24/+0x25 to the
    shop offset/count ($FF02AA/$FF02AC) -- template
    w14 high/low bytes. Buy ($01FCA4): slot = stock
    byte + offset; price via shop_price_calc; already-
    have check item_category_of >= cap 1; then the
    discipline gate at $01FD86: category <= 6 requires
    party array[cat-1] nonzero, else message $1E and
    no sale. Transaction: deduct price (code $400),
    inv_apply_resource(leader, cat*64+slot, 1, 1);
    for cat < 10 that routine ($02BCFE) routes to the
    party member whose order low nibble == cat and
    sets bit slot in that char's +0x2E bitmap via
    sys_bitmap_write -- the known-spell bitmap (the
    same +0x2E field category 10 rings use, minor
    0..10 there). Correction (2026-12-28,
    --spell-assign): SPELLS/PICK selection out of
    combat writes nothing; +0x25 is written only
    in combat, by spell_menu_cast and/or the C=8
    spell_assign_by_rank dispatch (see
    spell_assign_static_sweep).

    Guild-town merchants used live: template 79
    anchor 51 (Knight, spawn 111 b3=9, window
    offset1/count2 = Cleave/Knives, price recs
    22/23 raw 36), template 82 anchor 54 (Archer,
    spawn 117 b3=10, offset3/count2), template 81
    anchor 53 (Sorc, spawn 98 b3=8, offset3/count2 =
    Inform/Jolt, price recs 4/5 raw 56). Anchor keys
    (168,117)/(163,113)/(162,114), dests 45/46/47,
    key classes 15/12/15 (approach east/south/east).
    Live proof: --spell-buy (plain ROM, after Slash
    joins; Archer buy refused with no Feather).
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]

    # Category table: cats 1-6 spell blocks.
    cats = {}
    for c in range(1, 7):
        a = 0xD66A0 + 10 * c
        cats[c] = {"B": rom[a + 2], "count": rom[a + 3],
                   "cap": w(a + 4), "base": w(a + 8)}
        assert cats[c] == {"B": 7 + c, "count": 20,
                           "cap": 1,
                           "base": 20 * c - 19}, (c, cats[c])
    # Buy discipline gate + transaction bytes.
    assert rom[0x1FD86:0x1FDC4].hex() == (
        "0c79000600ff02a86234303900ff02a8534072003200"
        "e38141f900ff0e824a701800661a3f3c001e3f3c0048"
        "4eb900035612584f3d7c0014ffee6000008a")
    # inv_apply_resource cat<10 bitmap arm.
    assert rom[0x2BCFE:0x2BD70].hex() == (
        "0c6e000afffe6c6a302e0008c1fc003441f900ff02cc"
        "32300800c27c000fb26efffe672a3f2e000e3f2e000c"
        "3f2e000a302e0008c1fc003441f900ff02db72001230"
        "08003f014ebafe8c504f60a03f2e000e3f2efffc302e"
        "0008c1fc003441f900ff02e2d0882f004ebaf924504f"
        "60000b80")
    # Merchants: template window/anchor/xy, spawn b3.
    merch = {}
    for t, want in ((79, (111, 1, 2, 51, 3, 6, 5)),
                    (82, (117, 3, 2, 54, 3, 5, 8)),
                    (81, (98, 3, 2, 53, 3, 4, 6))):
        a = 0xCF1AC + 24 * t
        got = (w(a), rom[a + 14], rom[a + 15],
               w(a + 20) & 0x3FF, w(a + 20) >> 12,
               rom[a + 22], rom[a + 23])
        assert got == want, (t, got, want)
        merch[t] = {"spawn": got[0], "offset": got[1],
                    "count": got[2], "anchor": got[3],
                    "nibble": got[4], "xy": [got[5],
                                             got[6]],
                    "spawn_b3": rom[0xCECF0
                                    + 6 * got[0] + 3]}
    assert [merch[t]["spawn_b3"] for t in (81, 79, 82)] \
        == [8, 9, 10]
    # Anchors 51/54/53 keys and dests.
    anchors = {}
    for i, want in ((51, (168, 117, 45)),
                    (54, (163, 113, 46)),
                    (53, (162, 114, 47))):
        a = 0xD1D00 + 10 * i
        got = (w(a), w(a + 2), rom[a + 4])
        assert got == want, (i, got, want)
        anchors[i] = {"key": [got[0], got[1]],
                      "dest": got[2]}
    # Price records: Knight 22/23, Sorc 4/5.
    prices = {r: w(0xD6768 + 4 * r + 2)
              for r in (4, 5, 22, 23)}
    assert prices == {4: 56, 5: 56, 22: 36, 23: 36}, \
        prices
    return {"categories": {str(k): v
                           for k, v in cats.items()},
            "merchants": {str(k): v
                          for k, v in merch.items()},
            "anchors": {str(k): v
                        for k, v in anchors.items()},
            "price_raw": {str(k): v
                          for k, v in prices.items()}}


def spell_assign_static_sweep(rom, check_md5=True):
    """Static sweep for SPELLS-menu assignment (#274).

    Plain verdict (static half; live half is
    --spell-assign): assignment is a combat-menu
    action, not a world-menu one. MAIN Spells
    ($CCDD2, trailer 00 18 00 01) opens menu 24
    SPELLS ($CD3B6, header A=$43): "Choose party
    member below" ($01EDDE), cursor clamped to
    world_party_count($43)-1 ($01F1E6, party array
    $FF0E82 via $02979A-$02988D), so absent members
    are not offered at all. Selecting member cursor
    c resolves world_party_nth_index(c+1, $43) to a
    party-array index i and writes menu item i's
    C byte (i+1, the discipline, since party slots
    are discipline-ordered) to $FFBB6F ($01F9D0
    grp-8 arm $01FAB0), then opens menu 25 PICK
    ($CD416, header A=$49, sole static item No
    trailer 00 00 08 01). The PICK listing
    ($01EA4E) is known spells only:
    shop_count_category_items ($02CC14) counts and
    shop_find_nth_category_item ($02CC62) resolves
    cursor+1 to a slot in category $FFBB6F via
    item_category_of, so list index != slot when
    earlier slots are unknown (Sorc Inform is list
    index 2, slot 3). Cursor movement in PICK
    ($01F062) clamps $FFBB72 to count-1 and sets
    nothing else.
    Selection (verb_exec $01F296, header-A $49 arm
    $01F2B8): menu 25 with combat flag $FF010E
    bit 0 set calls spell_menu_cast ($03C2F4,
    actor $FF0EAA, slot = find_nth(cursor+1));
    only a nonzero return (or a non-PICK menu)
    reaches the generic arm ($01F384), which sets
    $FFBB6C = item C = 8 ($01F3BC), $FFBB70 =
    find_nth slot ($01F410) and next menu 0.
    Menu 25 out of combat (or cast return 0)
    branches $01F36C -> $01F454 and never sets
    $FFBB6C/$FFBB70, so the C=8 dispatch
    ($02068E -> $02027E, spell_assign_by_rank
    ($FFBB6F, $FFBB70)) is unreachable from a
    world PICK selection. Entering menu 24 in
    combat redirects to PICK with $FFBB6F = the
    actor's discipline ($01F5A4), so the discipline
    list cannot be chosen freely in combat either.
    spell_menu_cast: rank (= discipline) table
    record w0 bit 15 set -> actor +0x25 = slot
    ($03C33C) then spell_pick_target ($03BE8E);
    bit 15 clear -> spell_can_cast ($03C248:
    slot 0 always, else cost <= Power and record
    w1 low nibble <= order level nibble) and no
    +0x25 write there. spell_assign_by_rank
    ($037A9A): scans leader +0x14..+0x1E (six
    member words), last member with order low
    nibble == disc and +0x2C bit 13 clear wins;
    no match = no write; else member +0x25 =
    $FFBB70 ($037B3E), and in combat also order
    bit 8 set, $FFC382 = member, combat flags
    bit 10 set. It never checks the known-spell
    bitmap: the menu listing is the only gate.
    """
    import hashlib, struct
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return struct.unpack(">H", rom[a:a + 2])[0]

    # Menu records verbatim.
    assert rom[0xCCDD2:0xCCDE0].hex() == \
        "5370656c6c730000000000180001"
    assert rom[0xCD3B6:0xCD416].hex() == (
        "5350454c4c53000000004306"
        "536f726300000000000000190108"
        "4b6e696768740000000000190208"
        "4172636865720000000000190308"
        "4e6563726f000000000000190408"
        "456e63686e740000000000190508"
        "436f6e6a75720000000000190608")
    assert rom[0xCD416:0xCD430].hex() == (
        "5049434b0000000000004901"
        "4e6f000000000000000000000801")
    # SPELLS party-member choice: listing text,
    # cursor clamp, verb arm, party helpers.
    assert rom[0x1edde:0x1ee8c].hex() == (
        "3f3cc0002f3900ffbb823f3c00023f3c00033f3c"
        "0040487810004eb90001113c4fef00103f3ca000"
        "487a00cc3f3c00053f3c00043f3c004048781000"
        "4eb90001113c4fef00103f3ca000487a00b13f3c"
        "00063f3c00043f3c0040487810004eb90001113c"
        "4fef00103f3ca000487a00953f3c00073f3c0004"
        "3f3c0040487810004eb90001113c4fef00103f3c"
        "a000487a007a3f3c00083f3c00043f3c00404878"
        "10004eb90001113c4fef00106028")
    assert rom[0x1F1E6:0x1F292].hex() == (
        "302e0008b07900ff011866344a3900ffbb726616"
        "3f3c00434eb9000297f0544f534013c000ffbb72"
        "6006533900ffbb7213fc00ff00ffb08a33fcffff"
        "00ff009c302e0008b07900ff011a6636523900ff"
        "bb727000103900ffbb723f003f3c00434eb90002"
        "97f0544f321f48414241484182c0484113c100ff"
        "bb7233fcffff00ff009c602890bc000000426700"
        "fd3a53806700ff6e5d806700fde457806700fdde"
        "55806700fca45b806700fc9e")
    assert rom[0x1F9D0:0x1FB2A].hex() == (
        "207900ffbb82d1fc0000000c2d48fffc70001039"
        "00ffbb8041f900ffbb7411b900ffa7f808007000"
        "103900ffbb8041f900ffbb7a11b900ffbb720800"
        "7000103900ffbb72720e4eb90000de8e2040d1ee"
        "fffc70001028000d600000c47000103900ffbb72"
        "720e4eb90000de8e2040d1eefffc13e8000c00ff"
        "bb6c600000b47000103900ffbb7252403f003f3c"
        "00434eb900029834584f13c000ffbb6d60000092"
        "7000103900ffbb72720e4eb90000de8e2040d1ee"
        "fffc13e8000c00ffbb6d60707000103900ffbb72"
        "52403f003f3c00434eb900029834584f13c000ff"
        "bb6e60507000103900ffbb7252403f003f3c0043"
        "4eb900029834584fc1fc000e2040d1eefffc13e8"
        "000c00ffbb6f60240002ff2eff50ff72ff920002"
        "00020002ffb2b0bc00000009640ae380303b00e2"
        "4efb00007000103900ffbb72720e4eb90000de8e"
        "2040d1eefffc13e8000b00ffa7f8423900ffbb72"
        "523900ffbb80")
    assert rom[0x2979A:0x2988E].hex() == (
        "4e56fffe302e000848c0601c302e000a48c0e380"
        "41f900ff0e822200303018004e5e4e7570ff60f8"
        "90bc0000004367dc60f260ec4e560000302e0008"
        "48c0600a70064e5e4e75700060f890bc00000043"
        "67ee60f260ec4e56fffa426efffa3f2e000861d0"
        "544f3d40fffc426efffe60183f2efffe3f2e0008"
        "6186584f4a406704526efffa526efffe302efff"
        "eb06efffc6dde302efffa4e5e4e754e56fffc4a6e"
        "000a660670004e5e4e75426efffe426efffc602a"
        "3f2efffe3f2e00084ebaff42584f4a406714526e"
        "fffc302efffcb06e000a6606302efffe60cc526e"
        "fffe3f2e00084ebaff50544f322efffeb2406dc4"
        "70ff60b2")
    # verb_exec PICK branch + generic bb6c/bb70 arm.
    assert rom[0x1F31C:0x1F384].hex() == (
        "0c39001900ffa7f8664641f900ff010e3010c07c"
        "000167387000103900ffbb7252403f0070001039"
        "00ffbb6f3f003f3900ff02b24eb90002cc625c4f"
        "3f003f3900ff0eaa4eb90003c2f4584f4a406618"
        "0c39001900ffa7f8670000de0c39001500ffa7f8"
        "670000d2")
    assert rom[0x1F3B0:0x1F454].hex() == (
        "206efffc70001028000d6048206efffc13e8000c"
        "00ffbb6c6046206efffc13e8000c00ffbb6d6038"
        "7000103900ffbb7252403f007000103900ffbb6f"
        "3f003f3900ff02b24eb90002cc625c4f13c000ff"
        "bb6f600c538067b4558067be5b8067c870001039"
        "00ffbb7252403f007000103900ffbb6f3f003f39"
        "00ff02b24eb90002cc625c4f13c000ffbb70206e"
        "fffc13e8000b00ffa7f8423900ffbb72523900ff"
        "bb806006")
    # Discipline arm + combat redirect to PICK.
    assert rom[0x1F552:0x1F57A].hex() == (
        "7000103900ffbb72720e4eb90000de8e2040d1ee"
        "fffc13e8000c00ffbb6f6008538067bc5f8067d8")
    assert rom[0x1F5A4:0x1F600].hex() == (
        "0c39001800ffa7f8665241f900ff010e3010c07c"
        "00016744303900ff0eaac1fc003441f900ff02db"
        "720012300800b27900ff02b2662613fc001900ff"
        "a7f8303900ff0eaac1fc003441f900ff02cc3230"
        "0800c27c000f13c100ffbb6f")
    # PICK listing head + cursor clamp.
    assert rom[0x1EA4E:0x1EA66].hex() == (
        "7000103900ffbb6f3f003f3900ff02b2"
        "4eb90002cc14584f")
    assert rom[0x1F062:0x1F0FE].hex() == (
        "302e0008b07900ff011866264a3900ffbb726608"
        "423900ffbb726006533900ffbb7213fc00ff00ff"
        "b08a33fcffff00ff009c302e0008b07900ff011a"
        "665e523900ffbb727000103900ffbb723f007000"
        "103900ffbb6f3f003f3900ff02b24eb90002cc14"
        "584f321fb24065207000103900ffbb6f3f003f39"
        "00ff02b24eb90002cc14584f534013c000ffbb72"
        "33fcffff00ff009c13fc00ff00ffb08a")
    # Count / find-nth known-category helpers.
    assert rom[0x2CC14:0x2CC62].hex() == (
        "4e56fffa426efffa3f2e000a61c8544f3d40fffc"
        "426efffe6022302e000aed40d06efffe3f003f2e"
        "00084ebafcb2584f4a406704526efffa526efffe"
        "302efffeb06efffc6dd4302efffa4e5e4e75")
    assert rom[0x2CC62:0x2CCC4].hex() == (
        "4e56fffc4a6e000c660670004e5e4e75426efffe"
        "426efffc6032302e000aed40d06efffe3f003f2e"
        "00084ebafc64584f4a406714526efffc302efffc"
        "b06e000c6606302efffe60c4526efffe3f2e000a"
        "4ebaff36544f322efffeb2406dbc70ff60aa")
    # C=8 dispatch + caller + assign function.
    assert rom[0x2068E:0x20694].hex() == "51806700fbec"
    assert rom[0x2027E:0x2029A].hex() == (
        "7000103900ffbb703f007000103900ffbb6f"
        "3f004eb900037a9a584f")
    assert rom[0x37A9A:0x37B82].hex() == (
        "4e56fff848e70018303900ff02b2c1fc003441f9"
        "00ff02b42640d7c8426efffa426efffe302efffe"
        "48c0e3802040d1cb3d680014fff84a6efff8673c"
        "302efff8c1fc003441f900ff02cc32300800c27c"
        "000fb26e00086620302efff8c1fc003441f900ff"
        "02e032300800e759c27c000166063d6efff8fffa"
        "526efffe0c6e0006fffe6da04a6efffa66084cdf"
        "18004e5e4e75302efffac1fc003441f900ff02b4"
        "2840d9c8196e000b002541f900ff010e3010c07c"
        "00016726204cd1fc000000180250feff00500100"
        "33eefffa00ffc38241f900ff010e0250fbff0050"
        "040033fcffff00ff009a60a2")
    # spell_menu_cast + spell_can_cast.
    assert rom[0x3C2F4:0x3C362].hex() == (
        "4e5600002f0b302e0008c1fc003441f900ff02b4"
        "2640d7c8302b0018c07c000f534072003200e581"
        "41f900ffa7cc20301800322e000ac3fc00062041"
        "32300800e359c27c00016716176e000b00253f2e"
        "00084ebafb46544f265f4e5e4e753f2e000a3f2e"
        "00084ebafeec584f60ea")
    assert rom[0x3C248:0x3C2C0].hex() == (
        "4e56000048e70018302e0008c1fc003441f900ff"
        "02b42640d7c8302b0018c07c000f534072003200"
        "e58141f900ffa7cc302e000ac1fc000628701800"
        "d9c04a6e000a660a70014cdf18004e5e4e752f0c"
        "6126584fb06b001e6e1a302c0002c07c000f322b"
        "0018e849c27c000fb0416204700160d2700060ce")
    # Rank (= discipline) tables: w0 bit 15 for the
    # spells the live run knows. Sorc slots 0/1/3/4
    # (Stun/Clue/Inform/Jolt), Knight slots 0/1/2
    # (Stab/Cleave/Knives).
    tables = [0xD6B6C, 0xD6BEA, 0xD6C68, 0xD6CE6,
              0xD6D64, 0xD6DE2]
    recs = {}
    for disc, slots in ((1, (0, 1, 3, 4)),
                        (2, (0, 1, 2))):
        for slot in slots:
            a = tables[disc - 1] + 6 * slot
            recs[f"disc{disc}_slot{slot}"] = {
                "w0": "%04X" % w(a),
                "w1": "%04X" % w(a + 2),
                "w4": w(a + 4),
                "w0_bit15": w(a) >> 15}
    assert [recs[f"disc1_slot{s}"]["w0_bit15"]
            for s in (0, 1, 3, 4)] == [0, 1, 1, 0]
    assert [recs[f"disc2_slot{s}"]["w0_bit15"]
            for s in (0, 1, 2)] == [0, 0, 0]
    return {"rank_tables": ["%06X" % t
                            for t in tables],
            "known_records": recs}


def dragon_arrival_static_sweep(rom, check_md5=True):
    """Static sweep for live Dragon arrival (--dragon249).

    Dragon BFS from the case-0 dispersal cell (164,122)
    to each remainder anchor's entry approach, the
    38/38-per-step supplies cost, and the gem-
    arbitrage price chain that funds DragSt plus
    supplies. Bribe (dialogue entry 20, +10 word
    $1032 = type 1 delta +50, 10 gold) is used on
    the Mind shopkeeper, NOT template 31: $2EA92
    computes (att-50)*v with muls.w then ext.l
    ($02EB64-$02EB6C), truncating the product to
    int16 before divs #140, so DragSt (raw 101,
    v=1000 after m20=32 doubling) costs 986 at
    attitude 52 but 1110 at attitude 100
    (50*1000=50000 -> int16 -15536 -> -110).
    Gems (slot 2, raw 56): buy 64 at m20=2 /
    attitude 100 (halving slot 2), sell 395 to
    template 31 at attitude 52 (price 790 with
    doubling slot 2, sell = price/2). Mind
    food/water sellers (templates 15/16/17,
    m20=2, window (0,3) at anchors 34/35/44)
    charge 8/6 per +100 unit at attitude 100.
    """
    import hashlib, math
    assert len(rom) == 1048576
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    def price(raw, m20, att, slot):
        v = (raw - 16) * 5 if 20 < raw <= 100 else \
            (raw - 96) * 100 if raw > 100 else raw
        if m20 == 32:
            v *= 2
        # muls.w + ext.l ($02EB68): product is
        # truncated to int16 before the divs.
        prod = ((att - 50) * v + 32768) % 65536 - 32768
        v -= math.trunc(prod / 140)
        v = max(2, min(9000, v))
        tbl = w(0x1B298 + 2 * m20)
        if tbl >> 8 == slot:
            v = max(2, min(9000, v // 2))
        if tbl & 0xFF == slot:
            v = max(2, min(9000, v * 2))
        return v

    # Bribe entry 20: topic 8, +10 word type 1 +50.
    base = 0xD3102 + 12 * 20
    assert w(base) == 8 and w(base + 10) == 0x1032
    # Template 31: m20 32, stone window (22,3).
    t31 = 0xCF1AC + 24 * 31
    assert w(t31 + 12) == 32 and w(t31 + 14) == 0x1603
    assert price(101, 32, 52, 22) == 986
    assert price(101, 32, 100, 22) == 1110
    # Gems slot 2 raw 56 (record 188): buy/sell chain.
    assert w(0xD6768 + 188 * 4 + 2) == 56
    assert price(56, 2, 100, 2) == 64
    assert price(56, 32, 52, 2) == 790
    # Mind supplies sellers + prices at attitude 100.
    sellers = {}
    for i in (15, 16, 17):
        b = 0xCF1AC + 24 * i
        assert w(b + 12) == 2 and w(b + 14) == 0x0003
        sellers[i] = w(b + 20) & 0x3FF
    assert sellers == {15: 34, 16: 35, 17: 44}, sellers
    assert price(12, 2, 100, 0) == 8   # food +100
    assert price(8, 2, 100, 1) == 6    # water +100
    # Dragon cost base (38,38) bytes at $01C8C6 area:
    # mode-4 base is pinned in docs/logic.md 3.7; the
    # live flight trace measures the deduction.
    targets = {}
    for a, app in ((249, (152, 20)), (308, (244, 180)),
                   (391, (331, 92)), (392, (13, 184)),
                   (401, (8, 192)), (405, (329, 184))):
        ab = 0xD1D00 + 10 * a
        dist = _vessel_dragon_dist(
            str(REPO / "rop-original.gen"), app)
        steps = dist[(164, 122)]
        targets[a] = {
            "key": [w(ab), w(ab + 2)],
            "dest": rom[ab + 4], "msg": rom[ab + 5],
            "approach": list(app),
            "steps_from_dispersal": steps,
            "supplies_each": steps * 38}
    assert targets[249]["steps_from_dispersal"] == 114
    assert targets[308]["steps_from_dispersal"] == 138
    assert targets[391]["steps_from_dispersal"] == 197
    assert targets[392]["steps_from_dispersal"] == 213
    assert targets[401]["steps_from_dispersal"] == 226
    assert targets[249]["dest"] == 69
    assert targets[308]["dest"] == 104
    assert targets[391]["dest"] == 122
    assert targets[392]["dest"] == 170
    assert targets[401]["dest"] == 174
    # Dismount cells for the stride-2 flight controller
    # (board (164,123); see _dragon_dismount_cell):
    # parity-matched, terrain 5/9/18, short foot walk
    # to the approach, both flight legs even-length.
    for a, app in ((249, (152, 20)), (308, (244, 180)),
                   (391, (331, 92)), (392, (13, 184)),
                   (401, (8, 192)), (405, (329, 184))):
        dm, foot = _dragon_dismount_cell(app, (164, 123))
        targets[a]["dismount"] = list(dm)
        targets[a]["dismount_foot_steps"] = foot
        targets[a]["flight_cells"] = \
            abs(dm[0] - 164) + abs(dm[1] - 123)
    assert targets[249]["dismount"] == [152, 21]
    assert targets[308]["dismount"] == [244, 179]
    assert targets[391]["dismount"] == [330, 91]
    assert targets[392]["dismount"] == [12, 185]
    assert targets[401]["dismount"] == [8, 193]
    # 405 is a stand-on entry: approach = key itself.
    assert targets[405]["dismount"] == [328, 185]
    assert targets[405]["dismount_foot_steps"] == 2
    assert targets[405]["flight_cells"] == 226
    assert targets[405]["dest"] == 131
    return {"bribe_entry": 20, "bribe_delta": 50,
            "bribe_cost": 10,
            "dragst_price_att52": 986,
            "dragst_price_att100": 1110,
            "gem_buy_mind_att100": 64,
            "gem_sell_template31_att52": 395,
            "mind_supplies_sellers": sellers,
            "food_price_att100": 8,
            "water_price_att100": 6,
            "dragon_cost_per_step": [38, 38],
            "targets": {str(k): v
                        for k, v in targets.items()}}


def woman28_static_sweep(rom, check_md5=True):
    """Exhaustive static sweep for spawn-table record 28.

    Decodes the spawn table ($CECF0, 202x6), placement
    templates ($CF1AC, 462x24), anchors ($D1D00, 455x10,
    branch-2 byte at $D1CFC+10*A), name table ($CD430,
    396x16) and location events ($D601E, 161x6) from ROM
    bytes and asserts the --woman28 pins. Negative claims
    are scoped to exactly these tables plus the two
    world_tick pools (template key low10 2 and 4).
    """
    import hashlib
    assert len(rom) == 1048576, len(rom)
    if check_md5:
        assert hashlib.md5(rom).hexdigest() == \
            "30c18fdbe2183f64702ae9f1a45d63f9"

    def w(a):
        return (rom[a] << 8) | rom[a + 1]

    names = [rom[0xCD430 + 16 * i + 1:0xCD430 + 16 * i + 16]
             .split(b"\0")[0].decode("ascii", "replace")
             for i in range(396)]
    spawns = [(w(0xCECF0 + 6 * i), rom[0xCECF0 + 6 * i + 2],
               rom[0xCECF0 + 6 * i + 3], rom[0xCECF0 + 6 * i + 4],
               rom[0xCECF0 + 6 * i + 5]) for i in range(202)]
    tmpls = []
    for i in range(462):
        a = 0xCF1AC + 24 * i
        words = [w(a + 2 * j) for j in range(12)]
        tmpls.append(dict(idx=i, spawns=words[:6], w12=words[6],
                          w14=words[7], home=words[8],
                          b18=rom[a + 18], b19=rom[a + 19],
                          key=words[10], anchor=words[10] & 0x3FF,
                          nibble=words[10] >> 12,
                          direction=(words[10] >> 10) & 3,
                          x=rom[a + 22], y=rom[a + 23]))
    anchors = [dict(idx=i, keyx=w(0xD1D00 + 10 * i),
                    keyy=w(0xD1D00 + 10 * i + 2),
                    dest=rom[0xD1D00 + 10 * i + 4],
                    msg=rom[0xD1D00 + 10 * i + 5],
                    b2=rom[0xD1CFC + 10 * i]) for i in range(455)]
    events = []
    for i in range(161):
        w0 = w(0xD601E + 6 * i)
        kind = ((((w0 << 5) | (w0 >> 11)) & 0xFFFF) & 0xF)
        events.append(dict(idx=i, kind=kind, code=w0 & 0x7FF,
                           plus2=w(0xD601E + 6 * i + 2)))

    assert spawns[28] == (2, 0x4C, 28, 9, 2), spawns[28]
    assert names[2] == "Woman" and names[101] == "NEXUS"
    # Nexus is spawn 76 / template 194 at anchor 195, a
    # different record from spawn 28 entirely.
    assert [i for i, s in enumerate(spawns)
            if names[s[0]] == "NEXUS"] == [76]
    assert spawns[76] == (101, 0x28, 40, 8, 7)
    assert [t["idx"] for t in tmpls if 76 in t["spawns"]] == [194]
    assert (tmpls[194]["anchor"], tmpls[194]["nibble"],
            tmpls[194]["x"], tmpls[194]["y"]) == (195, 3, 5, 9)
    refs = [t for t in tmpls if 28 in t["spawns"]]
    assert [t["idx"] for t in refs] == [443], refs
    t443 = refs[0]
    assert t443["spawns"] == [28, 0, 0, 0, 0, 0]
    assert (t443["key"], t443["anchor"], t443["nibble"],
            t443["x"], t443["y"], t443["w12"], t443["w14"],
            t443["home"], t443["b18"], t443["b19"]) == \
        (0x300B, 11, 3, 5, 9, 36, 0x0201, 60, 60, 2), t443
    # Branch 1 reaches only placeholder anchor 11; branch 2
    # (b2 byte == 11) reaches exactly nine real anchors.
    assert (anchors[11]["keyx"], anchors[11]["keyy"]) == (999, 999)
    b2 = [a for a in anchors if a["b2"] == 11]
    assert [a["idx"] for a in b2] == \
        [76, 80, 186, 210, 224, 240, 291, 305, 387], b2
    assert all(a["dest"] == 53 and a["msg"] == 27
               and a["keyx"] != 999 for a in b2)
    # Gates: no kind-0 event gates template 443 (so the
    # seen-ring is the only suppressor) and w14 hi byte
    # $02 is time-always in sys_struct24_read.
    assert not [e for e in events
                if e["kind"] == 0 and e["plus2"] == 443]
    # No other spawn path in the swept tables: world_tick
    # pools low10 2/4 hold templates 30-35 / 36-73, none
    # referencing spawn 28; kind-3 location events spawn
    # mode-5 item codes, and none is at a branch-2 anchor
    # above with nibble 3.
    pools = {p: [t["idx"] for t in tmpls if t["anchor"] == p]
             for p in (2, 4)}
    assert pools[2] == list(range(30, 36)), pools
    assert pools[4] == list(range(36, 74)), pools
    assert not [t for t in tmpls if t["anchor"] in (2, 4)
                and 28 in t["spawns"]]
    kind3 = [e for e in events if e["kind"] == 3]
    assert len(kind3) == 16
    # Crafts family (spawn byte+3 == 28): spawns 27-30.
    crafts = {s: [t["idx"] for t in tmpls if s in t["spawns"]]
              for s in range(202) if spawns[s][2] == 28}
    assert crafts == {27: [29, 440, 445], 28: [443],
                      29: [441, 442], 30: [444]}, crafts
    # Control anchor 292: dest 53 / msg 27, branch-2 byte
    # 15, so template 440 (spawn 27) and not 443.
    assert (anchors[292]["dest"], anchors[292]["msg"],
            anchors[292]["b2"]) == (53, 27, 15)
    return {
        "spawn28": {"name_idx": 2, "name": "Woman",
                    "portrait": 0x4C, "category_b3": 28,
                    "raw": "00 02 4c 1c 09 02"},
        "templates_referencing_spawn28": [443],
        "template443": {k: t443[k] for k in
                        ("key", "anchor", "nibble", "direction",
                         "x", "y", "w12", "w14", "home", "b18",
                         "b19")},
        "branch1_anchor": 11,
        "branch1_placeholder": True,
        "branch2_anchors": [
            {k: a[k] for k in ("idx", "keyx", "keyy", "dest",
                               "msg")} for a in b2],
        "kind0_gate_events": [],
        "time_gate": "always (w14 $0201)",
        "seen_ring": "only suppressor (no kind-0 gate)",
        "world_tick_pools": {"low10_2": pools[2],
                             "low10_4": pools[4],
                             "spawn28_in_pools": False},
        "kind3_location_events": len(kind3),
        "nexus_name_idx": 101,
        "spawns_resolving_to_nexus": [76],
        "nexus_template": 194,
        "nexus_anchor": 195,
        "crafts_family_templates": {str(k): v
                                    for k, v in crafts.items()},
        "control_anchor292": {"dest": 53, "msg": 27, "b2": 15,
                              "template440_spawn": 27},
    }


# kind -> (locword, dest, chunk, via locword, via dest, wait test)
PREREQ_KINDS = {
    # bit 136 = byte 17 of $FFC326 ($FFC337), mask bit 0; contents
    # flag clears on grant -> re-enter.
    "idchest": (0x212F, 100, 177, 0x305A, 68,
                "        btst    #0,$FFC337\n"
                "        beq.w   .reenter\n"),
    # bit 132 = byte 16 ($FFC336), mask bit 4; rescue SETs it.
    "lenny": (0x305A, 68, 145, 0x212F, 100,
              "        btst    #4,$FFC336\n"
              "        bne.w   .reenter\n"),
    # bit 23 = byte 2 of $FFC326 ($FFC328), mask bit 7; the
    # mode-5 pickup clears it -> re-enter via anchor 90.
    "flipstone": (0x3063, 57, 134, 0x305A, 68,
                  "        btst    #7,$FFC328\n"
                  "        beq.w   .reenter\n"),
    # bit 100 = byte 12 of $FFC326 ($FFC332), mask bit 4; the
    # mode-5 pickup clears it -> re-enter via anchor 90.
    "fezzikring": (0x2195, 131, 208, 0x305A, 68,
                   "        btst    #4,$FFC332\n"
                   "        beq.w   .reenter\n"),
    # No hook re-entry: plain run aborts at op-15 (bit 100
    # clear), gems run ends into battle; the wait test only
    # re-enters if bit 100 clears after being set, which
    # neither run does before the runner stops.
    "fezzikwalk": (0x2195, 131, 208, 0x305A, 68,
                   "        btst    #4,$FFC332\n"
                   "        beq.w   .reenter\n"),
    # Battle seen + back at loc 131 for 16000 frames ->
    # hook re-entry; second re-entry from phase 6.
    "fezzikvictory": (0x2195, 131, 208, 0x305A, 68, FEZZIK_WAIT),
    # bit 98 = byte 12 of $FFC326 ($FFC332), mask bit 2; the
    # chest-contents flag clears on grant -> re-enter via
    # anchor 90. Plain (locked) it stays set: no re-entry.
    "sungem": (0x10A4, 107, 184, 0x305A, 68,
               "        btst    #2,$FFC332\n"
               "        beq.w   .reenter\n"),
    # Sun platform walk: same arrival as sungem but NO
    # position forge; bit 98 stays set (chest never opens
    # from the floor ring), so no hook re-entry.
    "sunplatform": (0x10A4, 107, 184, 0x305A, 68,
                    "        btst    #2,$FFC332\n"
                    "        beq.w   .reenter\n"),
    # bit 101 = byte 12 ($FFC332), mask bit 5; the tile
    # pickup clears it -> re-enter via anchor 90.
    "moongem": (0x309E, 110, 187, 0x305A, 68,
                "        btst    #5,$FFC332\n"
                "        beq.w   .reenter\n"),
    # Priest dialogue: no hook re-entry (bit 100 never sets
    # in either run, so the wait test never fires).
    "sunpriest": (0x20A4, 108, 185, 0x305A, 68,
                  "        btst    #4,$FFC332\n"
                  "        bne.w   .reenter\n"),
    "moonpriest": (0x209E, 109, 186, 0x305A, 68,
                   "        btst    #4,$FFC332\n"
                   "        bne.w   .reenter\n"),
    # MedSup dialogue: no hook re-entry (bit 100 never sets;
    # once-only is the repeat TALK, bit 182 gate on rec528).
    "medsup": (0x2072, 76, 153, 0x305A, 68,
               "        btst    #4,$FFC332\n"
               "        bne.w   .reenter\n"),
    # bit 102 = byte 12 ($FFC332), mask bit 6; the tile
    # pickup clears it -> re-enter via anchor 90.
    "passpickup": (0x312A, 162, 239, 0x305A, 68,
                   "        btst    #6,$FFC332\n"
                   "        beq.w   .reenter\n"),
    # bit 183 set + 16000 frames at loc 166 -> hook
    # re-entry; second transition from phase 6 to the
    # Moon Priest (SPARTA_SECOND).
    "sparta": (0x3142, 166, 243, 0x305A, 68, SPARTA_WAIT),
    # Spawn-28 Woman: anchor 76 nibble 3 (dest 53, chunk
    # 130); no hook re-entry (bit 100 never sets, so the
    # wait test never fires). Control: anchor 292 nibble 3
    # (same dest/msg, branch-2 byte 15 -> template 440).
    "woman28": (0x304C, 53, 130, 0x305A, 68,
                "        btst    #4,$FFC332\n"
                "        bne.w   .reenter\n"),
    "woman28control": (0x3124, 53, 130, 0x305A, 68,
                       "        btst    #4,$FFC332\n"
                       "        bne.w   .reenter\n"),
}


def build_prereq_rom(rom_path, out_dir, kind, grant_flip=False,
                     clear_bit23=False, set_bit100=False,
                     grant_gems=False, unforged=False,
                     grant_key=False, set_bit101=False,
                     grant_medsup=False, set_bit183=False,
                     grant_pass=False, clear_bit102=False,
                     chain_guard=False, grant_note=False):
    if kind == "fezzikvictory":
        grant_gems = True  # labelled forged gem grants
    stem = ("probe_" + kind + ("_flip" if grant_flip else "")
            + ("_clear23" if clear_bit23 else "")
            + ("_bit100" if set_bit100 else "")
            + ("_gems" if grant_gems and kind != "fezzikvictory"
               else "")
            + ("_unforged" if unforged else "")
            + ("_key" if grant_key else "")
            + ("_bit101" if set_bit101 else "")
            + ("_medsup" if grant_medsup else "")
            + ("_bit183" if set_bit183 else "")
            + ("_pass" if grant_pass else "")
            + ("_clear102" if clear_bit102 else "")
            + ("_chain" if chain_guard else "")
            + ("_note" if grant_note else ""))
    locword, dest, _chunk, viaword, viadest, wait = PREREQ_KINDS[kind]
    asm = PREREQ_ASM.replace("@GRANT@",
                             (PREREQ_SUN_TIME if kind == "sunpriest"
                              else PREREQ_MOON_TIME
                              if kind == "moonpriest" else "")
                             + (PREREQ_FLIP_GRANT if grant_flip else
                                PREREQ_CLEAR23 if clear_bit23 else
                                PREREQ_SET100 if set_bit100 else
                                PREREQ_GEMS_GRANT if grant_gems else
                                PREREQ_KEY_GRANT if grant_key else
                                PREREQ_SET101 if set_bit101 else
                                PREREQ_MEDSUP_GRANT if grant_medsup
                                else PREREQ_SET183 if set_bit183
                                else PREREQ_PASS_GRANT if grant_pass
                                else PREREQ_CLEAR102 if clear_bit102
                                else PREREQ_NOTE_GRANT if grant_note
                                else ""))
    if clear_bit23:
        # No pickup can clear bit 23 (already clear, no spawn):
        # never trigger the hook re-entry.
        wait = ("        btst    #7,$FFC328\n"
                "        bne.w   .reenter\n")
    if kind == "fezzikwalk":
        # Neither run re-enters: plain bit 100 never sets
        # (re-enter only if it sets); gems bit 100 sets and
        # stays set into battle, so test bit 99 instead
        # (Fezzik's spawn gate, set at entry, stays set):
        # re-enter only if it clears.
        wait = ("        btst    #4,$FFC332\n"
                "        bne.w   .reenter\n") if not grant_gems else \
               ("        btst    #3,$FFC332\n"
                "        beq.w   .reenter\n")
    if kind == "moongem" and not set_bit101:
        # Control: bit 101 starts clear and nothing sets it:
        # never trigger the hook re-entry.
        wait = ("        btst    #5,$FFC332\n"
                "        bne.w   .reenter\n")
    if kind == "passpickup" and clear_bit102:
        # Control: bit 102 starts clear and nothing sets it:
        # never trigger the hook re-entry.
        wait = ("        btst    #6,$FFC332\n"
                "        bne.w   .reenter\n")
    if kind == "fezzikring" and not set_bit100:
        # Control: bit 100 starts clear and nothing sets it:
        # never trigger the hook re-entry.
        wait = ("        btst    #4,$FFC332\n"
                "        bne.w   .reenter\n")
    asm = asm.replace("@POSTENTRY@",
                      PREREQ_SUN_POS if kind == "sungem" else "")
    asm = asm.replace("@HOLD@", FEZZIK_HOLD
                      if kind == "fezzikvictory" and not unforged
                      else SPARTA_HOLD
                      if kind == "sparta" and grant_note
                      and not unforged else "")
    asm = asm.replace("@PHASE6@", FEZZIK_PHASE6
                      if kind == "fezzikvictory" else
                      SPARTA_PHASE6 if kind == "sparta" else
                      PASS_CHAIN_PHASE6 if chain_guard else "")
    asm = asm.replace("@SECOND@", FEZZIK_SECOND
                      if kind == "fezzikvictory" else
                      SPARTA_SECOND if kind == "sparta" else
                      PASS_CHAIN_SECOND if chain_guard else "")
    if kind in ("fezzikvictory", "sparta") or chain_guard:
        # Clear victory/chain scratch (battle-seen / counters).
        asm = asm.replace(
            "        clr.w   $FFD81A\n",
            "        clr.w   $FFD81A\n        clr.w   $FFD818\n"
            "        clr.w   $FFD81C\n        clr.w   $FFD81E\n", 1)
    asm = asm.replace("@LOCWORD@", "$%04X" % locword)
    asm = asm.replace("@VIAWORD@", "$%04X" % viaword)
    asm = asm.replace("@DEST@", str(dest))
    asm = asm.replace("@VIADEST@", str(viadest))
    asm = asm.replace("@WAITTEST@", wait)
    assert "@" not in asm
    src = out_dir / f"{stem}.s"
    src.write_text(asm)
    subprocess.run([str(REPO / "tools/vasm/vasmm68k_mot"), "-Fbin",
                    "-o", str(out_dir / f"{stem}.bin"), str(src)],
                   check=True, capture_output=True)
    code = (out_dir / f"{stem}.bin").read_bytes()
    rom = bytearray(Path(rom_path).read_bytes())
    assert rom[0x1272:0x127A].hex() == "33fc000000ff0016", "hook site mismatch"
    assert all(b == 0xFF for b in rom[0xFD400:0xFD400 + len(code)]), "scratch not free"
    rom[0x1272:0x127A] = bytes.fromhex("4ef9000fd4004e71")  # jmp $FD400; nop
    rom[0xFD400:0xFD400 + len(code)] = code
    out = out_dir / f"{stem}.gen"
    out.write_bytes(rom)
    subprocess.run([sys.executable, str(REPO / "tools/checksum.py"),
                    "fix-all", str(out), str(out)], check=True, capture_output=True)
    return out, stem


def run_prereq(probe_rom, out_dir, stem, kind, grant_flip=False,
               clear_bit23=False, set_bit100=False,
               grant_gems=False, unforged=False, max_frames=90000,
               grant_key=False, set_bit101=False,
               grant_medsup=False, set_bit183=False,
               grant_pass=False, clear_bit102=False,
               chain_guard=False, grant_note=False):
    if kind == "fezzikvictory":
        grant_gems = True
    sys.path.insert(0, str(REPO / "tools"))
    os.chdir(REPO)
    from collections import deque
    from md_run import MD, parse_route
    md = MD(str(probe_rom))
    pads = []
    for n, pad in parse_route("tools/playtest_route_buc_orig.txt"):
        pads += [pad] * n
    chunk = PREREQ_KINDS[kind][2]
    # Anchor 298 chunk 239 is 32x32; every other prereq
    # kind is an 11x11 interior. The chain run switches
    # both back to the anchor-114 values (chunk 153).
    grid = 32 if kind in ("passpickup", "sparta") else 11
    # Terrain passability from the shipped table $5EDC4, as the
    # --seal-chest grid derivation: type in the set below walks.
    rom_bytes = Path(probe_rom).read_bytes()
    terrain = [((rom_bytes[0x5EDC4 + 2 * t] << 8
                 | rom_bytes[0x5EDC4 + 2 * t + 1]) >> 10) & 0x3F
               for t in range(512)]
    walk_terrain = {1, 5, 6, 7, 9, 17, 18, 19, 25, 26, 27, 28}

    def w(r, a):
        return int(r[a - 0xFF0000]) << 8 | int(r[a - 0xFF0000 + 1])

    def s(r, a, maxlen=210):
        out, prev0 = [], False
        for i in range(maxlen):
            c = int(r[a - 0xFF0000 + i])
            if c == 0:
                if prev0:
                    break
                prev0 = True
                out.append("|")
                continue
            prev0 = False
            out.append(chr(c) if 32 <= c < 127 else "\\x%02x" % c)
        return "".join(out).rstrip("|")

    def bit(r, n):
        return (int(r[0xC326 + (n >> 3)]) >> (n & 7)) & 1

    def shot(name):
        try:
            from PIL import Image
            Image.fromarray(md.screen()).save(out_dir / f"{stem}_{name}.png")
        except Exception:
            pass

    def cell_tile(r, x, y):
        buf = (w(r, 0xFFA896 + 4 * chunk) << 16) | w(r, 0xFFA896 + 4 * chunk + 2)
        if 0xFF0000 <= buf < 0x1000000 - 2 * (y * grid + x):
            return w(r, buf + 2 * (y * grid + x)) & 0x1FF
        return -1

    def chars(r):
        out = []
        for i in range(56):
            base = 0xFF02B4 + 52 * i
            mode = w(r, base) & 0xF
            if mode:
                out.append({"slot": i, "mode": mode, "id": w(r, base + 2),
                            "xy": (w(r, base + 0xC), w(r, base + 0xE)),
                            "dir": w(r, base + 0xA),
                            "hp": w(r, base + 0x1C),
                            "plus27": int(r[base - 0xFF0000 + 0x27]),
                            "sel14": w(r, base + 0x14),
                            # +0x16 word: mode-4 twin portrait
                            # (hi) | spawn byte+3 category (lo);
                            # +0x20/+0x22/+0x24/+0x26: mode-1
                            # merchant id / attitude / template
                            # w14 / influence (docs/logic.md s1).
                            "plus06": "%04X" % w(r, base + 6),
                            "plus16": "%04X" % w(r, base + 0x16),
                            "plus20": w(r, base + 0x20),
                            "plus22": w(r, base + 0x22),
                            "plus24": "%04X" % w(r, base + 0x24),
                            "plus26": int(r[base - 0xFF0000 + 0x26])})
        return out

    def twin_xy(r):
        leader = w(r, 0xFF02B2)
        lbase = 0xFF02B4 + 52 * (leader % 56)
        ltwin = w(r, lbase + 0x14)
        if ltwin >= 56:
            return (-1, -1)
        ltbase = 0xFF02B4 + 52 * ltwin
        return (w(r, ltbase + 0xC), w(r, ltbase + 0xE))

    def state(r, tiles=False):
        st = {"loc": w(r, 0xFF0E98),
              "locword": "%04X" % w(r, 0xFF0E92),
              "twin_xy": twin_xy(r),
              "bits": {n: bit(r, n)
                       for n in (22, 23, 88, 89, 90, 91, 92, 97, 98, 99, 100, 101, 102, 132, 133, 134, 135,
                                 136, 174, 182, 183)},
              "ptr": "%06X" % ((w(r, 0xFFC384) << 16)
                               | w(r, 0xFFC386)),
              "leader_xp": w(r, 0xFF02B4
                             + 52 * (w(r, 0xFF02B2) % 56) + 0x1A),
              "ff02a2": "%04X" % w(r, 0xFF02A2),
              "ff0112": "%04X" % w(r, 0xFF0112),
              "clock0e16": w(r, 0xFF0E16),
              "combat_flags010e": "%04X" % w(r, 0xFF010E),
              "location_mode00ae": w(r, 0xFF00AE),
              "hazard013e": w(r, 0xFF013E),
              "leader_plus06": "%04X" % w(
                  r, 0xFF02B4 + 52 * (w(r, 0xFF02B2) % 56) + 6),
              "twin_plus06": "%04X" % w(
                  r, 0xFF02B4 + 52 * (
                      w(r, 0xFF02B4
                        + 52 * (w(r, 0xFF02B2) % 56) + 0x14) % 56)
                  + 6),
              "shop_cat02a8": w(r, 0xFF02A8),
              "ff02a6": w(r, 0xFF02A6),
              "cell33_tile": cell_tile(r, 3, 3),
              "cell65_tile": cell_tile(r, 6, 5),
              "cell25_tile": cell_tile(r, 2, 5),
              "cell55_tile": cell_tile(r, 5, 5),
              "cell149_tile": cell_tile(r, 14, 9),
              "leader_ring_word": "%04X" % w(
                  r, 0xFF02B4 + 52 * (w(r, 0xFF02B2) % 56) + 0x2E),
              "leader_gold": w(r, 0xFF02B4
                               + 52 * (w(r, 0xFF02B2) % 56) + 0x2A),
              "leader_hp": w(r, 0xFF02B4
                             + 52 * (w(r, 0xFF02B2) % 56) + 0x1C),
              "enemy_reward": "%04X" % w(r, 0xFFC410),
              "battle_gold_total": w(r, 0xFFC40C),
              "battle_xp_total": w(r, 0xFFC40E),
              "battle_won_flag": w(r, 0xFFC40A),
              "inv_bitmaps": bytes(r[0xC33E:0xC33E + 12]).hex(),
              "menu": int(r[0xA7F8]), "menu_idx": int(r[0xBB72]),
              "menu_open": w(r, 0xFF00AC),
              "dialog_lock": "%04X" % w(r, 0xFF0110),
              "sel02a0": w(r, 0xFF02A0), "opt02a5": int(r[0x02A5]),
              "twin_dir": [c["dir"] for c in chars(r)
                           if c["xy"] == twin_xy(r) and c["mode"] == 4],
              "chars": chars(r),
              "buf": s(r, 0xFFBB86)}
        if tiles:
            st["tiles"] = [[cell_tile(r, x, y)
                            for x in range(grid)]
                           for y in range(grid)]
        return st

    events = []

    def event(tag, tiles=False):
        events.append({"event": tag, "frame": md.n,
                       **state(md.ram(), tiles=tiles)})

    def tap(btn, n=20, idle=120):
        for _ in range(n):
            yield btn
        for _ in range(idle):
            yield ""

    def dismiss(tag):
        for _ in range(12):
            r = md.ram()
            if w(r, 0xFF0110) == 0 and w(r, 0xFF00AC) == 0:
                break
            if w(r, 0xFF00AC) != 0 and w(r, 0xFF0110) == 0:
                yield from tap("C", 20, 90)
            else:
                yield from tap("A", 20, 60)
        event(tag)

    def passable(r, x, y, npc_cells):
        if not (0 <= x < grid and 0 <= y < grid):
            return False
        if (x, y) in npc_cells:
            return False
        t = cell_tile(r, x, y)
        return t >= 0 and (terrain[t] in walk_terrain
                           or terrain[t] >= 0x23 and t not in (263, 264))

    def bfs(r, start, goals):
        npc_cells = {c["xy"] for c in chars(r)
                     if c["mode"] in (4, 5)}
        npc_cells.discard(start)
        q = deque([start])
        prev = {start: None}
        while q:
            x, y = q.popleft()
            if (x, y) in goals:
                path = []
                cur = (x, y)
                while prev[cur] is not None:
                    path.append(cur)
                    cur = prev[cur]
                return list(reversed(path))
            for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0)):
                n = (x + dx, y + dy)
                if n not in prev and passable(r, n[0], n[1], npc_cells):
                    prev[n] = (x, y)
                    q.append(n)
        return None

    def walk_path(path, tag):
        for target in path:
            waited = 0
            while twin_xy(md.ram()) != target:
                if w(md.ram(), 0xFF00AC) != 0:
                    # Proximity auto-greeting opened a TALK
                    # menu mid-walk (Sparta template 309);
                    # dismiss it and keep walking.
                    yield from dismiss(tag + "_menu_dismiss")
                    waited = 0
                    continue
                xy = twin_xy(md.ram())
                if abs(xy[0] - target[0]) + abs(xy[1] - target[1]) != 1:
                    event(tag + "_offpath")
                    return False
                if waited > 1800:
                    event(tag + "_blocked")
                    return False
                waited += 1
                if waited % 600 > 300:
                    yield ""
                elif target[0] != xy[0]:
                    yield "R" if target[0] > xy[0] else "L"
                else:
                    yield "D" if target[1] > xy[1] else "U"
            for _ in range(6):
                yield ""
        event(tag + "_reached")
        return True

    def walk_to(goal, tag):
        for attempt in range(6):
            r = md.ram()
            path = bfs(r, twin_xy(r), {goal})
            if path is None:
                event(tag + "_nopath")
                for _ in range(240):
                    yield ""
                continue
            if (yield from walk_path(path, tag)):
                return True
            for _ in range(240):
                yield ""
        return False

    def face(direction):
        # Hold toward the (blocked) facing cell until the twin
        # direction byte matches; short taps do not turn it.
        want = {"U": 0, "R": 1, "D": 2, "L": 3}[direction]
        for _ in range(12):
            r = md.ram()
            leader = w(r, 0xFF02B2)
            ltwin = w(r, 0xFF02B4 + 52 * (leader % 56) + 0x14)
            if ltwin < 56 and w(r, 0xFF02B4 + 52 * ltwin + 0xA) == want:
                break
            for _ in range(40):
                yield direction
            for _ in range(20):
                yield ""
        event("face_" + direction)
        for _ in range(20):
            yield ""

    def approach(template, tag):
        # Walk to a stand cell from which the template's twin is
        # a centre/perpendicular scan-ahead hit, arriving with a
        # final step in the facing direction (as --seal-chest).
        for attempt in range(14):
            r = md.ram()
            mains = [c for c in chars(r)
                     if c["mode"] == 1 and c["id"] == template]
            if not mains:
                event(tag + "_absent")
                return None
            sel = w(r, 0xFF02B4 + 52 * mains[0]["slot"] + 0x14)
            twins = [c for c in chars(r) if c["slot"] == sel]
            if not twins:
                event(tag + "_notwin")
                return None
            tx, ty = twins[0]["xy"]
            candidates = []
            for dx, dy, facing in ((1, 0, "R"), (-1, 0, "L"),
                                   (0, 1, "D"), (0, -1, "U")):
                for k in range(1, 7):
                    for j in (-1, 0, 1):
                        stand = (tx - dx * k - dy * j,
                                 ty - dy * k + dx * j)
                        staging = (stand[0] - dx, stand[1] - dy)
                        candidates.append((k + abs(j), stand, staging,
                                           facing))
            candidates.sort()
            for _dist, stand, staging, facing in candidates:
                r = md.ram()
                npc_cells = {c["xy"] for c in chars(r)
                             if c["mode"] == 4}
                npc_cells.discard(twin_xy(r))
                if not (passable(r, stand[0], stand[1], npc_cells)
                        and passable(r, staging[0], staging[1],
                                     npc_cells)):
                    continue
                path = bfs(r, twin_xy(r), {staging})
                if path is None:
                    continue
                if not (yield from walk_path(path, tag + "_approach")):
                    continue
                if not (yield from walk_path([stand],
                                             tag + "_approach")):
                    continue
                yield from face(facing)
                return facing
            for _ in range(240):
                yield ""
        event(tag + "_failed")
        return None

    def chest_b(tag, cell=(3, 3)):
        # B facing the chest cell (3,3) from a reachable side
        # (south (3,4) first: north/west cells are wall/door,
        # east (4,3) is Man 331's spawn).
        cx, cy = cell
        # Adjacent sides first, then two-away sides (the gem
        # chests/pool cells are ringed by terrain-33 tiles
        # 272/273 the BFS will not enter; B may still reach).
        for goal, facing in (((cx, cy + 1), "U"), ((cx + 1, cy), "L"),
                             ((cx - 1, cy), "R"), ((cx, cy - 1), "D"),
                             ((cx, cy + 2), "U"), ((cx + 2, cy), "L"),
                             ((cx - 2, cy), "R"), ((cx, cy - 2), "D"),
                             ((cx, cy + 3), "U"), ((cx + 3, cy), "L"),
                             ((cx - 3, cy), "R"), ((cx, cy - 3), "D")):
            r = md.ram()
            if bfs(r, twin_xy(r), {goal}) is None:
                continue
            if not (yield from walk_to(goal, tag + "_walk")):
                continue
            yield from face(facing)
            yield from tap("B", 20, 240)
            shot(tag)
            event(tag + "_b")
            yield from dismiss(tag + "_dismissed")
            return True
        event(tag + "_unreachable")
        return False

    def program_idchest():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        yield from chest_b("chest_open")
        yield from chest_b("chest_close")
        yield from chest_b("chest_reopen")
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        yield from chest_b("chest_after_reentry_close")
        yield from chest_b("chest_after_reentry_reopen")
        shot("end")
        event("end")

    def program_lenny():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        facing = yield from approach(102, "lenny")
        if facing is None:
            event("end")
            return
        yield from tap("C", 20, 300)
        shot("greeting")
        event("greeting")
        # TALK menu 23: Down taps to index 7 = Show (topic 9),
        # as --keef-walk (6-frame taps step once).
        for _ in range(7):
            yield from tap("D", 6, 90)
        shot("show")
        event("show_selected")
        yield from tap("B", 20, 300)
        shot("show_picked")
        event("show_picked")
        yield from dismiss("show_dismissed")
        if not grant_flip:
            shot("end")
            event("end")
            return
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        # Lenny must be gone (bit 22 clear): approach reports absent.
        yield from approach(102, "lenny_after")
        shot("end")
        event("end")

    def pickup_b(tag, cell=(6, 5)):
        # B facing the mode-5 entity cell from a reachable
        # side (south first). With no entity spawned the walk
        # steps onto the cell itself and B still fires there.
        cx, cy = cell
        for goal, facing in (((cx, cy + 1), "U"), ((cx - 1, cy), "R"),
                             ((cx + 1, cy), "L"), ((cx, cy - 1), "D"),
                             ((cx, cy + 2), "U"), ((cx - 2, cy), "R"),
                             ((cx + 2, cy), "L"), ((cx, cy - 2), "D"),
                             ((cx, cy + 3), "U"), ((cx - 3, cy), "R"),
                             ((cx + 3, cy), "L"), ((cx, cy - 3), "D")):
            r = md.ram()
            if bfs(r, twin_xy(r), {goal}) is None:
                continue
            if not (yield from walk_to(goal, tag + "_walk")):
                continue
            yield from face(facing)
            yield from tap("B", 20, 50)
            shot(tag + "_msg")
            for _ in range(190):
                yield ""
            shot(tag)
            event(tag + "_b")
            yield from dismiss(tag + "_dismissed")
            return True
        event(tag + "_unreachable")
        return False

    def program_flipstone():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        yield from pickup_b("pickup")
        if clear_bit23:
            shot("end")
            event("end")
            return
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        # No respawn expected (bit 23 clear): B at (6,5) again
        # must grant nothing.
        yield from pickup_b("pickup_after_reentry")
        shot("end")
        event("end")

    def program_fezzikring():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        yield from pickup_b("pickup", cell=(2, 5))
        if not set_bit100:
            shot("end")
            event("end")
            return
        # The ring grant's 3000-XP side-effect queues a
        # congratulations box (MORE) that blocks movement;
        # advance it with real A taps, revealing the queued
        # "PERFCTIN TAKEN. (RINGS)" box behind it.
        for _ in range(3):
            yield from tap("A", 20, 90)
        shot("xp_dismissed")
        event("xp_dismissed")
        # Repeat attempt on the now-empty cell: no second grant.
        yield from pickup_b("pickup_repeat", cell=(2, 5))
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        # No respawn expected (bit 100 clear): B at (2,5) again
        # must grant nothing.
        yield from pickup_b("pickup_after_reentry", cell=(2, 5))
        shot("end")
        event("end")

    def scene_dismiss(tag):
        # A (MORE) taps while the dialog lock is held; once
        # it clears with the TALK menu still open, C quits
        # the menu (as dismiss() does) -- the lacks-a-gem
        # op-15 clears the lock early with menu 23 up and
        # the talk target deselected, and leaving that state
        # up resets the game ~150 frames after text 637
        # (observed with both ABC rotation and A-only).
        quiet = 0
        for i in range(9000):
            r = md.ram()
            ptr = (w(r, 0xFFC384) << 16) | w(r, 0xFFC386)
            if w(r, 0xFF0110) == 0 and w(r, 0xFF00AC) == 0 \
                    and (ptr >= 0x1A518 or ptr == 0x1A4F0
                         or ptr < 0x1A4E8):
                quiet += 1
                if quiet > 30:
                    break
            else:
                quiet = 0
            if i % 40 >= 20:
                yield ""
            elif w(md.ram(), 0xFF0110) == 0 \
                    and w(md.ram(), 0xFF00AC) != 0:
                yield "C"
            else:
                yield "A"
        shot(tag)
        event(tag)

    def talk_fezzik(tag):
        facing = yield from approach(342, tag)
        if facing is None:
            return False
        yield from tap("C", 20, 300)
        shot(tag + "_greeting")
        event(tag + "_greeting")
        yield from scene_dismiss(tag + "_scene_done")
        return True

    def program_fezzikwalk():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        if not (yield from talk_fezzik("fezzik")):
            shot("end")
            event("end")
            return
        if not grant_gems:
            # Dismissing text 637 with A resets the game
            # in this rig (idle/B/C leave it up); do it
            # explicitly and observe (no repeat select /
            # ring-cell B is reachable after the branch).
            yield from tap("A", 20, 900)
            shot("post_dismiss")
            event("post_dismiss")
            shot("end")
            event("end")
            return
        # Op-0 ends into battle (loc 80); stop there.
        # Victory and the scene-to-pickup chain are not
        # run here (pickup itself is --fezzik-ring).
        for _ in range(300):
            yield ""
        shot("battle")
        event("battle")
        shot("end")
        event("end")

    def battle_drive(tag, timeout=45000, return_loc=131):
        # A/B/C pads (Darius pattern) from scene end through
        # the loc-80 battle until the shipped return to loc
        # 131, death, or timeout. Returns True on return.
        seen_battle = False
        for i in range(timeout):
            r = md.ram()
            loc = w(r, 0xFF0E98)
            if loc == 80:
                if not seen_battle:
                    shot(tag + "_battle")
                    event(tag + "_battle")
                seen_battle = True
            if seen_battle and loc == return_loc:
                break
            if "killed in battle" in s(r, 0xFFBB86) or loc == 0:
                event(tag + "_death")
                return False
            yield "ABC"[(i // 40) % 3] if i % 40 < 20 else ""
        else:
            event(tag + "_battle_timeout")
            return False
        for _ in range(120):
            yield ""
        shot(tag + "_victory")
        event(tag + "_victory")
        yield from dismiss(tag + "_victory_dismissed")
        return True

    def talk_attempt(tag):
        # Repeat-talk attempt: approach Fezzik; absent is an
        # event, present gets C + scene dismiss + any battle.
        facing = yield from approach(342, tag)
        if facing is None:
            event(tag + "_absent_confirmed")
            return
        yield from tap("C", 20, 300)
        shot(tag + "_greeting")
        event(tag + "_greeting")
        yield from scene_dismiss(tag + "_scene_done")
        if w(md.ram(), 0xFF0E98) == 80:
            yield from battle_drive(tag)
        yield from dismiss(tag + "_dismissed")

    def wait_phase(n, tag, timeout=70000):
        for _ in range(timeout):
            if int(md.ram()[0xD800]) >= n:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot(tag)
        event(tag, tiles=True)

    def program_fezzikvictory():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        if not (yield from talk_fezzik("fezzik")):
            shot("end")
            event("end")
            return
        if not (yield from battle_drive("victory")):
            shot("end")
            event("end")
            return
        # Same continuous run: ring pickup attempt at (2,5)
        # (spawned on battle return, or not -- the question),
        # XP-box dismiss, repeat-talk attempt.
        yield from pickup_b("pickup_samerun", cell=(2, 5))
        for _ in range(3):
            yield from tap("A", 20, 90)
        event("pickup_samerun_done")
        yield from talk_attempt("repeat_talk")
        # Hook re-entry via anchor 90 (16000 post-victory
        # frames): absence / pickup checks.
        yield from wait_phase(6, "reentry")
        yield from pickup_b("pickup_after_reentry", cell=(2, 5))
        for _ in range(3):
            yield from tap("A", 20, 90)
        event("pickup_after_reentry_done")
        yield from talk_attempt("talk_after_reentry")
        # Second hook re-entry: no-respawn check.
        yield from wait_phase(7, "second_reentry")
        yield from pickup_b("pickup_second_reentry", cell=(2, 5))
        for _ in range(3):
            yield from tap("A", 20, 90)
        event("pickup_second_reentry_done")
        facing = yield from approach(342, "fezzik_final")
        if facing is None:
            event("fezzik_final_absent")
        shot("end")
        event("end")

    def program_sungem():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        # No entry B control: the forged position faces the
        # chest, so the first B is the chest attempt itself
        # (locked refusal plain, SUN KEY USED + grant with
        # --grant-key).
        yield from chest_b("chest_open", cell=(5, 5))
        if not grant_key:
            shot("end")
            event("end")
            return
        # Clear the queued SUN KEY USED / S GEM TAKEN boxes.
        for _ in range(3):
            yield from tap("A", 20, 90)
        event("chest_open_boxes_cleared")
        yield from chest_b("chest_close", cell=(5, 5))
        yield from chest_b("chest_reopen", cell=(5, 5))
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        yield from chest_b("chest_after_reentry_close", cell=(5, 5))
        yield from chest_b("chest_after_reentry_reopen", cell=(5, 5))
        shot("end")
        event("end")

    def program_sunplatform():
        nonlocal chunk
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from dismiss("entry_dismissed")
        # All four platform sides from the floor ring, no
        # position forge: hold into the class-33 platform
        # (must stay on the ring cell), then B facing the
        # chest 3 cells away (must grant nothing; bits
        # 97/98 stay 0/1). North goal (5,2) is template
        # 365's spawn; fall back to (6,2) if she holds it.
        for side, goal, facing in (("south", (5, 8), "U"),
                                   ("east", (8, 5), "L"),
                                   ("west", (2, 5), "R"),
                                   ("north", (5, 2), "D")):
            if side == "north" and bfs(
                    md.ram(), twin_xy(md.ram()), {goal}) is None:
                goal = (6, 2)
            yield from walk_to(goal, side + "_walk")
            yield from face(facing)
            for _ in range(480):
                yield facing
            for _ in range(60):
                yield ""
            shot(side)
            event(side + "_hold")
            yield from tap("B", 20, 240)
            shot(side + "_b")
            event(side + "_b")
            yield from dismiss(side + "_dismissed")
        # Stair loop: B facing tile 283 at (9,9) from (9,8)
        # transitions dest 107 -> 106 (player cell kept);
        # B facing tile 282 at (9,9) there returns to 107.
        yield from walk_to((9, 8), "stair_walk")
        yield from face("D")
        yield from tap("B", 20, 300)
        chunk = 183
        shot("stair_down")
        event("stair_down", tiles=True)
        yield from dismiss("stair_down_dismissed")
        yield from face("D")
        yield from tap("B", 20, 300)
        chunk = 184
        shot("stair_up")
        event("stair_up", tiles=True)
        yield from dismiss("stair_up_dismissed")
        shot("end")
        event("end")

    def program_moongem():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        yield from pickup_b("pickup", cell=(5, 5))
        if not set_bit101:
            shot("end")
            event("end")
            return
        yield from pickup_b("pickup_repeat", cell=(5, 5))
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        yield from pickup_b("pickup_after_reentry", cell=(5, 5))
        shot("end")
        event("end")

    def talk_session(template, picks, tag):
        # One TALK session: approach, C-select (greeting),
        # then for each (menu index, tag) pick navigate from
        # the current index with Down taps (Quest 3 / Show 7;
        # 6-frame taps as --keef-walk), B pick, and A-advance
        # the dialogue boxes until the text buffer and
        # message ring stop changing (the TALK menu stays
        # open behind the boxes; C does not close it while a
        # MORE box is up, observed 2026-12-21).
        facing = yield from approach(template, tag)
        if facing is None:
            return False
        yield from tap("C", 20, 300)
        shot(tag + "_greeting")
        event(tag + "_greeting")
        for target, ptag in picks:
            # Navigate, A-advancing any MORE box that blocks
            # menu movement (the text buffer already holds
            # the last queued line, so buffer/ring quiet does
            # not mean the boxes are cleared; menu index
            # movement is the test).
            for _attempt in range(12):
                cur = int(md.ram()[0xBB72])
                if cur == target:
                    break
                for _ in range((target - cur) % 11):
                    yield from tap("D", 6, 90)
                if int(md.ram()[0xBB72]) == target:
                    break
                yield from tap("A", 20, 150)
                yield from tap("A", 20, 150)
            shot(ptag + "_selected")
            event(ptag + "_selected")
            yield from tap("B", 20, 300)
            shot(ptag + "_picked")
            event(ptag + "_picked")
            # Clear question/reply/grant boxes with A taps,
            # stopping as soon as the menu index moves again
            # (Down+Up probe): extra A taps at the open menu
            # re-pick the current item (observed 2026-12-21:
            # a second Quest chain), so do not overshoot.
            for _ in range(20):
                cur = int(md.ram()[0xBB72])
                yield from tap("D", 6, 90)
                if int(md.ram()[0xBB72]) != cur:
                    yield from tap("U", 6, 90)
                    break
                yield from tap("A", 20, 150)
            shot(ptag + "_dismissed")
            event(ptag + "_dismissed")
        for _ in range(4):
            if w(md.ram(), 0xFF00AC) == 0:
                break
            yield from tap("C", 20, 150)
        event(tag + "_closed")
        return True

    def program_sunpriest():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        picks = [(3, "quest"), (7, "show")]
        if grant_medsup:
            # Repeat Show in the same session: MedSup was
            # taken, so no second key.
            picks.append((7, "show_repeat"))
        yield from talk_session(366, picks, "sunpriest")
        shot("end")
        event("end")

    def program_moonpriest():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from talk_session(
            373, [(3, "quest"), (3, "quest_repeat")],
            "moonpriest")
        shot("end")
        event("end")

    def talk_greeting(template, tag):
        # Greeting-only session (no menu picks): approach,
        # C-select, A-advance the greeting/MORE boxes until
        # the menu index moves again (Down+Up probe, as in
        # talk_session pick dismissal), then C-close.
        for attempt in range(6):
            facing = yield from approach(template, tag)
            if facing is None:
                return False
            yield from tap("C", 20, 300)
            if w(md.ram(), 0xFF00AC) != 0:
                break
            # C scan missed (the twin wandered): retry.
            event(tag + "_select_missed")
            for _ in range(240):
                yield ""
        shot(tag + "_greeting")
        event(tag + "_greeting")
        for _ in range(20):
            cur = int(md.ram()[0xBB72])
            yield from tap("D", 6, 90)
            if int(md.ram()[0xBB72]) != cur:
                yield from tap("U", 6, 90)
                break
            yield from tap("A", 20, 150)
        shot(tag + "_dismissed")
        event(tag + "_dismissed")
        for _ in range(4):
            if w(md.ram(), 0xFF00AC) == 0:
                break
            yield from tap("C", 20, 150)
        event(tag + "_closed")
        return True

    def program_medsup():
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        if not grant_pass:
            # No-pass control: the guard template 130
            # auto-greets on entry (rec526 text 622) and
            # battle follows (loc 80); idle-observe, no
            # pads, so the death box cannot reset the rig.
            for _ in range(1500):
                yield ""
            shot("end")
            event("end")
            return
        # Guard greeting rec527 text 623 is auto-shown on
        # entry (entry event buf; no battle, loc stays 76).
        # Necromancer template 131 greeting rec528->529:
        # texts 624/625, MedSup 858 given, bit 182 set.
        yield from talk_greeting(131, "necro")
        # Repeat TALK: rec528 gated on bit 182 clear, so
        # no second MedSup.
        yield from talk_greeting(131, "necro_repeat")
        shot("end")
        event("end")

    def program_passpickup():
        nonlocal chunk, grid
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from tap("B", 20, 180)
        event("control_b")
        yield from dismiss("control_b_dismissed")
        yield from pickup_b("pickup", cell=(14, 9))
        if clear_bit102:
            shot("end")
            event("end")
            return
        yield from pickup_b("pickup_repeat", cell=(14, 9))
        for _ in range(6000):
            if int(md.ram()[0xD800]) >= 6:
                break
            yield ""
        for _ in range(240):
            yield ""
        shot("reentry")
        event("reentry", tiles=True)
        yield from pickup_b("pickup_after_reentry", cell=(14, 9))
        if not chain_guard:
            shot("end")
            event("end")
            return
        # Hook transition to anchor 114 (16000 frames after
        # re-entry) carrying the genuinely obtained pass:
        # guard rec527 text 623 on entry, no battle; then
        # the Necromancer greeting + repeat, as --medsup
        # --grant-pass but with no pass forge.
        yield from wait_phase(7, "guard_entry")
        chunk, grid = 153, 11
        event("guard_entry_tiles", tiles=True)
        # The guard greeting box (text 623) blocks movement
        # until dismissed; it appears ~130 frames after the
        # transition, inside wait_phase's 240-frame settle,
        # so A-advance it explicitly (observed: approach
        # walks blocked at the entry cell without this).
        yield from tap("A", 20, 240)
        yield from tap("A", 20, 240)
        event("guard_dismissed")
        yield from talk_greeting(131, "necro")
        yield from talk_greeting(131, "necro_repeat")
        shot("end")
        event("end")

    def guard_talk():
        # Arena guard template 312: C facing him shows the
        # rec538/539 greeting text with NO TALK menu
        # (observed plain 2026-12-22: sel 255, menu 0), so
        # talk_greeting's menu-index dismissal would walk
        # the leader away. A-advance the box instead.
        facing = yield from approach(312, "guard")
        if facing is None:
            return False
        yield from tap("C", 20, 300)
        shot("guard_greeting")
        event("guard_greeting")
        if w(md.ram(), 0xFF00AC) != 0:
            # Note run: TALK menu is open behind the box
            # (sel = guard slot); A-advance until the menu
            # index moves (talk_greeting pattern), then
            # C-close. Extra A taps re-pick topics.
            for _ in range(20):
                cur = int(md.ram()[0xBB72])
                yield from tap("D", 6, 90)
                if int(md.ram()[0xBB72]) != cur:
                    yield from tap("U", 6, 90)
                    break
                yield from tap("A", 20, 150)
            for _ in range(4):
                if w(md.ram(), 0xFF00AC) == 0:
                    break
                yield from tap("C", 20, 150)
        else:
            # Plain run: no menu (sel 255); A-dismiss box.
            for _ in range(3):
                yield from tap("A", 20, 150)
        event("guard_dismissed")
        return True

    def program_sparta():
        nonlocal chunk, grid
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        # King template 307: greeting (generic while bit 92
        # set; rec537 needs it clear), then Show (index 7,
        # topic 9): plain no-note generic, --grant-note
        # rec536 text 632.
        yield from talk_session(307, [(7, "king_show")], "king")
        # Arena guard template 312 greeting: plain rec538
        # text 634 (bit 90 stays clear), note rec539 text
        # 635 + SET bit 90 (ev90 door tile (17,15)).
        yield from guard_talk()
        event("guard_done", tiles=True)
        if not grant_note:
            # Control: try to walk to the arena door cell
            # (17,15) / through it; bit 90 clear tile must
            # block (BFS nopath or blocked is the evidence),
            # and the King greeting still sets no bit 183.
            yield from walk_to((16, 15), "arena_door_attempt")
            yield from talk_greeting(307, "king_repeat")
            shot("end")
            event("end")
            return
        # Arena: walk west through the opened door and
        # engage templates 313/314 (ev91/92 gates) and
        # 315/316 if present. Hostile contact / C-select
        # is observed, not assumed: approach each, and if
        # no battle starts, walk onto its twin's cell
        # neighbourhood and wait.
        for tmpl in (313, 314, 315, 316):
            r = md.ram()
            if not [c for c in chars(r)
                    if c["mode"] == 1 and c["id"] == tmpl]:
                event(f"beast{tmpl}_absent")
                continue
            # C-select can scan-hit a neighbouring NPC
            # (observed: template 308 instead of 314);
            # dismiss and retry until battle or the
            # beast's own slot is selected.
            for attempt in range(10):
                yield from dismiss(f"beast{tmpl}_pre_dismiss")
                facing = yield from approach(tmpl,
                                             f"beast{tmpl}")
                event(f"beast{tmpl}_approached")
                if w(md.ram(), 0xFF0E98) == 80:
                    break
                yield from tap("C", 20, 300)
                event(f"beast{tmpl}_c")
                if w(md.ram(), 0xFF0E98) == 80:
                    break
                r = md.ram()
                mains = [c for c in chars(r)
                         if c["mode"] == 1 and c["id"] == tmpl]
                if mains and w(r, 0xFF02A0) == mains[0]["slot"]:
                    # Selected but no battle yet: A-advance
                    # the greeting, then wait briefly.
                    yield from tap("A", 20, 300)
                    event(f"beast{tmpl}_selected_no_battle")
                    break
                yield from dismiss(f"beast{tmpl}_wrong_select")
                for _ in range(240):
                    yield ""
            if w(md.ram(), 0xFF0E98) != 80:
                # Walk adjacent / into the twin and idle:
                # hostile proximity may start the battle.
                r = md.ram()
                mains = [c for c in chars(r)
                         if c["mode"] == 1 and c["id"] == tmpl]
                if mains:
                    sel = w(r, 0xFF02B4
                            + 52 * mains[0]["slot"] + 0x14)
                    twins = [c for c in chars(r)
                             if c["slot"] == sel]
                    if twins:
                        yield from walk_to(twins[0]["xy"],
                                           f"beast{tmpl}_contact")
                for _ in range(1200):
                    if w(md.ram(), 0xFF0E98) == 80:
                        break
                    yield ""
                event(f"beast{tmpl}_contact_done")
            if w(md.ram(), 0xFF0E98) == 80:
                if not (yield from battle_drive(
                        f"beast{tmpl}", return_loc=166)):
                    shot("end")
                    event("end")
                    return
            else:
                event(f"beast{tmpl}_no_battle")
        event("arena_done", tiles=True)
        # King greeting now: bit 92 clear -> rec537 text
        # 633, SET bit 183. Repeat: same greeting, bit
        # stays set.
        yield from dismiss("arena_done_dismiss")
        yield from talk_greeting(307, "king_triumph")
        yield from talk_greeting(307, "king_triumph_repeat")
        # Hook re-entry via anchor 90 (6000 frames after
        # bit 183 set at loc 166): 313/314 absent (ev91/92
        # clear), King greeting again.
        yield from wait_phase(6, "reentry")
        for tmpl in (313, 314, 315, 316):
            facing = yield from approach(tmpl,
                                         f"beast{tmpl}_after")
            if facing is None:
                event(f"beast{tmpl}_after_absent")
        yield from dismiss("reentry_dismiss")
        yield from talk_greeting(307, "king_after_reentry")
        # Hook transition to Moon Priest (6000 frames
        # after re-entry) carrying genuine bit 183:
        # Quest rec534 sets bit 101.
        yield from wait_phase(7, "moon_entry")
        chunk, grid = 186, 11
        event("moon_entry_tiles", tiles=True)
        yield from talk_session(
            373, [(3, "moon_quest"), (3, "moon_quest_repeat")],
            "moonpriest")
        shot("end")
        event("end")

    def program_woman28():
        # Anchor 76 (template 443, spawn 28) or control
        # anchor 292 (template 440, spawn 27): observe the
        # spawn at entry, TALK greeting, then Buy (TALK
        # menu index 5, submenu 5) with real pads.
        template = 440 if kind == "woman28control" else 443
        for _ in range(240):
            yield ""
        shot("entry")
        event("entry", tiles=True)
        yield from dismiss("entry_dismissed")
        if not (yield from talk_greeting(template, "woman")):
            shot("end")
            event("end")
            return
        # Second session: C-select again, Down to index 5
        # = Buy, B pick; observe the shop submenu / texts,
        # then C/A dismiss attempts. Menu-index movement is
        # the test that greeting boxes are cleared, as in
        # talk_session.
        facing = None
        for _attempt in range(6):
            facing = yield from approach(template, "woman_buy")
            if facing is None:
                break
            yield from tap("C", 20, 300)
            if w(md.ram(), 0xFF00AC) != 0:
                break
            # C scan missed (the twin wandered): retry, as
            # talk_greeting does.
            event("buy_select_missed")
            yield from dismiss("buy_missed_dismissed")
            facing = None
        if facing is not None:
            shot("buy_greeting")
            event("buy_greeting")
            for _attempt in range(12):
                cur = int(md.ram()[0xBB72])
                if cur == 5:
                    break
                for _ in range((5 - cur) % 11):
                    yield from tap("D", 6, 90)
                if int(md.ram()[0xBB72]) == 5:
                    break
                yield from tap("A", 20, 150)
                yield from tap("A", 20, 150)
            shot("buy_selected")
            event("buy_selected")
            yield from tap("B", 20, 300)
            shot("buy_open")
            event("buy_open")
            for _ in range(600):
                yield ""
            shot("buy_idle")
            event("buy_idle")
            yield from dismiss("buy_dismissed")
        shot("end")
        event("end")

    log, last, entry_at, done_r = [], None, None, None
    seen_texts = []
    gen = None
    for f in range(max_frames):
        r = md.ram()
        phase = int(r[0xD800])
        if phase >= 1 and entry_at is None:
            entry_at = f
            gen = (program_idchest() if kind == "idchest" else
                   program_lenny() if kind == "lenny" else
                   program_fezzikring() if kind == "fezzikring" else
                   program_fezzikwalk() if kind == "fezzikwalk" else
                   program_fezzikvictory()
                   if kind == "fezzikvictory" else
                   program_sungem() if kind == "sungem" else
                   program_sunplatform()
                   if kind == "sunplatform" else
                   program_moongem() if kind == "moongem" else
                   program_sunpriest() if kind == "sunpriest" else
                   program_moonpriest() if kind == "moonpriest"
                   else program_medsup() if kind == "medsup"
                   else program_passpickup()
                   if kind == "passpickup"
                   else program_sparta() if kind == "sparta"
                   else program_woman28()
                   if kind in ("woman28", "woman28control")
                   else program_flipstone())
        buf = s(r, 0xFFBB86)
        if buf and (not seen_texts or seen_texts[-1] != buf):
            seen_texts.append(buf)
        idx = w(r, 0xFFC324)
        slot = 0xFFBC94 + (idx % 8) * 210
        st = (phase, buf, idx, w(r, slot), s(r, slot + 10),
              bytes(r[0xC326:0xC326 + 26]).hex(), w(r, 0xFF0E98),
              w(r, 0xFF0E92), twin_xy(r),
              tuple(bit(r, n) for n in (22, 23, 88, 89, 90, 91, 92, 97, 98, 99, 100, 101, 102, 132, 133,
                                        134, 135, 136, 174, 182, 183)),
              (w(r, 0xFFC384) << 16) | w(r, 0xFFC386),
              w(r, 0xFF0110), w(r, 0xFF02A0), int(r[0x02A5]),
              cell_tile(r, 3, 3),
              bytes(r[0xC33E:0xC33E + 12]).hex(), w(r, 0xFF00AC),
              int(r[0xA7F8]), int(r[0xBB72]))
        if st != last:
            log.append({"frame": f, "phase": phase, "loc": st[6],
                        "locword": "%04X" % st[7], "twin_xy": st[8],
                        "bits": list(st[9]),
                        "cell33_tile": st[14],
                        "inv_bitmaps": st[15], "menu": st[17],
                        "menu_idx": st[18],
                        "ring_idx": idx, "slot_arg0": "%04X" % st[3],
                        "slot_text": st[4], "buf": buf,
                        "ptr": "%06X" % st[10],
                        "dialog_lock": "%04X" % st[11],
                        "sel02a0": st[12], "opt02a5": st[13],
                        "event_bitmap": st[5]})
            last = st
        if entry_at is None:
            md.step(pads[f] if f < len(pads) else "")
            continue
        try:
            pad = next(gen)
        except StopIteration:
            done_r = bytes(r)
            break
        if phase == 5:
            done_r = bytes(r)
            break
        md.step(pad)
    r = done_r if done_r is not None else md.ram()
    bitmaps = {}
    for name, off in (("pre_entry", 0xD820), ("post_entry", 0xD840),
                      ("after_reentry", 0xD860),
                      ("after_second_reentry", 0xD880)):
        bm = bytes(r[off:off + 26])
        bitmaps[name] = {"event_bitmap": bm.hex(),
                         "bits": {n: (bm[n >> 3] >> (n & 7)) & 1
                                  for n in (22, 23, 88, 89, 90, 91, 92, 97, 98, 99, 100, 101, 102, 132, 133, 134, 135,
                                  136, 174, 182, 183)}}
    bm = bytes(r[0xC326:0xC326 + 26])
    bitmaps["final"] = {"event_bitmap": bm.hex(),
                        "bits": {n: bit(r, n)
                                 for n in (22, 23, 88, 89, 90, 91, 92, 97, 98, 99, 100, 101, 102, 132, 133, 134, 135,
                                  136, 174, 182, 183)}}
    ring = []
    for i in range(8):
        slot = 0xFFBC94 + i * 210
        ring.append({"slot": i, "arg0": "%04X" % w(r, slot),
                     "arg1": "%04X" % w(r, slot + 6),
                     "arg2": "%04X" % w(r, slot + 8),
                     "text": s(r, slot + 10)})
    final = {"frames": md.n, "phase": int(r[0xD800]),
             "timeout_flag": w(r, 0xFFD812), "entry_at": entry_at,
             "kind": kind, "grant_flip": grant_flip,
             "clear_bit23": clear_bit23, "set_bit100": set_bit100,
             "grant_gems": grant_gems, "unforged": unforged,
             "grant_key": grant_key, "set_bit101": set_bit101,
             "grant_medsup": grant_medsup,
             "set_bit183": set_bit183,
             "grant_pass": grant_pass,
             "clear_bit102": clear_bit102,
             "chain_guard": chain_guard,
             "grant_note": grant_note,
             "woman28_static_sweep": (
                 woman28_static_sweep(rom_bytes, check_md5=False)
                 if kind in ("woman28", "woman28control")
                 else None),
             "sunplatform_static_sweep": (
                 sunplatform_static_sweep(rom_bytes,
                                          check_md5=False)
                 if kind == "sunplatform" else None),
             "pass1111_count_pre": w(r, 0xFFD904),
             "pass1111_count_post_forge": w(r, 0xFFD906),
             "medsup858_count_pre": w(r, 0xFFD8F8),
             "sunkey778_count_pre": w(r, 0xFFD8FA),
             "note1112_count_pre": w(r, 0xFFD8FC),
             "medsup858_count_post_forge": w(r, 0xFFD8FE),
             "sunkey778_count_post_forge": w(r, 0xFFD900),
             "note1112_count_post_forge": w(r, 0xFFD902),
             "fezzik342_slot_second_reentry": w(r, 0xFFD8B4),
             "ring650_count_second_reentry": w(r, 0xFFD8B6),
             "sgem859_count_second_reentry": w(r, 0xFFD8B8),
             "mgem860_count_second_reentry": w(r, 0xFFD8BA),
             "enemy_reward": "%04X" % w(r, 0xFFC410),
             "battle_gold_total": w(r, 0xFFC40C),
             "battle_xp_total": w(r, 0xFFC40E),
             "battle_won_flag": w(r, 0xFFC40A),
             "party": [{"slot": i,
                        "char": w(r, 0xFF0E82 + 2 * i),
                        "xp": w(r, 0xFF02B4 + 52 * (w(r, 0xFF0E82 + 2 * i) % 56) + 0x1A),
                        "hp": w(r, 0xFF02B4 + 52 * (w(r, 0xFF0E82 + 2 * i) % 56) + 0x1C),
                        "gold": w(r, 0xFF02B4 + 52 * (w(r, 0xFF0E82 + 2 * i) % 56) + 0x2A)}
                       for i in range(6)],
             "sgem859_count_pre": w(r, 0xFFD8A0),
             "sgem859_count_post_forge": w(r, 0xFFD8A2),
             "sgem859_count_after_reentry": w(r, 0xFFD8A4),
             "mgem860_count_pre": w(r, 0xFFD8A6),
             "mgem860_count_post_forge": w(r, 0xFFD8A8),
             "mgem860_count_after_reentry": w(r, 0xFFD8AA),
             "fezzik342_slot": w(r, 0xFFD8AC),
             "fezzik_twin_slot": w(r, 0xFFD8AE),
             "fezzik_twin_portrait": w(r, 0xFFD8B0),
             "fezzik342_slot_after_reentry": w(r, 0xFFD8B2),
             "ptr": "%06X" % ((w(r, 0xFFC384) << 16)
                              | w(r, 0xFFC386)),
             "leader_xp": w(r, 0xFF02B4
                            + 52 * (w(r, 0xFF02B2) % 56) + 0x1A),
             "leader": w(r, 0xFFD80C), "selector": w(r, 0xFFD810),
             "id_count_pre": w(r, 0xFFD8C8),
             "id_count_post_forge": w(r, 0xFFD8CA),
             "flip_count_pre": w(r, 0xFFD8CC),
             "flip_count_post_forge": w(r, 0xFFD8CE),
             "map_count_pre": w(r, 0xFFD8D8),
             "map_count_post_forge": w(r, 0xFFD8DA),
             "id_count_after_reentry": w(r, 0xFFD8D0),
             "flip_count_after_reentry": w(r, 0xFFD8D2),
             "map_count_after_reentry": w(r, 0xFFD8D4),
             "ring650_count_pre": w(r, 0xFFD8DC),
             "ring650_count_post_forge": w(r, 0xFFD8DE),
             "ring650_count_after_reentry": w(r, 0xFFD8D6),
             "leader_ring_word": "%04X" % w(
                 r, 0xFF02B4 + 52 * (w(r, 0xFF02B2) % 56) + 0x2E),
             "inv_bitmaps_pre": bytes(r[0xD8E0:0xD8E0 + 12]).hex(),
             "inv_bitmaps_post_forge": bytes(r[0xD8EC:0xD8EC + 12]).hex(),
             "loc": w(r, 0xFF0E98), "locword": "%04X" % w(r, 0xFF0E92),
             "bits": {n: bit(r, n)
                      for n in (22, 23, 88, 89, 90, 91, 92, 97, 98, 99, 100, 101, 102, 132, 133, 134, 135,
                                  136, 174, 182, 183)},
             "cell33_tile": cell_tile(r, 3, 3),
             "twin_xy": twin_xy(r), "chars": chars(r),
             "seen_texts": seen_texts}
    (out_dir / f"{stem}_log.json").write_text(
        json.dumps({"final": final, "bitmaps": bitmaps, "ring": ring,
                    "events": events, "log": log}, indent=1))
    print(stem, {k: v for k, v in final.items()
                 if k not in ("seen_texts", "chars")})
    for name, bm2 in bitmaps.items():
        print(name, bm2)
    for e in events:
        print("event", {k: v for k, v in e.items() if k != "chars"})
    for t in seen_texts:
        print("text:", repr(t))
    for e in ring:
        if e["text"]:
            print("ring", e["slot"], "arg0", e["arg0"], repr(e["text"]))
    return final


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case", type=int, nargs="?", default=None,
                    choices=sorted(CASES))
    ap.add_argument("--rom", default=str(REPO / "rop-original.gen"))
    ap.add_argument("--out", default="/tmp/cutscene_probe")
    ap.add_argument("--set-event-bit", type=int, default=None,
                    help="set this $FFC326 event bit when arming (conditional probe)")
    ap.add_argument("--script", type=lambda x: int(x, 0), default=None,
                    help="override script start address (segment probe)")
    ap.add_argument("--freeze", type=lambda x: int(x, 0), default=None,
                    help="override freeze address (segment probe)")
    ap.add_argument("--fiver-leave", action="store_true",
                    help="live-prove dialogue event 324 setting bit 174 "
                         "(no case; see module docstring)")
    ap.add_argument("--tutu-greeting", action="store_true",
                    help="live-prove Tutu's topic-10 greeting at anchor "
                         "391 (no case; see module docstring)")
    ap.add_argument("--tutu-walk", action="store_true",
                    help="normal-play walk + C (TALK) select Tutu at "
                         "anchor 391 (no case; see module docstring)")
    ap.add_argument("--tutu-select", action="store_true",
                    help="as --tutu-greeting but call shipped "
                         "combat_select_unit instead of forging topic 10")
    ap.add_argument("--fiver-walk", action="store_true",
                    help="normal-play walk + TALK cursor to City + "
                         "Yes at anchor 249 (no case; see docstring)")
    ap.add_argument("--fiver-city", action="store_true",
                    help="as --fiver-leave but select TALK>City via "
                         "verb_exec instead of forging topic 24, then "
                         "re-enter anchor 249 (see module docstring)")
    ap.add_argument("--yoppa-walk", action="store_true",
                    help="normal-play walk + C (TALK) select Yoppa at "
                         "anchor 195 (no case; plain = absent control, "
                         "--set-event-bit 139 = conditional spawn; "
                         "see module docstring)")
    ap.add_argument("--yoppa-victory", action="store_true",
                    help="forged-stat (Buc HP 140, enemy HP 5) Yoppa battle "
                         "victory + ring grant + re-entry probe; "
                         "implies bit 139 (see module docstring)")
    ap.add_argument("--keef-walk", action="store_true",
                    help="normal-play walk + TALK cursor to Show "
                         "(topic 9) at anchor 308 (no case; plain = "
                         "no-leaf control, --grant-leaf = forged "
                         "code-856 grant; see module docstring)")
    ap.add_argument("--grant-leaf", action="store_true",
                    help="with --keef-walk: grant code 856 via shipped "
                         "inv_apply_resource before entry (forged)")
    ap.add_argument("--leaf-walk", action="store_true",
                    help="normal-play sensor-puzzle solve + B at the "
                         "leaf cell (17,17) at anchor 401, twice "
                         "(grant + repeat; see module docstring)")
    ap.add_argument("--darius-walk", action="store_true",
                    help="normal-play walk north + C (TALK) select "
                         "Darius at anchor 392 / room 170 (no case; "
                         "plain = bit 144 init-SET spawn, "
                         "--clear-event-bit 144 = absent control; "
                         "see module docstring)")
    ap.add_argument("--darius-victory", action="store_true",
                    help="forged-stat (Buc HP 500, enemy HP 1) Darius "
                         "battle victory + re-entry + north walk "
                         "probe (see module docstring)")
    ap.add_argument("--clear-event-bit", type=int, default=None,
                    help="with --darius-walk: clear this $FFC326 "
                         "event bit before entry (conditional probe)")
    ap.add_argument("--leaf-reset", action="store_true",
                    help="toggle sensor 0 at anchor 401, exit to the "
                         "overworld via shipped transition(0,0,-1), "
                         "short vs long excursion, re-enter and read "
                         "sensor/door cells + chunk cache (see "
                         "module docstring)")
    ap.add_argument("--seal-use", action="store_true",
                    help="normal-play Holy Seal USE at anchor 392 / "
                         "room 170 via START>Inven>Items>H Seal "
                         "(no case; plain = control, --seal-rings "
                         "11 = conditional success; see docstring)")
    ap.add_argument("--seal-rings", type=int, default=None,
                    help="with --seal-use: forge leader ring bits "
                         "+$2E low N bits before entry (labelled)")
    ap.add_argument("--no-seal", action="store_true",
                    help="with --seal-use: skip the forged code-861 "
                         "grant (USE-list control)")
    ap.add_argument("--seal-chest", action="store_true",
                    help="normal-play Holy Seal chest at anchor 321 "
                         "(no case; plain = no-ID control, --grant-id "
                         "+ --lenny-rescued = full; see docstring)")
    ap.add_argument("--grant-id", action="store_true",
                    help="with --seal-chest: grant code 1113 Bandit "
                         "ID via shipped inv_apply_resource before "
                         "entry (forged)")
    ap.add_argument("--lenny-rescued", action="store_true",
                    help="with --seal-chest: set event bit 132 "
                         "(Lenny rescued) before entry (forged)")
    ap.add_argument("--id-chest", action="store_true",
                    help="normal-play Bandit ID chest ev135/136 at "
                         "anchor 303 (no case; plain = success, "
                         "arrival only forged; see docstring)")
    ap.add_argument("--lenny-rescue", action="store_true",
                    help="normal-play Lenny rescue chain rec145-149 "
                         "at anchor 90 (no case; plain = no-Flip-"
                         "Stone control, --grant-flip = full; "
                         "see docstring)")
    ap.add_argument("--flip-stone", action="store_true",
                    help="normal-play Flip Stone ev23 mode-5 "
                         "pickup at anchor 99 (no case; plain = "
                         "success, arrival only forged; "
                         "--clear-bit23 = no-spawn control; "
                         "see docstring)")
    ap.add_argument("--clear-bit23", action="store_true",
                    help="with --flip-stone: clear event bit 23 "
                         "before entry (forged control)")
    ap.add_argument("--fezzik-ring", action="store_true",
                    help="normal-play Ring of Perfection ev100 "
                         "mode-5 pickup at anchor 405 (no case; "
                         "plain = bit-100-clear control, "
                         "--set-bit100 = conditional pickup; "
                         "see docstring)")
    ap.add_argument("--set-bit100", action="store_true",
                    help="with --fezzik-ring: set event bit 100 "
                         "before entry, as case 6's op-11 leaves "
                         "it (forged)")
    ap.add_argument("--fezzik-walk", action="store_true",
                    help="normal-play walk + C (TALK) select Fezzik "
                         "at anchor 405, greeting 636 + case 6 "
                         "(no case; plain = lacks-a-gem branch, "
                         "--grant-gems = both-gems scene ending "
                         "into battle; see docstring)")
    ap.add_argument("--fezzik-victory", action="store_true",
                    help="both-gems scene + forged-stat battle "
                         "victory + same-run ring pickup attempt "
                         "+ repeat talk + re-entry checks at "
                         "anchor 405 (no case; gems forged; "
                         "see docstring)")
    ap.add_argument("--unforged", action="store_true",
                    help="with --fezzik-victory: no battle HP "
                         "hold (un-forged victory/death control)")
    ap.add_argument("--grant-gems", action="store_true",
                    help="with --fezzik-walk: grant codes 859+860 "
                         "Sun/Moon gems via shipped "
                         "inv_apply_resource before entry (forged)")
    ap.add_argument("--sun-gem", action="store_true",
                    help="normal-play Sun gem chest ev97/98 at "
                         "anchor 164 (no case; plain = locked "
                         "control, --grant-key = conditional "
                         "grant of code 859; see docstring)")
    ap.add_argument("--grant-key", action="store_true",
                    help="with --sun-gem/--sun-platform: grant "
                         "code 778 chest "
                         "key via shipped inv_apply_resource "
                         "before entry (forged)")
    ap.add_argument("--moon-gem", action="store_true",
                    help="normal-play Moon gem ev101 tile pickup "
                         "at anchor 158 (no case; plain = "
                         "bit-101-clear control, --set-bit101 = "
                         "conditional grant of code 860; see "
                         "docstring)")
    ap.add_argument("--set-bit101", action="store_true",
                    help="with --moon-gem: set event bit 101 "
                         "before entry, as dialogue rec534 "
                         "leaves it (forged)")
    ap.add_argument("--sun-priest", action="store_true",
                    help="normal-play Sun Priest dialogue "
                         "rec521-525 at anchor 164 nibble 2 "
                         "(no case; plain = no-MedSup control, "
                         "--grant-medsup = Show grants Sun Key "
                         "778; see docstring)")
    ap.add_argument("--grant-medsup", action="store_true",
                    help="with --sun-priest: grant code 858 "
                         "MedSup via shipped inv_apply_resource "
                         "before entry (forged)")
    ap.add_argument("--moon-priest", action="store_true",
                    help="normal-play Moon Priest dialogue "
                         "rec531-534 at anchor 158 nibble 2 "
                         "(no case; plain = note chain, bit 101 "
                         "clear, --set-bit183 = rec534 sets "
                         "bit 101; see docstring)")
    ap.add_argument("--set-bit183", action="store_true",
                    help="with --moon-priest: set event bit 183 "
                         "before entry, as the Sparta arena "
                         "chain leaves it (forged)")
    ap.add_argument("--medsup", action="store_true",
                    help="normal-play MedSup 858 dialogue "
                         "rec528/529 at anchor 114 nibble 2 "
                         "(no case; plain = no-pass guard "
                         "control, --grant-pass = guard passes "
                         "and Necromancer grants 858; see "
                         "docstring)")
    ap.add_argument("--grant-pass", action="store_true",
                    help="with --medsup: grant code 1111 pass "
                         "via shipped inv_apply_resource "
                         "before entry (forged)")
    ap.add_argument("--pass-pickup", action="store_true",
                    help="normal-play pass 1111 ev102 tile "
                         "pickup at anchor 298 (no case; plain "
                         "= success, arrival only forged; "
                         "--clear-bit102 = no-grant control; "
                         "--chain-guard = carry the obtained "
                         "pass to the anchor-114 guard/"
                         "Necromancer; see docstring)")
    ap.add_argument("--clear-bit102", action="store_true",
                    help="with --pass-pickup: clear event bit "
                         "102 before entry (forged control)")
    ap.add_argument("--chain-guard", action="store_true",
                    help="with --pass-pickup: after the "
                         "re-entry check, hook-transition to "
                         "anchor 114 with the obtained pass "
                         "(arrival forged, pass genuine)")
    ap.add_argument("--sparta", action="store_true",
                    help="normal-play Sparta arena chain at "
                         "anchor 322 (no case; plain = no-note "
                         "control, --grant-note = guard bit 90, "
                         "arena battles, King rec537 sets bit "
                         "183, chained to Moon Priest rec534 "
                         "bit 101; see docstring)")
    ap.add_argument("--grant-note", action="store_true",
                    help="with --sparta: grant code 1112 note "
                         "via shipped inv_apply_resource "
                         "before entry (forged)")
    ap.add_argument("--grant-flip", action="store_true",
                    help="with --lenny-rescue: grant code 900 Flip "
                         "Stone via shipped inv_apply_resource "
                         "before entry (forged)")
    ap.add_argument("--woman28", action="store_true",
                    help="normal-play spawn-table-28 Woman "
                         "template 443 at anchor 76 (no case; "
                         "arrival forged, TALK + Buy real pads; "
                         "see docstring)")
    ap.add_argument("--woman28-control", action="store_true",
                    help="sibling-shop control: template 440 "
                         "spawn 27 at anchor 292, no template "
                         "443 (see docstring)")
    ap.add_argument("--sun-platform", action="store_true",
                    help="normal-play Sun temple lava-platform "
                         "walk attempts at anchor 164 nibble 1 "
                         "(no case; plain = no key, --grant-key "
                         "= labelled Sun Key 778; no position "
                         "forge; see docstring)")
    ap.add_argument("--sun-platform-sweep", action="store_true",
                    help="run only the exhaustive static sweep "
                         "for the Sun platform and print it "
                         "as JSON")
    ap.add_argument("--woman28-sweep", action="store_true",
                    help="run only the exhaustive static sweep "
                         "for spawn 28 and print it as JSON")
    ap.add_argument("--overland195", action="store_true",
                    help="plain-ROM on-foot overland probe: "
                         "choke hold + Academy/shop anchor "
                         "entry + Mind depot Buy (no case; "
                         "see module docstring)")
    ap.add_argument("--overland-sweep", action="store_true",
                    help="run only the exhaustive static sweep "
                         "for overland arrival and print it "
                         "as JSON")
    ap.add_argument("--overland-variant", default=None,
                    choices=["choke", "academy", "shop"],
                    help="internal: single --overland195 run")
    ap.add_argument("--vessel", action="store_true",
                    help="vessel-arrival probe: plain DragSt "
                         "purchase + bit-0 gate control, and "
                         "labelled gateforge Dragon flight "
                         "to anchor 195 (no case; see "
                         "docstring)")
    ap.add_argument("--vessel-sweep", action="store_true",
                    help="run only the exhaustive static sweep "
                         "for vessel arrival and print it "
                         "as JSON")
    ap.add_argument("--vessel-variant", default=None,
                    choices=["plain", "gateforge"],
                    help="internal: single --vessel run")
    ap.add_argument("--bit0-story", action="store_true",
                    help="un-forged story progression "
                         "through Thalmus-death bit-0 "
                         "clear + DragSt USE (no case; "
                         "see docstring)")
    ap.add_argument("--dragon249", action="store_true",
                    help="un-forged Dragon arrival at a "
                         "remainder anchor after the "
                         "bit-0 story (no case; see "
                         "docstring)")
    ap.add_argument("--dragon-target", type=int,
                    default=249, choices=[57, 249, 308, 391, 392, 401, 405],
                    help="anchor for --dragon249")
    ap.add_argument("--dragon-sweep", action="store_true",
                    help="run only the static sweep for "
                         "Dragon arrival and print it "
                         "as JSON")
    ap.add_argument("--anchor405-sweep", action="store_true",
                    help="run only the static sweep for "
                         "anchor-405 stand-on entry and "
                         "print it as JSON")
    ap.add_argument("--topic38", action="store_true",
                    help="topic-38 caller origin: bit-0 "
                         "story with TALK -> Job at "
                         "Algoro instead of Fight "
                         "(no case; see docstring)")
    ap.add_argument("--topic38-sweep", action="store_true",
                    help="run only the static sweep for "
                         "topic 38's caller origin and "
                         "print it as JSON")
    ap.add_argument("--knight-symbol", action="store_true",
                    help="Knight symbol + Slash join: "
                         "extend the anchor-57 run "
                         "through Scourge (anchor 50), "
                         "guard, treasury chest and "
                         "Hack Show, plain ROM "
                         "(see knight_static_sweep)")
    ap.add_argument("--knight-sweep", action="store_true",
                    help="run only the static sweep for "
                         "the Knight symbol chain and "
                         "print it as JSON")
    ap.add_argument("--spell-buy", action="store_true",
                    help="spell buying live: extend the "
                         "Knight-symbol run (Slash joined) "
                         "to the Knight spell merchant at "
                         "anchor 51 and the Sorc merchant "
                         "at anchor 53, with the Archer "
                         "merchant at anchor 54 as the "
                         "no-Feather refusal control, "
                         "plain ROM (see "
                         "spell_static_sweep)")
    ap.add_argument("--spell-sweep", action="store_true",
                    help="run only the static sweep for "
                         "spell buying and print it as "
                         "JSON")
    ap.add_argument("--spell-assign", action="store_true",
                    help="SPELLS-menu assignment live: "
                         "extend the --spell-buy run "
                         "with START -> Spells -> "
                         "discipline -> PICK selections "
                         "out of combat and in a "
                         "roaming battle, plain ROM "
                         "(see spell_assign_static_"
                         "sweep)")
    ap.add_argument("--spell-assign-sweep",
                    action="store_true",
                    help="run only the static sweep for "
                         "SPELLS-menu assignment and "
                         "print it as JSON")
    ap.add_argument("--feather-join", action="store_true",
                    help="Feather join live: extend the "
                         "Knight-symbol run (Slash "
                         "joined) west by Dragon to "
                         "Quill (anchor 100, Show "
                         "refusal control), Lenny "
                         "(anchor 90), Flip Stone "
                         "(anchor 99), map, Arrow "
                         "(anchor 85, Flower gate), "
                         "Archer symbol, Feather "
                         "joins slot 2, plain ROM "
                         "(see feather_static_sweep)")
    ap.add_argument("--feather-sweep", action="store_true",
                    help="run only the static sweep for "
                         "Feather's join chain and "
                         "print it as JSON")
    ap.add_argument("--recruit-sweep", action="store_true",
                    help="run only the static sweep for "
                         "party recruitment and print it "
                         "as JSON")
    ap.add_argument("--bit0-sweep", action="store_true",
                    help="run only the static sweep for "
                         "bit-0 story progression and "
                         "print it as JSON")
    a = ap.parse_args()
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    if a.sun_platform_sweep:
        print(json.dumps(
            sunplatform_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.woman28_sweep:
        print(json.dumps(
            woman28_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.overland_sweep:
        print(json.dumps(
            overland_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.overland195:
        run_overland195(a.rom, out_dir,
                        variant=a.overland_variant)
        return
    if a.vessel_sweep:
        print(json.dumps(
            vessel_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.vessel:
        run_vessel(a.rom, out_dir, variant=a.vessel_variant)
        return
    if a.topic38_sweep:
        print(json.dumps(
            topic38_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.topic38:
        run_bit0_story(a.rom, out_dir, topic38=True)
        return
    if a.knight_sweep:
        print(json.dumps(
            knight_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.spell_sweep:
        print(json.dumps(
            spell_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.spell_assign_sweep:
        print(json.dumps(
            spell_assign_static_sweep(
                Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.spell_assign:
        run_bit0_story(a.rom, out_dir, dragon_target=57,
                       knight_symbol=True,
                       spell_buy=True,
                       spell_assign=True)
        return
    if a.spell_buy:
        run_bit0_story(a.rom, out_dir, dragon_target=57,
                       knight_symbol=True,
                       spell_buy=True)
        return
    if a.feather_sweep:
        print(json.dumps(
            feather_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.feather_join:
        run_bit0_story(a.rom, out_dir, dragon_target=57,
                       knight_symbol=True,
                       feather_join=True)
        return
    if a.knight_symbol:
        run_bit0_story(a.rom, out_dir, dragon_target=57,
                       knight_symbol=True)
        return
    if a.recruit_sweep:
        print(json.dumps(
            recruit_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.bit0_sweep:
        print(json.dumps(
            bit0_static_sweep(Path(a.rom).read_bytes()),
            indent=2))
        return
    if a.anchor405_sweep:
        print(json.dumps(
            anchor405_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.dragon_sweep:
        print(json.dumps(
            dragon_arrival_static_sweep(
                Path(a.rom).read_bytes()), indent=2))
        return
    if a.dragon249:
        run_bit0_story(a.rom, out_dir,
                       dragon_target=a.dragon_target)
        return
    if a.bit0_story:
        run_bit0_story(a.rom, out_dir)
        return
    if a.tutu_greeting or a.tutu_select or a.tutu_walk:
        rom, stem = build_tutu_probe_rom(a.rom, out_dir,
                                         select=a.tutu_select,
                                         set_event_bit=a.set_event_bit,
                                         walk=a.tutu_walk)
        run_tutu_probe(rom, out_dir, stem, walk=a.tutu_walk)
        return
    if a.fiver_walk:
        rom, stem = build_fiver_walk_rom(a.rom, out_dir)
        run_fiver_walk(rom, out_dir, stem)
        return
    if a.yoppa_walk or a.yoppa_victory:
        rom, stem = build_yoppa_walk_rom(a.rom, out_dir,
                                         set_event_bit=a.set_event_bit,
                                         victory=a.yoppa_victory)
        run_yoppa_walk(rom, out_dir, stem,
                       max_frames=60000 if a.yoppa_victory else 30000,
                       victory=a.yoppa_victory)
        return
    if a.keef_walk:
        rom, stem = build_keef_walk_rom(a.rom, out_dir,
                                        grant_leaf=a.grant_leaf)
        run_keef_walk(rom, out_dir, stem)
        return
    if a.leaf_walk:
        rom, stem = build_leaf_walk_rom(a.rom, out_dir)
        run_leaf_walk(rom, out_dir, stem)
        return
    if a.darius_walk or a.darius_victory:
        rom, stem = build_darius_walk_rom(
            a.rom, out_dir, clear_event_bit=a.clear_event_bit,
            victory=a.darius_victory)
        run_darius_walk(rom, out_dir, stem, victory=a.darius_victory,
                        clear_event_bit=a.clear_event_bit)
        return
    if a.seal_use:
        rom, stem = build_seal_use_rom(a.rom, out_dir,
                                       rings=a.seal_rings,
                                       no_seal=a.no_seal)
        run_seal_use(rom, out_dir, stem, rings=a.seal_rings,
                     no_seal=a.no_seal)
        return
    if a.id_chest or a.lenny_rescue or a.flip_stone or a.fezzik_ring \
            or a.fezzik_walk or a.fezzik_victory or a.sun_gem \
            or a.moon_gem or a.sun_priest or a.moon_priest \
            or a.sun_platform \
            or a.medsup or a.pass_pickup or a.sparta \
            or a.woman28 or a.woman28_control:
        kind = ("idchest" if a.id_chest else
                "lenny" if a.lenny_rescue else
                "fezzikring" if a.fezzik_ring else
                "fezzikwalk" if a.fezzik_walk else
                "fezzikvictory" if a.fezzik_victory else
                "sungem" if a.sun_gem else
                "sunplatform" if a.sun_platform else
                "moongem" if a.moon_gem else
                "sunpriest" if a.sun_priest else
                "moonpriest" if a.moon_priest else
                   "medsup" if a.medsup else
                   "passpickup" if a.pass_pickup else
                   "sparta" if a.sparta else
                   "woman28" if a.woman28 else
                   "woman28control" if a.woman28_control
                   else "flipstone")
        rom, stem = build_prereq_rom(a.rom, out_dir, kind,
                                     grant_flip=a.grant_flip,
                                     clear_bit23=a.clear_bit23,
                                     set_bit100=a.set_bit100,
                                     grant_gems=a.grant_gems,
                                     unforged=a.unforged,
                                     grant_key=a.grant_key,
                                     set_bit101=a.set_bit101,
                                     grant_medsup=a.grant_medsup,
                                     set_bit183=a.set_bit183,
                                     grant_pass=a.grant_pass,
                                     clear_bit102=a.clear_bit102,
                                     chain_guard=a.chain_guard,
                                     grant_note=a.grant_note)
        run_prereq(rom, out_dir, stem, kind, grant_flip=a.grant_flip,
                   clear_bit23=a.clear_bit23,
                   set_bit100=a.set_bit100,
                   grant_gems=a.grant_gems, unforged=a.unforged,
                   grant_key=a.grant_key, set_bit101=a.set_bit101,
                   grant_medsup=a.grant_medsup,
                   set_bit183=a.set_bit183,
                   grant_pass=a.grant_pass,
                   clear_bit102=a.clear_bit102,
                   chain_guard=a.chain_guard,
                   grant_note=a.grant_note,
                   max_frames=260000 if a.sparta else
                   180000 if a.fezzik_victory
                   or a.chain_guard else 90000)
        return
    if a.seal_chest:
        rom, stem = build_seal_chest_rom(a.rom, out_dir,
                                         grant_id=a.grant_id,
                                         lenny=a.lenny_rescued)
        run_seal_chest(rom, out_dir, stem, grant_id=a.grant_id,
                       lenny=a.lenny_rescued)
        return
    if a.leaf_reset:
        roms = {}
        for mode in ("short", "long"):
            roms[mode], stem = build_leaf_reset_rom(
                a.rom, out_dir, short=(mode == "short"))
        run_leaf_reset(roms, out_dir, "probe_leafreset")
        return
    if a.fiver_leave or a.fiver_city:
        rom = build_fiver_probe_rom(a.rom, out_dir, city=a.fiver_city)
        run_fiver_probe(rom, out_dir, city=a.fiver_city)
        return
    if a.case is None:
        ap.error("case is required unless --fiver-leave/--fiver-city/"
                 "--tutu-greeting/--tutu-select/--tutu-walk")
    suffix = "" if a.set_event_bit is None else f"_bit{a.set_event_bit}"
    if a.script is not None:
        suffix += f"_s{a.script:06X}"
    rom = build_probe_rom(a.case, a.rom, out_dir, a.set_event_bit, suffix,
                          a.script, a.freeze)
    run_probe(a.case, rom, out_dir, suffix=suffix, freeze=a.freeze)


if __name__ == "__main__":
    main()
