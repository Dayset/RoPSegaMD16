# Issue #036 — Reception & release history (reviews, dates, sales)

**Milestone:** Research
**Epic 6** (Research & history)
**Status:** done 2026-11-30 (all acceptance met — see the 2026-11-30 update at the end; parent-verified and closed)

## Goal
Assemble the game's reception and release history from magazines,
reviews, and sales accounts: what reviewers said at the time, when
and where it released, and how it sold. This is the history chapter
of the project — background, not RE evidence.

## Acceptance
- [ ] Contemporary reviews found and summarised (scores + the
  substance of the criticism: slowness, cryptic nature are already
  known from the Genesis Temple article — find the actual reviews)
- [ ] Release dates per region recorded with sources (the 1991 vs
  1992.JAN question from #034 is part of this)
- [ ] Sales/publishing facts recorded with sources: 1 MB + save-RAM
  cost, sell-out, no restock, best-selling used Genesis game
  (Rubin's account — find any second source or record that there
  is none)
- [ ] A short reception section drafted for `docs/overview.md`
  (or a standalone `docs/research/reception.md`) — submitted as a
  proposal, not applied directly

## Notes
- Junior-agent job: searching magazine archives (Internet Archive,
  RetroMags, Sega-16, MobyGames), reading, summarising. No ROM work.
- The Genesis Temple article (2020, upd. 2023) is the starting
  point, not the endpoint — it cites no review scores itself.
- Do not present a single reviewer's opinion as the consensus;
  give the range.

## Depends on
#034 (source map) for where to look. Start now on the known
sources (Genesis Temple, MobyGames, Sega-16).

## Status
open


## Work done 2026-11-09 (agent session, no ROM in VM)

- **Deliverable:** docs/research/reception.md — contemporary reviews table (GamePro Feb 1992, MegaTech 49% Jun 1992, VG&CE Mar 1992, Mean Machines) with the GamePro 21/25-vs-5/5 score conflict flagged for magazine-scan verification; per-region dates with sources; sales/publishing facts with the 'best-selling used game' claim recorded as single-source (Rubin) and the ~50,000-units figure flagged unverified; §4 is a DRAFT reception section for docs/overview.md.
- **Acceptance:** PARTIAL: reviews/dates/sales assembled from web sources searched this session; overview.md was NOT edited (the acceptance asks for a proposal — §4 is that proposal). Scores should be verified against magazine scans (Internet Archive/RetroMags) before the proposal is applied.

**Status after this session:** in progress — partial (see below). Not marked done.

## Update 2026-11-09 (continuation session)

- **GamePro score conflict RESOLVED against the magazine scan.** Internet Archive holds the full text of GamePro Issue 031 (February 1992): https://archive.org/stream/GamePro_Issue_031_February_1992/GamePro_Issue_031_February_1992_djvu.txt — read this session; it confirms Earth Angel's p.52 review, its substance and its five-category rating header. The category numerals are a printed graphic (absent from the OCR layer); a recap of the same scan (https://countzeroor.com/2009/06/25/where-i-read-gamepro-31/) reads them as FunFactor 5, Challenge 5, Graphics 4, Sound 4, Gameplay 3 = **21/25 exactly**, and Sega Retro's scan index independently converts GamePro to 84 (= 21/25). **Verdict: 21/25 is the aggregate; the older mirror's "5/5" is a single 5-scoring category mistaken for an overall score. Do not cite 5/5 as GamePro's overall mark.**
- **MegaTech review read in scan:** the full review is in **MegaTech issue 4 (April 1992), pp.29–31** — IA "Unedited Scans of UK Gaming Magazines" (MegaTech_04 full text read this session). In own words: controls extremely awkward, combat overly difficult, navigation hard, graphics slow/ugly, "tedious and unenjoyable"; verdict to give it a miss for Buck Rogers. Overall **49%** per Sega Retro's scan index and Wikipedia (both revisions). New discrepancy recorded honestly: Wikipedia's footnote cites issue 6 p.77 for the rating, but the full review itself is in issue 4 — the issue-6 pointer is presumably a later index listing; not resolved further.
- **Scores captured for the remaining two:** VideoGames & Computer Entertainment (Mar 1992, Howard H. Wen) **6/10**; Mean Machines (Mar 1992, issue 18, Automatic/Rignall) **41%** — size/concept praised, potential wasted by slow, unresponsive, frustrating gameplay (Wikipedia current + Sega Retro index).
- **Retrospective added, kept separate:** Sega-16 (2011) **4/10** — from #034.
- **§4 remains a draft proposal; docs/overview.md was NOT edited.**

## Update 2026-11-30

- **VG&CE score SCAN-VERIFIED.** The Internet Archive holds a full scan of VideoGames & Computer Entertainment issue 38 (March 1992): https://archive.org/details/video-games-computer-entertainment-march-1992 (Video Game History Foundation scan, 600 dpi, OCR'd; second IA copy: https://archive.org/details/vgce_92-03). Full text read and the p.52 page image inspected. The review runs **pp.52 + 56** ("continued on page 56"), signed **—H.H.W.** on p.56 (full name Howard H. Wen per Wikipedia's citation; the scan itself carries only the initials, expanded in full on another review in the same issue). The p.52 rating box prints Sound/Music 6, Graphics 8, Playability 6, **Overall 6** as black-highlighted numerals — **6/10 confirmed from the magazine itself**. What the OCR does not show: each rating row OCRs as an unmarked 1–10 sequence, so the awarded numeral is only distinguishable on the page image. Substance (own words, reception.md §1b): engrossing Ultima-style adventure with a Populous-like isometric look and a daunting world, undermined mainly by the diagonal movement control (neither alternative option helps; point-and-click suggested), plus a music-off function that only works until you enter a building — the same defect this repo's music-off patch fixes.
- **Mean Machines score SCAN-VERIFIED.** The Internet Archive holds a full scan of Mean Machines issue 18 (March 1992): https://archive.org/stream/mean-machines-magazine-18/MeanMachines_18_Mar_1992_djvu.txt (second IA copy: https://archive.org/details/Mean_Machines_Issue_18_1992-03_EMAP_Images_GB). Full text read and the pp.84–85 page images inspected. The review runs **pp.84–85** (contents-listed at p.84; Sega Retro's scan reference agrees, issue-18 PDF p.84), with a named COMMENT box per reviewer on the pages themselves: **RAD** (p.84) and **JULIAN** (p.85). The p.85 score box prints Presentation 80%, Graphics 64%, Sound 31%, Playability 42%, Lastability 60%, **Overall 41%** — **41% confirmed from the magazine itself**. What the OCR does not show: searching the full text for "41%" or "OVERALL" returns no match — the score box's display type OCRs only fragmentarily, so the scores were read from the page images, not the OCR layer. Substance (own words, reception.md §1c): both reviewers judge it wasted potential — a good, deep concept ruined by shoddy, slow, frustrating implementation, jerky scrolling/unresponsive movement, a hopeless combat system, and graphics/sound that fall away after the intros.
- **Files changed:** `docs/research/reception.md` (§1 table rows for both reviews rewritten as scan-verified with category scores and fuller substance; new §1b and §1c verification notes, following the §1a GamePro pattern) and this issue file (this update). `docs/overview.md` was NOT edited; reception.md §4 remains a draft proposal.
- **Acceptance status after this update:**
  - Contemporary reviews found and summarised — **met**: all four (GamePro, MegaTech, VG&CE, Mean Machines) are now verified against the actual magazine scans, with scores and substance recorded; no contemporary score in reception.md remains secondary-source-only.
  - Release dates per region recorded with sources — **met as recorded** (unchanged this session): the 1991 vs 1992.JAN tension is documented with sources and no winner picked, per #034's instruction.
  - Sales/publishing facts recorded with sources — **met as recorded** (unchanged this session): the "best-selling used Genesis game" claim is recorded as single-source (Rubin) with no second source found, as the acceptance item allows; the ~50,000-units figure remains flagged unverified.
  - Reception section drafted as a proposal, not applied — **met**: reception.md §4 is that draft; it has not been applied to `docs/overview.md`.
- **Status: still open — not marked done by this session.** Every acceptance item now appears met on the evidence above, but closure is left to the parent/owner review, consistent with how previous sessions on this issue recorded their work. Remaining gaps: none for the review scores; the standing, by-design open records are the unresolved 1991-vs-1992.JAN release-date tension and the single-source status of the "best-selling used game" claim.

## Update 2026-12-01

- **§4 APPLIED to docs/overview.md.** The reception section is now
  live in the overview as "Reception & release history (#036)",
  placed before "Open questions". It is an expansion of the §4
  draft, not a verbatim paste: the draft named only GamePro and
  MegaTech, so the applied version adds VG&CE 6/10 and Mean
  Machines 41% (both scan-verified 2026-11-30), the Sega-16 4/10
  retrospective (kept separate), and the §3 sales caveats
  (single-source Rubin claim; ~50,000 units unverified, do not
  cite). All four contemporary scores in the applied section were
  cross-checked against reception.md §1/§1a–§1c before applying.
  `docs/research/reception.md` now records §4 as applied, with
  the original draft kept below it as the proposal it was.
- **Files changed (uncommitted in the working tree):**
  `docs/overview.md`, `docs/research/reception.md`, this issue
  file. No ROM, code, or build files touched; no rebuild
  verification needed for a docs-only change. Commit/push/PR is
  for the parent step — PR #1 is merged, so this belongs on a new
  branch, not on agent/all-open-issues.
