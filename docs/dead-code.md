# Dead code in the shipped ROM (verified 2026-12-11)

Source: public repo Dayset/RoPSegaMD16, main 5dfeb7d. Original ROM MD5
`30c18fdbe2183f64702ae9f1a45d63f9`, verified.

## Method lesson: a name scan cannot prove dead code

An orphaned label with no name references and no fall-through is NOT
proof of dead code. Switch case arms are reached through computed jump
offset tables that hold relative offsets, not labels, so a
name-reference scan misses them entirely. This is exactly how code 109
at `L033944` was wrongly called dead: it is case 0 of the
`npc_place_char` switch table at `L0346F2` (see below). Before any
dead-code verdict in `rop.s`, decode the nearby `jmp *+2(pc,d0.w)`
dispatches (69 in the file) and check whether any offset lands on the
candidate address. Only the table decode settles it.

Each verdict below used: every name reference in `disasm/src/rop.s`,
every numeric address reference (`$addr` form) in `rop.s`, every label
or address mention anywhere else in the repo (`disasm/symbols/*.csv`,
tools, docs), the preceding instruction (fall-through or not), the
enclosing routine and whether it is live, and any computed jump or
dispatch table that could land on the address. A `dc.l` table entry
counts as live.

## Headline correction: code 109 is LIVE, not dead

`npc_place_char` contains an 18-case switch. Its head is at `L034716`:

```
L034716:
    cmp.l #$12,d0
    bcc.w L03409E
    asl.l #$1,d0
    move.w L0346F2(pc,d0.w),d0
    jmp *+2(pc,d0.w)
```

The table at `L0346F2` holds 18 signed word offsets from base `$034728`
(decoded from the ROM bytes, not from labels). All 18 targets land
exactly on instruction boundaries that are labels in the disassembly:

| case | target | label |
| --- | --- | --- |
| 0 | `$033944` | `L033944`, the code 109 block |
| 1 | `$03409E` | `L03409E`, shared default |
| 2 | `$0339A0` | `L0339A0`, bra to `L03472A` |
| 3 | `$033EFA` | `L033EFA` |
| 4 | `$03409E` | default |
| 5 | `$0339A4` | `L0339A4`, candidate 1 below |
| 6-10 | `$03409E` | default |
| 11 | `$033D88` | `L033D88` |
| 12 | `$033E30` | `L033E30` |
| 13 | `$033C8C` | `L033C8C` |
| 14-16 | `$03409E` | default |
| 17 | `$033B8C` | `L033B8C` |

The switch is fed only from the block at `L03392E`, reached when the
action argument `$a(a6)` equals 4. That block computes the index as
bits 4-9 of the first word of a character record (pointer in `-$26(a6)`,
built as record index times `$34` plus `ram_merchant_base`), then
branches to `L034716`. The default arm at `L03409E` re-derives the same
index from `-$22(a6)` and handles values above `$10`.

Consequence: error 109 CAN fire in normal play. When the switch index
is 0, control lands at `$033944`, calls `combat_move_unit`, and shows
the Void screen with N equal to 109 on any nonzero return. The live
Void sites are `$6D`-`$71` (seven), not `$6E`-`$71` (six). See
`docs/void-death-message.md` and `docs/error-codes.md`.

## 1. `L0339A4`: LIVE

Party-leader distance check inside `npc_place_char`. One name mention
in `rop.s` (its own definition), no numeric address references anywhere
in the repo, preceded by `bra.w L03472A` at `L0339A0`, so no
fall-through. Enclosing routine `npc_place_char` is live: four `jsr`
callers in `combat_turn_run` (`$022958`, `$02296A`, `$0229CC`,
`$022A0A`) and one at `$034B46`.

Reached by computed jump: case 5 of the table above, offset `-$D84`
from `$034728` to `$0339A4`. The block compares the character's x and y
against the party leader's position, threshold 3, and exits to
`L033AA0`. Verdict: LIVE, switch case arm.

## 2. `FUN_00dd1a`: DEAD

Ext-port pad read, block `$00DD1A`-`$00DD5B`. One name mention, no
numeric references. Preceded by `bra.b L00DCB8` at `$00DD18` (the end
of `pad2_read`), so no fall-through. Its first instruction is `rts`,
so even a call would return at once. The body after the `rts` is a
complete pad read for `pad_ext_ctrl` and `pad_ext_data`, mirroring
`pad2_read` exactly.

Enclosing area is live pad code: `pad2_read` has 8 `jsr` callers,
`pad1_read` has 1 caller plus boot calls to `pad1_read_boot`. But every
pad call site names `pad1_read` or `pad2_read` directly. There is no
pad dispatcher that selects a third port, and `pad_ext_ctrl` and
`pad_ext_data` are referenced nowhere else in the repo. Verdict: DEAD.
A stubbed-out third controller port read. The body is doubly
unreachable, behind the entry `rts` and with no callers.

## 3. `FUN_00df00`: DEAD

Unsigned 32-bit division wrapper, block `$00DF00`-`$00DF09`. One name
mention, no numeric references. Preceded by `rts` at `$00DEFE` (the
end of `math_mod32`), so no fall-through. Body: save d1, call
`math_udiv32`, restore d1, test d0, return. It returns the quotient
in d0.

The math family around it: `div32_signed` at `$00DEB2` (signed
quotient, 7 `jsr` callers, live), `math_rem32_signed` at `$00DEDA`
(signed remainder, 2 callers, live), `math_mod32` at `$00DEF4`
(unsigned remainder, 4 callers, live), `math_udiv32` at `$00DF0A`
(shared core, 4 internal `bsr` callers). `FUN_00df00` is the unsigned
quotient twin and has zero callers. No function-pointer table
references it. Verdict: DEAD. An unused helper, the one member of the
division family nothing calls.

## 4. `FUN_0297cc`: DEAD

Two bytes, `$0297CC`-`$0297CD`: `bra.b L0297BA`. One name mention, no
numeric references. Preceded by `bra.b L0297BE` at `$0297CA`, so no
fall-through. The bra jumps to the `unlk a6; rts` epilogue of the
preceding routine `world_party_member_at`. It sits in the gap between
`world_party_member_at` and `world_party_size`. Both enclosing
routines are live (`world_party_count` calls `world_party_size` and
`world_party_member_at`). The bra is inter-routine gap filler that
happens to decode as an instruction, not a routine. Verdict: DEAD.

## 5. `FUN_0297ee`: DEAD

Two bytes, `$0297EE`-`$0297EF`: `bra.b L0297DC`. One name mention, no
numeric references. Preceded by `bra.b L0297E0` at `$0297EC`, so no
fall-through. The bra jumps to the epilogue of `world_party_size`.
Same gap filler pattern, between `world_party_size` and
`world_party_count`. Verdict: DEAD.

## 6. `FUN_02cc12`: DEAD

Two bytes, `$02CC12`-`$02CC13`: `bra.b L02CC0C`. One name mention, no
numeric references. Preceded by `bra.b L02CBF6` at `$02CC10`, so no
fall-through. The bra jumps to the epilogue of `shop_category_count`.
Gap between `shop_category_count` (live, called by
`shop_count_category_items`) and `shop_count_category_items`. Verdict:
DEAD.

## 7. `FUN_02ecc8`: DEAD

Two bytes, `$02ECC8`-`$02ECC9`: `bra.b L02EC94`. One name mention, no
numeric references. Preceded by `bra.b L02ECB6` at `$02ECC6`, so no
fall-through. `L02EC94` is `unlk a6; rts`, the epilogue of the
enclosing routine `sys_struct24_read`. Gap between `sys_struct24_read`
(live, the placement gate routine) and `world_draw_link_icons`.
Verdict: DEAD.

## 8. `FUN_038850`: DEAD

Loop-continuation block of `combat_set_target`, `$038850`-`$038889`.
One name mention, no numeric references. Preceded by `rts` at
`$03884E`, so no fall-through. Enclosing routine `combat_set_target`
is live (called once, `jsr combat_set_target(pc)` at `$036F0C`).

The block increments the loop counter `-$2(a6)`, loops back to the
head `L0387F6` while the counter is below 6, and on exit checks the
party leader and calls `combat_victory_announce` or
`combat_lock_action` before returning 0 through the shared epilogue
`L03884A`. It is unreachable because the loop body falls through to
the exit at `L038848` instead of to this block: the body at `L0387F6`
checks one slot, optionally writes, then falls into `moveq #$1,d0` at
`L038848` and returns. The counter is set to 0 at entry and never
incremented on the executed path. The only other reference to the loop
head `L0387F6` anywhere is this block's own back-edge. The nearby
table `tbl_jump_table_038788` belongs to `spell_get_damage` (used at
`$03879E`), not to this routine, so no computed jump reaches `$038850`
either. Verdict: DEAD. An orphaned loop continuation. The shipped
routine runs its body once and returns 1, which may itself be a bug,
but that is a separate question from this block's reachability. Open:
whether running the body once is intended, or whether the orphaned
6-iteration loop is a shipped bug. That needs a live check of what
calls it with, at `$036F0C`.

## 9. `FUN_043314`: DEAD

Two bytes, `$043314`-`$043315`: `bra.b L04332E`. One name mention, no
numeric references. Preceded by `bra.b L04333A` at `$043312`, so no
fall-through. The bra jumps to the shared epilogue at `L04332E`
(`lea.l ram_save_field_016a; movem.l (a7)+,d0-d1; rts`) inside
`save_validate`. Enclosing routine `save_validate` is live (called
from boot at `$00030C`). The `ram.csv` note naming `FUN_043314` as a
read site of `$FF016A` is a documentation attribution, not a code
reference: the instruction at `$043314` reads nothing. Verdict: DEAD.
Gap filler inside `save_validate`, not a routine.

## Spot checks: the 362 orphaned L-labels

A name-reference scan of `rop.s` found 362 orphaned `L` labels, 8
orphaned `FUN_` labels, and 46 orphaned named routines. Most are NOT
dead. Two clusters were checked against the computed-jump pattern.
The `L013020` run inside `menu_verb_input` is a set of case arms (set
d6 to 3, 0, 1, 2, then branch to the shared tail), dispatched through
`jmp *+2(pc,d0.w)` at `$01306E`, `$013098`, `$0130F4` and `$01311E`.
The `L017270` cluster is a set of fraction arms (multiply by 7 and
divide by 8, multiply by 3 and divide by 4, and so on), dispatched
through `jmp *+2(pc,d0.w)` at `$01738C`. There are 69
`jmp *+2(pc,d0.w)` dispatches in `rop.s`. The computed-jump pattern
explains the bulk of the 362 orphaned `L` labels: they are switch case
arms reached through offset tables, not by name. The orphan count is
therefore not a dead-code count. The 9 candidates above were checked
individually because a name scan cannot tell a case arm from a
genuinely dead block. Only the table decode settles it.

## Previously documented dead code (index)

- Vessel spawner: `world_ensure_location_entity` (`$02C212`, the Q15
  block) is LIVE, not dead code. It is reached through the shop buy
  block (`$01FDC4` → `inv_apply_resource`, category-15 codes 960-963,
  jump table `$02C8C4`), so Ship and Dino are buyable from crafts
  merchants. The earlier dead-code verdict (2026-11-12) was wrong: it
  checked only event/grant sources, and no Q15 code is producible from
  those. See `docs/logic.md` section 3.7 and the README (#221).
- Handler `$1E5A0`: the command-23 dispatch entry (`$D566`, which
  calls `$1E5A0`) is dead code, so the handler is unreachable
  (static, resolved 2026-11-10). See `docs/architecture.md`.
- Case 8: the unreachable battle-start stub. See
  `docs/cutscene-case8.md`.
- Case 9: the unreachable 50-XP grant. See `docs/cutscene-case9.md`.

## What is still open

- Whether `combat_move_unit` returns nonzero through the case 0 and
  case 5 arms in normal play. Same live emulator breakpoint probe as
  the Void report's open pin, now covering `$6D` as well as `$6E`-`$71`.
- The semantic ID of the `npc_place_char` switch index: bits 4-9 of
  the first word of the character record (record equals index times
  `$34` plus `ram_merchant_base`), selected when the action argument
  is 4. Which gameplay value that field holds is unpinned.
- Whether `combat_set_target` running its body once is intended, or
  whether the orphaned 6-iteration loop in `FUN_038850` is a shipped
  bug. That needs a live check of what calls it with, at `$036F0C`.
- The 2-byte bra fillers (candidates 4, 5, 6, 7, 9) are dead as code,
  but whether the original compiler emitted them as alignment padding
  or they are remains of removed functions is unknown. It does not
  affect the verdicts.
