# Russian 2012 translation — technical notes (issue #035)

Status 2026-11-09 (agent session): written from the **patch-diff
evidence already recorded in this repo during #004** (PROGRESS.md
#004 entry) — i.e. the claims below were verified against the
patch by the #004 session, which is exactly the verification the
acceptance asks for; the patch itself was NOT re-downloaded in
this session (it must stay out of the repo, git-ignored like the
ROM) and no translated text is copied here — mechanism only.
Patch: "Rings of Power [ru] + 3 мода 1.0", romhacking.ru,
2012-06-14, by **bybyc9lc9l**, editor Dizzy; 59.8 KB; 5,809
downloads as of 2026-11-09 (issue file). Web corroboration this
session: the patch circulates as `Rings of Power UE [T+Rus
bybyc9lc9l]` (Internet Archive [RUS] collection listing) and the
author's other bybyc9lc9l translations are widely catalogued.

## 1. The translation's own change list (acceptance item 1)

Per the issue file (from the patch's description): translated
text + graphics changes; **gender splits** (Russian grammar needs
masculine/feminine variants the English system lacks); **faster
text output**; **redone fonts** (Cyrillic); the **archer-randomness
experiment removed**. (The description itself was not re-fetched
this session — recorded from the issue, flagged as description-
level, distinct from the diff-verified §2.)

## 2. Technical approach — from the patch diff (acceptance item 2, verified in #004)

- It **repoints the `$136FC` dictionary-table base**:
  `$DC0C2` → `$D6F30` (the dictionary offset table moves).
- It adds a **new pointer table at `$D7030`** plus **compressed
  blocks**, read by a **new reader routine at `$D6F50`** — i.e. it
  replaces the dictionary-based text system with compressed-block
  text for the translated strings.
- **Font uploads** hooked at `$FD0D0` / `$1AA70` / `$E8C70`
  (Cyrillic glyphs into the game's font path).
- It **NOPs the runtime checksum check at `0xFD09C`** (inside the
  `0xFD07C` self-test) instead of recomputing the expected sum —
  the pragmatic hacker's alternative to our `checksum.py fix-all`.
- **Why this cracked #004:** the author changed the text system
  FROM dictionary-based TO compressed blocks. That a translator
  *had* to replace the system was the key hint that the original
  is dictionary-based — which is how the 3,466-word dictionary
  reading (`$136FC`, blob `0x0D6EBA–0x0DC0C0` + table `0x0DC0C2`)
  was found and then validated 647/649 against the fan corpus.

## 3. The 3 mods (acceptance item 3 — PARTIAL)

The patch ships as "[ru] + 3 мода" (translation + 3 mods). The
repo's recorded evidence names only one mod-adjacent change with
confidence: the **archer-randomness experiment removal** (§1).
The other mods are **not described in any committed repo file**,
and their one-line descriptions require reading the romhacking.ru
release page — **owed** (browser read of that page; not fetched
this session). Do not guess them here.

### Update 2026-11-09 (continuation session) — release page still not found; one named lead

Searches run 2026-11-09: Russian query ("Rings of Power русский
перевод bybyc9lc9l 3 мода romhacking"), an English romhacking.net
query, an exact-title Russian query, and a site-targeted Russian
query. **The romhacking.ru release page itself did NOT surface
in any of them and was not read — this is recorded as not found,
not as checked-and-empty.**

One lead surfaced, explicitly **not** the release page and **not
settled**: the NES Ninja ROM listing for the game
(http://nesninja.com/game/sega/rings-of-power/roms) catalogues
bybyc9lc9l-translation ROM variants named: the base
`[T+Rus_bybyc9lc9l]`, **(4 Mods Hack)**, **(Easy Hack)**,
**(Ero Hack)** and **(Money Hack)**, plus a separate
`[T+Rus_bybyc9lc9l]` "The Hand of Nexus Hack" file. This
suggests the bundled mod variants circulate under the names
Money Hack / Easy Hack / Ero Hack — consistent with §034's
earlier note that the IA [RUS] collection lists a "Money Hack"
variant — but ROM-set file names are not the release page's
mod list: the count also disagrees ("+ 3 мода" on the release
vs a "4 Mods Hack" combined variant in the set, and the
archer-randomness removal of §1 maps to none of the three names
obviously). The identity of "the other two mods" therefore
remains **UNVERIFIED** pending the release page itself.

Background find: an Emu-Land forum interview with bybyc9lc9l
(https://www.emu-land.net/forum/index.php/topic,68103.0/imode.html)
confirms he took up Rings of Power (SMD) after a suggestion by
se1katsu and rebuilt its dictionary text system into plain
blocks with Russian gender/number splits (matching §2); it
contains no mod list.

### Update 2026-11-30 — the 3 mods IDENTIFIED from the release's own files

The romhacking.ru release page itself is **still not found**
(routes tried this session, in addition to the four 2026-11-09
searches: four more web searches — Russian release/mod queries
and an emu-land query — and a Wayback CDX query over
`romhacking.ru*` filtered for "rings" plus a `romhacking.ru/load*`
listing grep; both CDX queries returned nothing). The mod
identities no longer depend on the page: they are proven by
diffing the release's own circulating ROM builds.

**Files diffed** (Internet Archive, `genesisvariations`
collection, items uploaded 2022-10-30; accessed 2026-11-30 via
the archive.org metadata/download service; kept out of the repo,
diffed in scratch space only). The base file was first verified
to be the same build #004 diffed: against the verified original
ROM it shows the checksum NOP at `0xFD09C` (`6602`→`4E71`), the
`$136FC` table-base references at `0x1378A`/`0x1379A` repointed
`$000DC0C2`→`$000D6F30`, a reference to the new table `$000D7030`
(at `0xD6F6C`, inside the new reader) and to the reader
`$000D6F50` (at `0x32ED6`) — all §2 claims reproduce exactly.

| IA identifier | MD5 | vs base |
|---|---|---|
| `Rings_of_Power_UE__TRus_bybyc9lc9l` (base) | `e28442c707deb0dc9ae3ac9a6acb30b7` | — |
| `…_Money_Hack` | `813c495e11113f35eb8dcf04f42dd195` | 26 bytes, 7 ranges |
| `…_Easy_Hack` | `8c3b0f741390e7fe3abadd86f058453d` | 12 bytes, 4 ranges |
| `…_Ero_Hack` | `162318a5e03b945eaab201837c3d81f6` | 10 bytes, 5 ranges |
| `…_4_Mods_Hack` | `be8314b80a5c1c26d033a1463f0c1f70` | 48 bytes, 16 ranges |

**The "4 Mods Hack" is exactly the byte union of the other
three** (26+12+10 = 48 bytes; the three diff sets are disjoint
and their union matches the 4-Mods diff range-for-range). So
the release's three optional mods are **Money, Easy, Ero** —
the NES Ninja names were right, but they are no longer a lead:
each mod's mechanism is byte-proven below. The fourth
modification relative to the original game is the
archer-randomness removal of §1, which is baked into the base
translation build all variants share (no separate variant file
exists for it; its byte site was not isolated). That reconciles
"+ 3 мода" (the three optional hacks) with "4 Mods Hack" (all
four gameplay changes vs the original) — the reconciliation is
an inference from the files; the mechanisms are proven.

**Money** — gold pinned to max, provisions never drain:
- In the step handler `FUN_00024984`, all six `sub.w` that
  deduct the per-step food cost (`-$8(a6)` from `$FFC364`) and
  water cost (`-$6(a6)` from `$FFC366`) are NOPed
  (`0x24F4A`/`0x24F60`/`0x24F74`, `0x24F84`/`0x24F9A`/`0x24FAE`)
  → food and water never decrease while travelling.
- In the resource routine `$2BBD2`'s gold case, the `ble` at
  `0x2C48E` is NOPed → every gold adjustment falls into the cap
  load and stores `0x3A98` (15,000) to `$FF02DE`. Any gold
  change — gain or spend — sets gold to the 15,000 cap.

**Easy** — max level from any XP, free full restore, damage gated:
- In `$2BBD2`'s XP case (`0x2C4E2`), the `bls` at `0x2C51A` is
  NOPed → every XP grant falls into the cap load and sets XP
  (`struct+0x1A`) to `0x32C8` (13,000, the cap) → maximum level
  on the first XP grant.
- In the options panel `$26E44`'s stat refresh, two one-byte
  address tweaks: the store at `0x271EC` is retargeted from
  `+0x20` (max HP) to `+0x1C` (current HP) — byte `0x271EB`
  `D4`→`D0` — so current HP is written with the clamped max-HP
  value; and the comparison source at `0x27280` is retargeted
  from `+0x22` (max Power) to `+0x24` — byte `0x27285`
  `D6`→`D8` — while the reload still comes from `+0x22`, so
  current Power is set to max Power whenever it exceeds the
  small `+0x24` word (in practice, always). Net: opening the
  panel fully restores HP and Power.
- In the damage routine `$3B1EE`'s tail, the subtraction
  `move.w -$a(a6),d0; sub.w d0,$1c(a0)` at `0x3B3B2` is
  replaced by `jsr $E6650; nop`. `$E6650` is a gate routine
  added by the translation itself (present in all five builds,
  called only from this Easy site): it performs the HP
  subtraction only when the scratch word at `$FFFFCC` holds
  one of {`6`, `0x11`, `0x14`, `0x17`, `0x30`, `0x31`}, and
  returns without applying damage otherwise. `$FFFFCC` is
  written only by the translation's `$B6550` hook (which stores
  the current-entity index byte when `$FF0E78` changes), and
  the original game never references it; its value during
  combat is not statically determinable, so how often damage
  lands in practice is the one point this diff cannot settle —
  the gating mechanism itself is byte-proven.

**Ero** — the intro's secret graphics always on:
- The intro function at `0x123B0` reads joypad 2 (`$DCE2`) at
  `0x12420`; only if the returned byte is `0xFA` (the secret
  combo — the game's built-in uncensored-intro code) does it
  set the local flag `-$E(a6)` (`0x1243A`). Five graphics
  uploads later in the function are gated on that flag by
  `tst.w -$e(a6); beq` (at `0x124E0`, `0x126C2`, `0x1282E`,
  `0x128E6`, `0x129E8`). The Ero build NOPs all five `beq`s →
  the extra tile uploads (blocks built around `$AAAA` pattern
  words at VRAM offsets derived from `$FF866A`/`$FF8672`)
  happen unconditionally: the Naughty Dog intro always uses
  the secret-code graphics variant, no code entry needed.

One-line summaries (acceptance item 3):
- **Money:** gold is set to the 15,000 cap on any gold change,
  and food/water never drain while travelling.
- **Easy:** any XP grant sets XP to the 13,000 cap, the options
  panel fully restores HP/Power, and `$3B1EE` HP damage is
  routed through a gate that suppresses it for most values of
  its scratch word.
- **Ero:** the intro always shows the secret pad-2-code
  graphics variant without entering the code.

## 4. User comments (acceptance item 4)

- **Music-off bug comment:** recorded in `patches/music-off/README.md`
  — the player report that opens that file ("if you turn the music
  off in the game, when the location/screen changes it automatically
  turns back on") is the same bug class the translation's users
  reported; our patch README is the canonical record and the fix.
  (The comment text lives there in Russian + translation; not
  duplicated here.)
- **EEPROM→SRAM comment:** commenters on the translation asked
  for the save system to be reworked from EEPROM to SRAM (issue
  #031 notes this; `docs/save-validation.md` §3 confirms EEPROM
  is the shipped medium — which is what makes the request
  intelligible). Relevance: #019 (medium decided: serial EEPROM)
  and #031 (tribute does NOT reproduce the weak validation; an
  SRAM-style rework on ROM would be a #022-class mod).
