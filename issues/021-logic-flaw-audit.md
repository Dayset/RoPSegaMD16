# Issue #021 — Combat / XP / gold / spell tables + logic-flaw audit

**Epic 2**  
**Milestone:** M4  
**Status:** done (2026-11-09)

## Goal
Map the numbers behind the game and audit them for logic flaws.

## Acceptance
- [x] XP table, level-up, gold/shop, combat damage, spell tables located
- [x] Each `docs/overview.md` audit question answered with an address +
      a trace: proven, or killed with evidence
- [x] Debug mode (`Diags On/Off`, format string `0x023934`) reachability decided
- [x] Audit written to `docs/logic-audit.md` — no claim without evidence

## Notes
- Depends on #007, #008, #020. A suspected flaw is not a finding until
  it is reproduced.



## Work done 2026-11-09 (agent session, no ROM in VM)

- **Deliverable:** docs/logic-audit.md — the full audit: all tables located (§1); every docs/overview.md audit question answered or explicitly left open with its owed experiment (§2: save-sum weak-by-design, XP/gold overflow verdicts, joypad drop/debounce mechanism proven, the PROVEN divide-by-zero hazard via $FF0E18[2], dead-code inventory); debug-mode evidence assembled (§3); ten proven flaws F1-F10 tabled (§4).
- **Acceptance:** MET: tables item; audit written to docs/logic-audit.md; most overview questions answered with address + repo evidence. PARTIAL: debug-mode reachability NOT decided (no xref traced; verb menus contain no Diags entry); live-combat path, save corruption matrix, Bribe action, food/water routine, Void-message trigger remain open — each needs ROM/BlastEm traces itemised in the doc §5. No claim was closed on inference.

**Status after this session:** in progress — partial (see below). Not marked done.

## Update 2026-11-09 (continuation)

- PAR/Gens RAM codes from #033 cross-verified against the repo
  struct: all six per-character blocks land exactly on the
  $FF02B4/0x34 grid at +0x1A/+0x1C/+0x1E (docs/logic-audit.md §6).
  Mortimer vs Obliky assignment NOT resolved — hypothesis
  (FF05DA=Mortimer) recorded as low-confidence with the decisive
  live experiment named. Money code = slot-0 +0x2A with the exact
  gold-cap value; Food/Water at $FFC364/366 unverified.
- Game Genie codes decoded (new tools/decode_gamegenie.py):
  master code R1JA-86Y6 = 0xFD09C:0x4E75, replacing the checksum
  routine's `bne` with `rts` — the bypass, verified against the
  ROM. All other codes land in the unmapped 0x9C00-0xA500 block;
  two fan-list anomalies pinned (docs/research/game-genie-decoded.md).

## Update 2026-11-09 (continuation) — BRIBE + FOOD/WATER TRACED

- **Bribe: LOCATED.** Executor case at 0x20466–0x204C6 in
  $1F296: gate $1E49A($FF0E18)==0, gold ≥ 10 check, −10 gold
  via $2BBD2(1, −10, 0x400, leader), attitude effect via
  $2A22A(8, 0, leader) + $298D2. Full trace in
  docs/logic-audit.md §7.1. (docs/logic.md's "not located"
  note is superseded.)
- **Food/water: honest negative for the named sites.**
  $FF0E16 is the world clock (mod-2400 tick counter in
  world_tick), not a provisions store; none of
  $2F1F0/$2FA2A/$302F0/$2EC80 consume food/water, and the
  $32C56 call in $2155E is a position lookup. Trace in
  docs/logic-audit.md §7.2. Remaining candidate named: the
  Camp verb case in $1F296 (not yet traced).
**Status stays in progress** — debug-mode reachability and
the live-combat/save-corruption items from §5 remain open.

## Update 2026-11-09 (session #3, ROM + BlastEm debugger) — CAMP, DEBUG MODE, SAVE MATRIX CLOSED

Full traces in docs/logic-audit.md §8.

- **Camp verb: TRACED.** Executor C-code dispatch (at
  $2068E) enumerated — Camp is C=$1C → case 0x204CE →
  $3019A(0). Camp: 1/3-chance random encounter spawn
  ($32D4C), $FF00C0 table pass, world clock set to the
  next 540/0 boundary, **Food −100 / Water −100**, party
  heal ¼ of missing HP/Power. The $2BBD2 item path calls
  $3019A(1): message + ½ heal, no provisions/clock cost.
- **Food/water: RESOLVED (the §5 item-4 lead was Camp).**
  The consumption routine is in $3019A at
  0x30346–0x303B4, decrementing $FFC364/$FFC366 by 100
  per Camp, clamped [1, 30000] — the fan PAR addresses
  and their 0x7530 value are confirmed as the live
  stores/clamp max. §7.2's 0x302F0 "clamp pass" is Camp's
  own clock-set block (corrected in §8.1).
- **Debug mode: REACHABILITY DECIDED.** The Diags toggle
  is executor case C=$37 at 0x205BC (flag $FF0134); the
  options panel $26E44 draws "Diags On/Off" from it
  (state 8, strings $27548/$27551 — the $2752A xref the
  audit owed is the pea at 0x26F28 and siblings); the flag
  changes input decoding in $12FE8 (rejected pad nibbles
  decode as directions only when ON) and persists via
  $2F11A/$2F896. Live value at a fresh boot: $FFFF (ON by
  default, from the ROM RAM-init image). The $26E44 call
  branch was observed live in the attract loop
  (advance-to 0x1B9AA stop). The format string $023934
  has NO reference anywhere in the ROM — the sprintf
  overlay is not evidenced in shipped code. Verdict:
  **the setting is reachable and functional; the overlay
  is inert.** (Forcing the state-8 page under the debugger
  was blocked by a tool limit — BlastEm 0.6.3.4's `se`
  rejects memory destinations; recorded in §8.4.)
- **Save corruption matrix: RUN (Q1 closed).** $4323C's
  check fully decoded (S = sum of bytes 0..125 mod 256;
  stored pair must be S / ~S). Debugger d1 readbacks on
  crafted EEPROM images (scratch files only): blank = 3
  (rejected), forged pair = **0 (accepted)**, 1-byte
  flip = 2 (detected), compensating pair = **0 (NOT
  detected)**. The checksum is proven forgeable.
- **Live combat: attract negative.** Breakpoints at
  $3A842/$3B094/$3B1EE/$40880 armed power-on → intro →
  main loop: zero hits. F9's live half still needs driven
  gameplay (no input driver in this setup).

**Status stays in progress.** Remaining: Q5 (Void-message
trigger), live-combat items (F5/F9 live halves), F2's
either/or, F7's caller proof, Doggonia fee, item-record
+4..+9 bytes, $FF012C live mapping, party-name writes,
the (A,B,grp) executor-dispatch half, post-harness PC=0.
All need driven gameplay or deeper static work — itemised
in docs/logic-audit.md §5.

## Update 2026-11-09 (session #4, LIVE GAMEPLAY — input driver built)

Full write-up: docs/logic-audit.md §9; screenshots in
docs/logic-audit-evidence/; driver recipe in
docs/toolchain-vm.md (BlastEm input-driver section).

- **Input driver: BUILT (route (a)).** xdotool under Xvfb
  drove the full game twice (title → new game → overworld →
  town/menus/dialogue → Camps → two battles). Route (b)
  (RAM pad injection) was not needed; the debugger was used
  alongside via the `u` key on the same PTY.
- **Live combat: CLOSED (§5 item 1).** Breakpoint stops at
  $3B1EE in the Evin fight read return address 0x3A846
  three times running — **the live caller is $3A842 in
  $3A62E**; $3B094 and $40880 never fired. Battle won:
  +6 XP, +20 gold (all values debugger/HUD-verified).
- **F5: REFUTED for non-level-up grants** — Buc ended at
  HP 7/20 after the +6 XP grant. Level-up half untested.
- **F9: dispatch half answered** (path above; args
  3, 1, 0xB, $FFFF, a0 = slot 5 recorded). Field-writing
  half still open.
- **Debug mode: runtime-closed** — SYSTEM panel drawn
  live ("DIAGS: ON"), toggled OFF/ON via the menu with
  $FF0134 reading 0 then 1 in the debugger (the §8.2
  set-1), HELP toggled too.
- **Camp: live-confirmed §8.1** — controlled Camp measured
  Food/Water at exactly −100 each; clock set to the 0/540
  boundaries exactly. NEW sub-item: provisions also drain
  outside Camp over travel/time (totals exceed Camp's
  accounting in both long intervals); mechanism unfound.
- **Q5: trigger ANSWERED** — the Void dream ("You DREAM
  OF THE DEMON VOID…") is a Camp rest event; fired once
  (first sleep-until-dawn camp), absent in 3 other camps.
  The message-id xref / timer half remains static work.
- **Beggar event (incidental):** YES = −50 gold exactly
  (observed twice, 1000→900); NO = the beggar (Evin)
  attacks. Buc = slot 1 verified from the live side
  (XP landed at $FF0302 — §6's fan-PAR slot).
- **Pad-2 teleport: inconclusive** (combo sent via
  config bindings; no relocation observed; bindings
  themselves unverified).

**Status stays in progress.** Remaining: F2, F7 caller,
Doggonia fee, $FF012C live, Bribe live, F5 level-up half,
extra provision drain, Q5 xref, party-name writes,
(A,B,grp) dispatch, post-harness PC=0.

## Update 2026-11-09 (session #5, LIVE GAMEPLAY II) — drain solved, F5 closed, pad-2/teleport proven in code

Full write-up: docs/logic-audit.md §10; evidence:
docs/logic-audit-evidence/s5-*.png.

- **Extra provision drain (§9.2 unknown): SOLVED.** It is a
  per-step movement cost in the entity step handler
  FUN_00024984 (store at 0x24F78, gated $FF00AE==1):
  measured Food −3 / Water −1 per step on grassland
  (breakpoint-caught, amounts = the step record's
  +0x26/+0x28 locals exactly, clamps [1, 30000]); 60 s
  idle moved the clock +300 ticks with zero drain — not
  clock-driven, not per-member.
- **F5 level-up half: DECIDED — refuted.** A real Evin
  victory (6 XP) with the stored total raised to 101 at
  the $2C4E2 store (one register edit, method stated in
  §10.2): max HP recomputed 20 → 35, current HP 4 → 4.
  No grant of either kind heals current HP/Power; F5 is
  closed as refuted, maxima-recompute is the true half.
- **Pad-2 teleport: mechanism proven, bindings proven,
  execution conditions not met.** Bit encoding derived
  from $DCE2 (bit7 Start, bit6 A, bit5 C, bit4 B — the
  save-validation.md §2 A/B labels are swapped; erratum
  in §10.3). Bindings runtime-proven three ways ($FF8646
  latched $E0; boot hold → $FF0168=1 clear-save path;
  over-long hold → 0x4333A blackout). The cheat itself
  is code-located: Map verb → FUN_0002DCCE (gate: Map
  item + outside — refusal message observed live) →
  map screen FUN_0001664E cmp $FF8646 #$E0 at 0x16C72 →
  $3081A with the highlight's coordinates. No Map item
  was obtained in-session (Mind reached, no shop
  transaction completed), so the final keypress is
  still unexecuted — "conditions not met", not false.
  Bonus code finds: map-screen $A5 combo (Start+C+Left+
  Up → leader HP/Power maxima 140/9000) and the intro
  $FA combo (Down+Right+A+B+C+Start, FUN_000123B0) =
  the fan "Topples Lady" cheat.

**Status stays in progress.** Remaining: F2, F7 caller,
Doggonia fee, $FF012C live, Bribe live, Q5 xref,
party-name writes, (A,B,grp) dispatch, post-harness
PC=0, teleport/$A5 live execution.

## Update 2026-11-09 (session #6, LIVE GAMEPLAY III) — PAD-2 TELEPORT EXECUTED

Full write-up: docs/logic-audit.md §11; evidence:
docs/logic-audit-evidence/s6-*.png.

- **Pad-2 teleport: EXECUTED end-to-end — the fan
  cheat is TRUE.** Map screen (FUN_0001664E) open with
  its conditions satisfied, highlight panned to the
  east coast, pad-2 A+C+Start held: the debugger
  stopped at the armed **$3081A breakpoint** with
  return address **$16CAE** (the map screen's own
  `jsr $3081A` at 0x16CA8) and stack arguments
  **X=171, Y=125**; the leader's position moved
  **(111, 125) → (171, 125)** via $2570A, and exiting
  the map screen showed the east-coast shore in the
  overworld. §10.3's "execution outstanding" is
  closed.
- **The Map was GRANTED, not shop-bought — labelled
  plainly.** The purchase was attempted in earnest
  first (two fresh drives into Mind; Academy, harbour,
  warehouse and residential districts explored; no
  BUY menu ever reached; three deaths). The shop
  category rule was pinned statically meanwhile (NPC
  +0x17 byte vs item-record code at $D66A2+i·10, gated
  on +0x25 > 0, init at 0x2A48A; Map = category 13,
  slot 6). Because this BlastEm build's debugger
  cannot write RAM at all (§8.4), the grant was made
  in the scratch ROM copy only: init immediate at
  0x2CE3D $01 → $41 (`move.b #$41, $FFC340` — bit 6 =
  Map, alongside the stock bit 0 = So Sym), checksums
  re-fixed on the scratch copy; live RAM read back
  $FFC340 = $4100 and INVEN lists the Map. The repo
  ROM is byte-untouched. A genuine shop purchase of
  the Map remains uncompleted and is recorded as an
  open sub-item, not smoothed over.
- **$A5 god-mode combo: still not live-verified**
  (Buc died to a destination encounter — Scourge +
  Knight + Priest — before a second map-screen visit).

**Status stays in progress.** Remaining: F2, F7 caller,
Doggonia fee, $FF012C live, Bribe live, Q5 xref,
party-name writes, (A,B,grp) dispatch, post-harness
PC=0, $A5 live, a genuine Map shop purchase.

## Update 2026-11-09 (session #7) — STATIC REMAINDER CLEARED; $A5 CONFIRMED; PURCHASE NARROWED TO ITS LAST TWO STEPS

Full write-up: docs/logic-audit.md §12; evidence:
docs/logic-audit-evidence/s7-*.png (post-rebuild). The
pre-wipe live screenshots were lost in a VM /tmp wipe
mid-session; the $A5 / Bribe / $FF012C numbers in §12
are the in-session debugger transcriptions, labelled
as such in the doc.

- **(a) F2 RESOLVED.** $2EA92's doubling gate is OR,
  not AND (§3.4 corrected). Missed table found: word
  table at $1B298 indexed by merchant type — high byte
  = halve-slot, low byte = double-slot. Type 32 word
  0xFF02 doubles Gems: 200 → 400 → attitude-40 428 →
  ×2 = 856 → sell /2 = **428 = the guide's number**.
  $2EA92 has exactly 6 call sites; no hidden path.
- **(b) F7 RESOLVED.** $FF02A0 has ONE store (0x2A458);
  all $2A454 callers pass 0x00FF (reset) or a
  zero-extended entity byte. 0xFFFF is unreachable;
  the sentinel is 0x00FF by design. Latent only.
- **(c) Doggonia fee ANSWERED.** No 1,000-gold fee in
  code (45-site $2BBD2 census; no −1000 anywhere; the
  $298D2 data-driven gold commands at 0x29F28/0x2A0E0
  are the only scripted-charge mechanism). Live: the
  Doggon tax is **150 gold**, demanded verbatim at the
  tax posts, paid twice (1000→850, 970→820).
- **(d) Item bytes RESOLVED.** Records start at
  $D66A0 (not $D66A6): +0 spawner byte, +1 message id,
  +2 shop code, +3 price-record count, +4 word =
  per-slot count cap, +6 name_idx, +8 w. #007's
  "+4..+9" were the next record's head.
- **(e) Party-name writes RESOLVED.** Spawn-time
  template copies only ($23B84: 0x23F52 from $CECF0
  templates — party = templates 1–6, names 57–62; kind-1
  path 0x23D5A from $CF1AC); save load block-copies.
  No creation/rename UI exists.
- **(f) (A,B,grp) dispatch RESOLVED.** A = action-class
  selector ($1FE8A/$20148 chains), B = menu state →
  $FFA7F8, grp = C-staging class ($1F404: grp 1 →
  $FFBB6C, grp 3 → $FFBB6D, grp 8 → combat). The "#020
  mapping to $D28E codes" premise was wrong; only
  command 21 enters $1F296.
- **(g) Q5 NARROWED.** Dream records 1085–1090 /
  Void 1091–1095 / Nexus 1096+ at $DDBD8; Camp trigger
  picks visitor templates Thalmus/VOID/NEXUS (Cookie on
  RNG(30)==0) — P(Void dream) ≈ 1/9. The 0x1215A death
  string has NO xref (index-selected from the
  0x11F000–0x123000 block); its selecting index/caller
  is the precise remainder.
- **(h) PC=0 DIAGNOSED + FIXED.** Harness artifact:
  the 0x35C hook is a jsr inside a VDP busy-poll loop;
  both #007/#008 harnesses exited `jmp 0x362` without
  popping the return address — 4 stack bytes leak per
  poll iteration (fault A7 $FFD3B8 = 6,246 B ≈ 1,561
  leaks below boot SSP 0xFFEC1E). Fix applied to
  tools/test_logic_harness.s + tools/test_spells_
  harness.s (`lea 4(%sp),%sp` at all four exits).
- **(i) $FF012C MAPPED.** = current combat
  action/effect code: 0 in attract/field/overworld/
  map/menus/conversation; 0x200 during a live battle;
  0x201 once on a death screen; 0 again at the PICK
  menu (set during action resolution).
- **(j) Bribe EXECUTED LIVE.** Captain at the tax
  post: "PSSST! HOW ABOUT 10 GOLD?", gold 850 → 840
  (−10 exactly), attitude 64 → 100 (+36, $2A22A mode
  8), +0x20 unchanged.
- **Item 2(a) $A5 combo CONFIRMED.** Map screen,
  scratch-grant vehicle (labelled, as §11): pad-2
  Start+C+Left+Up → leader HP 20 → 140, Power
  1000 → 9000, maxima 20 → 140 / 1000 → 9000
  ($FF0304/$FF0306/$FF0308/$FF030A); slot 0 unchanged.
- **Item 2(b) genuine Map purchase STILL OPEN —
  narrowed to its last two steps.** Rule complete:
  Map = cat 13, slot 6, base 415 gold; cat-13 code is
  0, so it is vended via the BUY verb "Items" (C=13)
  in any real shopkeeper's conversation; the test is
  $FF02A8 ≠ 0x7530 in conversation. City reached 3×;
  every conversation opened read the sentinel. Never
  yet executed: entering a Mind shop building (plaza
  stairs-building doorstep reached ~(124,110),
  entry test interrupted by the /tmp wipe) and the
  $FF02A8 read inside a Mind shop. Solo Buc died
  twice more post-rebuild (beast ~12/hit; mutual kill
  with knight Davin). Resume point: this session's
  EEPROM save (970 gold, field-south, COMBAT=MANUAL)
  via title CONTINUE.

**Status stays in progress** — on exactly two
sub-items: (g)'s death-string index/caller, and the
genuine Map purchase (2b). Everything else on the
§11.3 list is closed.

## Update 2026-11-09 (session #8) — (g) SOLVED; 2(b) attempted again, still open

Full write-up: docs/logic-audit.md §13; evidence:
docs/logic-audit-evidence/s8-*.png.

- **(g) Q5 death string: SOLVED — there is no index
  and no caller in the expected sense.** The string
  starts at **0x1215E**, not 0x1215A (the four bytes at
  0x1215A are FUN_00012072's own `unlk a6; rts`,
  4E 5E 4E 75 — printable ASCII that fooled the string
  scan). Its only reference is a PC-relative
  `pea $1215E(pc)` at 0x120F2 inside FUN_00012072
  itself (part 2 at 0x121B2 via `pea` at 0x12122) —
  which is why every longword/lea census was negative.
  FUN_00012072 is the **fatal-error screen**: it
  composes part 1 + the decimal of its word argument +
  part 2, draws it, busy-waits, soft-resets. Entry
  points: exactly two `jsr` sites — the pass-through
  trampoline $12FA0 (36 call sites, **every one pushing
  a compile-time constant**: invariant/cap checks,
  codes 0x15–0x1E, 0x32, 0x3C, 0x46, 0x6D–0x71, 0xC8,
  0xE6–0xEA, 0x190–0x192) and the MANX stack guard at
  0x1224C (code 100). **The displayed "seconds" number
  is a decimal error code; there is no Void timer and
  no in-fiction trigger** — the screen fires only on
  internal consistency-check failure. Live-negative
  corroboration: Buc's many battle deaths (sessions
  #7–#8) always showed the ordinary "YOU HAVE BEEN
  KILLED IN BATTLE" screen, never this text. Census
  re-verified byte-for-byte this session.
- **2(b) genuine Map purchase: STILL OPEN — narrowed
  again.** Session #7's EEPROM recovered (970 gold
  save; CONTINUE verified). New live results: tax paid
  (beggar −50, captain −150 → 820) and the captain's
  re-demand does not re-charge; **the §12.12 decisive
  test was executed on the post captain: $FF02A8 =
  0x7530 in his TALK menu (slot 4) — not a shopkeeper**
  (s8-taxdone.png). A banked overworld save (870 gold,
  (111,128), Food 1312/Water 1728) survived restarts
  and deaths. Travel economy measured: an overworld
  coarse cell costs ≈40–90 per-step units (Food
  1312→472 over ~10 cells) vs 1 unit per close-view
  step — the road must be walked in close view.
  Session #8's runs ended in three fatal road
  encounters (knight pair; post garrison + caster;
  bear pair, bear hit = 12) and one driver input
  freeze (recovered); Mind was not reached this
  session, and the seller NPC remains unisolated among
  all conversations opened in sessions #6–#8. Exact
  resume recipe in §13.2 (Camp to dawn first; close-view
  road in short hops; sweep unopened Mind conversations
  reading $FF02A8).

**Status stays in progress** — on exactly one
sub-item: the genuine Map purchase (2b). (g) is closed;
everything else on the §11.3 list was already closed.
The main line's "done" status for this issue vs this
line's "in progress" is reconciled in
docs/reconciliation-2026-11-09.md.
## Result (2026-11-09)
- `docs/logic-audit.md` written. Verdicts: gold overflow PROVEN +
  reproduced (15000+17768 -> 0, boundary at 32768); negative damage
  heals PROVEN + reproduced (HP 100 -> 106); save checksum WEAK and
  its result never read; debug mode IS reachable, format string dead;
  Void trigger NOT located; `$12072` spin loop solved (harness
  artifact); giant-function dispatch mapped; `$2B240` solves the
  +0x1E/+0x22 puzzle; `$1E0A4` = opposite-direction map; `$1F296` +
  `$12FE8` command maps done; **command 23 writer resolved 2026-11-10
  — there is none (dead dispatch case, see below)**; terrain
  decoder source ~0x60400+ (0x044000-0x05FFFF killed); food/water
  routine NOT located (leads killed); DoT drains stack (-10/round +
  1 HP 1/3 chance); `$1350` pop semantics reproduced.
- **Command 23 — resolved 2026-11-10 [static]: there is no writer; the
  `$D28E` switch case 23 is dead code.** The command byte lives at
  `$FF0240`. Its only writer is `$12FE8` (`0x12FE8–0x13650`), which
  builds a 4-byte record in its frame ([byte0 = command at `-$4(a6)`,
  byte1 = selection at `-$3(a6)`, word = -1 at `-$2(a6)`]) and copies
  it to `$FF0240` via `move.l (a1)+,(a0)+` at three exit sites
  (`$013154`, `$0131CC`, `$01363C`), returning `$FF0240` in d0;
  `$D28E` calls it at `$D3C0`, and again at `$D3D8` if the first call
  produced command 0, copying `$FF0240` back into its own frame
  `-$4(a6)`. Exhaustive enumeration of every immediate byte write to
  the command slot `-$4(a6)` in the whole disassembly gives 14
  distinct values — 0 (clr), 10, 20, 21,
  22, 24, 25, 30, 35, 37, 40, 45, 50, 55 — **never 23** (no
  `move.b #$17,-$4(a6)` exists anywhere). No register byte-write to
  `-$4(a6)` exists in `$12FE8`, no arithmetic on `-$4(a6)` exists
  anywhere, and all 6 `$FF0240` references in both disassembly files
  are the reset RAM-clear and the 6 `lea.l $ff0240.l,a0` sites inside
  `$12FE8` (no alternative address computation). `$D28E`'s own frame
  writes are only 10 (`$D328`) and 0 (`$D462`, `$D8BA`). The only
  "23" near the command production is `move.b #$17,-$3(a6)` at
  `$0135CC`, which writes 23 to the *selection* byte (`$FF0241`),
  not the command byte — and only when the selection index `$FFA7F8`
  is already 23 (a verb-table index), producing command 25. The
  handler `$1E5A0` is NOT dead: it reloads the current menu record
  from `$FFA7F8` (via `$FF01EA` offsets into the `$CCDB8` verb table),
  sets `$FFBB82`, and redraws unless the record's A byte is 'I'/'L'/
  'B' — called live from `$1B994` (in `$1B918`, world-map redraw),
  `$209FC` (in `$20884`, command-24 handler), `$20BBE` (in `$20A88`,
  command-25 area), and `$2D4E0` (in `$2D3DC`, called from `$2A188`
  and `$368D8`), all four after the same `$138A8` → `$FFB08A` →
  `$FF00AC` → `$1E5A0` (else `$26DD2`) pattern. So only the
  command-23 dispatch entry is dead, not the routine. No live run:
  the static enumeration covers all code paths exhaustively, so a
  live sample could only confirm a subset of it.
- **Bribe (10 gold) — LOCATED 2026-11-10 [static].** The merchant-
  submenu verb "Bribe" (ROM `0xCD38C`, in the Buy/Sell/Show/Bribe/
  Fight submenu, matching the official manual), record byte 12 =
  `0x19` = **C 25**; the C-dispatch (`$02068E`) case 25 goes to
  handler **`$020466`**, which checks the party gold (`$FF02DE`,
  char struct `+0x2A`) is ≥ 10 (`cmpi.w #$a`, skip if less),
  deducts **10 gold** via `$2BBD2(char, 0x400, −10, 1)` (`$0204A0`),
  then raises the attitude via `$02A22A` → `$0298D2` → `$02CE74`
  (positive delta). **Delta mechanism PINNED (2026-11-10)
  [static]:** `$02CE74(char, delta)` moves the live attitude
  (`+0x22`) by the full delta and the persistent `$FF00C0` entry
  (indexed by `+0x20`) by `(char.+0x26 × delta) / 100`, both
  clamped to [−100, +100]; delta = ±(event word & `0xFFF`),
  positive for type 1, negative for type 3. **Event records
  ENUMERATED (2026-11-10) [static]:** 11 records in the `$0D3102`
  table have word0 == 8; the event word is the record's +10 word
  (type << 12 | delta). Type-1 deltas: **50** (rec 20), **99**
  (rec 75), **15** (rec 603); type-3: 1 (rec 44); type-0xF: 0
  (recs 18/19/189/550). **Which record matches is the merchant's
  +0x02 (template index)** — `$0331A4` scores `0x4000` for a +2
  match + `0x10000` for the event id + `RNG(0x400)`; for +0x02 ==
  1, recs 18/19 win (type 0xF); for other merchants the winner is
  RNG-selected among the tied records, so **the Bribe's delta is
  not a single universal number**. **Delta mechanism confirmed
  LIVE (2026-11-10, `.scratch023/`, 6/6, test ROM
  `d4a75f32562e6f3732ae0ec74df34b97`):** `$02CE74` moves the live
  attitude by the full delta and the persistent `$FF00C0` entry by
  pct×delta/100, both clamped [−100,+100] — six cases incl. the live
  +100 clamp, the persistent −100 clamp, the −1350/100 → −13
  truncation, and the real +99 rec-75 delta (live 0→99, entry 0→79).
  The `$0331A4` record-match is **RESOLVED [live]** (2026-11-10,
  `.scratch025/`, batch mode, RNG seed 1): +0x02 == 1 → rec 19 ($F000,
  type 0xF, delta 0); +0x02 == 0 → rec 20 ($1032, type 1, +50) — the
  simulated picks, SP unchanged. The old debugger failures were a
  SIGSEGV from an unset char struct (`$FF02B2`/goods list), not a
  hang. **`$02A22A` return semantics
  PINNED (2026-11-10) [static]:** it returns
  `char[char[arg1].+0x14].+0x26`, used by `$0298D2` as a char
  index — in the Bribe context that byte is the merchant's char
  index, not a percentage; the percentage `$02CE74` uses is a
  different +0x26 byte (via the merchant's +0x27). The handler
  is gated on `$01E49A($FF0E18)` returning 0 (a
  message-queue-state precondition). There is **no** Bribe goods
  code in `$2BBD2` (quotient 16, remainders 0–4 only; remainder ≥ 5
  exits) — the Bribe is a verb/C-code action, not a goods
  transaction. (Note: `docs/logic-audit.md` §16 has been updated
  with the same findings.)
- Q13 SOLVED: post-harness PC=0 fault is a stack leak in the hook
  design (`jsr` + `jmp`, never `rts`) — the hook sits on the attract
  loop's VBlank spin, so the stack plummets into RAM in ~3 s. Fixed
  with `rts` in all three harness sources; fixed #007 harness still
  90/90 and runs 12 s clean. The #008 harness faults identically if
  left running (observation-window artifact, not immunity).
- Audit harness `tools/test_audit_harness.s`: 25/25 PASS.
- Corrections applied: EEPROM `$43012`/`$430F4` labels swapped
  (READ/WRITE), `$12FE8` "only 0 or 37" corrected, `docs/overview.md`
  audit list answered, `docs/logic.md` §7.3 resolved.
- ROM MD5 unchanged (`30c18fdbe2183f64702ae9f1a45d63f9`).

## Update 2026-11-30 — Bribe audit question RESOLVED (docs/logic-audit.md §24)

Dayset's question from play (2026-11-30): Bribe seems to work
every time — surely it should sometimes fail. Full static trace
of the Bribe chain (executor case `0x20466–0x204C6` → `$2A22A` →
`$298D2` → `$2CE74`) is in `docs/logic-audit.md` §24. Verdict:

- **Bribe cannot fail by chance.** There is no success roll
  anywhere in the chain. The RNG (`$12B82`) inside `$2A22A` is
  reachable only on its selector-1 path (`0x02A28A`); Bribe
  passes selector 0, so `$2A22A` is a deterministic partner
  lookup on the Bribe path: partner =
  entity[ entity[leader].+0x14 ].+0x26 (byte).
- **Attitude formula, proven:** `attitude = clamp(attitude +
  delta, −100, +100)`, written by `move.w d0, (a0, d1.l)` at
  **`0x02CF00`** in `$2CE74`. `delta` is not a constant and not
  rolled: it is the signed low-12-bit operand of the NPC's
  selected dialogue/script command (applied at `0x029C66`
  +operand / `0x029C8A` −operand, and `0x02A04C` / `0x02A076`).
  `$2CE74` always writes once called — no refusal branch, no
  RNG. (Session #7's live +36, 64 → 100, is consistent with an
  operand of 36 or any operand ≥ 36 under the clamp; one sample
  cannot distinguish, and §24 says so.)
- **The only "does nothing" paths are structural:** the
  `$1E49A` gate is now characterised — it returns
  |byte[0] − byte[1]| of the `$FF0E18` message-queue struct and
  the case requires 0 (queue drained); a failed gate or the
  ≥10-gold check exits **before** any charge. But gold is
  charged (at `0x0204A0`) **before** the effect chain runs, so
  an NPC whose Bribe data carries no attitude command — or a
  bribe at attitude 100 — still costs the 10 gold.
- **Refusal line:** "How dare you insult my honor…" is
  `$DDBD8` record 140 (guard/jailer flavour block, records
  137–142). It is an authored per-NPC Bribe-topic response,
  selected deterministically by `$32D4C` from NPC data (inputs
  include current attitude, `+0x17` dialogue group, `+0x20`,
  `+0x27`) — not an outcome the Bribe code can roll. The exact
  `$32D4C` arithmetic mapping a specific NPC to record 140 /
  to a specific operand was not fully decoded; that narrowed
  remainder, and a live repeated-bribe series (not run — no
  BlastEm on PATH in this VM), are recorded in §24.4.
- Issue status unchanged: #021 stays done; this was a follow-on
  audit question, now resolved. ROM MD5 unchanged.

## Update 2026-11-30 (later) — Bribe selection decoded (docs/logic-audit.md §25)

The §24.4 data-side remainder is closed. `$32D4C` topic
selection runs `$331A4` over the 1005×12-byte table at
`$D3102` (scoring fully decoded in §25.2; implemented in
`tools/bribe_selection.py`). Bribe findings:

- **The captain's operand is 50, not 36.** Template 43 is
  the unique kind-1 template with `+0x20` word == 14
  (§12.10's captain); his Bribe selection is the generic
  entry 20 (record 116, command `0x1032` = +50), and
  64 + 50 clamps to the observed 100. (His §12.10 reply
  line does not match record 116 — flagged in §25.4 as a
  narrowed remainder; the numbers match uniquely.)
- **Record 140 (the refusal) is selected exactly by
  dialogue-group byte `+0x17` == 2** — the `$CECF0`
  encounter records 62–65, 67, 70, 72, 156. No attitude
  command; its class-3 operand-1 command fires a hostile
  reaction instead. No kind-1 template has group 2.
- **Per-group Bribe values:** generic NPCs +50 (entry 20);
  group 23 → +99 (entry 75); group 20 → +15 (entry 603);
  group 2 → refusal (entry 44); templates 1 / 194 / 86 and
  the state-conditional templates 76 / 193 get special
  lines with no raise.
- **No attitude dependence, repeat bribes pay out:** all
  11 topic-8 entries skip the attitude range test, so the
  same delta applies every bribe until the 100 clamp —
  including at attitude 100, where the same entry is
  selected and the 10 gold is still charged for nothing.
  "Bribe to WORSHIPFUL" is the shipped behaviour, by data.
