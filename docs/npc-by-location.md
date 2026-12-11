# NPC locations, Rings of Power (Sega Mega Drive)

Per-location NPC spawn list, rendered from the original ROM. For each of the 455 locations (anchors 0 to 454), the NPC templates that spawn when the party enters, with template number, name, anchor number, and gates.

## Source

- Original ROM: `rop-original.gen`, MD5 `30c18fdbe2183f64702ae9f1a45d63f9` (verified before rendering).
- Placement table base: `$CF1AC`, 462 records of 24 bytes, ending at `$D1CFC`. Note: the often quoted offset `$CF1C0` is 20 bytes into the table, it is template 0 placement key word (`0x3001`), not the table base. The loader code indexes the table by `$CF1C0 + 24*i`, which is template `i` word at offset +20, so both namings describe the same table.
- Anchor table: `$D1D00`, 455 records of 10 bytes. Anchor `A` is the location id used by `world_enter_location`.
- Spawn table: `$CECF0`, 202 records of 6 bytes. Name table: `$CD430`, 396 entries of 16 bytes. Song table: `$D63E4`, 175 records of 4 bytes.
- Method: `world_enter_location` (`$03090A`) placement matching, implemented exactly as coded (see Table format below). Rendered by re-running the issue 280 render script (`tools/render_npc_by_location.py`) against the verified ROM, all 29 self-checks passed. The per-anchor render matches the landing-280 render except em/en dash cleanup; the header, the live-verified findings below, and the JSON companion are new.
- Generated: 2026-12-10.

## Table format (as decoded from the loader code)

Each placement record is 24 bytes, big-endian words, at `$CF1AC + 24*i` for template `i` (0 to 461):

- Words 0 to 5 (offsets 0 to 11): spawn list, six spawn-table (`$CECF0`) record indices, 0 means an empty slot. The NPC name comes from the first entry: spawn record, name index word, name table. A template can spawn a group of up to six NPCs.
- Word 6 (offset 12): `w12`, merchant id 0 to 35 (36 = sentinel, no merchant). Stored at char +0x20. See Placement field meanings below.
- Word 7 (offset 14): time gate. High byte `0xFF` means day-side only, spawns only while `$FF0E16` is 557 or less. High byte `0xFE` means night-side only, spawns only while `$FF0E16` is 558 or more. Anything else means always.
- Word 8 (offset 16): `home`, signed base attitude. Live attitude = clamp(home + (b18 x `$FF00C0`[w12]) / 100, -100, +100) at char +0x22. See Placement field meanings below.
- Byte 18: `b18`, influence % (weight in the attitude formula, and char +0x26). Byte 19: `b19`, level (char +0x00 bits 4-9). See Placement field meanings below.
- Word 10 (offset 20): placement key. Low 10 bits are the anchor id, bits 10 and 11 are the facing direction (0 to 3), bits 12 to 15 are the floor or variant nibble.
- Bytes 22 and 23: placement x and y inside the location.

Matching, per `world_enter_location` (`$03090A`, disassembly lines 42645 onward): for anchor `A = $FF0E92 & 0x3FF` and floor nibble `N = $FF0E92 >> 12`, a template spawns when its key low 10 bits equal `A` (branch 1) or equal the byte at `$D1CFC + 10*A` (branch 2, literal code behavior), AND its key bits 12 to 15 equal `N`. Then the gates apply: the kind-0 event-bit gate or the seen-ring gate, then the `sys_struct24_read` gate, then the word 7 time gate. The spawn call is `entity_spawn(1, -1, template, -1, 0, 0, 0)` followed by `npc_place_group(entity, x, y, direction)`.

Two more spawn paths exist and are listed separately below the per-anchor sections: the `world_tick` random pools (placement key low 10 bits 2 and 4, on placeholder anchors 2 and 4, so they never spawn on entry) and the location events of the third loop (kinds 1, 2, 3).

## Verification anchors (all pass)

- Anchor 347, template 398, Woman, dest 43, gate ev138 (initially SET). Mutation Woman, Mesa inn 2nd floor, event-138 gated. Confirmed from raw ROM bytes: template 398 key `0x495B`, anchor 347, nibble 4, spawn list [26] which resolves to Woman, placed at (3, 1).
- Anchor 392, template 424, Darius, dest 170, gate ev144 (initially SET). Confirmed from raw ROM bytes: template 424 key `0x3988`, anchor 392, nibble 3, spawn list [110, 114, 117, 127, 138, 143] which resolves to Darius plus five Nobodies, placed at (15, 9). The location event ev143 (kind 1, tile `0x112` plus bit at (15, 27)) is the Fount door tile.
- Anchor 125, Kaos, dest 88, chunk 165. Confirmed present in the render with four branch-1 templates (136 to 139, all Nobody) and location event ev30 (kind 3, mode-5 spawn, code 1152).

## Live-verified findings (issue #273)

Live-verified findings, issue #273 (2026-11-24; probe logs in `scratch-273/`):

- **Branch 2 is literal, as rendered.** Entering anchor 170 spawns Rashiid-27 (branch 2) AND Rashiid-28 (branch 1), two Rashiids at (5,3); anchor 249 spawns Man-438/439, not 437; anchor 123 adds nothing via branch 2. `$FFC408` after entering 170 is 32 = the previous record's +7 byte, confirming the same literal read. (The double Rashiid at 170 is also issue #275 O3.)
- **Mode-5 (kind-3) entities are ground items, not people.** ev9/ev10 at anchor 30 (codes 768/66, +0x06 = $203/$207) render as a gold key at (4,3) and a red tablet at (11,4); ev100 (Ring 650, +0x06 = $202) renders as a gold key at (2,5) in anchor 405; ev85 (code 339, +0x06 = $207) renders as a red tablet at (3,6) in anchor 391. The kind-3 loop (`L030CCC`) checks only the event bit, no seen-ring check, so every entry re-spawns them: re-entering anchor 30 duplicates ev9/ev10 in the char table (slots 22/23 alongside 11/12).
- **Day/night clock.** `$FF0E16` advances 1 per `world_tick` (`$02155E`); measured live about 1 unit per 20 VBlank frames in-room (about 0.35 s), so a full 2400-unit cycle is about 14 min (DAY 558 to 2399, about 10.7 min, NIGHT 18 to 539, about 3.0 min). HUD TIME hour = (`$FF0E16`//100 + 10) mod 24, 12-hour: dusk (0) = 11 PM, dawn (540) = 4 AM.
- **Attitude / template bytes.** Template +16 is a SIGNED word (0xFFBA = -70); live attitude = clamp(home + b18% x `$FF00C0`[w12], -100, +100) stored at char +0x22. Char +0x20 is mode-dependent: mode-1 = w12, or `$FFC408` when w12==36 (live: Man-438/439 at anchor 249 show +0x20 = 32 = `$FFC408`). Template +19 feeds char **+0x00** bits 4-9 (level), not +0x18; +18 is the per-merchant influence % (char +0x26). See `docs/logic.md` section 1.

## Summary counts

- Locations (anchors 0 to 454): 455. Placement templates: 462, one anchor each, branch 1.
- Anchors with at least one branch-1 template: 188. Anchors with no branch-1 template: 267.
- Anchors with at least one NPC (branch 1 or branch 2): 401. Anchors with zero NPCs: 54.
- Branch-2 extra pairs (literal `$D1CFC` read): 472 across 274 anchors.
- Anchors with a placement NPC or a location event: 405. Anchors with nothing at all: 50.
- Floor-nibble distribution over templates: 0: 4, 1: 10, 2: 37, 3: 387, 4: 17, 5: 5, 6: 2. Nibble 3 is the normal floor.
- Time-gated templates: 14 day-side only (`0xFF`), 12 night-side only (`0xFE`).
- Bit-gated templates (kind-0 event): 49, one kind-0 event each. See the table below.
- Distinct spawn records used: 187 of 202. Distinct names used: 54.
- Multi-floor anchors (more than one nibble): 23.

## Known location names

Only four locations have pinned names in the project docs. Every other anchor is listed by number only, its name is unknown. The anchor record `msg` byte was tested 2026-12-10 and does NOT index location names; it is a greeting text, see the next section.

- Anchor 30: Academy classroom (dest 156)
- Anchor 125: Kaos
- Anchor 347: Mesa inn, 2nd floor (dest 43)
- Anchor 392: Fount of Heaven interior (dest 170)

## Greeting text (anchor msg byte)

Tested 2026-12-10. The anchor record `msg` byte (byte +5 of the 10-byte `$D1D00` record) is a dialog-corpus text record id, and the game shows it when the party enters a location. `npc_location_greet` (`$026076`) reads the current anchor's `msg` byte and passes it to `text_enqueue_message` as the record id, when `ram_location_mode` is 2 (in-location) and the leader's byte in the `$FF02DD` table (stride `$34`) is `$FF`; the location-entry path in `sys_struct52_flag_test` (`$0265BE`, `msg` read at `$02685C` after `world_location_transition`) does the same. `msg_queue_consume` (`$026CCA`) renders it through `tile_record_load` (`$011AE4`), which decodes the text record via `text_record_dispatch`. The `^` in the signpost texts is the in-game line break.

It does NOT name the location. Only 22 distinct `msg` values exist for 455 anchors, and the texts are descriptions, road signs, or place-type labels, not names. Several anchors carry a text that does not match their location: anchor 30 (Academy classroom) shows 29, "The Lobotomy Club sits atop Cogito Falls"; anchor 347 (Mesa inn, 2nd floor) shows 15, "Behind the waterfall is a hidden cave!"; anchor 392 (Fount of Heaven interior) shows 83, a road sign. The default value 26 ("This impressive structure is the Tower of Kaos") covers 128 anchors, including the placeholder records. So location names cannot be pinned from `msg`; the table below records what each anchor actually shows, as greeting text.

| msg | Anchors | Text |
| --- | --- | --- |
| 5 | 1: 398 | An Enchanter's Guild. |
| 14 | 9: 22, 51-52, 201, 217, 237, 317, 328, 382 | A dark cave. |
| 15 | 20: 19, 45, 58-59, 89, 111, 126, 140, 208-209, 234-235, 245, 290, 301, 309, 325, 340, 347, 379 | Behind the waterfall is a hidden cave! |
| 16 | 21: 50, 98-99, 114-120, 189-194, 355, 395, 397, 405-406 | A tall lighthouse guards the harbor entrance. |
| 18 | 23: 20, 44, 71-73, 88, 105, 113, 127, 145, 154, 197, 222, 244, 258, 284-285, 299, 316, 334, 338, 348, 380 | A center of civic government. |
| 19 | 40: 6-8, 34-35, 47, 60-63, 86-87, 109-110, 112, 128, 142, 198, 232-233, 241-242, 264-265, 269-271, 297, 302, 306, 323-324, 326-327, 339, 345-346, 359, 378, 404 | A secret temple hidden in the jungle. |
| 24 | 8: 57, 196, 214, 267, 321-322, 336, 407 | This is the Necromantic Academy -- a chill creeps up your spine. |
| 25 | 17: 16-17, 43, 77, 91, 108, 125, 146, 187, 195, 215, 246, 257, 272, 307, 337, 376 | The center entrance to this huge building leads to the Conjurors' Guild hall and the Library of Perfection. |
| 26 | 128: 0-5, 9-10, 28, 36-41, 46, 64-70, 92-97, 129-132, 143-144, 147-152, 155, 171-185, 188, 206-207, 212-213, 225-231, 247-252, 259-262, 273-283, 293-296, 310-315, 329-332, 342-343, 350-354, 360-365, 368-375, 402, 449-450 | This impressive structure is the Tower of Kaos. |
| 27 | 26: 11-15, 33, 75-76, 80-81, 106, 153, 186, 210-211, 223-224, 239-240, 291-292, 304-305, 333, 387-388 | This Temple is unqiue; it supports both Red Priests and Black Priests. |
| 28 | 10: 23, 54, 82-84, 202, 218, 263, 289, 383 | This is the world famous Drunken Dragon. |
| 29 | 10: 21, 30-32, 53, 200, 216, 236, 300, 381 | The Lobotomy Club sits atop Cogito Falls. The sign reads: "Come on in and lose your mind." |
| 30 | 9: 25, 55, 121-122, 204, 220, 287, 319, 386 | The dreaded Mines of Misery. |
| 31 | 13: 24, 56, 101-103, 203, 219, 238, 288, 320, 358, 384, 408 | A nice little restaraunt. |
| 32 | 11: 26, 137-139, 205, 221, 286, 318, 341, 349, 385 | The Great Cathedral of Nexus is the largest Temple in the world. It was built  on the spot where Nexus first appeared. |
| 33 | 9: 100, 156-157, 394, 396, 400-401, 403, 410 | This Citadel is the home of the Holy Order of Paladins of Nexus. |
| 71 | 7: 29, 49, 136, 170, 356, 366, 451 | Keep out, Belmont Residence: Private! |
| 73 | 2: 399, 409 | New Sparta - no one is welcome |
| 83 | 27: 18, 42, 48, 74, 85, 90, 104, 107, 123-124, 141, 199, 243, 255-256, 268, 298, 303, 308, 344, 357, 367, 377, 389-392 | Speed - 72 klicks south ^Cathedral - 55 north |
| 85 | 10: 27, 78-79, 133-135, 253-254, 266, 335 | Cathedral - 64 klicks west ^Perfection - 243 east |
| 86 | 3: 452-454 | Kaos - 235 klicks east^Perfection - 12 west^Fenopolis - 80 south |
| 89 | 51: 158-169, 393, 411-448 | Fenopolis - 105 north |
## Placement field meanings (w12, home, b18, b19)

Decoded 2026-12-10 from `entity_spawn` (`$023B84`) and `world_enter_location` (`$03090A`), reconciled with the live-verified findings in issue #273 and the merchant-attitude table in `docs/save.md`. `world_enter_location` passes no placement fields to `entity_spawn`: it calls `entity_spawn(1, -1, template, -1, 0, 0, 0)`, and `entity_spawn` reads the template record itself at `$CF1AC + 24*template`.

- `w12` (word 6, offset 12): merchant id, 0 to 35, stored at char +0x20 (`$023D94`). It indexes the persistent 36-word merchant-attitude table `$FF00C0` (see `docs/save.md`). The sentinel value 36 (`$24`) means no merchant: char +0x20 takes `$FFC408` instead (`$023DA8`). `$FFC408` is set by `world_enter_location` on branch-2 matches (`$030B52`) from the previous anchor record's +7 byte, so its value depends on the entry path. 39 of 462 templates use 36; 81 use 34 (the most common id; CAMP's attitude recovery skips entry 34). Merchant id 32 is the Commerce merchant (price doubling in `$2EA92`).
- `home` (word 8, offset 16, signed): base attitude. Live attitude at spawn is clamp(home + (b18 x `$FF00C0`[w12]) / 100, -100, +100), stored at char +0x22 (`$023DE0`-`$023E7A`). Range over templates: -90 to 100, in steps of 10 (plus 0 and 5).
- `b18` (byte 18): influence %, two uses in `entity_spawn`. It is the percentage weight in the attitude formula above (`$023E04`), and it is stored at char +0x26 (`$023EC6`) as the per-point rate for later attitude adjustments: `$02CE74` moves a `$FF00C0` entry by (char +0x26 x delta) / 100. Values over templates: 0 (6), 5 (7), 10 (59), 40 (118), 60 (9), 70 (8), 80 (36), 90 (176), 100 (41), and 232 (2: templates 21 and 185, both Ak Thul; the code reads the byte unsigned, so 232% weight).
- `b19` (byte 19): level. At spawn, when the spawn arg is -1 (the `world_enter_location` path), char +0x00 bits 4-9 take `b19 << 4` (`$023C88`); `npc_leader_init` (`$02548E`) does the same for the leader. In `world_tick`'s random-spawn pool (`$021BD0`-`$021C86`), a level-5 template can score 0 (only when the 0-999 roll is 0; any other template re-rolls 0-499 instead), and the winner's level feeds `entity_spawn` as the level arg: 5 stays 5, anything else becomes 11. Values over templates: 0 (1: template 0, Buc only), 2 (241), 5 (87), 11 (110), 12 (19), 13 (2), 17 (2).

## Event-gated spawns (kind-0 event gate)

These 49 templates spawn only when their event bit is set in `$FFC326`, or through the seen-ring gate. Initial state comes from `shop_merchant_scan`: SET means the bit starts set, CLEAR means it starts clear and needs its setter. The two pinned cases are ev138 (Mutation Woman) and ev144 (Darius).

| Template | Name | Anchor | Nibble | Event | Initial |
| --- | --- | --- | --- | --- | --- |
| 1 | Thalmus | 30 | 3 | ev0 | SET |
| 3 | Roakus | 30 | 3 | ev1 | SET |
| 92 | Red Beard | 61 | 3 | ev122 | SET |
| 75 | Slash | 57 | 3 | ev13 | SET |
| 333 | MR. Belmont | 321 | 3 | ev131 | CLEAR |
| 334 | Lenny | 321 | 3 | ev132 | CLEAR |
| 329 | MR. Belmont | 303 | 4 | ev133 | SET |
| 398 | Woman | 347 | 4 | ev138 | SET |
| 193 | Yoppa | 195 | 3 | ev139 | CLEAR |
| 91 | Nobody | 50 | 2 | ev14 | SET |
| 424 | Darius | 392 | 3 | ev144 | SET |
| 349 | Mean Dean | 47 | 3 | ev147 | SET |
| 350 | Nobody | 407 | 3 | ev149 | SET |
| 351 | Nobody | 407 | 4 | ev151 | SET |
| 353 | Abattoir | 407 | 5 | ev153 | SET |
| 354 | Motarin | 400 | 1 | ev159 | SET |
| 5 | Imino | 30 | 3 | ev2 | SET |
| 115 | Feather | 100 | 0 | ev21 | SET |
| 102 | Lenny | 90 | 3 | ev22 | SET |
| 124 | Nobody | 104 | 2 | ev28 | SET |
| 119 | Mortimer | 103 | 3 | ev29 | SET |
| 6 | Yoppa | 43 | 3 | ev3 | SET |
| 149 | Obliky | 112 | 4 | ev31 | SET |
| 148 | Xylotyl | 123 | 6 | ev32 | CLEAR |
| 138 | Nobody | 125 | 3 | ev33 | CLEAR |
| 150 | Nobody | 112 | 3 | ev38 | SET |
| 7 | Fezzik | 34 | 3 | ev4 | SET |
| 159 | Alexi | 137 | 3 | ev41 | SET |
| 175 | Nobody | 155 | 3 | ev44 | SET |
| 176 | Nobody | 156 | 3 | ev46 | SET |
| 8 | Darius | 34 | 3 | ev5 | SET |
| 218 | Fiver | 249 | 3 | ev53 | SET |
| 213 | Shmup | 214 | 3 | ev54 | SET |
| 4 | Roakus | 47 | 3 | ev6 | CLEAR |
| 226 | Sarah | 180 | 3 | ev60 | SET |
| 228 | Bob | 183 | 3 | ev61 | SET |
| 229 | Hideous | 188 | 3 | ev62 | SET |
| 232 | Nobody | 194 | 3 | ev64 | SET |
| 240 | Imino | 267 | 3 | ev69 | SET |
| 20 | Algoro | 46 | 3 | ev7 | SET |
| 241 | Imino | 267 | 2 | ev70 | SET |
| 394 | Man | 336 | 4 | ev73 | CLEAR |
| 320 | Guardian | 357 | 3 | ev76 | SET |
| 389 | Tutu | 391 | 6 | ev79 | SET |
| 390 | Tutu | 391 | 5 | ev80 | CLEAR |
| 313 | Nobody | 322 | 3 | ev91 | SET |
| 314 | Nobody | 322 | 3 | ev92 | SET |
| 297 | Man | 309 | 4 | ev95 | SET |
| 342 | Fezzik | 405 | 2 | ev99 | SET |

## Per-anchor list

Anchor `A` below is the `$D1D00` record index. `dest` is the record byte at +4 (the room and song-table index). `chunk` is 77 plus dest. The song record gives the party entry position. Branch 1 is the direct key match, branch 2 is the literal `$D1CFC` byte match. `time` is the word 7 gate, `gate` is the kind-0 event gate or the seen-ring gate. `spawnlist` lists the spawn-table records the template brings in, with resolved names.
## Anchor 1, key (999,999) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl   0 Buc        nib 3 dir 0 ( 5, 5) home   0 w12  1 time:always gate:seen-ring spawnlist[1]=Buc b18 0 b19 0
- tmpl  29 Woman      nib 3 dir 0 (99,99) home  90 w12 32 time:always gate:seen-ring spawnlist[27,27]=Woman+Woman b18 90 b19 13
- tmpl 425 Nobody     nib 3 dir 0 ( 5, 5) home   0 w12  1 time:always gate:seen-ring spawnlist[201]=Nobody b18 0 b19 2
## Anchor 2, key (999,999) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl  30 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  31 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  32 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  33 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[50,44]=Man+Nobody b18 40 b19 5
- tmpl  34 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[54,47,55,53]=Man+Nobody+Man+Man b18 40 b19 5
- tmpl  35 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[57,48,56,54,55,53]=Man+Nobody+Man+Man+Man+Man b18 40 b19 5
## Anchor 4, key (999,999) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl  36 Nobody     nib 3 dir 0 (91, 0) home 65466 w12 34 time:always gate:seen-ring spawnlist[161,161,161,161]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  37 Nobody     nib 3 dir 0 (91, 2) home 65466 w12 34 time:always gate:seen-ring spawnlist[162,162,162,161]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  38 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,162,162,162]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  39 Nobody     nib 3 dir 0 (91, 2) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,162,162,162,161]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  40 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,163,163,162,162,161]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  41 Nobody     nib 3 dir 0 (90, 1) home  70 w12 31 time:always gate:seen-ring spawnlist[162,162,162]=Nobody+Nobody+Nobody b18 40 b19 2
- tmpl  42 Man        nib 3 dir 0 (99, 1) home  40 w12 19 time:always gate:seen-ring spawnlist[21,21]=Man+Man b18 40 b19 5
- tmpl  43 Man        nib 3 dir 0 (99, 1) home  40 w12 14 time:always gate:seen-ring spawnlist[22,64,64]=Man+Man+Man b18 40 b19 5
- tmpl  44 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[175,175,178,178]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  45 Nobody     nib 3 dir 0 (99, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[176,176,179,179,178]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  46 Nobody     nib 3 dir 0 (99, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[177,177,180,180,179]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  47 Man        nib 3 dir 0 (91, 0) home 65466 w12 34 time:always gate:seen-ring spawnlist[50,50]=Man+Man b18 40 b19 5
- tmpl  48 Man        nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[51,51,51,51]=Man+Man+Man+Man b18 40 b19 5
- tmpl  49 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[54,52,52,52,9]=Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  50 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[54,55,53,53,52,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  51 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[56,54,55,54,55,53]=Man+Man+Man+Man+Man+Man b18 40 b19 5
- tmpl  52 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,56,54,55,53,9]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  53 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,57,56,54,55,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  54 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,55,55,55,55,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  55 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[81,81]=Man+Man b18 40 b19 5
- tmpl  56 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,81,81]=Man+Man+Man b18 40 b19 5
- tmpl  57 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[79,79]=Man+Man b18 40 b19 5
- tmpl  58 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[81,81,80]=Man+Man+Man b18 40 b19 5
- tmpl  59 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,81,81,80]=Man+Man+Man+Man b18 40 b19 5
- tmpl  60 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,82,81,81]=Man+Man+Man+Man b18 40 b19 5
- tmpl  61 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[83,82,81,81]=Man+Man+Man+Man b18 40 b19 5
- tmpl  62 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[83,83,82,82,81,81]=Man+Man+Man+Man+Man+Man b18 40 b19 5
- tmpl  63 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[84]=Nobody b18 40 b19 5
- tmpl  64 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[84,84]=Nobody+Nobody b18 40 b19 5
- tmpl  65 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[85,84,84]=Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  66 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[85,85]=Nobody+Nobody b18 40 b19 5
- tmpl  67 Wyvern     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[88]=Wyvern b18 40 b19 5
- tmpl  68 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[89,89,88]=Nobody+Nobody+Wyvern b18 40 b19 5
- tmpl  69 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[89,89,89,88,88,88]=Nobody+Nobody+Nobody+Wyvern+Wyvern+Wyvern b18 40 b19 5
- tmpl  70 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[91,89,89,89,89,88]=Nobody+Nobody+Nobody+Nobody+Nobody+Wyvern b18 40 b19 5
- tmpl  71 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[91,90,90,89,89,89]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  72 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[92,91,91,90,90,89]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  73 Nobody     nib 3 dir 0 (99, 2) home 65476 w12 34 time:always gate:seen-ring spawnlist[189,189,189]=Nobody+Nobody+Nobody b18 40 b19 5
## Anchor 6, key (999,999) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 7, key (999,999) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 8, key (999,999) dest 72 msg 19 chunk 149 (11x11) | party enters at song rec 72: (3,10) dir 0 song 9
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 433 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 434 Man        nib 3 dir 2 ( 8, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 435 Woman      nib 3 dir 1 ( 1, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[37]=Woman b18 40 b19 11
- tmpl 436 Woman      nib 3 dir 3 ( 9, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 9, key (999,999) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 10, key (999,999) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 11, key (999,999) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 12, key (999,999) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 444 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[30]=Woman b18 60 b19 2
## Anchor 13, key (999,999) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 445 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[27]=Woman b18 60 b19 2
## Anchor 14, key (999,999) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 442 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[29]=Woman b18 60 b19 11
## Anchor 15, key (999,999) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 16, key (999,999) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 17, key (999,999) dest 63 msg 25 chunk 140 (11x11) | party enters at song rec 63: (5,1) dir 2 song 3
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 448 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39,39]=Nobody+Nobody+Nobody b18 100 b19 2
## Anchor 18, key (999,999) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 19, key (999,999) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
### Branch 1, floor nibble 4
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 20, key (999,999) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 23, key (999,999) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 24, key (999,999) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 25, key (999,999) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 26, key (999,999) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 27, key (999,999) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 28, key (999,999) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl 461 Man        nib 3 dir 2 ( 5, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[20]=Man b18 40 b19 11
## Anchor 29, key (999,999) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
**Placeholder (999,999), unreachable as $FF0E92 in normal play. Templates listed here spawn only via branch 2 at other anchors, or via the world_tick pools (low10 2/4).**
### Branch 1, floor nibble 3
- tmpl  27 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2
## Anchor 30, key (116,113) dest 156 msg 29 chunk 233 (32x32) | party enters at song rec 156: (29,16) dir 3 song 13
### Branch 1, floor nibble 3
- tmpl   1 Thalmus    nib 3 dir 3 ( 9,17) home  70 w12  2 time:always gate:ev0(init:SET clearer=Buc intro script op-11 $1A1D8 (b3=0)) spawnlist[94]=Thalmus b18 80 b19 2
- tmpl   2 El Gripa   nib 3 dir 1 (12,13) home  60 w12  2 time:always gate:seen-ring spawnlist[95,96]=El Gripa+Beenie b18 90 b19 12
- tmpl   3 Roakus     nib 3 dir 2 (18, 5) home  70 w12  2 time:always gate:ev1(init:SET clearer=Buc intro script op-11 $1A1E0 (b3=0)) spawnlist[101]=Roakus b18 80 b19 2
- tmpl   5 Imino      nib 3 dir 0 (18, 7) home  70 w12 15 time:always gate:ev2(init:SET clearer=Buc intro script op-11 $1A1F0 (b3=0)) spawnlist[102]=Imino b18 80 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev9 kind 3 nibble 3: MODE-5 SPAWN if bit 9 set: code 768 (cat 12) at offset (4,3)
- ev10 kind 3 nibble 3: MODE-5 SPAWN if bit 10 set: code 66 (cat 1) at offset (11,4)
- ev11 kind 2 nibble 3: tile 0x107+bit at offset (7,3)
## Anchor 31, key (119,113) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
### Branch 1, floor nibble 3
- tmpl  13 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 32, key (118,110) dest 50 msg 29 chunk 127 (11x11) | party enters at song rec 50: (5,8) dir 0 song 13
### Branch 1, floor nibble 3
- tmpl  14 Nobody     nib 3 dir 1 ( 5, 5) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 33, key (123,112) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*33) = 13 (5 = matches nothing).
### Branch 2 (key == 13, literal $D1CFC read)
- tmpl 445 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[27]=Woman b18 60 b19 2
## Anchor 34, key (118,108) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
### Branch 1, floor nibble 3
- tmpl   7 Fezzik     nib 3 dir 2 ( 2, 6) home  70 w12 34 time:always gate:ev4(init:SET clearer=Buc intro script op-11 $1A200 (b3=0)) spawnlist[104]=Fezzik b18 80 b19 2
- tmpl   8 Darius     nib 3 dir 0 ( 2, 9) home  70 w12 34 time:always gate:ev5(init:SET clearer=Buc intro script op-11 $1A208 (b3=0)) spawnlist[105]=Darius b18 80 b19 2
- tmpl  15 Man        nib 3 dir 2 ( 5, 2) home  40 w12  2 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
## Anchor 35, key (121,107) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
### Branch 1, floor nibble 3
- tmpl  16 Man        nib 3 dir 2 ( 5, 1) home  40 w12  2 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl  18 Woman      nib 3 dir 2 ( 5, 7) home  40 w12  2 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
- tmpl  19 Man        nib 3 dir 3 ( 7, 8) home 65446 w12 19 time:always gate:seen-ring spawnlist[33]=Man b18 5 b19 5
## Anchor 36, key (118,113) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*36) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 37, key (118,114) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*37) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 38, key (120,115) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl  22 Man        nib 3 dir 2 ( 2, 7) home   0 w12  2 time:always gate:seen-ring spawnlist[7]=Man b18 0 b19 2
## Anchor 39, key (118,109) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl  23 Man        nib 3 dir 3 ( 3, 7) home   0 w12  2 time:always gate:seen-ring spawnlist[8]=Man b18 0 b19 2
## Anchor 40, key (122,112) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl  24 Woman      nib 3 dir 3 ( 9, 6) home   0 w12  2 time:always gate:seen-ring spawnlist[9]=Woman b18 0 b19 2
## Anchor 41, key (119,107) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl  25 Woman      nib 3 dir 2 ( 8, 4) home   0 w12  2 time:always gate:seen-ring spawnlist[10]=Woman b18 0 b19 2
## Anchor 42, key (119,114) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*42) = 18 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl   9 Man        nib 3 dir 1 ( 2, 7) home   5 w12 19 time:always gate:seen-ring spawnlist[34]=Man b18 5 b19 11
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 43, key (120,107) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
### Branch 1, floor nibble 3
- tmpl   6 Yoppa      nib 3 dir 1 ( 4, 8) home  70 w12 10 time:always gate:ev3(init:SET clearer=Buc intro script op-11 $1A1F8 (b3=0)) spawnlist[103]=Yoppa b18 80 b19 2
- tmpl  21 Ak Thul    nib 3 dir 0 ( 5, 4) home 100 w12 10 time:always gate:seen-ring spawnlist[38,39,39]=Ak Thul+Nobody+Nobody b18 232 b19 2
## Anchor 44, key (121,112) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*44) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  17 Man        nib 3 dir 1 ( 5, 5) home  40 w12  2 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 45, key (123,108) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*45) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 46, key (118,119) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl  20 Algoro     nib 3 dir 2 ( 5, 7) home   5 w12  2 time:always gate:ev7(init:SET) spawnlist[97]=Algoro b18 5 b19 2
## Anchor 47, key (107,123) dest 155 msg 19 chunk 232 (32x32) | party enters at song rec 155: (4,30) dir 0 song 9
### Branch 1, floor nibble 3
- tmpl   4 Roakus     nib 3 dir 2 (25, 3) home  70 w12  2 time:always gate:ev6(init:CLEAR setter=Buc intro script op-11 $1A1E8 (b3=1)) spawnlist[109]=Roakus b18 80 b19 2
- tmpl 165 Larry      nib 3 dir 1 ( 5, 7) home  40 w12  2 time:always gate:seen-ring spawnlist[149]=Larry b18 40 b19 2
- tmpl 166 Man        nib 3 dir 1 ( 3,16) home  40 w12  2 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 167 Woman      nib 3 dir 2 ( 5,26) home  40 w12  2 time:always gate:seen-ring spawnlist[25]=Woman b18 40 b19 2
- tmpl 168 Woman      nib 3 dir 2 (20,23) home  40 w12  2 time:always gate:seen-ring spawnlist[25]=Woman b18 40 b19 12
- tmpl 169 Woman      nib 3 dir 2 ( 2,14) home  40 w12  2 time:always gate:seen-ring spawnlist[25]=Woman b18 40 b19 12
- tmpl 170 Man        nib 3 dir 1 (11,26) home  40 w12  2 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 11
- tmpl 171 Man        nib 3 dir 1 (13,28) home  40 w12  2 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 11
- tmpl 172 Man        nib 3 dir 2 (20,28) home  40 w12  2 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 173 Man        nib 3 dir 1 (25,21) home  40 w12  2 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 174 Man        nib 3 dir 2 (12,11) home  40 w12  2 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 349 Mean Dean  nib 3 dir 2 (12,18) home  80 w12 34 time:always gate:ev147(init:SET) spawnlist[195]=Mean Dean b18 10 b19 2
## Anchor 48, key (111,105) dest 89 msg 83 chunk 166 (11x11) | party enters at song rec 89: (5,5) dir 0 song 11
### Branch 1, floor nibble 3
- tmpl  10 Man        nib 3 dir 2 ( 3, 2) home  80 w12  2 time:always gate:seen-ring spawnlist[62]=Man b18 90 b19 2
- tmpl  11 Man        nib 3 dir 1 ( 2, 7) home  80 w12  2 time:always gate:seen-ring spawnlist[62]=Man b18 90 b19 2
- tmpl  12 Man        nib 3 dir 1 ( 8, 2) home   5 w12 19 time:always gate:seen-ring spawnlist[34]=Man b18 5 b19 11
## Anchor 49, key (144,105) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
### Branch 1, floor nibble 3
- tmpl  26 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2
## Anchor 50, key (172,114) dest 38 msg 16 chunk 115 (11x11) | party enters at song rec 38: (8,5) dir 3 song 2
### Branch 1, floor nibble 2
- tmpl  91 Nobody     nib 2 dir 1 ( 2, 3) home   0 w12 34 time:always gate:ev14(init:SET) spawnlist[44]=Nobody b18 100 b19 5
## Anchor 51, key (168,117) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*51) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  79 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 52, key (171,115) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*52) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  80 Nobody     nib 3 dir 2 ( 6, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 53, key (162,114) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
Branch-2 byte ($D1CFC+10*53) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  81 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 54, key (163,113) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*54) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  82 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 55, key (173,115) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*55) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  84 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 56, key (166,115) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*56) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  83 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 57, key (170,108) dest 157 msg 24 chunk 234 (32x32) | party enters at song rec 157: (28,15) dir 3 song 5
### Branch 1, floor nibble 3
- tmpl  74 Hack       nib 3 dir 2 (23, 8) home  60 w12  3 time:always gate:seen-ring spawnlist[115,73]=Hack+Man b18 90 b19 2
- tmpl  75 Slash      nib 3 dir 2 (24, 5) home  90 w12  3 time:always gate:ev13(init:SET) spawnlist[116]=Slash b18 90 b19 2
- tmpl  76 Man        nib 3 dir 3 (14,25) home  30 w12  3 time:always gate:seen-ring spawnlist[64]=Man b18 90 b19 17
- tmpl  77 Nobody     nib 3 dir 3 ( 7,10) home  30 w12  3 time:always gate:seen-ring spawnlist[112]=Nobody b18 90 b19 11
- tmpl  78 Nobody     nib 3 dir 3 ( 9,17) home  30 w12  3 time:always gate:seen-ring spawnlist[112]=Nobody b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev16 kind 1 nibble 3: tile 0x112+bit at offset (15,24)
- ev17 kind 2 nibble 3: tile 0x107+bit at offset (19,22)
## Anchor 58, key (163,117) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*58) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 59, key (164,117) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*59) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 60, key (164,113) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*60) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 61, key (164,115) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*61) = 7 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  92 Red Beard  nib 3 dir 1 ( 1, 4) home  90 w12 34 time:always gate:ev122(init:SET) spawnlist[187]=Red Beard b18 10 b19 11
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 62, key (168,115) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*62) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 63, key (170,115) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*63) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 64, key (162,115) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*64) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 65, key (165,113) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*65) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 66, key (166,113) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*66) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 67, key (167,117) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*67) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 68, key (169,115) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*68) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 69, key (172,117) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*69) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 70, key (173,116) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*70) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 71, key (166,117) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*71) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  88 Man        nib 3 dir 1 ( 5, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 72, key (170,117) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*72) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  89 Man        nib 3 dir 1 ( 5, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 73, key (171,117) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*73) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  90 Man        nib 3 dir 1 ( 5, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 74, key (169,113) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*74) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 75, key (170,105) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*75) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 76, key (170,111) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*76) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 77, key (172,113) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
### Branch 1, floor nibble 3
- tmpl  85 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 78, key (178,107) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
### Branch 1, floor nibble 5
- tmpl  86 Man        nib 5 dir 3 ( 5, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 79, key (178,111) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
### Branch 1, floor nibble 3
- tmpl  87 Man        nib 3 dir 3 ( 5, 5) home  40 w12  3 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 80, key (6,82) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*80) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 81, key (8,83) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*81) = 14 (5 = matches nothing).
### Branch 2 (key == 14, literal $D1CFC read)
- tmpl 442 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[29]=Woman b18 60 b19 11
## Anchor 82, key (6,83) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
### Branch 1, floor nibble 3
- tmpl  93 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
- tmpl  94 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12  4 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 83, key (14,81) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
### Branch 1, floor nibble 3
- tmpl  95 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
- tmpl  96 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12  4 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 84, key (17,85) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
### Branch 1, floor nibble 3
- tmpl  97 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
- tmpl  98 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12  4 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 85, key (11,89) dest 64 msg 83 chunk 141 (11x11) | party enters at song rec 64: (2,10) dir 0 song 12
### Branch 1, floor nibble 3
- tmpl 105 Nobody     nib 3 dir 3 ( 5, 9) home  90 w12  4 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
### Branch 1, floor nibble 4
- tmpl 104 Arrow      nib 4 dir 0 ( 8, 7) home  60 w12  4 time:always gate:seen-ring spawnlist[123,73]=Arrow+Man b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev20 kind 1 nibble 3: tile 0x112+bit at offset (2,6)
## Anchor 86, key (8,81) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*86) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 87, key (16,81) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*87) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 88, key (8,92) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*88) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  99 Man        nib 3 dir 1 ( 5, 5) home  40 w12  4 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 89, key (10,92) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*89) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 90, key (18,81) dest 68 msg 83 chunk 145 (11x11) | party enters at song rec 68: (5,9) dir 0 song 11
### Branch 1, floor nibble 3
- tmpl 100 Man        nib 3 dir 3 ( 7, 8) home  80 w12  4 time:always gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 101 Man        nib 3 dir 2 ( 7, 4) home  30 w12  4 time:always gate:seen-ring spawnlist[67,63]=Man+Man b18 90 b19 2
- tmpl 102 Lenny      nib 3 dir 1 ( 3, 3) home  30 w12 34 time:always gate:ev22(init:SET) spawnlist[125]=Lenny b18 10 b19 5
## Anchor 91, key (11,81) dest 63 msg 25 chunk 140 (11x11) | party enters at song rec 63: (5,1) dir 2 song 3
Branch-2 byte ($D1CFC+10*91) = 17 (5 = matches nothing).
### Branch 2 (key == 17, literal $D1CFC read)
- tmpl 448 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39,39]=Nobody+Nobody+Nobody b18 100 b19 2
## Anchor 92, key (7,81) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*92) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 93, key (13,92) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*93) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 94, key (15,81) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*94) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 95, key (15,84) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*95) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 96, key (17,84) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*96) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 97, key (19,82) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*97) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 98, key (11,84) dest 21 msg 16 chunk 98 (11x11) | party enters at song rec 21: (8,5) dir 3 song 2
### Branch 1, floor nibble 3
- tmpl 103 Carp       nib 3 dir 2 ( 9, 9) home 100 w12  4 time:always gate:seen-ring spawnlist[126]=Carp b18 100 b19 2
## Anchor 99, key (16,93) dest 57 msg 16 chunk 134 (11x11) | party enters at song rec 57: (4,1) dir 2 song 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev23 kind 3 nibble 3: MODE-5 SPAWN if bit 23 set: code 900 (cat 14) at offset (6,5)
## Anchor 100, key (36,80) dest 61 msg 33 chunk 138 (11x11) | party enters at song rec 61: (10,4) dir 3 song 4
### Branch 1, floor nibble 0
- tmpl 110 Man        nib 0 dir 3 ( 4, 4) home 65486 w12 34 time:always gate:seen-ring spawnlist[51,50,44]=Man+Man+Nobody b18 90 b19 5
- tmpl 113 Nobody     nib 0 dir 0 ( 4, 7) home  90 w12  4 time:always gate:seen-ring spawnlist[120]=Nobody b18 90 b19 11
- tmpl 114 Quill      nib 0 dir 3 ( 7, 2) home  90 w12  4 time:always gate:seen-ring spawnlist[118]=Quill b18 90 b19 2
- tmpl 115 Feather    nib 0 dir 3 ( 8, 2) home  90 w12  4 time:always gate:ev21(init:SET) spawnlist[124]=Feather b18 90 b19 2
### Branch 1, floor nibble 1
- tmpl 109 Man        nib 1 dir 3 ( 4, 8) home 65486 w12 34 time:always gate:seen-ring spawnlist[50]=Man b18 90 b19 5
- tmpl 112 Nobody     nib 1 dir 0 ( 4, 4) home  90 w12  4 time:always gate:seen-ring spawnlist[120]=Nobody b18 90 b19 11
### Branch 1, floor nibble 2
- tmpl 107 Man        nib 2 dir 2 ( 7, 3) home 65486 w12 34 time:always gate:seen-ring spawnlist[50]=Man b18 90 b19 5
- tmpl 108 Man        nib 2 dir 0 ( 2, 7) home 65486 w12 34 time:always gate:seen-ring spawnlist[50]=Man b18 90 b19 5
- tmpl 111 Nobody     nib 2 dir 0 ( 4, 4) home  90 w12  4 time:always gate:seen-ring spawnlist[120]=Nobody b18 90 b19 11
### Branch 1, floor nibble 3
- tmpl 106 Man        nib 3 dir 1 ( 7, 4) home 65486 w12 34 time:always gate:seen-ring spawnlist[50]=Man b18 90 b19 5
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev19 kind 1 nibble 3: tile 0x112+bit at offset (8,4)
## Anchor 101, key (151,178) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*101) = 101 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 116 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
- tmpl 117 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 118 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 102, key (153,178) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*102) = 101 (5 = matches nothing).
### Branch 2 (key == 101, literal $D1CFC read)
- tmpl 116 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
- tmpl 117 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 118 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 103, key (145,170) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*103) = 101 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 119 Mortimer   nib 3 dir 2 ( 2, 5) home  90 w12  5 time:always gate:ev29(init:SET) spawnlist[131]=Mortimer b18 90 b19 2
### Branch 2 (key == 101, literal $D1CFC read)
- tmpl 116 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
- tmpl 117 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 118 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 104, key (154,171) dest 71 msg 83 chunk 148 (11x11) | party enters at song rec 71: (8,9) dir 0 song 14
### Branch 1, floor nibble 2
- tmpl 120 Flemm      nib 2 dir 1 ( 6, 6) home  60 w12  5 time:always gate:seen-ring spawnlist[132]=Flemm b18 90 b19 2
- tmpl 121 Woman      nib 2 dir 0 ( 7, 7) home  60 w12  5 time:always gate:seen-ring spawnlist[133]=Woman b18 90 b19 2
- tmpl 122 Woman      nib 2 dir 1 ( 6, 5) home  60 w12  5 time:always gate:seen-ring spawnlist[133]=Woman b18 90 b19 2
- tmpl 123 Woman      nib 2 dir 3 ( 8, 6) home  60 w12  5 time:always gate:seen-ring spawnlist[133]=Woman b18 90 b19 2
- tmpl 124 Nobody     nib 2 dir 0 ( 3, 3) home  30 w12  5 time:always gate:ev28(init:SET) spawnlist[128]=Nobody b18 90 b19 2
### Branch 1, floor nibble 3
- tmpl 125 Nobody     nib 3 dir 0 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 2
- tmpl 126 Nobody     nib 3 dir 1 ( 5, 8) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 127 Man        nib 3 dir 0 ( 2, 6) home  90 w12  9 time:always gate:seen-ring spawnlist[8]=Man b18 90 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev25 kind 1 nibble 2: tile 0x112+bit at offset (4,4)
- ev24 kind 3 nibble 3: MODE-5 SPAWN if bit 24 set: code 1152 (cat 18) at offset (3,7)
- ev26 kind 1 nibble 3: tile 0x112+bit at offset (2,4)
## Anchor 105, key (147,176) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*105) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 134 Man        nib 3 dir 1 ( 5, 5) home  40 w12  5 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 106, key (149,181) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*106) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 107, key (151,173) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*107) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 108, key (152,170) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*108) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 109, key (153,171) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*109) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 110, key (150,175) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*110) = 7 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 128 Nobody     nib 3 dir 1 ( 1, 4) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 111, key (155,175) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*111) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 112, key (137,189) dest 72 msg 19 chunk 149 (11x11) | party enters at song rec 72: (3,10) dir 0 song 9
Branch-2 byte ($D1CFC+10*112) = 8 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 150 Nobody     nib 3 dir 3 ( 5, 5) home  20 w12  6 time:always gate:ev38(init:SET) spawnlist[135,136,136,136,136,136]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 90 b19 5
### Branch 1, floor nibble 4
- tmpl 149 Obliky     nib 4 dir 3 ( 6, 3) home  90 w12  6 time:always gate:ev31(init:SET) spawnlist[141]=Obliky b18 90 b19 11
### Branch 2 (key == 8, literal $D1CFC read)
- tmpl 433 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 434 Man        nib 3 dir 2 ( 8, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 435 Woman      nib 3 dir 1 ( 1, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[37]=Woman b18 40 b19 11
- tmpl 436 Woman      nib 3 dir 3 ( 9, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 113, key (138,190) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*113) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 135 Man        nib 3 dir 1 ( 5, 5) home  40 w12  5 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 114, key (156,183) dest 76 msg 16 chunk 153 (11x11) | party enters at song rec 76: (5,8) dir 0 song 14
### Branch 1, floor nibble 2
- tmpl 130 Nobody     nib 2 dir 3 ( 3, 3) home  50 w12  5 time:always gate:seen-ring spawnlist[127,127,127,127,64,64]=Nobody+Nobody+Nobody+Nobody+Man+Man b18 90 b19 5
- tmpl 131 Nobody     nib 2 dir 1 ( 5, 6) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 12
### Branch 1, floor nibble 3
- tmpl 129 Nobody     nib 3 dir 2 ( 3, 6) home  30 w12  5 time:FF:onl gate:seen-ring spawnlist[128,64]=Nobody+Man b18 90 b19 2
## Anchor 115, key (169,166) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
Branch-2 byte ($D1CFC+10*115) = 115 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 132 Nobody     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
## Anchor 116, key (167,164) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
### Branch 1, floor nibble 3
- tmpl 133 Curtis     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[134]=Curtis b18 90 b19 11
## Anchor 117, key (152,166) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
Branch-2 byte ($D1CFC+10*117) = 115 (5 = matches nothing).
### Branch 2 (key == 115, literal $D1CFC read)
- tmpl 132 Nobody     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
## Anchor 118, key (164,168) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
Branch-2 byte ($D1CFC+10*118) = 115 (5 = matches nothing).
### Branch 2 (key == 115, literal $D1CFC read)
- tmpl 132 Nobody     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
## Anchor 119, key (146,168) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
Branch-2 byte ($D1CFC+10*119) = 115 (5 = matches nothing).
### Branch 2 (key == 115, literal $D1CFC read)
- tmpl 132 Nobody     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
## Anchor 120, key (143,172) dest 12 msg 16 chunk 89 (11x11) | party enters at song rec 12: (5,8) dir 0 song 4
Branch-2 byte ($D1CFC+10*120) = 115 (5 = matches nothing).
### Branch 2 (key == 115, literal $D1CFC read)
- tmpl 132 Nobody     nib 3 dir 2 ( 3, 2) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
## Anchor 121, key (112,82) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*121) = 121 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 141 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
- tmpl 142 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12  6 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 122, key (112,86) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*122) = 121 (5 = matches nothing).
### Branch 2 (key == 121, literal $D1CFC read)
- tmpl 141 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
- tmpl 142 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12  6 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 123, key (105,83) dest 83 msg 83 chunk 160 (11x11) | party enters at song rec 83: (9,3) dir 3 song 7
### Branch 1, floor nibble 3
- tmpl 143 Nobody     nib 3 dir 0 ( 7, 1) home  90 w12  6 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
- tmpl 144 Nobody     nib 3 dir 0 ( 6, 7) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 1, floor nibble 4
- tmpl 145 Nobody     nib 4 dir 1 ( 2, 6) home  90 w12  6 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 2
- tmpl 146 Nobody     nib 4 dir 3 ( 6, 7) home  90 w12  6 time:always gate:seen-ring spawnlist[139]=Nobody b18 90 b19 2
- tmpl 147 Nobody     nib 4 dir 2 ( 6, 2) home  90 w12  6 time:always gate:seen-ring spawnlist[139]=Nobody b18 90 b19 2
### Branch 1, floor nibble 6
- tmpl 148 Xylotyl    nib 6 dir 1 ( 7, 4) home  60 w12  6 time:FF:onl gate:ev32(init:CLEAR setter=dialog ev231 (2nd dispatch key 12)) spawnlist[142]=Xylotyl b18 90 b19 2
## Anchor 124, key (111,80) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*124) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 125, key (106,80) dest 88 msg 25 chunk 165 (11x11) | party enters at song rec 88: (5,9) dir 0 song 3
### Branch 1, floor nibble 3
- tmpl 136 Nobody     nib 3 dir 1 ( 2, 8) home  70 w12 10 time:always gate:seen-ring spawnlist[39]=Nobody b18 10 b19 2
- tmpl 137 Nobody     nib 3 dir 0 ( 8, 8) home  70 w12 34 time:always gate:seen-ring spawnlist[44]=Nobody b18 10 b19 2
- tmpl 138 Nobody     nib 3 dir 0 ( 5,10) home 65456 w12 34 time:always gate:ev33(init:CLEAR setter=dialog ev226 (1st dispatch key 12)) spawnlist[44]=Nobody b18 10 b19 5
- tmpl 139 Nobody     nib 3 dir 2 ( 8, 2) home  70 w12 34 time:always gate:seen-ring spawnlist[136,41]=Nobody+Man b18 10 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev30 kind 3 nibble 3: MODE-5 SPAWN if bit 30 set: code 1152 (cat 18) at offset (9,8)
## Anchor 126, key (106,88) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*126) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 127, key (109,88) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*127) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 140 Man        nib 3 dir 1 ( 5, 5) home  40 w12  6 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 128, key (109,89) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*128) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 129, key (111,89) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*129) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 130, key (112,83) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*130) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 131, key (112,84) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*131) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 132, key (112,87) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*132) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 133, key (101,67) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*133) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 134, key (109,66) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*134) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 135, key (110,74) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*135) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 136, key (117,94) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
### Branch 1, floor nibble 3
- tmpl 164 Dry        nib 3 dir 2 ( 5, 3) home  40 w12  7 time:always gate:seen-ring spawnlist[150]=Dry b18 40 b19 2
## Anchor 137, key (36,139) dest 77 msg 32 chunk 154 (11x11) | party enters at song rec 77: (9,2) dir 3 song 15
### Branch 1, floor nibble 3
- tmpl 159 Alexi      nib 3 dir 1 ( 1, 3) home  90 w12  7 time:always gate:ev41(init:SET) spawnlist[147]=Alexi b18 90 b19 2
- tmpl 160 Nobody     nib 3 dir 0 ( 7, 4) home  90 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
- tmpl 161 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 1, floor nibble 4
- tmpl 162 Nobody     nib 4 dir 0 ( 7, 4) home  90 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 2
### Branch 1, floor nibble 5
- tmpl 163 Haze       nib 5 dir 2 ( 2, 6) home  60 w12  7 time:always gate:seen-ring spawnlist[148]=Haze b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev40 kind 1 nibble 4: tile 0x112+bit at offset (1,4)
## Anchor 138, key (36,137) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*138) = 138 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 157 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
- tmpl 158 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 139, key (36,141) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*139) = 138 (5 = matches nothing).
### Branch 2 (key == 138, literal $D1CFC read)
- tmpl 157 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
- tmpl 158 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 140, key (37,136) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*140) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 141, key (38,136) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*141) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 142, key (40,136) dest 82 msg 19 chunk 159 (11x11) | party enters at song rec 82: (6,10) dir 0 song 9
### Branch 1, floor nibble 3
- tmpl 153 Nobody     nib 3 dir 3 ( 7, 9) home  40 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 40 b19 2
- tmpl 154 Nobody     nib 3 dir 2 ( 5, 1) home  40 w12  7 time:always gate:seen-ring spawnlist[144]=Nobody b18 40 b19 12
- tmpl 155 Man        nib 3 dir 1 ( 2, 5) home  40 w12  7 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 156 Woman      nib 3 dir 3 ( 8, 5) home  40 w12  7 time:always gate:seen-ring spawnlist[37]=Woman b18 40 b19 2
## Anchor 143, key (42,136) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*143) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 144, key (43,136) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*144) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 145, key (43,144) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*145) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 151 Man        nib 3 dir 1 ( 5, 5) home  40 w12  7 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 146, key (44,137) dest 63 msg 25 chunk 140 (11x11) | party enters at song rec 63: (5,1) dir 2 song 3
Branch-2 byte ($D1CFC+10*146) = 17 (5 = matches nothing).
### Branch 2 (key == 17, literal $D1CFC read)
- tmpl 448 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39,39]=Nobody+Nobody+Nobody b18 100 b19 2
## Anchor 147, key (45,144) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*147) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 148, key (33,144) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*148) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 149, key (35,144) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*149) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 150, key (37,144) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*150) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 151, key (39,144) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*151) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 152, key (41,144) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*152) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 153, key (13,138) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*153) = 14 (5 = matches nothing).
### Branch 2 (key == 14, literal $D1CFC read)
- tmpl 442 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[29]=Woman b18 60 b19 11
## Anchor 154, key (13,140) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*154) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 152 Man        nib 3 dir 1 ( 5, 5) home  40 w12  7 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 155, key (82,54) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl 175 Nobody     nib 3 dir 2 ( 5, 7) home  10 w12 19 time:always gate:ev44(init:SET) spawnlist[151]=Nobody b18 5 b19 2
## Anchor 156, key (66,213) dest 91 msg 33 chunk 168 (11x11) | party enters at song rec 91: (4,9) dir 0 song 4
### Branch 1, floor nibble 3
- tmpl 176 Nobody     nib 3 dir 2 ( 4, 7) home 65466 w12 19 time:always gate:ev46(init:SET) spawnlist[152,152,152,152]=Nobody+Nobody+Nobody+Nobody b18 5 b19 5
## Anchor 157, key (54,108) dest 90 msg 33 chunk 167 (11x11) | party enters at song rec 90: (4,9) dir 0 song 7
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev48 kind 2 nibble 3: tile 0x107+bit at offset (4,2)
## Anchor 158, key (258,152) dest 110 msg 89 chunk 187 (11x11) | party enters at song rec 110: (1,4) dir 1 song 11
### Branch 1, floor nibble 1
- tmpl 372 Woman      nib 1 dir 0 ( 5, 8) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 12
### Branch 1, floor nibble 2
- tmpl 370 Woman      nib 2 dir 2 ( 2, 5) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 2
- tmpl 371 Man        nib 2 dir 2 ( 7, 3) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 2
- tmpl 373 Man        nib 2 dir 0 ( 5, 9) home  80 w12 22 time:FF:onl gate:seen-ring spawnlist[184]=Man b18 40 b19 2
### Branch 1, floor nibble 3
- tmpl 369 Man        nib 3 dir 0 ( 1, 3) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 159, key (259,155) dest 112 msg 89 chunk 189 (11x11) | party enters at song rec 112: (5,1) dir 2 song 10
Branch-2 byte ($D1CFC+10*159) = 159 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 367 Woman      nib 3 dir 3 ( 8, 2) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
- tmpl 368 Man        nib 3 dir 0 ( 5, 6) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 160, key (260,156) dest 112 msg 89 chunk 189 (11x11) | party enters at song rec 112: (5,1) dir 2 song 10
Branch-2 byte ($D1CFC+10*160) = 159 (5 = matches nothing).
### Branch 2 (key == 159, literal $D1CFC read)
- tmpl 367 Woman      nib 3 dir 3 ( 8, 2) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
- tmpl 368 Man        nib 3 dir 0 ( 5, 6) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 161, key (261,153) dest 112 msg 89 chunk 189 (11x11) | party enters at song rec 112: (5,1) dir 2 song 10
Branch-2 byte ($D1CFC+10*161) = 159 (5 = matches nothing).
### Branch 2 (key == 159, literal $D1CFC read)
- tmpl 367 Woman      nib 3 dir 3 ( 8, 2) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
- tmpl 368 Man        nib 3 dir 0 ( 5, 6) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 162, key (261,154) dest 112 msg 89 chunk 189 (11x11) | party enters at song rec 112: (5,1) dir 2 song 10
Branch-2 byte ($D1CFC+10*162) = 159 (5 = matches nothing).
### Branch 2 (key == 159, literal $D1CFC read)
- tmpl 367 Woman      nib 3 dir 3 ( 8, 2) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
- tmpl 368 Man        nib 3 dir 0 ( 5, 6) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 163, key (262,154) dest 112 msg 89 chunk 189 (11x11) | party enters at song rec 112: (5,1) dir 2 song 10
Branch-2 byte ($D1CFC+10*163) = 159 (5 = matches nothing).
### Branch 2 (key == 159, literal $D1CFC read)
- tmpl 367 Woman      nib 3 dir 3 ( 8, 2) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
- tmpl 368 Man        nib 3 dir 0 ( 5, 6) home  40 w12 22 time:FF:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
## Anchor 164, key (268,154) dest 107 msg 89 chunk 184 (11x11) | party enters at song rec 107: (1,4) dir 1 song 11
### Branch 1, floor nibble 1
- tmpl 365 Woman      nib 1 dir 0 ( 5, 2) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 12
### Branch 1, floor nibble 2
- tmpl 363 Woman      nib 2 dir 2 ( 2, 5) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 2
- tmpl 364 Man        nib 2 dir 2 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 2
- tmpl 366 Man        nib 2 dir 0 ( 5, 9) home  80 w12 21 time:FE:onl gate:seen-ring spawnlist[184]=Man b18 40 b19 2
### Branch 1, floor nibble 3
- tmpl 362 Man        nib 3 dir 0 ( 1, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev97 kind 2 nibble 1: tile 0x107+bit at offset (5,5)
## Anchor 165, key (265,153) dest 111 msg 89 chunk 188 (11x11) | party enters at song rec 111: (1,5) dir 1 song 10
Branch-2 byte ($D1CFC+10*165) = 165 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 360 Man        nib 3 dir 0 ( 2, 9) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 12
- tmpl 361 Woman      nib 3 dir 0 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
## Anchor 166, key (265,155) dest 111 msg 89 chunk 188 (11x11) | party enters at song rec 111: (1,5) dir 1 song 10
Branch-2 byte ($D1CFC+10*166) = 165 (5 = matches nothing).
### Branch 2 (key == 165, literal $D1CFC read)
- tmpl 360 Man        nib 3 dir 0 ( 2, 9) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 12
- tmpl 361 Woman      nib 3 dir 0 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
## Anchor 167, key (265,156) dest 111 msg 89 chunk 188 (11x11) | party enters at song rec 111: (1,5) dir 1 song 10
Branch-2 byte ($D1CFC+10*167) = 165 (5 = matches nothing).
### Branch 2 (key == 165, literal $D1CFC read)
- tmpl 360 Man        nib 3 dir 0 ( 2, 9) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 12
- tmpl 361 Woman      nib 3 dir 0 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
## Anchor 168, key (265,157) dest 111 msg 89 chunk 188 (11x11) | party enters at song rec 111: (1,5) dir 1 song 10
Branch-2 byte ($D1CFC+10*168) = 165 (5 = matches nothing).
### Branch 2 (key == 165, literal $D1CFC read)
- tmpl 360 Man        nib 3 dir 0 ( 2, 9) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 12
- tmpl 361 Woman      nib 3 dir 0 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
## Anchor 169, key (267,152) dest 111 msg 89 chunk 188 (11x11) | party enters at song rec 111: (1,5) dir 1 song 10
Branch-2 byte ($D1CFC+10*169) = 165 (5 = matches nothing).
### Branch 2 (key == 165, literal $D1CFC read)
- tmpl 360 Man        nib 3 dir 0 ( 2, 9) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[182]=Man b18 40 b19 12
- tmpl 361 Woman      nib 3 dir 0 ( 7, 3) home  40 w12 21 time:FE:onl gate:seen-ring spawnlist[183]=Woman b18 40 b19 11
## Anchor 170, key (270,132) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
Branch-2 byte ($D1CFC+10*170) = 29 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl  28 Rashiid    nib 3 dir 2 ( 5, 3) home 100 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 10 b19 2
### Branch 2 (key == 29, literal $D1CFC read)
- tmpl  27 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2
## Anchor 171, key (30,217) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*171) = 171 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 221 Woman      nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[12]=Woman b18 40 b19 2
## Anchor 172, key (31,218) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*172) = 171 (5 = matches nothing).
### Branch 2 (key == 171, literal $D1CFC read)
- tmpl 221 Woman      nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[12]=Woman b18 40 b19 2
## Anchor 173, key (32,216) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*173) = 173 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 222 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[11,12]=Man+Woman b18 40 b19 2
## Anchor 174, key (32,219) dest 118 msg 26 chunk 195 (11x11) | party enters at song rec 118: (9,5) dir 3 song 1
Branch-2 byte ($D1CFC+10*174) = 171 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 223 Man        nib 3 dir 2 ( 4, 2) home  40 w12 24 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 2
### Branch 2 (key == 171, literal $D1CFC read)
- tmpl 221 Woman      nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[12]=Woman b18 40 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev58 kind 1 nibble 3: tile 0x112+bit at offset (1,3)
## Anchor 175, key (32,220) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*175) = 171 (5 = matches nothing).
### Branch 2 (key == 171, literal $D1CFC read)
- tmpl 221 Woman      nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[12]=Woman b18 40 b19 2
## Anchor 176, key (33,217) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*176) = 173 (5 = matches nothing).
### Branch 2 (key == 173, literal $D1CFC read)
- tmpl 222 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[11,12]=Man+Woman b18 40 b19 2
## Anchor 177, key (33,222) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*177) = 171 (5 = matches nothing).
### Branch 2 (key == 171, literal $D1CFC read)
- tmpl 221 Woman      nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[12]=Woman b18 40 b19 2
## Anchor 178, key (31,215) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*178) = 178 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 179, key (33,214) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*179) = 178 (5 = matches nothing).
### Branch 2 (key == 178, literal $D1CFC read)
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 180, key (34,214) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*180) = 180 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 225 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13,14]=Man+Woman b18 40 b19 2
- tmpl 226 Sarah      nib 3 dir 1 ( 2, 2) home  40 w12 25 time:always gate:ev60(init:SET) spawnlist[159]=Sarah b18 80 b19 2
## Anchor 181, key (34,216) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*181) = 178 (5 = matches nothing).
### Branch 2 (key == 178, literal $D1CFC read)
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 182, key (35,217) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*182) = 178 (5 = matches nothing).
### Branch 2 (key == 178, literal $D1CFC read)
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 183, key (35,222) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*183) = 183 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 227 Man        nib 3 dir 1 ( 7, 4) home  40 w12 25 time:always gate:seen-ring spawnlist[13,14]=Man+Woman b18 40 b19 2
- tmpl 228 Bob        nib 3 dir 1 ( 2, 2) home  40 w12 25 time:always gate:ev61(init:SET) spawnlist[191]=Bob b18 80 b19 2
## Anchor 184, key (36,215) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*184) = 178 (5 = matches nothing).
### Branch 2 (key == 178, literal $D1CFC read)
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 185, key (38,215) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*185) = 178 (5 = matches nothing).
### Branch 2 (key == 178, literal $D1CFC read)
- tmpl 224 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[13]=Man b18 40 b19 2
## Anchor 186, key (34,218) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*186) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 187, key (37,215) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*187) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 188, key (120,133) dest 116 msg 26 chunk 193 (11x11) | party enters at song rec 116: (5,9) dir 0 song 4
### Branch 1, floor nibble 3
- tmpl 229 Hideous    nib 3 dir 2 ( 3, 4) home 65496 w12 34 time:always gate:ev62(init:SET clearer=shop action $02DFDC (clears 62,63)) spawnlist[157,158,158,161,161,161]=Hideous+Woman+Woman+Nobody+Nobody+Nobody b18 40 b19 2
- tmpl 230 Nobody     nib 3 dir 2 ( 5, 8) home 65456 w12 34 time:always gate:seen-ring spawnlist[161,161,161,161,161,161]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 189, key (120,134) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*189) = 189 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 190, key (120,135) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*190) = 189 (5 = matches nothing).
### Branch 2 (key == 189, literal $D1CFC read)
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 191, key (120,136) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*191) = 189 (5 = matches nothing).
### Branch 2 (key == 189, literal $D1CFC read)
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 192, key (120,137) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*192) = 189 (5 = matches nothing).
### Branch 2 (key == 189, literal $D1CFC read)
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 193, key (120,138) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*193) = 189 (5 = matches nothing).
### Branch 2 (key == 189, literal $D1CFC read)
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 194, key (121,137) dest 92 msg 16 chunk 169 (11x11) | party enters at song rec 92: (3,4) dir 0 song 4
Branch-2 byte ($D1CFC+10*194) = 189 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 232 Nobody     nib 3 dir 1 ( 4, 6) home  40 w12 31 time:always gate:ev64(init:SET) spawnlist[161]=Nobody b18 70 b19 2
### Branch 2 (key == 189, literal $D1CFC read)
- tmpl 231 Nobody     nib 3 dir 3 ( 6, 8) home 65456 w12 36 time:always gate:seen-ring spawnlist[161,161,161]=Nobody+Nobody+Nobody b18 80 b19 5
## Anchor 195, key (52,84) dest 159 msg 25 chunk 236 (32x32) | party enters at song rec 159: (15,1) dir 2 song 3
### Branch 1, floor nibble 3
- tmpl 184 Nobody     nib 3 dir 3 (24, 9) home 100 w12 10 time:always gate:seen-ring spawnlist[39]=Nobody b18 100 b19 2
- tmpl 185 Ak Thul    nib 3 dir 0 (15,24) home 100 w12 10 time:always gate:seen-ring spawnlist[38]=Ak Thul b18 232 b19 2
- tmpl 186 Man        nib 3 dir 0 (21, 2) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 187 Man        nib 3 dir 0 (24, 2) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 188 Man        nib 3 dir 3 ( 2,10) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 189 Man        nib 3 dir 1 (29, 7) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 190 Man        nib 3 dir 2 ( 5,29) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 191 Man        nib 3 dir 2 (18,29) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 2
- tmpl 192 Man        nib 3 dir 1 ( 7,18) home 100 w12 10 time:always gate:seen-ring spawnlist[40]=Man b18 100 b19 12
- tmpl 193 Yoppa      nib 3 dir 0 (15,17) home  60 w12 10 time:always gate:ev139(init:CLEAR setter=dialog ev465 (1st dispatch key 12)) spawnlist[107,113,121,129,137,145]=Yoppa+Nobody+Nobody+Nobody+Nobody+Nobody b18 90 b19 2
- tmpl 194 NEXUS      nib 3 dir 1 ( 5, 9) home  60 w12 10 time:always gate:seen-ring spawnlist[76]=NEXUS b18 90 b19 2
## Anchor 196, key (60,71) dest 93 msg 24 chunk 170 (11x11) | party enters at song rec 93: (5,9) dir 0 song 11
### Branch 1, floor nibble 3
- tmpl 195 Nobody     nib 3 dir 1 ( 3, 9) home 100 w12 10 time:always gate:seen-ring spawnlist[42]=Nobody b18 100 b19 2
- tmpl 196 Nobody     nib 3 dir 3 ( 7, 9) home 100 w12 10 time:always gate:seen-ring spawnlist[42]=Nobody b18 100 b19 2
- tmpl 197 Nobody     nib 3 dir 2 ( 5, 2) home 100 w12 10 time:always gate:seen-ring spawnlist[42]=Nobody b18 100 b19 2
### Branch 1, floor nibble 4
- tmpl 198 Nobody     nib 4 dir 3 ( 8, 2) home 100 w12 10 time:always gate:seen-ring spawnlist[43]=Nobody b18 100 b19 11
- tmpl 199 Nobody     nib 4 dir 3 ( 9, 8) home 100 w12 10 time:always gate:seen-ring spawnlist[43]=Nobody b18 100 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev86 kind 2 nibble 4: tile 0x107+bit at offset (1,7)
## Anchor 197, key (48,74) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*197) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 177 Man        nib 3 dir 1 ( 5, 5) home  40 w12 10 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 198, key (49,69) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*198) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 199, key (49,70) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*199) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 200, key (49,72) dest 50 msg 29 chunk 127 (11x11) | party enters at song rec 50: (5,8) dir 0 song 13
Branch-2 byte ($D1CFC+10*200) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 178 Nobody     nib 3 dir 1 ( 5, 5) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 201, key (51,74) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*201) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 179 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 202, key (53,69) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*202) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 180 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 203, key (53,70) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*203) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 181 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 204, key (53,72) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*204) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 182 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 205, key (55,72) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*205) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 183 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 206, key (61,73) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*206) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 207, key (55,74) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*207) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 208, key (56,69) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*208) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 209, key (59,74) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*209) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 210, key (62,74) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*210) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 211, key (62,71) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*211) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 213, key (77,106) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl 200 Man        nib 3 dir 2 ( 5, 7) home   5 w12 19 time:always gate:seen-ring spawnlist[20]=Man b18 5 b19 2
## Anchor 214, key (131,156) dest 153 msg 24 chunk 230 (32x32) | party enters at song rec 153: (17,30) dir 0 song 11
### Branch 1, floor nibble 3
- tmpl 208 Man        nib 3 dir 2 (16,19) home  50 w12 14 time:always gate:seen-ring spawnlist[156]=Man b18 90 b19 2
- tmpl 209 Man        nib 3 dir 2 (18,19) home  50 w12 14 time:always gate:seen-ring spawnlist[156]=Man b18 90 b19 2
- tmpl 210 Man        nib 3 dir 1 (14, 8) home  50 w12 14 time:always gate:seen-ring spawnlist[156]=Man b18 90 b19 2
- tmpl 211 Man        nib 3 dir 0 (12,13) home  50 w12 14 time:always gate:seen-ring spawnlist[156]=Man b18 90 b19 2
- tmpl 212 Doggon XXIV nib 3 dir 3 (10,16) home  70 w12 14 time:always gate:seen-ring spawnlist[153]=Doggon XXIV b18 90 b19 2
- tmpl 213 Shmup      nib 3 dir 2 (18, 7) home  20 w12 14 time:always gate:ev54(init:SET) spawnlist[154]=Shmup b18 90 b19 2
- tmpl 214 Man        nib 3 dir 0 (23,23) home  70 w12 32 time:always gate:seen-ring spawnlist[66]=Man b18 10 b19 11
- tmpl 215 Man        nib 3 dir 2 (24,15) home  30 w12 14 time:always gate:seen-ring spawnlist[67]=Man b18 90 b19 2
- tmpl 216 Man        nib 3 dir 1 ( 6,23) home  30 w12 14 time:always gate:seen-ring spawnlist[68]=Man b18 90 b19 2
- tmpl 217 Woman      nib 3 dir 3 ( 8,12) home  50 w12 14 time:always gate:seen-ring spawnlist[10]=Woman b18 90 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev50 kind 1 nibble 3: tile 0x112+bit at offset (17,18)
- ev51 kind 1 nibble 3: tile 0x112+bit at offset (13,7)
- ev52 kind 1 nibble 3: tile 0x112+bit at offset (12,14)
## Anchor 215, key (128,157) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
### Branch 1, floor nibble 3
- tmpl 219 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 216, key (129,156) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
Branch-2 byte ($D1CFC+10*216) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 202 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 217, key (135,150) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*217) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 203 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 218, key (134,156) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*218) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 204 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 219, key (131,159) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*219) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 205 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 220, key (132,159) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*220) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 206 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 221, key (133,156) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*221) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 207 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 222, key (129,159) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*222) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 201 Man        nib 3 dir 1 ( 5, 5) home  40 w12 14 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 223, key (135,156) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*223) = 14 (5 = matches nothing).
### Branch 2 (key == 14, literal $D1CFC read)
- tmpl 442 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[29]=Woman b18 60 b19 11
## Anchor 224, key (139,155) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*224) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 225, key (134,146) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl 220 Man        nib 3 dir 2 ( 5, 4) home  40 w12 14 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 226, key (134,148) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*226) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 227, key (135,146) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*227) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 228, key (135,149) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*228) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 229, key (137,148) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*229) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 230, key (138,153) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*230) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 231, key (139,154) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*231) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 232, key (135,153) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*232) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 233, key (136,147) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*233) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 234, key (137,152) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*234) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 235, key (142,157) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*235) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 236, key (145,18) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
Branch-2 byte ($D1CFC+10*236) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 250 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 237, key (148,18) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*237) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 251 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 238, key (154,21) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*238) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 252 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 239, key (155,16) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*239) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 240, key (147,18) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*240) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 241, key (146,18) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*241) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 242, key (153,14) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*242) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 243, key (148,17) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*243) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 244, key (149,21) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*244) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 253 Man        nib 3 dir 1 ( 5, 5) home  40 w12 32 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 245, key (153,16) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*245) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 246, key (150,15) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*246) = 17 (5 = matches nothing).
### Branch 2 (key == 17, literal $D1CFC read)
- tmpl 448 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39,39]=Nobody+Nobody+Nobody b18 100 b19 2
## Anchor 247, key (150,19) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*247) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 248, key (151,19) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*248) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 249, key (152,19) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*249) = 10 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 218 Fiver      nib 3 dir 0 ( 2, 9) home  50 w12 32 time:always gate:ev53(init:SET) spawnlist[155]=Fiver b18 90 b19 2
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 250, key (153,19) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*250) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 251, key (154,19) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*251) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 252, key (156,14) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*252) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 253, key (160,15) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*253) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 254, key (160,17) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*254) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 255, key (81,167) dest 154 msg 83 chunk 231 (32x32) | party enters at song rec 154: (16,30) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl 269 Man        nib 3 dir 1 ( 4, 6) home  40 w12 31 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
- tmpl 270 Nobody     nib 3 dir 2 (26,12) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 2
- tmpl 271 Fen Ho     nib 3 dir 2 (26, 5) home  60 w12 31 time:always gate:seen-ring spawnlist[164]=Fen Ho b18 100 b19 2
- tmpl 272 Nobody     nib 3 dir 1 (26,14) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 12
- tmpl 273 Nobody     nib 3 dir 3 (11, 8) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 12
- tmpl 274 Nobody     nib 3 dir 3 ( 2,20) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 2
- tmpl 275 Nobody     nib 3 dir 3 ( 9,19) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 11
- tmpl 276 Nobody     nib 3 dir 1 (25,20) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 11
- tmpl 277 Nobody     nib 3 dir 0 (18, 8) home  40 w12 31 time:always gate:seen-ring spawnlist[161]=Nobody b18 70 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev142 kind 1 nibble 3: tile 0x112+bit at offset (26,11)
## Anchor 256, key (76,23) dest 96 msg 83 chunk 173 (11x11) | party enters at song rec 96: (5,5) dir 0 song 12
### Branch 1, floor nibble 2
- tmpl 283 Man        nib 2 dir 1 ( 3, 5) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 11
- tmpl 284 Man        nib 2 dir 3 ( 7, 4) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 11
### Branch 1, floor nibble 3
- tmpl 280 Man        nib 3 dir 1 ( 4, 5) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 2
- tmpl 281 Man        nib 3 dir 2 ( 8, 3) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 2
- tmpl 282 Man        nib 3 dir 0 ( 8, 7) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 2
### Branch 1, floor nibble 4
- tmpl 285 Man        nib 4 dir 3 ( 8, 2) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 12
- tmpl 286 Man        nib 4 dir 3 ( 8, 8) home  60 w12 20 time:always gate:seen-ring spawnlist[73]=Man b18 100 b19 11
## Anchor 257, key (78,21) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*257) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 258, key (78,25) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*258) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 279 Man        nib 3 dir 1 ( 5, 5) home  40 w12 20 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 259, key (79,21) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*259) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 260, key (79,25) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*260) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 261, key (81,25) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*261) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 262, key (82,25) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*262) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 263, key (80,21) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*263) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 278 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 264, key (82,21) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*264) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 265, key (83,21) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*265) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 266, key (77,15) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*266) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 267, key (219,41) dest 161 msg 24 chunk 238 (32x32) | party enters at song rec 161: (31,15) dir 3 song 11
### Branch 1, floor nibble 2
- tmpl 241 Imino      nib 2 dir 1 ( 4,26) home  60 w12 15 time:always gate:ev70(init:SET) spawnlist[106,113,121,129,136,144]=Imino+Nobody+Nobody+Nobody+Nobody+Nobody b18 90 b19 2
- tmpl 245 Man        nib 2 dir 0 ( 3, 6) home 65446 w12  8 time:always gate:seen-ring spawnlist[169]=Man b18 10 b19 5
- tmpl 246 Man        nib 2 dir 2 (27, 4) home 65446 w12  8 time:always gate:seen-ring spawnlist[171]=Man b18 10 b19 5
- tmpl 247 Man        nib 2 dir 0 (14, 9) home 65446 w12  8 time:always gate:seen-ring spawnlist[171]=Man b18 10 b19 5
- tmpl 248 Man        nib 2 dir 0 ( 8,22) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
### Branch 1, floor nibble 3
- tmpl 239 Richileau IXX nib 3 dir 1 ( 8,15) home  70 w12 15 time:always gate:seen-ring spawnlist[165]=Richileau IXX b18 90 b19 2
- tmpl 240 Imino      nib 3 dir 1 ( 9,17) home  60 w12 15 time:always gate:ev69(init:SET) spawnlist[106]=Imino b18 90 b19 2
- tmpl 242 Man        nib 3 dir 0 ( 7, 6) home  70 w12 15 time:always gate:seen-ring spawnlist[17]=Man b18 90 b19 11
- tmpl 243 Man        nib 3 dir 1 (30,13) home  50 w12 15 time:always gate:seen-ring spawnlist[64]=Man b18 90 b19 2
- tmpl 244 Man        nib 3 dir 1 (30,17) home  50 w12 15 time:always gate:seen-ring spawnlist[64]=Man b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev67 kind 1 nibble 2: tile 0x112+bit at offset (18,15)
- ev68 kind 3 nibble 2: MODE-5 SPAWN if bit 68 set: code 775 (cat 12) at offset (20,21)
- ev66 kind 1 nibble 3: tile 0x112+bit at offset (26,28)
## Anchor 268, key (204,46) dest 113 msg 83 chunk 190 (11x11) | party enters at song rec 113: (9,5) dir 3 song 7
### Branch 1, floor nibble 5
- tmpl 249 Man        nib 5 dir 0 ( 2, 7) home  70 w12 15 time:always gate:seen-ring spawnlist[17]=Man b18 90 b19 2
## Anchor 269, key (209,43) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*269) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 270, key (209,49) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*270) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 271, key (216,50) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*271) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 272, key (209,44) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*272) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 273, key (209,45) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*273) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 274, key (209,50) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*274) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 275, key (210,50) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*275) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 276, key (211,45) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*276) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 277, key (211,50) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*277) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 278, key (212,45) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*278) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 279, key (212,49) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*279) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 280, key (212,50) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*280) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 281, key (216,51) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*281) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 282, key (216,52) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*282) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 283, key (217,52) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*283) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 284, key (209,47) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*284) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 233 Man        nib 3 dir 1 ( 5, 5) home  40 w12 15 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 285, key (218,52) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*285) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 234 Man        nib 3 dir 1 ( 5, 5) home  40 w12 15 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 286, key (209,48) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*286) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 238 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 287, key (211,44) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*287) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 237 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 288, key (212,47) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*288) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 236 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 289, key (212,48) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*289) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 235 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 290, key (214,48) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*290) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 291, key (220,48) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*291) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 292, key (220,52) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*292) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 293, key (248,53) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*293) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 294, key (250,53) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*294) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 295, key (250,54) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*295) = 10 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 254 Nobody     nib 3 dir 0 ( 2, 9) home  90 w12  2 time:always gate:seen-ring spawnlist[188]=Nobody b18 90 b19 2
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 296, key (252,54) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*296) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 297, key (248,55) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*297) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 298, key (254,54) dest 162 msg 83 chunk 239 (32x32) | party enters at song rec 162: (4,29) dir 0 song 10
### Branch 1, floor nibble 3
- tmpl 264 Man        nib 3 dir 3 ( 8,29) home  60 w12 30 time:always gate:seen-ring spawnlist[18]=Man b18 40 b19 2
- tmpl 265 Aristotle  nib 3 dir 0 (28,12) home  60 w12 30 time:always gate:seen-ring spawnlist[174]=Aristotle b18 40 b19 2
- tmpl 266 Man        nib 3 dir 3 (29,30) home  60 w12 30 time:always gate:seen-ring spawnlist[18]=Man b18 40 b19 2
- tmpl 267 Man        nib 3 dir 0 (18, 5) home  60 w12 30 time:always gate:seen-ring spawnlist[18]=Man b18 40 b19 12
- tmpl 268 Man        nib 3 dir 1 (15,10) home  60 w12 30 time:always gate:seen-ring spawnlist[18]=Man b18 40 b19 2
## Anchor 299, key (250,57) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*299) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 263 Man        nib 3 dir 1 ( 5, 5) home  40 w12 30 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 300, key (251,54) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
Branch-2 byte ($D1CFC+10*300) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 255 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
- tmpl 256 Nobody     nib 3 dir 3 ( 8, 3) home  90 w12  2 time:always gate:seen-ring spawnlist[188]=Nobody b18 90 b19 11
## Anchor 301, key (251,56) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*301) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 302, key (203,113) dest 72 msg 19 chunk 149 (11x11) | party enters at song rec 72: (3,10) dir 0 song 9
Branch-2 byte ($D1CFC+10*302) = 8 (5 = matches nothing).
### Branch 2 (key == 8, literal $D1CFC read)
- tmpl 433 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 434 Man        nib 3 dir 2 ( 8, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[36]=Man b18 40 b19 2
- tmpl 435 Woman      nib 3 dir 1 ( 1, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[37]=Woman b18 40 b19 11
- tmpl 436 Woman      nib 3 dir 3 ( 9, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 303, key (204,117) dest 100 msg 83 chunk 177 (11x11) | party enters at song rec 100: (5,1) dir 2 song 11
### Branch 1, floor nibble 2
- tmpl 331 Man        nib 2 dir 0 ( 4, 3) home  80 w12 34 time:always gate:seen-ring spawnlist[54]=Man b18 10 b19 2
- tmpl 332 Man        nib 2 dir 2 ( 7, 6) home  70 w12 34 time:always gate:seen-ring spawnlist[41]=Man b18 10 b19 11
### Branch 1, floor nibble 3
- tmpl 330 Man        nib 3 dir 0 ( 5, 6) home  80 w12 34 time:always gate:seen-ring spawnlist[53]=Man b18 10 b19 11
### Branch 1, floor nibble 4
- tmpl 329 MR. Belmont nib 4 dir 1 ( 6, 4) home  80 w12 34 time:always gate:ev133(init:SET) spawnlist[61,73]=MR. Belmont+Man b18 10 b19 12
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev135 kind 2 nibble 2: tile 0x107+bit at offset (3,3)
- ev134 kind 1 nibble 3: tile 0x112+bit at offset (2,3)
## Anchor 304, key (238,179) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*304) = 14 (5 = matches nothing).
### Branch 2 (key == 14, literal $D1CFC read)
- tmpl 442 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[29]=Woman b18 60 b19 11
## Anchor 305, key (240,176) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*305) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 306, key (238,182) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*306) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 307, key (239,177) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*307) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 308, key (243,180) dest 104 msg 83 chunk 181 (11x11) | party enters at song rec 104: (9,5) dir 3 song 5
### Branch 1, floor nibble 1
- tmpl 298 Keef       nib 1 dir 2 ( 2, 3) home  60 w12 17 time:always gate:seen-ring spawnlist[190,73]=Keef+Man b18 40 b19 2
- tmpl 303 Man        nib 1 dir 0 ( 7, 5) home  40 w12 17 time:always gate:seen-ring spawnlist[81]=Man b18 40 b19 2
### Branch 1, floor nibble 2
- tmpl 301 Man        nib 2 dir 2 ( 2, 6) home  40 w12 17 time:always gate:seen-ring spawnlist[81]=Man b18 40 b19 12
- tmpl 302 Man        nib 2 dir 3 ( 8, 2) home  40 w12 17 time:always gate:seen-ring spawnlist[81]=Man b18 40 b19 11
### Branch 1, floor nibble 3
- tmpl 299 Man        nib 3 dir 1 ( 5, 5) home  40 w12 17 time:always gate:seen-ring spawnlist[81]=Man b18 40 b19 11
- tmpl 300 Man        nib 3 dir 1 ( 6, 2) home  40 w12 17 time:always gate:seen-ring spawnlist[81]=Man b18 40 b19 11
## Anchor 309, key (244,183) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*309) = 19 (5 = matches nothing).
### Branch 1, floor nibble 4
- tmpl 297 Man        nib 4 dir 2 ( 3, 1) home  40 w12 17 time:always gate:ev95(init:SET) spawnlist[83]=Man b18 40 b19 11
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 310, key (238,178) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*310) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 311, key (239,183) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*311) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 312, key (244,177) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*312) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 313, key (245,177) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*313) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 314, key (246,178) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*314) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 315, key (246,182) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*315) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 316, key (246,179) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*316) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 296 Man        nib 3 dir 1 ( 5, 5) home  40 w12 17 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 317, key (238,180) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*317) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 292 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 318, key (240,183) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*318) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 295 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 319, key (246,180) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*319) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 294 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 320, key (246,181) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*320) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 293 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 321, key (307,181) dest 164 msg 24 chunk 241 (32x32) | party enters at song rec 164: (3,15) dir 1 song 11
### Branch 1, floor nibble 3
- tmpl 333 MR. Belmont nib 3 dir 1 (18,17) home 65456 w12 34 time:always gate:ev131(init:CLEAR setter=dialog ev568 (2nd dispatch key 12)) spawnlist[61,60,60,58,59,57]=MR. Belmont+Man+Man+Man+Man+Man b18 80 b19 5
- tmpl 334 Lenny      nib 3 dir 0 (26,23) home  80 w12 34 time:always gate:ev132(init:CLEAR setter=dialog ev149 (1st dispatch key 12)) spawnlist[125]=Lenny b18 10 b19 2
- tmpl 335 Man        nib 3 dir 3 (20,16) home  80 w12 34 time:always gate:seen-ring spawnlist[54]=Man b18 10 b19 2
- tmpl 336 Man        nib 3 dir 2 (16, 3) home  80 w12 34 time:always gate:seen-ring spawnlist[57]=Man b18 10 b19 2
- tmpl 337 Man        nib 3 dir 1 (14,10) home  80 w12 34 time:always gate:seen-ring spawnlist[57,54,55]=Man+Man+Man b18 10 b19 2
- tmpl 338 Man        nib 3 dir 0 (10,22) home  80 w12 34 time:always gate:seen-ring spawnlist[57,54,55]=Man+Man+Man b18 10 b19 2
- tmpl 339 Man        nib 3 dir 3 ( 8,16) home  80 w12 34 time:always gate:seen-ring spawnlist[57,56,56,54,55,55]=Man+Man+Man+Man+Man+Man b18 10 b19 2
- tmpl 340 Man        nib 3 dir 3 (22, 8) home  80 w12 34 time:always gate:seen-ring spawnlist[57,56,56,54,55,55]=Man+Man+Man+Man+Man+Man b18 10 b19 2
- tmpl 341 Man        nib 3 dir 2 ( 6,24) home  70 w12 34 time:always gate:seen-ring spawnlist[41]=Man b18 10 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev126 kind 3 nibble 3: MODE-5 SPAWN if bit 126 set: code 1103 (cat 17) at offset (7,9)
- ev127 kind 1 nibble 3: tile 0x112+bit at offset (21,17)
- ev128 kind 1 nibble 3: tile 0x112+bit at offset (25,24)
- ev129 kind 2 nibble 3: tile 0x107+bit at offset (25,28)
## Anchor 322, key (115,215) dest 166 msg 24 chunk 243 (32x32) | party enters at song rec 166: (30,15) dir 3 song 11
### Branch 1, floor nibble 3
- tmpl 306 Nobody     nib 3 dir 3 (24, 5) home 100 w12 28 time:always gate:seen-ring spawnlist[181]=Nobody b18 100 b19 5
- tmpl 307 Nobody     nib 3 dir 1 (23,16) home 100 w12 28 time:always gate:seen-ring spawnlist[181]=Nobody b18 100 b19 2
- tmpl 308 Nobody     nib 3 dir 2 (11,11) home 100 w12 28 time:always gate:seen-ring spawnlist[181]=Nobody b18 100 b19 2
- tmpl 309 Nobody     nib 3 dir 2 ( 7,13) home 100 w12 28 time:always gate:seen-ring spawnlist[180]=Nobody b18 100 b19 12
- tmpl 310 Nobody     nib 3 dir 2 (16, 6) home 100 w12 28 time:always gate:seen-ring spawnlist[181]=Nobody b18 100 b19 13
- tmpl 311 Man        nib 3 dir 2 ( 7,17) home  30 w12 28 time:always gate:seen-ring spawnlist[67]=Man b18 90 b19 11
- tmpl 312 Nobody     nib 3 dir 1 (18,16) home 100 w12 28 time:always gate:seen-ring spawnlist[176]=Nobody b18 100 b19 2
- tmpl 313 Nobody     nib 3 dir 2 (15,14) home 65446 w12 34 time:always gate:ev91(init:SET) spawnlist[87]=Nobody b18 100 b19 11
- tmpl 314 Nobody     nib 3 dir 2 (12,13) home 65446 w12 34 time:always gate:ev92(init:SET) spawnlist[92]=Nobody b18 100 b19 11
- tmpl 315 Nobody     nib 3 dir 2 (14,16) home 65446 w12 34 time:always gate:seen-ring spawnlist[86]=Nobody b18 100 b19 11
- tmpl 316 Nobody     nib 3 dir 2 (13,16) home 65446 w12 34 time:always gate:seen-ring spawnlist[91]=Nobody b18 100 b19 11
- tmpl 317 Nobody     nib 3 dir 2 ( 4, 4) home 65446 w12 34 time:always gate:seen-ring spawnlist[86]=Nobody b18 100 b19 5
- tmpl 318 Nobody     nib 3 dir 2 ( 4,25) home 65446 w12 34 time:always gate:seen-ring spawnlist[91]=Nobody b18 100 b19 5
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev88 kind 2 nibble 3: tile 0x107+bit at offset (26,3)
- ev90 kind 1 nibble 3: tile 0x112+bit at offset (17,15)
## Anchor 323, key (107,198) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*323) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 324, key (108,198) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*324) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 325, key (109,198) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*325) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 326, key (116,209) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*326) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 327, key (117,213) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*327) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 328, key (114,210) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*328) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 304 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 329, key (114,211) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*329) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 330, key (114,212) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*330) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 331, key (117,209) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*331) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 332, key (117,216) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*332) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 333, key (117,212) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*333) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 334, key (118,216) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*334) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 305 Man        nib 3 dir 1 ( 5, 5) home  40 w12 28 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 335, key (123,209) dest 32 msg 85 chunk 109 (11x11) | party enters at song rec 32: (10,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*335) = 27 (5 = matches nothing).
### Branch 2 (key == 27, literal $D1CFC read)
- tmpl 455 Man        nib 3 dir 3 ( 5, 5) home  40 w12 36 time:always gate:seen-ring spawnlist[35]=Man b18 40 b19 11
## Anchor 336, key (174,202) dest 119 msg 24 chunk 196 (11x11) | party enters at song rec 119: (9,5) dir 3 song 15
### Branch 1, floor nibble 3
- tmpl 393 Man        nib 3 dir 2 ( 4, 3) home  70 w12 27 time:always gate:seen-ring spawnlist[17]=Man b18 90 b19 11
### Branch 1, floor nibble 4
- tmpl 394 Man        nib 4 dir 0 ( 3, 8) home  70 w12 27 time:always gate:ev73(init:CLEAR setter=dialog ev372 (2nd dispatch key 12)) spawnlist[17]=Man b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev72 kind 1 nibble 4: tile 0x112+bit at offset (5,7)
## Anchor 337, key (177,199) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*337) = 17 (5 = matches nothing).
### Branch 2 (key == 17, literal $D1CFC read)
- tmpl 448 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 10 time:always gate:seen-ring spawnlist[39,39,39]=Nobody+Nobody+Nobody b18 100 b19 2
## Anchor 338, key (174,205) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*338) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 392 Man        nib 3 dir 1 ( 5, 5) home  40 w12 27 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 339, key (175,206) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*339) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 340, key (177,206) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*340) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 341, key (179,206) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*341) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 391 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 342, key (181,206) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*342) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 343, key (183,206) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*343) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 344, key (248,143) dest 136 msg 83 chunk 213 (11x11) | party enters at song rec 136: (5,2) dir 2 song 11
### Branch 1, floor nibble 1
- tmpl 399 Man        nib 1 dir 2 ( 5, 4) home  70 w12 29 time:always gate:seen-ring spawnlist[15]=Man b18 90 b19 11
### Branch 1, floor nibble 3
- tmpl 400 Man        nib 3 dir 2 ( 5, 5) home  70 w12 29 time:always gate:seen-ring spawnlist[15]=Man b18 90 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev137 kind 3 nibble 1: MODE-5 SPAWN if bit 137 set: code 1114 (cat 17) at offset (8,6)
## Anchor 345, key (241,141) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*345) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 346, key (241,142) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*346) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 347, key (241,143) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*347) = 19 (5 = matches nothing).
### Branch 1, floor nibble 4
- tmpl 398 Woman      nib 4 dir 2 ( 3, 1) home  40 w12 29 time:always gate:ev138(init:SET) spawnlist[26]=Woman b18 40 b19 11
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 348, key (243,139) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*348) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 396 Man        nib 3 dir 1 ( 5, 5) home  40 w12 29 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 349, key (244,139) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*349) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 395 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 350, key (237,136) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*350) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 351, key (245,139) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*351) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 352, key (246,140) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*352) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 353, key (248,141) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*353) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 354, key (249,141) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*354) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 355, key (238,135) dest 121 msg 16 chunk 198 (11x11) | party enters at song rec 121: (5,9) dir 0 song 2
### Branch 1, floor nibble 3
- tmpl 397 Man        nib 3 dir 2 ( 1, 1) home  70 w12 29 time:always gate:seen-ring spawnlist[15]=Man b18 90 b19 11
## Anchor 356, key (238,152) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
Branch-2 byte ($D1CFC+10*356) = 29 (5 = matches nothing).
### Branch 2 (key == 29, literal $D1CFC read)
- tmpl  27 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2
## Anchor 357, key (308,123) dest 172 msg 83 chunk 249 (32x32) | party enters at song rec 172: (28,30) dir 0 song 14
### Branch 1, floor nibble 3
- tmpl 320 Guardian   nib 3 dir 2 (28,24) home  70 w12  8 time:always gate:ev76(init:SET) spawnlist[166]=Guardian b18 90 b19 2
- tmpl 321 Man        nib 3 dir 0 (28,15) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
- tmpl 322 Man        nib 3 dir 0 (23,13) home 65446 w12  8 time:always gate:seen-ring spawnlist[171]=Man b18 10 b19 5
- tmpl 323 Man        nib 3 dir 0 (19, 7) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
- tmpl 324 Man        nib 3 dir 0 (27, 3) home 65446 w12  8 time:always gate:seen-ring spawnlist[171]=Man b18 10 b19 5
- tmpl 325 Man        nib 3 dir 0 (13, 3) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
- tmpl 326 Man        nib 3 dir 0 ( 7, 3) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
- tmpl 327 Man        nib 3 dir 0 ( 5, 4) home 65446 w12  8 time:always gate:seen-ring spawnlist[171]=Man b18 10 b19 5
- tmpl 328 Man        nib 3 dir 0 ( 5,25) home 65446 w12  8 time:always gate:seen-ring spawnlist[172]=Man b18 10 b19 5
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev77 kind 1 nibble 3: tile 0x112+bit at offset (28,27)
- ev78 kind 3 nibble 3: MODE-5 SPAWN if bit 78 set: code 646 (cat 10) at offset (3,5)
## Anchor 358, key (311,124) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*358) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 319 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 359, key (305,125) dest 51 msg 19 chunk 128 (11x11) | party enters at song rec 51: (5,8) dir 0 song 9
Branch-2 byte ($D1CFC+10*359) = 7 (5 = matches nothing).
### Branch 2 (key == 7, literal $D1CFC read)
- tmpl 429 Man        nib 3 dir 2 ( 5, 1) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 430 Man        nib 3 dir 2 ( 6, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8]=Man b18 40 b19 2
- tmpl 431 Woman      nib 3 dir 2 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[10]=Woman b18 40 b19 11
- tmpl 432 Woman      nib 3 dir 2 ( 6, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[25]=Woman b18 60 b19 12
## Anchor 360, key (305,126) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*360) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 361, key (306,123) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*361) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 362, key (308,127) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*362) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 363, key (309,122) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*363) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 364, key (309,126) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*364) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 365, key (310,122) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*365) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 366, key (297,122) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
Branch-2 byte ($D1CFC+10*366) = 29 (5 = matches nothing).
### Branch 2 (key == 29, literal $D1CFC read)
- tmpl  27 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2
## Anchor 367, key (243,25) dest 169 msg 83 chunk 246 (32x32) | party enters at song rec 169: (15,30) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl 413 Lucius     nib 3 dir 2 (23,23) home  90 w12  5 time:always gate:seen-ring spawnlist[173]=Lucius b18 90 b19 2
- tmpl 414 Nobody     nib 3 dir 0 ( 5, 3) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
- tmpl 415 Nobody     nib 3 dir 3 ( 2,23) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
- tmpl 416 Nobody     nib 3 dir 3 (27, 5) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 2
- tmpl 417 Nobody     nib 3 dir 2 (26,29) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 2
- tmpl 418 Nobody     nib 3 dir 2 (24,16) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
## Anchor 368, key (306,31) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*368) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 369, key (307,29) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*369) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 370, key (308,28) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*370) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 371, key (308,31) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*371) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 372, key (310,27) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*372) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 373, key (312,27) dest 69 msg 26 chunk 146 (11x11) | party enters at song rec 69: (9,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*373) = 10 (5 = matches nothing).
### Branch 2 (key == 10, literal $D1CFC read)
- tmpl 438 Man        nib 3 dir 1 ( 7, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[8,10]=Man+Woman b18 40 b19 2
- tmpl 439 Man        nib 3 dir 1 ( 2, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[11]=Man b18 40 b19 11
## Anchor 374, key (312,28) dest 55 msg 26 chunk 132 (11x11) | party enters at song rec 55: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*374) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 375, key (314,29) dest 56 msg 26 chunk 133 (11x11) | party enters at song rec 56: (5,8) dir 0 song 10
Branch-2 byte ($D1CFC+10*375) = 9 (5 = matches nothing).
### Branch 2 (key == 9, literal $D1CFC read)
- tmpl 437 Man        nib 3 dir 2 ( 5, 4) home  40 w12 36 time:always gate:seen-ring spawnlist[7,9]=Man+Woman b18 40 b19 2
## Anchor 376, key (309,25) dest 52 msg 25 chunk 129 (11x11) | party enters at song rec 52: (5,2) dir 2 song 3
Branch-2 byte ($D1CFC+10*376) = 16 (5 = matches nothing).
### Branch 2 (key == 16, literal $D1CFC read)
- tmpl 447 Nobody     nib 3 dir 0 ( 5, 6) home 100 w12 36 time:always gate:seen-ring spawnlist[39,39]=Nobody+Nobody b18 100 b19 2
## Anchor 377, key (312,25) dest 54 msg 83 chunk 131 (11x11) | party enters at song rec 54: (8,5) dir 3 song 11
Branch-2 byte ($D1CFC+10*377) = 18 (5 = matches nothing).
### Branch 2 (key == 18, literal $D1CFC read)
- tmpl 449 Man        nib 3 dir 2 ( 5, 1) home  80 w12 36 time:FE:onl gate:seen-ring spawnlist[32]=Man b18 100 b19 2
- tmpl 450 Man        nib 3 dir 1 ( 3, 4) home  80 w12 36 time:always gate:seen-ring spawnlist[62,63,63]=Man+Man+Man b18 90 b19 2
## Anchor 378, key (308,27) dest 49 msg 19 chunk 126 (11x11) | party enters at song rec 49: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*378) = 6 (5 = matches nothing).
### Branch 2 (key == 6, literal $D1CFC read)
- tmpl 426 Man        nib 3 dir 2 ( 5, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[23]=Man b18 40 b19 2
- tmpl 427 Man        nib 3 dir 3 ( 4, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 428 Woman      nib 3 dir 2 ( 2, 6) home  40 w12 36 time:always gate:seen-ring spawnlist[9]=Woman b18 40 b19 2
## Anchor 379, key (314,27) dest 43 msg 15 chunk 120 (11x11) | party enters at song rec 43: (8,5) dir 3 song 9
Branch-2 byte ($D1CFC+10*379) = 19 (5 = matches nothing).
### Branch 2 (key == 19, literal $D1CFC read)
- tmpl 451 Man        nib 3 dir 2 ( 4, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[24]=Man b18 40 b19 2
- tmpl 453 Man        nib 3 dir 2 ( 4, 8) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[7]=Man b18 40 b19 2
- tmpl 452 Woman      nib 4 dir 1 ( 7, 2) home  40 w12 36 time:FE:onl gate:seen-ring spawnlist[26]=Woman b18 40 b19 11
- tmpl 454 Man        nib 4 dir 2 ( 4, 7) home  40 w12 36 time:FF:onl gate:seen-ring spawnlist[34]=Man b18 40 b19 11
## Anchor 380, key (309,31) dest 48 msg 18 chunk 125 (11x11) | party enters at song rec 48: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*380) = 20 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 406 Man        nib 3 dir 1 ( 5, 5) home  40 w12 26 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
### Branch 2 (key == 20, literal $D1CFC read)
- tmpl 446 Man        nib 3 dir 2 ( 7, 2) home  40 w12 36 time:always gate:seen-ring spawnlist[31]=Man b18 80 b19 2
## Anchor 381, key (310,32) dest 47 msg 29 chunk 124 (11x11) | party enters at song rec 47: (8,5) dir 3 song 13
Branch-2 byte ($D1CFC+10*381) = 21 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 407 Nobody     nib 3 dir 2 ( 4, 6) home  90 w12  2 time:always gate:seen-ring spawnlist[98]=Nobody b18 90 b19 2
## Anchor 382, key (312,29) dest 45 msg 14 chunk 122 (11x11) | party enters at song rec 45: (5,7) dir 0 song 5
Branch-2 byte ($D1CFC+10*382) = 22 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 408 Nobody     nib 3 dir 2 ( 6, 5) home  90 w12  3 time:always gate:seen-ring spawnlist[111]=Nobody b18 90 b19 2
## Anchor 383, key (310,25) dest 46 msg 28 chunk 123 (11x11) | party enters at song rec 46: (2,4) dir 1 song 12
Branch-2 byte ($D1CFC+10*383) = 23 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 409 Nobody     nib 3 dir 0 ( 5, 8) home  90 w12  4 time:always gate:seen-ring spawnlist[117]=Nobody b18 90 b19 11
### Branch 2 (key == 23, literal $D1CFC read)
- tmpl 456 Nobody     nib 3 dir 0 ( 7, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[119]=Nobody b18 90 b19 11
## Anchor 384, key (310,28) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
Branch-2 byte ($D1CFC+10*384) = 24 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 410 Nobody     nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[127]=Nobody b18 90 b19 11
### Branch 2 (key == 24, literal $D1CFC read)
- tmpl 457 Nobody     nib 3 dir 1 ( 0, 1) home  90 w12  5 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 11
- tmpl 458 Nobody     nib 3 dir 1 ( 8, 3) home  90 w12 36 time:always gate:seen-ring spawnlist[128]=Nobody b18 90 b19 2
## Anchor 385, key (310,29) dest 81 msg 32 chunk 158 (11x11) | party enters at song rec 81: (9,7) dir 3 song 15
Branch-2 byte ($D1CFC+10*385) = 26 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 412 Nobody     nib 3 dir 3 ( 2, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 2
### Branch 2 (key == 26, literal $D1CFC read)
- tmpl 460 Nobody     nib 3 dir 0 ( 5, 5) home  90 w12 36 time:always gate:seen-ring spawnlist[144]=Nobody b18 90 b19 11
## Anchor 386, key (311,27) dest 87 msg 30 chunk 164 (11x11) | party enters at song rec 87: (8,1) dir 2 song 7
Branch-2 byte ($D1CFC+10*386) = 25 (5 = matches nothing).
### Branch 1, floor nibble 3
- tmpl 411 Nobody     nib 3 dir 3 ( 2, 8) home  90 w12  6 time:always gate:seen-ring spawnlist[135]=Nobody b18 90 b19 11
### Branch 2 (key == 25, literal $D1CFC read)
- tmpl 459 Nobody     nib 3 dir 0 ( 5, 6) home  90 w12 36 time:always gate:seen-ring spawnlist[136]=Nobody b18 90 b19 11
## Anchor 387, key (316,32) dest 53 msg 27 chunk 130 (11x11) | party enters at song rec 53: (8,5) dir 3 song 10
Branch-2 byte ($D1CFC+10*387) = 11 (5 = matches nothing).
### Branch 2 (key == 11, literal $D1CFC read)
- tmpl 443 Woman      nib 3 dir 0 ( 5, 9) home  60 w12 36 time:always gate:seen-ring spawnlist[28]=Woman b18 60 b19 2
## Anchor 388, key (317,34) dest 67 msg 27 chunk 144 (11x11) | party enters at song rec 67: (5,9) dir 0 song 10
Branch-2 byte ($D1CFC+10*388) = 15 (5 = matches nothing).
### Branch 2 (key == 15, literal $D1CFC read)
- tmpl 440 Woman      nib 3 dir 3 ( 8, 7) home  60 w12 36 time:always gate:seen-ring spawnlist[27]=Woman b18 60 b19 11
- tmpl 441 Woman      nib 3 dir 2 ( 3, 2) home  60 w12 36 time:FE:onl gate:seen-ring spawnlist[29]=Woman b18 60 b19 2
## Anchor 389, key (274,97) dest 163 msg 83 chunk 240 (32x32) | party enters at song rec 163: (30,5) dir 3 song 10
### Branch 1, floor nibble 3
- tmpl 381 Man        nib 3 dir 1 (28, 4) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 11
- tmpl 382 Man        nib 3 dir 0 ( 9, 2) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 2
- tmpl 383 Man        nib 3 dir 2 (18,24) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 11
- tmpl 384 Man        nib 3 dir 3 (12,25) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 2
- tmpl 385 Man        nib 3 dir 1 ( 9,25) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 2
- tmpl 386 Man        nib 3 dir 2 (12,14) home  70 w12 30 time:always gate:seen-ring spawnlist[19]=Man b18 90 b19 2
- tmpl 387 Man        nib 3 dir 1 (19, 4) home  70 w12 30 time:always gate:seen-ring spawnlist[19,19]=Man+Man b18 90 b19 11
- tmpl 388 Man        nib 3 dir 0 (21,21) home  70 w12 30 time:always gate:seen-ring spawnlist[19,19,19]=Man+Man+Man b18 90 b19 11
## Anchor 390, key (312,82) dest 171 msg 83 chunk 248 (32x32) | party enters at song rec 171: (16,2) dir 2 song 10
### Branch 1, floor nibble 3
- tmpl 288 Man        nib 3 dir 0 (14,23) home  90 w12 19 time:always gate:seen-ring spawnlist[185]=Man b18 90 b19 11
- tmpl 289 Man        nib 3 dir 0 (14,19) home  90 w12 19 time:always gate:seen-ring spawnlist[185]=Man b18 90 b19 11
- tmpl 290 Man        nib 3 dir 0 (14,14) home  90 w12 19 time:always gate:seen-ring spawnlist[185]=Man b18 90 b19 11
- tmpl 291 Man        nib 3 dir 0 ( 8,16) home  90 w12 19 time:always gate:seen-ring spawnlist[185]=Man b18 90 b19 11
## Anchor 391, key (331,91) dest 122 msg 83 chunk 199 (11x11) | party enters at song rec 122: (5,9) dir 0 song 7
### Branch 1, floor nibble 5
- tmpl 390 Tutu       nib 5 dir 0 ( 5, 4) home 65466 w12 19 time:always gate:ev80(init:CLEAR setter=Tutu script op-11 $1A420 (b3=1)) spawnlist[186,138,137,137]=Tutu+Nobody+Nobody+Nobody b18 10 b19 5
### Branch 1, floor nibble 6
- tmpl 389 Tutu       nib 6 dir 0 ( 5, 3) home  70 w12 19 time:always gate:ev79(init:SET clearer=Tutu script op-11 $1A418 (b3=0)) spawnlist[186]=Tutu b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev85 kind 3 nibble 5: MODE-5 SPAWN if bit 85 set: code 339 (cat 5) at offset (3,6)
- ev81 kind 1 nibble 6: tile 0x112+bit at offset (5,4)
## Anchor 392, key (12,184) dest 170 msg 83 chunk 247 (32x32) | party enters at song rec 170: (15,30) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl 424 Darius     nib 3 dir 2 (15, 9) home  60 w12 34 time:always gate:ev144(init:SET) spawnlist[110,114,117,127,138,143]=Darius+Nobody+Nobody+Nobody+Nobody+Nobody b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev143 kind 1 nibble 3: tile 0x112+bit at offset (15,27)
## Anchor 393, key (330,62) dest 158 msg 89 chunk 235 (32x32) | party enters at song rec 158: (31,15) dir 3 song 1
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev93 kind 3 nibble 3: MODE-5 SPAWN if bit 93 set: code 648 (cat 10) at offset (0,15)
## Anchor 394, key (218,87) dest 173 msg 33 chunk 250 (32x32) | party enters at song rec 173: (13,30) dir 0 song 4
### Branch 1, floor nibble 3
- tmpl 374 Nobody     nib 3 dir 1 (12,27) home 65466 w12 34 time:always gate:seen-ring spawnlist[48,46,45]=Nobody+Nobody+Nobody b18 90 b19 5
- tmpl 375 Nobody     nib 3 dir 2 ( 7,22) home 65466 w12 34 time:always gate:seen-ring spawnlist[49]=Nobody b18 90 b19 5
- tmpl 376 Nobody     nib 3 dir 1 (14,20) home 65466 w12 34 time:always gate:seen-ring spawnlist[49]=Nobody b18 90 b19 5
- tmpl 377 Nobody     nib 3 dir 2 (25,10) home 65466 w12 34 time:always gate:seen-ring spawnlist[49]=Nobody b18 90 b19 5
- tmpl 378 Nobody     nib 3 dir 0 ( 7,11) home 65466 w12 34 time:always gate:seen-ring spawnlist[48,48,47,46]=Nobody+Nobody+Nobody+Nobody b18 90 b19 5
- tmpl 379 Nobody     nib 3 dir 1 (13, 9) home 65466 w12 34 time:always gate:seen-ring spawnlist[49]=Nobody b18 90 b19 5
- tmpl 380 Nobody     nib 3 dir 1 (24,15) home 65466 w12 34 time:always gate:seen-ring spawnlist[49]=Nobody b18 90 b19 5
## Anchor 395, key (136,47) dest 127 msg 16 chunk 204 (11x11) | party enters at song rec 127: (7,9) dir 0 song 13
### Branch 1, floor nibble 2
- tmpl 258 Nobody     nib 2 dir 2 ( 5, 2) home  90 w12  2 time:always gate:seen-ring spawnlist[188]=Nobody b18 90 b19 2
### Branch 1, floor nibble 3
- tmpl 257 Guardian   nib 3 dir 2 ( 7, 8) home  90 w12 20 time:FF:onl gate:seen-ring spawnlist[74]=Guardian b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev106 kind 1 nibble 3: tile 0x112+bit at offset (6,7)
## Anchor 396, key (303,118) dest 129 msg 33 chunk 206 (11x11) | party enters at song rec 129: (9,1) dir 3 song 5
### Branch 1, floor nibble 2
- tmpl 260 Nobody     nib 2 dir 2 ( 8, 7) home 65446 w12 34 time:always gate:seen-ring spawnlist[92]=Nobody b18 10 b19 11
- tmpl 261 Nobody     nib 2 dir 2 ( 3, 8) home 65446 w12 34 time:always gate:seen-ring spawnlist[92]=Nobody b18 10 b19 11
- tmpl 262 Flamory    nib 2 dir 2 ( 3, 3) home  90 w12 34 time:always gate:seen-ring spawnlist[93]=Flamory b18 10 b19 11
### Branch 1, floor nibble 3
- tmpl 259 Nobody     nib 3 dir 1 ( 6, 2) home 65446 w12 34 time:always gate:seen-ring spawnlist[90,90,90]=Nobody+Nobody+Nobody b18 10 b19 17
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev107 kind 1 nibble 3: tile 0x112+bit at offset (8,1)
## Anchor 398, key (185,40) dest 132 msg 5 chunk 209 (11x11) | party enters at song rec 132: (9,8) dir 3 song 2
### Branch 1, floor nibble 3
- tmpl 420 Man        nib 3 dir 0 ( 2, 7) home 65446 w12 34 time:always gate:seen-ring spawnlist[169]=Man b18 10 b19 5
- tmpl 421 Man        nib 3 dir 0 ( 4, 0) home 65446 w12  8 time:FF:onl gate:seen-ring spawnlist[169]=Man b18 10 b19 5
- tmpl 422 Man        nib 3 dir 0 ( 0, 1) home 65446 w12  8 time:FF:onl gate:seen-ring spawnlist[167]=Man b18 10 b19 5
- tmpl 423 Man        nib 3 dir 0 ( 6, 3) home 65446 w12  8 time:FF:onl gate:seen-ring spawnlist[167]=Man b18 10 b19 5
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev124 kind 2 nibble 3: tile 0x107+bit at offset (2,8)
## Anchor 399, key (301,54) dest 39 msg 73 chunk 116 (11x11) | party enters at song rec 39: (5,7) dir 0 song 4
### Branch 1, floor nibble 3
- tmpl 419 Nobody     nib 3 dir 2 ( 7, 2) home  90 w12  7 time:always gate:seen-ring spawnlist[143]=Nobody b18 90 b19 11
## Anchor 400, key (132,17) dest 143 msg 33 chunk 220 (11x11) | party enters at song rec 143: (9,9) dir 0 song 14
### Branch 1, floor nibble 1
- tmpl 354 Motarin    nib 1 dir 3 ( 4, 7) home 65446 w12  8 time:always gate:ev159(init:SET) spawnlist[192,172,172,171,171]=Motarin+Man+Man+Man+Man b18 10 b19 5
### Branch 1, floor nibble 2
- tmpl 357 Man        nib 2 dir 1 ( 9, 8) home 65446 w12  8 time:always gate:seen-ring spawnlist[172,172,172]=Man+Man+Man b18 10 b19 5
- tmpl 358 Man        nib 2 dir 1 ( 3, 7) home 65446 w12  8 time:always gate:seen-ring spawnlist[172,171,169]=Man+Man+Man b18 10 b19 5
### Branch 1, floor nibble 3
- tmpl 355 Man        nib 3 dir 2 ( 5, 9) home 65446 w12  8 time:always gate:seen-ring spawnlist[172,171,170]=Man+Man+Man b18 10 b19 5
- tmpl 356 Man        nib 3 dir 2 ( 6, 4) home 65446 w12  8 time:always gate:seen-ring spawnlist[172,170,171]=Man+Man+Man b18 10 b19 5
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev158 kind 1 nibble 3: tile 0x112+bit at offset (8,7)
## Anchor 402, key (338,105) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
### Branch 1, floor nibble 3
- tmpl 287 Nobody     nib 3 dir 3 ( 2, 1) home  70 w12 34 time:always gate:seen-ring spawnlist[86]=Nobody b18 10 b19 2
## Anchor 403, key (263,154) dest 139 msg 33 chunk 216 (11x11) | party enters at song rec 139: (7,0) dir 2 song 13
### Branch 1, floor nibble 1
- tmpl 404 Guardian   nib 1 dir 0 ( 6, 3) home  70 w12 10 time:always gate:seen-ring spawnlist[75]=Guardian b18 90 b19 2
- tmpl 405 Guardian   nib 1 dir 0 ( 3, 9) home  70 w12 10 time:always gate:seen-ring spawnlist[75]=Guardian b18 90 b19 2
### Branch 1, floor nibble 2
- tmpl 402 Guardian   nib 2 dir 1 ( 2, 9) home  70 w12 10 time:always gate:seen-ring spawnlist[75]=Guardian b18 90 b19 2
- tmpl 403 Guardian   nib 2 dir 3 ( 7, 9) home  70 w12 10 time:always gate:seen-ring spawnlist[75]=Guardian b18 90 b19 2
### Branch 1, floor nibble 3
- tmpl 401 Guardian   nib 3 dir 0 ( 7, 6) home  70 w12 10 time:always gate:seen-ring spawnlist[75]=Guardian b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev108 kind 3 nibble 1: MODE-5 SPAWN if bit 108 set: code 641 (cat 10) at offset (8,2)
- ev112 kind 1 nibble 1: tile 0x112+bit at offset (5,4)
- ev113 kind 1 nibble 1: tile 0x112+bit at offset (5,9)
- ev110 kind 1 nibble 2: tile 0x112+bit at offset (2,8)
- ev111 kind 1 nibble 2: tile 0x112+bit at offset (7,8)
- ev109 kind 1 nibble 3: tile 0x112+bit at offset (5,9)
## Anchor 404, key (244,210) dest 140 msg 19 chunk 217 (11x11) | party enters at song rec 140: (1,5) dir 1 song 9
### Branch 1, floor nibble 3
- tmpl 343 Poor Amo   nib 3 dir 1 ( 6, 3) home  80 w12  6 time:always gate:seen-ring spawnlist[193]=Poor Amo b18 10 b19 2
- tmpl 344 Nobody     nib 3 dir 3 ( 8, 3) home  80 w12  6 time:always gate:seen-ring spawnlist[140]=Nobody b18 10 b19 2
- tmpl 345 Nobody     nib 3 dir 2 ( 3, 2) home  80 w12  6 time:always gate:seen-ring spawnlist[140]=Nobody b18 10 b19 2
- tmpl 346 Nobody     nib 3 dir 0 ( 3, 8) home  80 w12  6 time:always gate:seen-ring spawnlist[140]=Nobody b18 10 b19 2
- tmpl 347 Nobody     nib 3 dir 3 ( 8, 7) home  80 w12  6 time:always gate:seen-ring spawnlist[140]=Nobody b18 10 b19 2
## Anchor 405, key (329,184) dest 131 msg 16 chunk 208 (11x11) | party enters at song rec 131: (4,1) dir 2 song 15
### Branch 1, floor nibble 2
- tmpl 342 Fezzik     nib 2 dir 2 ( 3, 8) home  60 w12 34 time:always gate:ev99(init:SET) spawnlist[108,113,121,130,137,145]=Fezzik+Nobody+Nobody+Nobody+Nobody+Nobody b18 90 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev100 kind 3 nibble 2: MODE-5 SPAWN if bit 100 set: code 650 (cat 10) at offset (2,5)
## Anchor 406, key (163,114) dest 30 msg 16 chunk 107 (11x11) | party enters at song rec 30: (8,5) dir 3 song 2
### Branch 1, floor nibble 3
- tmpl 348 Carl       nib 3 dir 2 ( 3, 2) home  80 w12  3 time:always gate:seen-ring spawnlist[194]=Carl b18 10 b19 2
## Anchor 407, key (280,182) dest 144 msg 24 chunk 221 (11x11) | party enters at song rec 144: (5,9) dir 0 song 11
### Branch 1, floor nibble 3
- tmpl 350 Nobody     nib 3 dir 1 ( 4, 6) home 65456 w12 34 time:always gate:ev149(init:SET) spawnlist[198,199,197,197]=Nobody+Nobody+Nobody+Nobody b18 10 b19 2
- tmpl 352 Nobody     nib 3 dir 2 ( 7, 4) home 65456 w12 34 time:always gate:seen-ring spawnlist[198,199,199,197]=Nobody+Nobody+Nobody+Nobody b18 10 b19 2
### Branch 1, floor nibble 4
- tmpl 351 Nobody     nib 4 dir 3 ( 6, 5) home 65456 w12 34 time:always gate:ev151(init:SET) spawnlist[198,199,197,197]=Nobody+Nobody+Nobody+Nobody b18 10 b19 2
### Branch 1, floor nibble 5
- tmpl 353 Abattoir   nib 5 dir 0 ( 6, 7) home 65456 w12 34 time:always gate:ev153(init:SET) spawnlist[196,198,198,199,199,91]=Abattoir+Nobody+Nobody+Nobody+Nobody+Nobody b18 10 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev155 kind 1 nibble 3: tile 0x112+bit at offset (1,3)
- ev156 kind 1 nibble 4: tile 0x112+bit at offset (9,3)
- ev157 kind 3 nibble 4: MODE-5 SPAWN if bit 157 set: code 1119 (cat 17) at offset (8,8)
## Anchor 408, key (60,177) dest 74 msg 31 chunk 151 (11x11) | party enters at song rec 74: (1,9) dir 1 song 14
### Branch 1, floor nibble 3
- tmpl 359 Eddie      nib 3 dir 0 ( 5, 9) home  90 w12  5 time:always gate:seen-ring spawnlist[200]=Eddie b18 10 b19 2
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev114 kind 3 nibble 3: MODE-5 SPAWN if bit 114 set: code 863 (cat 13) at offset (2,0)
## Anchor 409, key (38,88) dest 39 msg 73 chunk 116 (11x11) | party enters at song rec 39: (5,7) dir 0 song 4
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev145 kind 2 nibble 3: tile 0x107+bit at offset (4,5)
## Anchor 449, key (55,60) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
Branch-2 byte ($D1CFC+10*449) = 28 (5 = matches nothing).
### Branch 2 (key == 28, literal $D1CFC read)
- tmpl 461 Man        nib 3 dir 2 ( 5, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[20]=Man b18 40 b19 11
### Location events (world_enter_location 3rd loop; only the nibble-matching one fires)
- ev115 kind 3 nibble 3: MODE-5 SPAWN if bit 115 set: code 864 (cat 13) at offset (2,1)
## Anchor 450, key (67,121) dest 66 msg 26 chunk 143 (11x11) | party enters at song rec 66: (5,8) dir 0 song 7
Branch-2 byte ($D1CFC+10*450) = 28 (5 = matches nothing).
### Branch 2 (key == 28, literal $D1CFC read)
- tmpl 461 Man        nib 3 dir 2 ( 5, 7) home  40 w12 36 time:always gate:seen-ring spawnlist[20]=Man b18 40 b19 11
## Anchor 451, key (151,75) dest 29 msg 71 chunk 106 (11x11) | party enters at song rec 29: (7,8) dir 0 song 2
Branch-2 byte ($D1CFC+10*451) = 29 (5 = matches nothing).
### Branch 2 (key == 29, literal $D1CFC read)
- tmpl  27 Rashiid    nib 3 dir 2 ( 5, 3) home  40 w12 29 time:always gate:seen-ring spawnlist[71,72,72]=Rashiid+Man+Man b18 40 b19 2

## Anchors with no placement NPC and no location event

50 anchors: 0, 3, 5, 21, 22, 212, 397, 401, 410, 411, 412, 413, 414, 415, 416, 417, 418, 419, 420, 421, 422, 423, 424, 425, 426, 427, 428, 429, 430, 431, 432, 433, 434, 435, 436, 437, 438, 439, 440, 441, 442, 443, 444, 445, 446, 447, 448, 452, 453, 454

(Anchors 0-29 are (999,999) placeholders and are unreachable as $FF0E92 in normal play.)

## world_tick random-spawn pools (NOT entry spawns)

Anchors 2 and 4 are (999,999) placeholders, so these templates never spawn via `world_enter_location`. `world_tick` ($021BC4) randomly spawns one template with placement key low10 == 2 per tick-window, and ($021D80) one with low10 == 4 (with extra conditions: x-byte vs cell, +14 byte vs threshold, sys_condition_test on the y-byte).
### Pool low10 == 2
- tmpl  30 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  31 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  32 Man        nib 3 dir 0 (99,99) home  40 w12 32 time:always gate:seen-ring spawnlist[69,70,70]=Man+Man+Man b18 40 b19 2
- tmpl  33 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[50,44]=Man+Nobody b18 40 b19 5
- tmpl  34 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[54,47,55,53]=Man+Nobody+Man+Man b18 40 b19 5
- tmpl  35 Man        nib 3 dir 0 (99,99) home 65476 w12 34 time:always gate:seen-ring spawnlist[57,48,56,54,55,53]=Man+Nobody+Man+Man+Man+Man b18 40 b19 5
### Pool low10 == 4
- tmpl  36 Nobody     nib 3 dir 0 (91, 0) home 65466 w12 34 time:always gate:seen-ring spawnlist[161,161,161,161]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  37 Nobody     nib 3 dir 0 (91, 2) home 65466 w12 34 time:always gate:seen-ring spawnlist[162,162,162,161]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  38 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,162,162,162]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  39 Nobody     nib 3 dir 0 (91, 2) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,162,162,162,161]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  40 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[163,163,163,162,162,161]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  41 Nobody     nib 3 dir 0 (90, 1) home  70 w12 31 time:always gate:seen-ring spawnlist[162,162,162]=Nobody+Nobody+Nobody b18 40 b19 2
- tmpl  42 Man        nib 3 dir 0 (99, 1) home  40 w12 19 time:always gate:seen-ring spawnlist[21,21]=Man+Man b18 40 b19 5
- tmpl  43 Man        nib 3 dir 0 (99, 1) home  40 w12 14 time:always gate:seen-ring spawnlist[22,64,64]=Man+Man+Man b18 40 b19 5
- tmpl  44 Nobody     nib 3 dir 0 (91, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[175,175,178,178]=Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  45 Nobody     nib 3 dir 0 (99, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[176,176,179,179,178]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  46 Nobody     nib 3 dir 0 (99, 1) home 65466 w12 28 time:always gate:seen-ring spawnlist[177,177,180,180,179]=Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  47 Man        nib 3 dir 0 (91, 0) home 65466 w12 34 time:always gate:seen-ring spawnlist[50,50]=Man+Man b18 40 b19 5
- tmpl  48 Man        nib 3 dir 0 (91, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[51,51,51,51]=Man+Man+Man+Man b18 40 b19 5
- tmpl  49 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[54,52,52,52,9]=Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  50 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[54,55,53,53,52,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  51 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[56,54,55,54,55,53]=Man+Man+Man+Man+Man+Man b18 40 b19 5
- tmpl  52 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,56,54,55,53,9]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  53 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,57,56,54,55,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  54 Man        nib 3 dir 0 (99, 1) home 65466 w12 34 time:always gate:seen-ring spawnlist[57,55,55,55,55,10]=Man+Man+Man+Man+Man+Woman b18 40 b19 5
- tmpl  55 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[81,81]=Man+Man b18 40 b19 5
- tmpl  56 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,81,81]=Man+Man+Man b18 40 b19 5
- tmpl  57 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[79,79]=Man+Man b18 40 b19 5
- tmpl  58 Man        nib 3 dir 0 (91, 0) home 65466 w12 17 time:always gate:seen-ring spawnlist[81,81,80]=Man+Man+Man b18 40 b19 5
- tmpl  59 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,81,81,80]=Man+Man+Man+Man b18 40 b19 5
- tmpl  60 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[82,82,81,81]=Man+Man+Man+Man b18 40 b19 5
- tmpl  61 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[83,82,81,81]=Man+Man+Man+Man b18 40 b19 5
- tmpl  62 Man        nib 3 dir 0 (91, 1) home 65466 w12 17 time:always gate:seen-ring spawnlist[83,83,82,82,81,81]=Man+Man+Man+Man+Man+Man b18 40 b19 5
- tmpl  63 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[84]=Nobody b18 40 b19 5
- tmpl  64 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[84,84]=Nobody+Nobody b18 40 b19 5
- tmpl  65 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[85,84,84]=Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  66 Nobody     nib 3 dir 0 (90, 0) home 65476 w12 34 time:always gate:seen-ring spawnlist[85,85]=Nobody+Nobody b18 40 b19 5
- tmpl  67 Wyvern     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[88]=Wyvern b18 40 b19 5
- tmpl  68 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[89,89,88]=Nobody+Nobody+Wyvern b18 40 b19 5
- tmpl  69 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[89,89,89,88,88,88]=Nobody+Nobody+Nobody+Wyvern+Wyvern+Wyvern b18 40 b19 5
- tmpl  70 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[91,89,89,89,89,88]=Nobody+Nobody+Nobody+Nobody+Nobody+Wyvern b18 40 b19 5
- tmpl  71 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[91,90,90,89,89,89]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  72 Nobody     nib 3 dir 0 (99, 3) home 65476 w12 34 time:always gate:seen-ring spawnlist[92,91,91,90,90,89]=Nobody+Nobody+Nobody+Nobody+Nobody+Nobody b18 40 b19 5
- tmpl  73 Nobody     nib 3 dir 0 (99, 2) home 65476 w12 34 time:always gate:seen-ring spawnlist[189,189,189]=Nobody+Nobody+Nobody b18 40 b19 5

## Appendix: kind-3 events decoded (anchor/nibble for the world_enter_location mode-5 path)

In `npc_attitude_event_apply` the kind-3 path indexes $CF1C0 by +2×24, all 16 records are out of ROM there (dead). In `world_enter_location` the SAME records are decoded as anchor=(+2 & 0x3FF), nibble=(+2>>12): on entry to that (anchor, nibble) with the event bit set, a mode-5 entity with the record's code spawns.
- ev9: +2=12318 anchor 30 nibble 3 code 768 (cat 12) offset (4,3)
- ev10: +2=12318 anchor 30 nibble 3 code 66 (cat 1) offset (11,4)
- ev23: +2=12387 anchor 99 nibble 3 code 900 (cat 14) offset (6,5)
- ev24: +2=12392 anchor 104 nibble 3 code 1152 (cat 18) offset (3,7)
- ev30: +2=12413 anchor 125 nibble 3 code 1152 (cat 18) offset (9,8)
- ev68: +2=8459 anchor 267 nibble 2 code 775 (cat 12) offset (20,21)
- ev78: +2=12645 anchor 357 nibble 3 code 646 (cat 10) offset (3,5)
- ev85: +2=20871 anchor 391 nibble 5 code 339 (cat 5) offset (3,6)
- ev93: +2=12681 anchor 393 nibble 3 code 648 (cat 10) offset (0,15)
- ev100: +2=8597 anchor 405 nibble 2 code 650 (cat 10) offset (2,5)
- ev108: +2=4499 anchor 403 nibble 1 code 641 (cat 10) offset (8,2)
- ev114: +2=12696 anchor 408 nibble 3 code 863 (cat 13) offset (2,0)
- ev115: +2=12737 anchor 449 nibble 3 code 864 (cat 13) offset (2,1)
- ev126: +2=12609 anchor 321 nibble 3 code 1103 (cat 17) offset (7,9)
- ev137: +2=4440 anchor 344 nibble 1 code 1114 (cat 17) offset (8,6)
- ev157: +2=16791 anchor 407 nibble 4 code 1119 (cat 17) offset (8,8)

## Event-bit lifecycle ($FFC326), how the gates move

Initial state: `shop_merchant_scan` ($02B5F4, called at $01B75A new-game and $02F904 reset) sets bit *i* = top bit of event *i*'s w0 (i < 161) and clears bits 161-183. Save/load restores the bitmap from the save buffer ($030060 loop, 184 bits). During play the bits move only via: dialog events (first dispatch on rec+10: keys 12 SET / 13 CLEAR / 5 TOGGLE; second dispatch on rec+8: keys 12 SET / 13 CLEAR), script op-11 (`sys_event_run` $02DB06), and shop actions (bit 143 SET at $02DE46; bits 62/63 CLEAR at $02DFDC; bit 180 SET at $02E0C4). Whole-ROM op-11 scan finds 12 real sites ($1A1D8-$1A208 intro, $1A418/$1A420/$1A438/$1A480 Tutu, $1A508 Fezzik); full $D3102 dispatch enumeration finds NO dialog event that sets bits 0-8, 79, or 80.

Initially-CLEAR gating events and their setters:
- bit 6: Buc intro script op-11 $1A1E8 (b3=1), gates tmpl 4 Roakus @ anchor 47 nib 3
- bit 32: dialog ev231 (2nd dispatch key 12), gates tmpl 148 Xylotyl @ anchor 123 nib 6
- bit 33: dialog ev226 (1st dispatch key 12), gates tmpl 138 Nobody @ anchor 125 nib 3
- bit 73: dialog ev372 (2nd dispatch key 12), gates tmpl 394 Man @ anchor 336 nib 4
- bit 80: Tutu script op-11 $1A420 (b3=1), gates tmpl 390 Tutu @ anchor 391 nib 5
- bit 100: Fezzik script op-11 $1A508 (b3=1) [mode-5 gate, not a template gate]
- bit 131: dialog ev568 (2nd dispatch key 12), gates tmpl 333 MR. Belmont @ anchor 321 nib 3
- bit 132: dialog ev149 (1st dispatch key 12), gates tmpl 334 Lenny @ anchor 321 nib 3
- bit 139: dialog ev465 (1st dispatch key 12), gates tmpl 193 Yoppa @ anchor 195 nib 3

The three scene swaps this explains:
- **Buc classroom**: bits 0-5 SET at scan, so Thalmus/Roakus-3/Imino/Yoppa/Fezzik-7/Darius-8 spawn on first entry to anchors 30/43/34. The intro script ($1A1B0+, op-11s $1A1D8-$1A208) then CLEARs bits 0-5 and SETs bit 6, after the scene the classroom cast no longer respawns via placement, and Roakus-4 appears at anchor 47.
- **Tutu tower**: bit 79 SET at scan, so Tutu-389 is standing at anchor 391 nibble 6 (5,3) on first entry, the first meeting works. The Tutu script CLEARs bit 79 ($1A418) and SETs bit 80 ($1A420): on re-entry Tutu-389 is gone and Tutu-390 spawns at nibble 5 (5,4). Bit 81 is cleared then set by the same script ($1A438/$1A480) for its kind-1 tile writes.
- **Fezzik chamber**: bit 99 SET at scan, so Fezzik-342 is standing at anchor 405 nibble 2 (3,8) from the start. The Fezzik script SETs bit 100 ($1A508): on re-entry to 405/nib 2 the kind-3 mode-5 entity (code 650, Ring of Perfctin) spawns.

## Summary counts

- Templates: 462. Branch-1 (anchor,template) pairs: 462 (one anchor per template).
- Anchors with >=1 branch-1 template: 188; with none: 267.
- Branch-2 extra pairs (literal $D1CFC read): 472 across 274 anchors.
- Anchors with a placement NPC or location event: 405; with nothing: 50.
- Multi-floor anchors (>1 nibble): 23: 19[3, 4], 85[3, 4], 100[0, 1, 2, 3], 104[2, 3], 112[3, 4], 114[2, 3], 123[3, 4, 6], 137[3, 4, 5], 158[1, 2, 3], 164[1, 2, 3], 196[3, 4], 256[2, 3, 4], 267[2, 3], 303[2, 3, 4], 308[1, 2, 3], 336[3, 4], 344[1, 3], 391[5, 6], 395[2, 3], 396[2, 3], 400[1, 2, 3], 403[1, 2, 3], 407[3, 4, 5]
- Floor-nibble distribution over templates: {0: 4, 1: 10, 2: 37, 3: 387, 4: 17, 5: 5, 6: 2}
- Time-gated templates: +14 hi 0xFF (day-side, $FF0E16<=557): 14; 0xFE (night-side, >=558): 12.
- Bit-gated templates (kind-0 event): 49 (one kind-0 event each).
- Distinct spawn records used: 187 of 202; distinct names used: 54.
