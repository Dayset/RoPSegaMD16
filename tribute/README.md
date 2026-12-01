# Rings of Power — Tribute remake (M7)

Recreate the same environment (Ushka Bau, its cities, quests, systems) in
the open-source Esenthel C++ Titan Engine. A tribute project, not a
commercial product. No sale, no crowdfunding, clear attribution to
Naughty Dog / EA as the original creators.

Two switches (the product's heart):
1. **Presentation: classic (isometric) vs modern (3D).** Same world, same
   logic, two cameras/rendering styles. Classic aims at the original's look
   and feel (isometric overworld, original pacing); modern is a free 3D
   camera over the same terrain.
2. **Combat: old vs new.** Old = the original combat, bugs and all;
   new = a fixed combat. Switchable, so the tribute never pretends the
   fix is the original.

Rule: a remake behaviour is either **verified** (traced to a ROM address)
or labelled **tribute** (our invention, e.g. the new combat). Never present
a tribute behaviour as "how the original worked". The RE docs in this repo
are the spec the remake implements.

## Layout

- `RoP/` — the tribute app (classic isometric mode, #023). Source in
  `RoP/Source/`, Linux build in `RoP/Linux/`, data in `RoP/Data/`.
- `EsenthelEngine/` — the engine source. **Not committed to this repo**
  (large, separately licenced). See `ENGINE_VERSION.txt` for the exact
  commit. Clone vs submodule decision (#023): **clone** (a separate
  directory, not a submodule), because the official repo is gone and a
  submodule would force every fresh checkout to clone the full history
  of a fork-of-a-fork. The version is pinned by hash in
  `ENGINE_VERSION.txt`; re-fetch it with the tarball URL in `build.sh`.
- `build.sh` — top-level build (ThirdPartyLibs -> Engine -> RoP app).
- `patches/` — engine patches applied by `build.sh` after a fresh fetch
  (see "Engine patches" below).
- `assets/` — extracted ROM assets (the #024 asset pipeline output).

## Engine patches (#023)

The stock 2019 engine segfaults at startup (Gui.* globals are null when
the first Desktop is constructed). Three null-deref guards in
`Engine/Source/Gui/Gui Object.cpp` fix it; they live in
`patches/esenthel-null-deref.patch` (4 hunks) and `build.sh` applies the
patch automatically after a fresh engine fetch (skipped when already
applied). The patch was verified against the true 86f897a tarball:
applies cleanly, result byte-identical to the #023 worktree's patched
file, app starts and renders. The engine itself is never committed, so
the patch file is the only copy of the fix — do not delete it.

## Engine source (#023)

- **Source:** `feiyunwill/EsenthelEngine`, master,
  commit `86f897a749522d14207772e5d055e00b8ea4ddce` (2019-03-10, "ok").
  Pinned in `ENGINE_VERSION.txt`.
- **Why this copy:** the official `Esenthel/EsenthelEngine` GitHub repo
  is gone (404 via the API, 2026-11-14). The surviving copies are forks
  of `feiyunwill/EsenthelEngine`; this is the canonical, smallest one
  (373 MB full history, 1.2 GB extracted). Mirrors exist
  (`Karolyna84/EsenthelEngine`, `study-game-engines/esenthel`) but are
  larger and no newer.
- **Licence:** free to use to create games/applications; unlimited
  games/apps; source may be redistributed; may NOT be integrated into
  other game engines not based on Titan/Esenthel. Our engine code built
  on it must clearly state it is based on Esenthel. (Read the licence
  file in the engine repo before shipping anything.)
- **Linux build:** the engine's Linux makefiles use **clang++** (not
  g++). Requires clang plus X11/GL/OpenAL/Motif dev libraries
  (`libmotif-dev` for `Xm/MwmUtil.h`, plus `libxrandr-dev`,
  `libxinerama-dev`, `libxmu-dev`, `libxxf86vm-dev`, `libxi-dev`,
  `libxcursor-dev`, `libopenal-dev`, `libudev-dev`, `libgl1-mesa-dev`,
  `zlib1g-dev`, `unixodbc-dev`, `libxext-dev`).
- **PhysX:** the real PhysX SDK is NOT in the engine repo (only
  `Android` + `Dummy`). On Linux the app links the **Dummy** libs
  (`ThirdPartyLibs/PhysX/Dummy/Linux`, pre-built stubs). Verified:
  the built `EsenthelEngine.a` references 0 real PhysX SDK symbols,
  so the dummy libs satisfy the link.

## Build

```sh
./build.sh            # ThirdPartyLibs -> Engine -> RoP app (Release)
./build.sh clean      # clean all build outputs
```

Or step by step (all Release, from `tribute/`):

```sh
# ThirdPartyLibs (17 libs that need building; FBX/JpegTurbo/Flac/Opus/VP
# and PhysX-Dummy are pre-built and skipped)
for lib in Recast Png Vorbis Theora SQLite Webp LZ4 Ogg Tiff FreeType \
           Bullet Snappy LZMA LZHAM Zstd FDK-AAC mbedTLS; do
  make -C EsenthelEngine/ThirdPartyLibs/$lib/Linux CONF=Release -j2
done
# Engine (324 .cpp files, ~10 min at -j2)
make -C EsenthelEngine/Engine/Linux CONF=Release -j2
# RoP app
make -C RoP/Linux CONF=Release
```

Run (from the RoP dir — DataPath is relative to the working directory):

```sh
cd RoP && ./RoP        # arrow keys walk the dot, ESC quits
```

The window is 1024x768 windowed (set in InitPre via D.mode). Do NOT run
fullscreen under a headless X server: DrawState() skips drawing when
fullscreen + unfocused, which is always true there.

## Status (#023, engine setup & project skeleton)

- [x] Engine source acquired + pinned (feiyunwill, 86f897a, 2019-03-10)
- [x] Engine static lib builds on Linux (`EsenthelEngine.a`, 17 MB, 0 errors)
- [x] ThirdPartyLibs build (17 libs; 6 pre-built, PhysX dummy)
- [x] RoP app builds + runs (classic isometric skeleton)
- [ ] Game rules (later issues: #024 assets, #025 world, #026 logic,
      #027 combat, #028 presentation, #029 dialogue, #030 audio, #031 save)

## Workstreams (docs/tribute-remake.md, Epic 5, milestone M7)

- #023 engine setup & project skeleton (this) — done
- #024 asset extraction pipeline (builds on #004–#006)
- #025 world & overworld
- #026 game logic reimplementation (needs #007/#008 docs)
- #027 combat: classic vs new (needs #007)
- #028 presentation: classic isometric vs modern 3D (needs #025)
- #029 dialogue & UI (builds on #004)
- #030 audio (needs #018)
- #031 save system (needs #019)

Note: the GitHub issues numbered #023/#024 are NOT these workstreams
(#023 is a docs issue about packed-vs-planar tiles, #024 is a workflow
issue). The M7 milestone on GitHub is empty (0 issues) — the #023–#031
workstream numbers come from docs/tribute-remake.md and were never
filed as GitHub issues. Filing the M7 workstream issues is a follow-up
for the parent agent, not this setup task.

---

## Supplement — agent/all-open-issues line version (2026-11-09, retained verbatim by the 2026-12-01 reconciliation)

The version below is the branch line's skeleton-era README plus its #024 asset-pipeline run report. Its statements that the project is 'skeleton only' and that `tribute/assets/` is git-ignored/regenerable are superseded by the main-line state above (main tracks selected tribute assets as committed data). Retained in full — see `docs/reconciliation-2026-12-01.md`.

# tribute/ — Rings of Power tribute remake (Esenthel/Titan)

Skeleton created 2026-11-09 (agent session) for issue #023.
Design: `docs/tribute-remake.md`; per-issue specs: `docs/tribute/`.

- Engine: Esenthel Engine (Titan), C++, by Grzegorz Slazinski.
  Source: https://github.com/Esenthel/EsenthelEngine — cloned as a
  sibling checkout, **never committed to this repo**.
- Engine commit: <fill on clone — see docs/tribute/023-engine-setup.md>
- Licence file: <path inside the engine clone — read before shipping>
- This project is based on Esenthel Engine (licence requirement).

## Layout (each subdirectory is owned by one issue)

| Dir | Owner issue | Contents |
|---|---|---|
| `assets/` | #024 | Exported by `tools/extract_assets.py` from your own ROM dump; not committed if derived from the ROM |
| `world/` | #025 | Terrain, map data, city placement |
| `logic/` | #026 | Stats, XP, gold, shops (all game state lives here) |
| `combat/` | #027 | Classic + new combat and the switch |
| `presentation/` | #028 | Classic/modern cameras and render styles |
| `ui/` | #029 | Verbs, dialogue, menus, HUD |
| `audio/` | #030 | Music/SFX, Quiet flag |
| `save/` | #031 | Versioned JSON saves |

## Build (once #023's engine steps are done on this machine)

1. Clone the engine (see `docs/tribute/023-engine-setup.md`).
2. `python3 ../tools/extract_assets.py` (needs `../rop-original.gen`).
3. Open this project in the Esenthel Editor; build for Windows/Linux.

Status: **skeleton only** — no engine project files yet; the first
build (window + one textured quad) is #023's remaining acceptance.

## Asset pipeline — RUN 2026-11-09 (issue #024)

`python3 tools/extract_assets.py` (system python3; needs PIL)
ran end-to-end against the verified ROM. All exporters are
implemented as wrappers over the repo's proven decoders
(render_tiles / decode_map / extract_text). Outputs
(git-ignored, regenerable; see `tribute/assets/manifest.json`
for per-file provenance):

| Output | Count | Verification |
|---|---|---|
| `assets/palettes.json` | 31 × 16 RGB | table shape checked |
| `assets/tiles/tileset_recNN.png` | 37 tilesets, 7,149 tiles (packed decode, palette 1, scale 2) | classes from the #005 inventory; maps/text records excluded |
| `assets/sprites/sprite_recNN.png` | 90, all exactly 48×48, embedded palettes | rec 0 pixel-matches the committed #005 portrait render |
| `assets/maps/map_recNN.json` | 21 maps, {tile, flipH, flipV} entries + tileset/palette/loader from the $1194A call sites | every map rectangular (entries == rows×cols); no map word carries bits beyond tile/flips (max word 0x19DC), so the split is lossless; paired layers tagged `layer_alt` |
| `assets/text/dialogue.json` | 1,183 records (1183 malformed excluded; 1181/1182 expand to the literal `"<NA>"`) | record 0 = "unknown building." — the shipped dropped-"An" bug, exported verbatim per the spec's paradox rule |
| `assets/text/books.json` | 4 streams (Nexus, Buc, credits, bestiary) | Book of Nexus opening matches the in-game intro text |
| `assets/text/dictionary.json` | 3,466 words | count = $136FC table size |

**What the Esenthel import step (owner machine, #023) still
needs:** the engine-side loader for these formats (PNG
tilesets/sprites are direct textures; maps/dialogue JSON
need a small importer into Esenthel's data model), the
engine project itself (no engine files exist yet — #023's
first-build acceptance is open), and per-screen palette
assignment for tilesets beyond the export default (palette 1;
the map JSONs already carry their call-site palettes where
known). The $E358 map-bitmap streams (issue #017) are a
separate data family (terrain/MM-map bitmaps) and are NOT
part of this export contract; tools/decode_e358.py covers
them if #025 wants the bitmaps.
