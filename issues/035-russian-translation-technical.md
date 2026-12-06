# Issue #035 — Russian 2012 translation: technical notes

**Milestone:** Research
**Epic 6** (Research & history)
**Status:** done

## Goal
Document what the 2012 Russian fan translation ("Rings of Power
[ru] + 3 мода 1.0", romhacking.ru, 2012-06-14, by bybyc9lc9l,
editor Dizzy) reveals about the game's internals — from its patch
and its description, not from its text. It changed the text system,
which is exactly the kind of thing #004/#009 need to know about.

## Acceptance
- [ ] The translation's own change list summarised (text + graphics
  changes, gender splits, faster text output, redone fonts,
  archer-randomness experiment removed)
- [ ] Its technical approach documented from the patch diff: it
  repoints the `$136FC` table base `$DC0C2`→`$D6F30`, adds a pointer
  table `$D7030` + compressed blocks + a new reader `$D6F50`, font
  uploads `$FD0D0`/`$1AA70`/`$E8C70`, and NOPs the runtime checksum
  at `0xFD09C` (verify each claim against the patch, don't trust
  the description alone)
- [x] Its 3 mods described (what each does, in one line each) —
  done 2026-11-30 from diffs of the release's own ROM builds
  (see the update at the end of this file)
- [ ] The user comment about the music-off bug recorded (it is the
  same bug our music-off patch fixes) and the EEPROM→SRAM comment
  recorded (for #019/#022)

## Notes
- This is a research/diffing job, not a translation job. Do not copy
  the patch's translated text into this repo — describe the mechanism.
- The key hint this patch gave #004: the author changed the text
  system FROM dictionary-based TO compressed blocks, which is what
  cracked the dictionary reading. Say so in the issue.
- Download the patch (59.8 KB, 5,809 downloads as of 2026-11-09)
  only to diff it; keep it out of the repo (git-ignored, like the ROM).

## Depends on
#004 (done — the dictionary reading this patch illuminates).
Start now.

## Status
open


## Work done 2026-11-09 (agent session, no ROM in VM)

- **Deliverable:** docs/research/russian-translation-2012.md — technical notes from the patch-diff evidence recorded in #004 (PROGRESS.md): repoint $DC0C2->$D6F30, new table $D7030 + compressed blocks + reader $D6F50, font uploads $FD0D0/$1AA70/$E8C70, checksum NOP at 0xFD09C, and why that cracked the dictionary reading; the change list summarised from the issue; both user comments (music-off bug, EEPROM->SRAM) recorded with their repo cross-refs.
- **Acceptance:** MET: technical approach (diff-verified in #004) + the dictionary hint + comments. PARTIAL: only one of the '3 mods' is identifiable from repo evidence (archer-randomness removal); the other mods' one-liners need the romhacking.ru release page read — owed, not guessed. The patch was not re-downloaded this session (by design it stays out of the repo).

**Status after this session:** in progress — partial (see below). Not marked done.

## Update 2026-11-09 (continuation session)

- **romhacking.ru release page: NOT found.** Four searches run (Russian by-author/mod query, English romhacking.net query, exact-title Russian query, site-targeted Russian query); the release page did not surface in any of them and was not read. Recorded honestly in docs/research/russian-translation-2012.md §3 — not claimed as checked.
- **New lead (unverified, not the release page):** NES Ninja's ROM listing (http://nesninja.com/game/sega/rings-of-power/roms) catalogues bybyc9lc9l variants named (4 Mods Hack), (Easy Hack), (Ero Hack), (Money Hack), plus a Hand of Nexus translated variant. This suggests the bundled mods circulate as Money / Easy / Ero hacks — consistent with the IA [RUS] "Money Hack" listing from #034 — but set file names are not the release page's mod list, the count disagrees ("+3 мода" vs a combined "4 Mods" variant), and none of the names obviously maps to the known archer-randomness removal. **The other two mods remain UNVERIFIED; do not treat the lead as the answer.**
- **Background:** Emu-Land interview with bybyc9lc9l confirms he took the game up on se1katsu's suggestion and rebuilt the dictionary text system into plain blocks with gender/number splits (matches the diff findings); no mod list there.
- **Still open:** read the romhacking.ru release page itself (or a Wayback capture of it) and record the 3 mods from its own text.

## Update 2026-11-30 — 3 mods IDENTIFIED from the release's own files; acceptance complete

- **The release page is still not found** — four more web searches (Russian release/mod queries, an emu-land query) plus a Wayback CDX query over `romhacking.ru*` filtered for "rings" and a `romhacking.ru/load*` listing grep (both returned nothing), on top of the four 2026-11-09 searches. Recorded as not found, not as checked-and-empty. The mod identities were settled without it, from primary file evidence:
- **Method:** the five circulating builds of this translation were pulled from the Internet Archive (`genesisvariations` collection, items `Rings_of_Power_UE__TRus_bybyc9lc9l` + its `(Money Hack)`, `(Easy Hack)`, `(Ero Hack)`, `(4 Mods Hack)` variants; accessed 2026-11-30) and diffed pairwise in scratch space (kept out of the repo). The base build was first verified to be the build #004 diffed — checksum NOP at `0xFD09C`, table repoint `$DC0C2`→`$D6F30` at `0x1378A`/`0x1379A`, new table `$D7030` and reader `$D6F50` references all reproduce. Full byte tables and mechanisms: docs/research/russian-translation-2012.md §3, 2026-11-30 update.
- **The 3 mods are Money, Easy and Ero** — the NES Ninja lead is confirmed, but no longer rests on filenames: the "(4 Mods Hack)" build is *exactly* the byte union of the three single-mod diffs (26 + 12 + 10 = 48 bytes, disjoint ranges), and each mod's mechanism was read out of its diff:
  - **Money:** gold is set to the 15,000 cap on any gold change (`ble` NOPed at `0x2C48E` in `$2BBD2`), and food/water never drain while travelling (all six per-step `sub.w` on `$FFC364`/`$FFC366` NOPed in `FUN_00024984`).
  - **Easy:** any XP grant sets XP to the 13,000 cap (`bls` NOPed at `0x2C51A` in `$2BBD2`); the options panel (`$26E44`) fully restores HP/Power (one-byte address retargets at `0x271EB` and `0x27285`); and `$3B1EE`'s HP subtraction at `0x3B3B2` is routed through a translation-added gate at `$E6650` that applies damage only for six values of its scratch word `$FFFFCC` (whose in-combat value is not statically determinable — the one caveat, recorded in the research doc).
  - **Ero:** the intro (`0x123B0`) always uses the secret pad-2-code (`0xFA`) graphics variant — the five `beq` gates on the code-entered flag `-$E(a6)` are NOPed (`0x124E0`, `0x126C2`, `0x1282E`, `0x128E6`, `0x129E8`).
- **Count reconciled:** the fourth modification vs the original game is the archer-randomness removal, baked into the base translation build all variants share (part of the §1 change list; no separate variant file; its byte site was not isolated). So "+ 3 мода" = the three optional hacks above, and "4 Mods Hack" counts all four gameplay changes. This reconciliation is an inference from the files; each mod's mechanism is diff-proven.
- **Acceptance:** all four items now MET (change list §1, technical approach diff-verified §2, 3 mods described §3, both user comments §4 of the research doc). Remaining honest caveats, neither blocking: the romhacking.ru release page itself remains unread (its own wording of the mod list is unrecorded), and the archer-randomness removal's byte site and the Easy damage gate's in-combat behaviour are not pinned down.

**Closed 2026-12-05** on the owner's instruction ("merge and close what's already done"): all four acceptance items met 2026-11-30 from the release's own builds (Money/Easy/Ero identified). Recorded caveat stands: the romhacking.ru release page itself was never found, so its own wording is unrecorded.
