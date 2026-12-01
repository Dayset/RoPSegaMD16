# rings-of-power.ru — catalogue (issue #032)

Completed 2026-11-09 (agent session) from the existing scrape in
`docs/research/rings-of-power-ru/` (SCRAPE-REPORT.md) + the saved
files themselves. **No re-download was done or needed** — everything
below is verified against the files in this repo. Site: Russian
WordPress fan site 2009–2010 by Sozidatel (Kirill Bagnyukov),
translation project that **never shipped** (see Gaps).

## 1. File inventory (acceptance item 1 — MET for what exists in repo)

Saved under `docs/research/rings-of-power-ru/`:
| File | Size | What |
|---|---|---|
| `RingsOfPower-World.png` | 2,907,123 | Full world map 8076×4654 — Dayset-verified legit/perfect (#006) |
| `4translate.doc` + `txt/4translate.txt` | 297,984 / 36,072 | Glossary, 18 pp (§4) |
| `english-and-russian.doc` + txt | 237,568 / 92,981 | Game text EN+RU — the #004 ground-truth corpus (647/649) |
| `russian.doc` + `txt/russian.txt` | 130,048 / 59,504 | Same text, Russian only |
| `walkthrough/RingsofPower.doc` + `txt/RingsofPower.txt` | 1,234,432 / 133,578 | Full Russian walkthrough (Mayer/Efremov), ~11,600 words in txt form |
| `SCRAPE-REPORT.md` | — | The 2026-11-09 scrape report this catalogue builds on |

**Still only on the site (not saved, per .gitignore / scope):**
the animated GIF of the map (9.7 MB), the other 16 soundtrack MP3s
(only the main theme was fetched, to /tmp, now lost), the
walkthrough `.rar` wrapper, and the English ROM link (deliberately
never downloaded — commercial ROM). Blog pages were read via the
browser but not archived as files. **Gap recorded:** if the site
dies, the blog text and 16 MP3s are the un-backed-up remainder.

## 2. Walkthrough mechanics leads (acceptance item 2 — hypotheses, NOT facts)

Mined from `txt/RingsofPower.txt` (line refs to the txt file):
- **Bribe = 10 gold, repeatable, raises merchant attitude to
  WORSHIPFUL; at VIOLENT the merchant attacks and trade becomes
  impossible** (line 11). Also: stealing from the Academy degrades
  attitude; good attitude discounts FOOD & WATER. → Status vs ROM:
  attitude itself is PROVEN in `$2EA92` + the `$2155E` drift loop
  (#007/#020); the Bribe action and the 10-gold figure are
  **still unlocated in code** (logic-audit §5 item 5). Hypothesis.

[Main-line §1 above; the branch line's 2026-11-30 rewritten §1a–§1d follows — it supersedes on file inventory (live re-read) and on the Bribe lead. Both kept per the 2026-12-01 reconciliation.]

files themselves. Site: Russian WordPress fan site 2009–2010 by
Sozidatel (Kirill Bagnyukov), translation project that **never
shipped** (see Gaps).

**Updated 2026-11-30:** §1 was re-verified against the **live
site** (see §1 source note) and now enumerates every downloadable
file on `/files/` and `/files/sounds` by name, URL and listed
size; §2's Bribe lead was corrected to live-verified (§7.1/§12 of
`docs/logic-audit.md`); §3 gained the `Guilds.mp3` filename
finding.

## 1. File inventory (acceptance item 1 — MET, live-verified 2026-11-30)

**Source used for the 2026-11-30 re-check: the live site
itself** — `https://rings-of-power.ru/files/`,
`https://rings-of-power.ru/files/sounds`,
`https://rings-of-power.ru/`, `/page/2/` and `/page/3/` were all
read live on 2026-11-30 (page crawls timestamped 2026-12-01
04:57–04:58 UTC). No Wayback capture was needed. No file was
downloaded into the repo in this re-check — binary links were
resolved to their URLs only (inventory, not download).

### 1a. Saved in this repo — `docs/research/rings-of-power-ru/` (10 files, checked 2026-11-30)

| File | Size (bytes) | What |
|---|---|---|
| `RingsOfPower-World.png` | 2,907,123 | Full world map 8076×4654 — Dayset-verified legit/perfect (#006) |
| `4translate.doc` | 297,984 | Glossary, 18 pp (§4) |
| `txt/4translate.txt` | 36,072 | Text conversion of the glossary |
| `english-and-russian.doc` | 237,568 | Game text EN+RU — the #004 ground-truth corpus (647/649) |
| `txt/english-and-russian.txt` | 92,981 | Text conversion of the above |
| `russian.doc` | 130,048 | Same text, Russian only |
| `txt/russian.txt` | 59,504 | Text conversion of the above |
| `walkthrough/RingsofPower.doc` | 1,234,432 | Full Russian walkthrough (Mayer/Efremov), extracted from the site's `walkthrough.rar` |
| `txt/RingsofPower.txt` | 133,578 | Text conversion of the walkthrough, ~11,600 words (note: it lives in `txt/`, not in `walkthrough/`) |
| `SCRAPE-REPORT.md` | 9,156 | The 2026-11-09 scrape report this catalogue builds on |

Not in the repo (fetched to `/tmp` only during the 2026-11-09
scrape and since lost; sizes from SCRAPE-REPORT.md): the animated
GIF (9,706,419 bytes), the walkthrough `.rar` wrapper (996,505
bytes), the main-theme MP3 (1,634,637 bytes, saved locally at the
time as `Rings-main-theme.mp3`), and a 900-px map thumbnail
(83,685 bytes). All four are in `.gitignore` scope
(`*.gif` / `*.rar` / `*.mp3` / `map-thumb.jpg` under this
directory).

### 1b. `/files/` page — every downloadable file/link enumerated (live, 2026-11-30)

The page (dated 2 May 2009) offers **4 downloadable files** plus
2 page links:

| # | Item (page label, translated) | URL | Size listed on page | Saved in repo? |
|---|---|---|---|---|
| F1 | English ROM of Rings of Power | `https://rings-of-power.ru/wp-content/uploads/2009/05/rings_of_power.gen` | not listed | **No — site-only.** Commercial ROM; deliberately never downloaded |
| F2 | Map without animation (static world map) | `https://rings-of-power.ru/map/RingsOfPower-World.png` | ~2.77 MB | **Yes** — `RingsOfPower-World.png`, 2,907,123 bytes (matches the listed size) |
| F3 | Animated map | `https://rings-of-power.ru/map/RingsOfPower-World%28Animated%29.gif` (file name `RingsOfPower-World(Animated).gif`) | ~9.25 MB | **No — site-only** in repo terms; fetched to `/tmp` only in the 2026-11-09 scrape (9,706,419 bytes, SCRAPE-REPORT.md), `*.gif` is git-ignored here |
| F4 | Walkthrough (link word "прохождения") | `https://rings-of-power.ru/wp-content/uploads/2009/05/walkthrough.rar` | not listed | **Wrapper no — site-only** (996,505 bytes per SCRAPE-REPORT.md; `*.rar` git-ignored). Its extracted document **is** saved: `walkthrough/RingsofPower.doc` |
| F5 | Soundtracks (link word "саундтреки") | `https://rings-of-power.ru/files/sounds` | — | Page link, not a file — enumerated in §1c |
| F6 | Emulator logo at the top of the page | External link (logo image hosted at `gens.me`); the page text says to click the logo to find the emulator itself | — | Not a site file; nothing to save |

(The page also embeds three illustration images under
`wp-content/uploads/2009/05/` — a map thumbnail, a road-sign card
and a supply card. They are page decoration, not offered
downloads, and are not counted as files.)

### 1c. `/files/sounds` page — all 17 soundtrack MP3s enumerated (live, 2026-11-30)

Page dated 4 Jan 2010. **All 17 are site-only — none is saved in
this repo** (`*.mp3` is git-ignored under this directory). The
main theme was fetched to `/tmp` only during the 2026-11-09
scrape (see §1a); the other 16 were never downloaded. This
re-check enumerates the 16 filenames the original scrape never
listed. All URLs are under
`https://rings-of-power.ru/wp-content/uploads/2009/12/`.

| # | Display title on page (Russian → English) | File name | Size listed on page |
|---|---|---|---|
| S1 | Главная тема (тема Колец) — Main theme (Rings theme); page spells it "Главаня", a typo | `Rings.mp3` | ~1.55 MB |
| S2 | Тема Волшебников — Wizards | `Sorcerer.mp3` | ~1.2 MB |
| S3 | Тема Рыцарей — Knights | `Knight.mp3` | ~1.04 MB |
| S4 | Тема Лучниц — Archers | `Archer.mp3` | ~1.08 MB |
| S5 | Тема Колдуний — Sorceresses | `Conjuror.mp3` | ~856 KB |
| S6 | Тема Некромантов — Necromancers (page spells it "Неркомантов", a typo) | `Necromancer.mp3` | ~1.07 MB |
| S7 | Тема Чародеев (также тема карты) — Enchanters (also the map theme) | `Guilds.mp3` | ~1.13 MB |
| S8 | Битва — Battle | `Combat.mp3` | ~1.45 MB |
| S9 | Замок — Castle | `Castle.mp3` | ~1.54 MB |
| S10 | Смерть — Death | `Death.mp3` | ~616 KB |
| S11 | Нексус — Nexus | `Nexus.mp3` | ~737 KB |
| S12 | Квест — Quest | `Quest.mp3` | ~41.6 KB |
| S13 | В море — At sea | `Seas.mp3` | ~835 KB |
| S14 | Чей-то дом — Someone's home | `House.mp3` | ~1.57 MB |
| S15 | Таверна — Tavern | `Inside.mp3` | ~1.38 MB |
| S16 | Победа — Victory | `Victory.mp3` | ~155 KB |
| S17 | На улице — On the street | `Wilds.mp3` | ~1.16 MB |

File names do not always match display titles: the Enchanters
track is `Guilds.mp3` (see the §3 caveat), the Tavern track is
`Inside.mp3`, At sea is `Seas.mp3`, and On the street is
`Wilds.mp3`.

### 1d. Blog pages and the translation-documents page (live, 2026-11-30)

Blog pagination is reachable live: **3 pages, 12 posts** —
page 1 (home) has the last post (27 May 2010); page 2 has 10
posts (Apr 2010 – May 2009: site restoration after the fire,
userbars, the sounds update, design change, progress reports,
fan art, avatars, support banner); page 3 has one post, "О
переводе" (About the translation). The blog pages were **read
live in this re-check but are still not archived as files** in
this repo — the gap from the 2026-11-09 catalogue stands, now
with a fresh read date: if the site dies, the blog text remains
the un-backed-up remainder (partly summarised in
SCRAPE-REPORT.md).

The page-3 post links the 3 translation documents — **all 3 are
saved in this repo**, and their live file names match the saved
names exactly:

| Item (page label, translated) | URL | Size listed on page | Saved file |
|---|---|---|---|
| Glossary of terms ("Словарь терминов") | `https://rings-of-power.ru/wp-content/uploads/2009/05/4translate.doc` | ~288 KB | `4translate.doc`, 297,984 bytes (291 KiB — the page's figure is approximate and does not match exactly) |
| Russian-with-English texts | `https://rings-of-power.ru/wp-content/uploads/2009/05/english-and-russian.doc` | ~232 KB | `english-and-russian.doc`, 237,568 bytes (= 232 KiB, matches) |
| Pure Russian text | `https://rings-of-power.ru/wp-content/uploads/2009/05/russian.doc` | ~127 KB | `russian.doc`, 130,048 bytes (= 127 KiB, matches) |

**Count summary (2026-11-30):** 4 downloadable files on
`/files/` (F1–F4) + 17 MP3s on `/files/sounds` (S1–S17) = **21
site downloadable files enumerated**; plus the 3 translation
documents linked from blog page 3 = **24 file URLs checked in
total**. Of the 21: 1 is saved as-is (F2), 1 is saved in
extracted form (F4), and 19 are site-only (F1, F3, S1–S17).

## 2. Walkthrough mechanics leads (acceptance item 2 — hypotheses, NOT facts, except where marked verified)

Mined from `txt/RingsofPower.txt` (line refs to the txt file):
- **Bribe = 10 gold, repeatable, raises merchant attitude to
  WORSHIPFUL** (line 11). → Status vs ROM: **the 10-gold cost and
  the attitude raise are LIVE-VERIFIED, no longer a hypothesis.**
  Static trace (`docs/logic-audit.md` §7.1): Bribe is a case in
  the verb executor `$1F296` at `0x20466–0x204C6` — funds check
  `cmpi.w #$a` (requires ≥10 gold), cost applied via
  `$2BBD2(1, −10, …)`, attitude effect via `$2A22A` mode 8.
  Live execution (session #7, 2026-11-09, `docs/logic-audit.md`
  §12.10): Bribe was selected in the Doggon tax-post captain's
  TALK menu; Buc's scripted line "PSSST! HOW ABOUT 10 GOLD?"
  appeared; **gold 850 → 840 (exactly −10); captain's attitude
  64 → 100 (+36)**; conversation exited cleanly. Attitude itself
  was already proven in the price function `$2EA92` + the
  `$2155E` drift loop (#007/#020). What remains guide-only: that
  Bribe *always* lands on the WORSHIPFUL label (the live case
  reached 100, the maximum observed), and the walkthrough's
  related claims below.
- **Still hypotheses (unverified):** at VIOLENT the merchant
  attacks and trade becomes impossible (line 11); stealing from
  the Academy degrades attitude; good attitude discounts FOOD &
  WATER specifically (line 11's context). None of these was
  executed or traced — they stay labelled as walkthrough claims.
- **Bribe also works on NPCs for quest items** — e.g. bribe the
  wizard → receive the Dove (line 232); bribe four tavern patrons
  to WORSHIPFUL before a killing (line 390). → Hypothesis for
  #020/#021: Bribe may be a general verb, not merchant-only.
  Supporting observation, not proof: the live-verified Bribe in
  §12.10 was used on the tax-post captain, a guard/event NPC
  rather than a shopkeeper, so the Bribe menu option does appear
  outside shops; receiving quest items via Bribe was not
  verified.
- Combat modes MANUAL/AUTO/Wary and quest coordinates throughout
  (degrees-minutes, e.g. Dragon Cave at (30'3" 11'9")) —
  player-observed; the verb table's MOOD set (Berzrk/Advnce/Hold/
  Wary) partially corroborates the mode names from ROM (#020).

## 3. Soundtrack — 17 named tracks (acceptance item 3 — MET, from SCRAPE-REPORT; filenames added 2026-11-30)

Main theme (Rings theme), Wizards, Knights, Archers, Sorceresses,
Necromancers, Enchanters (also the map theme), Battle, Castle,
Death, Nexus, Quest, At sea, Someone's home, Tavern, Victory, On
the street. Handed to #018/#030 (`docs/sound.md` §4,
`docs/tribute/030-audio.md`). The MP3 file name and listed size
for each track are now enumerated in §1c. Caveat, updated
2026-11-30: a commenter on the sounds page names "Guilds" as a
favourite track, which is not one of the 17 display titles — but
the Enchanters track's file is literally named `Guilds.mp3`
(§1c, S7), and the ROM menu also contains "Guilds". The
commenter was most plausibly referring to that file by its file
name; whether "Guilds" is additionally a distinct in-game track
remains unverified, so the 17-title list is still not proven
complete.

## 4. 4translate.doc glossary summary (acceptance item 4 — MET)

Structure (from `txt/4translate.txt` contents page): Synopsis,
Geographic places, City guide, Historical figures, **Magic &
skills**, Races & classes, Items, Interface, Interesting phrases,
Other. The Magic & skills section names the **6 Disciplines** and
discusses spells incl. **STUN, CLUE, DISPERSE, MIRAGE** with role
explanations (txt lines ~406–409 for STUN/CLUE). For #008: useful
as terminology cross-check only — the author states it is his
personal opinion ("моё личное ИМХО"), and the ROM's own discipline
names (Sorc/Knight/Archer/Necro/Enchnt/Conjur, PARTY menu #020)
are the authority.

## 5. Gaps (acceptance item 5 — MET)

- **Lost:** content destroyed in the April 2010 Hosting.UA
  datacenter fire (Europe-10); only partially restored. The team's
  translation tool (mentioned Jan 2010) has no download and is
  presumed lost in the fire.
- **Never solved:** ROM text insertion — text was translated but
  the team never worked out how to put it back ("вопрос … ещё не
  решён", Nov 2009). Progress claims contradict ("practically
  complete" Nov 2009 vs "~30% done" Dec 2009) — cite neither.
- **Contradiction recorded:** the site's /files/ link to the 2012
  translation via romhacking.net.ru is dead (404); the live home
  of that patch is romhacking.ru (#035).
- **Still site-only by design (re-confirmed live 2026-11-30):**
  the 17 soundtrack MP3s, the animated GIF, the walkthrough
  `.rar` wrapper and the English ROM link are all still up on the
  live site and still not in this repo (`.gitignore` scope /
  commercial ROM). The blog text (3 pages, 12 posts) was read
  live on 2026-11-30 but is not archived as files — see §1d.
