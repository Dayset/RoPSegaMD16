# Reconciliation 2026-12-01 — merging the two work lines

On 2026-12-01, at Dayset's direction ("do the careful merge — keep
both sides, verify, then merge"), `origin/main` (61fa93c) was merged
into `agent/all-open-issues` (f56bef4) so PR #1 becomes mergeable.

The two lines had diverged since the session-#7/#8 union merge
(GitHub #2): main carried 477 commits the branch lacked (main-line
sessions through 2026-11-28 — README demo videos, Academy clips,
GitHub-issue work numbered into the #300s, milestones M8–M11), and
the branch carried 63 commits main lacked (the sessions #4–#10 line
plus the 2026-11-30 work: Bribe §24/§25, the #032/#034/#035/#036
research closures). 18 files conflicted. Resolution followed the
session-#7/#8 precedent: **union for docs and issue files** (main's
text is the live structure; the branch's dated sections are kept in
full), **main's versions for code/tools with the rebuild gate as
arbiter**, and **no silent winner on factual contradictions** — both
statements stand with their dates, listed in §3 below.

## 1. Per-file resolution

| File | Resolution |
|---|---|
| `.gitignore` | Union of both rule sets. Main's `!tribute/assets/*.bin` exception kept; branch's blanket `tribute/assets/` ignore **not** carried over (main tracks 919 files there — the rule would contradict tracked content; noted in the file). `rop-original.gen` / `*.gen` remain ignored. |
| `PROGRESS.md` | Main's epics/milestones/board kept as live (its board predates and does not show the branch's closures). The branch's five 2026-11-30 log entries are appended verbatim under a dated reconciliation section, with a note recording the #032/#034/#035/#036 closures. Board not rewritten. |
| `docs/logic-audit.md` | Union. Main's §19 (`vdp_ram_clear`, #16/#112) placed before the branch's §23–§25; the branch's §24 + §25 (Bribe) survive intact. The two lines' audits use independent section numbering — both kept. |
| `docs/logic.md` | Union at both conflicted passages (§3.6 Bribe, open-list items 3–4): branch text and main text both kept, joined by bracketed reconciliation notes pointing here. See contradiction C1/C2. |
| `docs/sound.md` | Main's 1,093-line document is the live text; the branch's 120-line original is appended verbatim as a dated supplement with a supersession banner (see C4). |
| `docs/hardware-limits.md` | Main's checklist is the live text; the branch's version is appended verbatim as a dated supplement (it carries unique items: TMSS, exception-vector detail, pacing delay). See C6. |
| `docs/research/reception.md` | Branch's 2026-11-30 update kept (scan-verified VG&CE 6/10 and Mean Machines 41% rows + §1b/§1c); the two lines agreed on the scores. |
| `docs/research/rings-of-power-ru-catalog.md` | Main's §1 kept, branch's rewritten §1a–§1d follows it (live 2026-11-30 re-read; supersedes on inventory and on the Bribe lead); branch's later hunks kept (§2 supporting observation, §3 heading/completion, site-only note). |
| `docs/research/russian-translation-2012.md` | Branch's 2026-11-30 §3 update kept in full (the 3 mods — Money, Easy, Ero — identified from the release's own builds). |
| `docs/research/sources.md` | Union of the table rows (main's gamecompanies/VGFacts rows + branch's Landail/HG101 rows); branch's RESOLVED notes and the longplay/speedrun CORRECTION kept in full. |
| `issues/018-sound-z80.md` | Main's status line kept ("done 2026-11-10, write-up docs/sound.md"). See C7. |
| `issues/022-first-mod.md` | Union: the branch's full shipped-patch history, then main's "Rendering-fix breakdown (GitHub #22 / L037)" section. See C8. |
| `issues/037-original-engine-rendering-fix.md` | Main's status is the live status; the branch line's session-#8 status is kept as a dated note directly under it. See C3. |
| `tools/build.sh`, `tools/test_harness.sh`, `tools/verify_rebuild.py`, `tools/README.md` | Main's versions taken (main moved to vasm + a feature-build system; the branch's GNU-as variants were not carried over). The rebuild gate (§2) passes on the merged tree with these versions. The branch-only `tools/bribe_selection.py` came through clean and still runs (captain case reproduces: entry 20, Δ +50, RNG-proof). |
| `tribute/README.md` | Main's README is the live text; the branch's skeleton-era README + #024 pipeline report is appended verbatim as a dated supplement. See C5. |

## 2. Verification (run on the merged tree, before committing)

- `sh tools/install_vasm.sh` — installed vasm 2.0f-era binaries
  (`tools/vasm/vasmm68k_mot`, `tools/vasm/vasmz80_oldstyle`; the
  directory is git-ignored, as on main).
- `sh tools/build.sh` — assembled `disasm/src/rop.s` (+ Z80 driver)
  to `build/rop-rebuilt.gen`, exactly 1,048,576 bytes.
- `python3 tools/verify_rebuild.py build/rop-rebuilt.gen rop-original.gen`
  — **PASS byte-identical (1048576 bytes)**, exit 0.
- `cmp build/rop-rebuilt.gen rop-original.gen` — identical (main's
  build computes both checksums in its second pass, so even the
  checksum fields match).
- `git grep` for conflict markers (`<<<<<<<` / `>>>>>>>`) across all
  tracked files — none remain.
- `rop-original.gen` untouched: MD5
  `30c18fdbe2183f64702ae9f1a45d63f9` before and after; still
  git-ignored, never staged.
- Working-tree note: the branch line's regenerable
  `tools/extract_assets.py` outputs under `tribute/assets/`
  (`maps/`, `sprites/`, `text/`, `tiles/`; ~1.5 MB, git-ignored on
  the branch, untracked in the merged tree) were moved out of the
  working tree to scratch backup during this reconciliation so the
  merge commit is clean; they are regenerable from the ROM and are
  not part of either line's tracked content.

## 3. Factual contradictions between the lines (both statements kept)

- **C1 — Bribe record selection ($331A4 scoring).** Main line
  (2026-11-10/11, `docs/logic.md` §3.5/§3.6): scoring =
  `0x4000` (record +2 == merchant +0x02) + `0x10000` (event id) +
  `RNG(0x400)`; for merchants with +0x02 == 0 or 2–39 all event-8
  records tie at `0x10000`, so "the winner is RNG-selected among
  the tied records — the Bribe's delta is not a single universal
  number". Branch line (2026-11-30, `docs/logic-audit.md` §25 +
  `tools/bribe_selection.py`): scoring additionally includes
  group/partner byte keys (`0x1000`/`0x2000`), a state-condition
  eligibility bit (`0x8000`) and an attitude-range eligibility test
  (`0x800`), with deterministic margins spaced ≥ `0x800` over the
  0..1023 RNG tie-break — entry 20 (+50) wins deterministically
  (RNG-proof) for the captain and 193/199 kind-1 templates.
  **Agreement:** write site `0x02CF00` in `$2CE74`, the clamp
  formula, the 11 records and their deltas (50/99/15; rec 44 no
  attitude change), and main's own live test (+0x02 == 0 → rec 20,
  +50) matches the branch's computed winner for that case. The
  disagreement is the completeness of the scoring model for the
  general merchant case. Neither text was altered; a decisive
  check would run both models over all merchant templates and
  compare winners against live picks.
  **RESOLVED 2026-12-01 (later) — the decisive check was run and
  the branch model is correct for the general merchant case.**
  Both models were run head-to-head over all 200 kind-1 templates
  × 6 attitudes (−100…+100) × both state conditions = 2,400 cases
  (main model re-implemented from `docs/logic.md` §3.6; branch
  model = `tools/bribe_selection.py` full $331A4 scoring).
  Branch winner RNG-proof (margin > 0x3FF): 2,388/2,400 (99.5%).
  Main model predicts an RNG tie in 2,376/2,400 — it omits
  $331A4's score2 specificity gate and the byte-key/state
  eligibility bits, so its "ties" are a model-completeness gap.
  Merchant templates 0–39: entry 20 (+50) wins 468/480, entry 19
  (delta 0) 12/480 (template 1 only). All three live picks match
  the branch model deterministically (captain tpl 43 att 64 →
  entry 20, margin 0x10000; main live tests npc02==0 → entry 20,
  npc02==1 → entry 19); under the main model the first two are
  each ~1/11 by RNG (~0.8% jointly). No mode-0x33 fallback fired;
  no attitude dependence. **Caveats kept:** template 1's entries
  18/19 tie exactly (margin 0) but both give delta 0, so the one
  true coin flip changes nothing; template 193 is the single
  condition-dependent case (entry 548's byte+5 = 0xFF is a live
  RAM state condition, `$2C8F2(...) == 0` — if it fails, branch
  picks entry 20 (+50), main still picks 548; no live Bribe of
  template 193 observed). C1 is therefore resolved for 199/200
  templates. A short resolution note was also added at
  `docs/logic.md` §3.6; neither line's original text was altered.
- **C2 — Gems sell price 428.** Branch line (`docs/logic.md`
  open-list item 4; #007 summary): "impossible under `$2EA92` —
  guide wrong, or a different sell path". Main line (resolved live
  2026-11-10): the guide was right — `$2EA92(14, 2)` = 856 at
  Commerce (attitude 40), sell 428, via the slot-doubling table at
  `$1B299` the earlier analysis missed. (The branch line's own
  audit §12/F2 also found the `$1B298` halve/double table
  reproducing 428, so the branch's open-list text was stale
  relative to both lines.) Both statements kept with dates in
  `docs/logic.md`.
- **C3 — #037 patch status.** Branch line: no patch built
  (trace-first gate held; Academy/Thalmus beat unreached). Main
  line: patch shipped 2026-11-09 (items 2–5), measurement-verified,
  then **not accepted** by Dayset on visual check 2026-11-10
  ("teleported, no sub-cell movement"). Different work, opposite-
  reading statuses; main's is live in the issue file, branch's kept
  as a dated note. Related intra-main tension, recorded without
  editing either text: main's `PROGRESS.md` log says "#037 done
  2026-11-09 — smooth tile movement + .ips + patched ROM" while
  main's `issues/037` status records Dayset's rejection; the issue
  file is the more detailed record.
- **C4 — Z80 driver disassembly.** Branch `docs/sound.md`
  (2026-11-09): "the Z80 driver binary itself has not been
  disassembled (tooling gap)". Main: driver disassembled, issue
  closed 2026-11-10. Temporal supersession; branch version kept as
  a supplement with a banner saying so.
- **C5 — Tribute assets / M7 state.** Branch: tribute project
  "skeleton only", `tribute/assets/` git-ignored and regenerable.
  Main: M7 progressed in its sessions; 919 files under
  `tribute/assets/` are tracked as committed data. Main's state is
  live (see the `.gitignore` note); branch README kept as a
  supplement.
- **C6 — Harness presence.** Branch `docs/hardware-limits.md`:
  the harness "implements the intended flow but cannot run in this
  VM: no ROM, no assembler, no BlastEm". Main
  `docs/hardware-limits.md`: the harness is "not yet present in
  this repository… blocked". Both were environment-scoped claims
  from different workspaces. In the merged tree main's
  `tools/test_harness.sh` is present and the byte-identity gate
  above passes; BlastEm itself was not run in this reconciliation.
- **C7 — #018 completion date.** Branch: "done (2026-11-09)".
  Main: "done 2026-11-10 (write-up: docs/sound.md)". Dating only;
  main's line kept.
- **C8 — #022 file scope.** On main, `issues/022-first-mod.md`
  also carries the rendering-fix breakdown (cross-referenced as
  GitHub #22 / L037); on the branch it documents only the
  distance-fix mod. Both parts kept; the file now covers both.

## 4. What was NOT done

- PR #1 itself was not merged by this reconciliation — the branch
  was made mergeable and pushed; the merge of PR #1 is the parent
  step.
- No statement in either line's documents was edited to force
  agreement; contradictions are listed in §3, not resolved by
  deletion.
