# Issue #032 — Catalogue rings-of-power.ru (Russian fan site)

**Milestone:** Research
**Epic 6** (Research & history)
**Status:** done 2026-11-30 (all acceptance met — see the 2026-11-30 update at the end; parent-verified and closed)

## Goal
Finish cataloguing the rings-of-power.ru fan site (2009–2010, by
Sozidatel / Kirill Bagnyukov) as a reference database for the
project. A first scrape already exists — this issue completes it and
extracts the remaining usable content.

## Acceptance
- [ ] Full file inventory of the site's `/files/` (what was already
  saved under `docs/research/rings-of-power-ru/` vs what is still
  only on the site)
- [ ] The 1.2 MB Russian walkthrough mined for mechanics leads
  (merchant attitudes, Bribe, combat modes, spells) — each lead
  written up as a hypothesis with its source page/section, not as fact
- [ ] The 17 named soundtrack tracks listed (for #018/#030)
- [ ] The 4translate.doc glossary (6 Disciplines, spells, races/
  classes) summarised for #008
- [ ] Gaps recorded: what was lost (the 2010 datacenter fire), what
  was never solved (ROM text insertion — the translation never shipped)

## Notes
- Junior-agent job: browsing, reading Russian, summarising. No ROM
  work, no code. Read Russian where the source is Russian; write the
  notes in English.
- Already saved (2026-11-09): `docs/research/rings-of-power-ru/`
  — except the MP3/GIF/RAR/map-thumb, which stay local-only per
  .gitignore. Do not re-download what is already saved; verify
  against the site instead.
- The site's fan translation NEVER shipped (text translated, ROM
  insertion never solved) — do not describe it as a released patch.
  The released 2012 Russian patch is a different thing (#035).
- Ground truth already used from this site: the full world map of
  Ushka Bau (Dayset-verified legit/perfect, 2026-11-09) and the
  `english-and-russian.doc` transcription (647/649 validation in #004).

## Depends on
Nothing. Start now.

## Status
open


## Work done 2026-11-09 (agent session, no ROM in VM)

- **Deliverable:** docs/research/rings-of-power-ru-catalog.md — catalogue from the existing scrape (no re-download): full in-repo file inventory with sizes + what remains only on the site; walkthrough mined for mechanics leads (Bribe 10 gold to WORSHIPFUL, VIOLENT = merchant attacks, Bribe as a general NPC verb) written as hypotheses with txt line refs; 17 soundtrack tracks listed; 4translate glossary summarised; gaps recorded (2010 datacenter fire losses, insertion never solved, contradictory progress claims).
- **Acceptance:** MET (from repo evidence): inventory, track list, glossary summary, gaps. The walkthrough-mining item is met at hypothesis level as the acceptance words it ('written up as a hypothesis'); ROM verification of the Bribe lead stays with #021.

**Status after this session:** in progress — partial (see below). Not marked done.

## Update 2026-11-30 (agent session — live-site re-verification + Bribe correction)

- **Source used: the live site, not Wayback.** On 2026-11-30
  `https://rings-of-power.ru/files/`, `/files/sounds`, `/`
  (blog page 1), `/page/2/` and `/page/3/` were all read live
  (page crawls timestamped 2026-12-01 04:57–04:58 UTC). The site
  is up; no Wayback capture was needed. Binary links were
  resolved to their URLs only — nothing was downloaded into the
  repo (ROM, MP3s, GIF and RAR remain inventory-only, per scope).
- **Acceptance item 1 — the gap is now closed.** The catalogue
  (§1b/§1c) now enumerates **every** downloadable file: the
  `/files/` page offers 4 downloadable files — the English ROM
  (`wp-content/uploads/2009/05/rings_of_power.gen`, size not
  listed, site-only, never downloaded), the static map
  (`/map/RingsOfPower-World.png`, ~2.77 MB, **saved** in repo),
  the animated map (`/map/RingsOfPower-World(Animated).gif`,
  ~9.25 MB, site-only / git-ignored) and the walkthrough
  (`wp-content/uploads/2009/05/walkthrough.rar`, size not
  listed; wrapper site-only, extracted `.doc` **saved**) — plus
  2 page links (soundtracks sub-page; an external emulator-logo
  link). The `/files/sounds` page lists **17 MP3s**, now all
  enumerated by file name, URL and listed size (all under
  `wp-content/uploads/2009/12/`; all site-only). That is **21
  site downloadable files enumerated in total**. The 16
  non-main-theme MP3 filenames the SCRAPE-REPORT never listed
  are now recorded — including the surprises that the Enchanters
  track's file is `Guilds.mp3`, Tavern is `Inside.mp3`, At sea
  is `Seas.mp3` and On the street is `Wilds.mp3`. Repo contents
  were checked directly: 10 files under
  `docs/research/rings-of-power-ru/` (exact byte sizes in
  catalogue §1a).
- **Blog pagination verified live:** 3 pages, 12 posts (page 3
  is the "About the translation" post, whose 3 document links —
  `4translate.doc`, `english-and-russian.doc`, `russian.doc` —
  match the saved repo files by name; the two text documents
  also match the page's listed KiB sizes exactly, the
  glossary's ~288 KB figure is approximate). The blog pages were
  read live but are **still not archived as files** — that
  remainder is recorded in catalogue §1d/§5, as before.
- **Acceptance item 2 — Bribe claim corrected.** Catalogue §2
  no longer calls Bribe / the 10-gold figure "unlocated in
  code / hypothesis". Per `docs/logic-audit.md` §7.1 (static
  trace: executor case `$1F296` at `0x20466–0x204C6`, `cmpi.w
  #$a` funds check, `$2BBD2` −10 gold) and §12.10 (session #7,
  2026-11-09, live execution on the Doggon tax-post captain:
  scripted "PSSST! HOW ABOUT 10 GOLD?", **gold 850 → 840,
  attitude 64 → 100**), Bribe's 10-gold cost and attitude raise
  are recorded as **live-verified**. Kept as hypotheses, still
  unverified: VIOLENT merchants attacking / trade becoming
  impossible, Academy-theft attitude loss, the FOOD & WATER
  discount claim, "always lands on WORSHIPFUL" as a general
  rule, and Bribe-for-quest-items as a general verb (the Dove
  etc.) — the live case does show the Bribe option appearing on
  a non-shopkeeper NPC, noted as an observation, not proof.
- **Acceptance item 3 — strengthened:** the 17 track titles
  were already listed; their file names, URLs and listed sizes
  are now enumerated (catalogue §1c). The "Guilds" caveat is
  updated: the Enchanters MP3 is literally named `Guilds.mp3`,
  which plausibly explains the commenter's "Guilds" — a
  distinct extra track remains unverified.
- **Acceptance items 4 and 5:** unchanged and already met
  (glossary summary; gaps recorded — fire losses, unsolved ROM
  insertion, dead romhacking.net.ru link).

**Acceptance verdict after this update:**
- Item 1 (full `/files/` inventory, saved vs site-only): **MET**
  — complete enumerated inventory, live-verified 2026-11-30.
- Item 2 (walkthrough mined, leads as hypotheses): **MET** —
  and its Bribe lead has since been upgraded to live-verified
  by #021 work (logic-audit §7.1/§12.10); the rest remain
  labelled hypotheses, as the item requires.
- Item 3 (17 soundtrack tracks listed): **MET** — titles,
  file names, URLs and listed sizes.
- Item 4 (4translate glossary summarised): **MET**.
- Item 5 (gaps recorded): **MET**.

**What remains open:** nothing in the acceptance list. The
recorded remainders are by-design exclusions and documented
gaps, not unmet acceptance items: the MP3s / GIF / RAR / ROM
stay site-only (git-ignored scope; the ROM is never downloaded),
and the blog text is read-and-summarised but not archived as
files (catalogue §1d/§5) — if the site dies, that blog text is
the un-backed-up remainder. On that basis this issue is ready
to be marked done, subject to the parent's verification and
commit; the Status line at the top is left unchanged for the
parent to flip.
