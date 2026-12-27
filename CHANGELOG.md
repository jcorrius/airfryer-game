# Changelog

All notable changes to **AIRFRYER: The Point & Click Adventure** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Note:** Changes are recorded under `[Unreleased]` first. `VERSION` is only bumped and a new release tagged when explicitly requested.

## [Unreleased]

### Added
- Single-source `VERSION` file displayed on the startup/language menu (`gLangSelect`), `ESC` pause menu (`gPauseMenu`), `Game.agf` EXE metadata, and packaged release `README.txt` files.
- Dedicated **Beta Testers** section in `locales/credits.json` (`beta_testers.heading` in all 4 languages + `beta_testers.names` list) rendered dynamically in the scrolling credits crawl (`room9.asc`).
- `CHANGELOG.md` and explicit-only versioning policy in `AGENTS.md`.
- Isolated automated end-to-end playtest bridge (`PlaytestBot.ash/.asc`) and runner (`tools/playtest.py`) covering both `full_ending_a` and `ending_b` with screenshot captures.
- `.gitattributes` defining cross-platform Linux/Windows line endings (`LF` for tooling/docs, `CRLF` for AGS `.agf`/`.ash`/`.asc`), binary handling for AGS/media assets, and `linguist-generated` hints for auto-generated files.
- **Classic LucasArts SCUMM Open/Close Door Mechanic:** Added persistent two-sided door state (`gDoorKitchenOpen`, `gDoorBedroomOpen`, `gDoorBathroomOpen`, `gDoorTerraceOpen`) synced visually on both sides of all 4 physical doorways (Living Room stays an open archway), 20 pixel-matched & lighting-matched door overlay sprites (`tools/generate_art.py --doors-only`), 3 new Foley SFX (`sfx_door_open.ogg`, `sfx_door_close.ogg`, `sfx_door_slide.ogg`), 8 localized dialogue keys across all 4 languages (→ 244 keys each), right-click `LOOK AT` support on open doorways without leaving the room (`gRightClickLook`), automatic Terrace door opening during Act 2 airfryer carry + visual closing/locking into Act 3, and visual Act 3 red-hot slammed Kitchen door with glowing latch aligned to the handle (`room3.asc`–`room8.asc`, `GameState.ash/.asc`, `AudioDirector.ash/.asc`, `tools/playtest.py`).

### Changed
- **90s Brushed-Steel Appliance Console UI redesign:** Added bold 8pt outlined console font (`AGSFNT3.TTF`), pixel-art brushed-gunmetal console panel with recessed sentence trough, indicator LEDs, 8 framed inventory pockets (with top-left icon offset centering), 3-state beveled verb keycaps (idle/hover/active with glowing amber rim & status LED), pixel-art scroll arrows & power-LED menu button, and matching brushed-steel frames/buttons across `gHudTemp`, `gCharSwitch` portraits, `gPauseMenu`, and `gSaveLoad` (`tools/generate_art.py --ui-only`, `tools/AgsProjectSync.cs`, `VerbUI.asc`).
- **Full-screen LucasArts Chapter Title Cards & zero same-room transitions:** Added `Room 10: Chapter Card` with 5 themed `480×270` ornate intertitle frames (`bg_chapter_0..4.png`, all GUIs and cursor hidden, click/Space skip, 13 new localized keys across all 4 languages → 236 keys each), centralized full-screen Fade-to-Black transitions via `TransitionToRoom()` and `StartChapterTransition()` enforcing a strict `targetRoom != player.Room` invariant across `room2.asc`–`room9.asc`, deferred player switching cleanly to `eEventEnterRoomBeforeFadein` (zero `!NewRoom` warnings), and restored the canon Beat 6 **Red-Lit Hallway (`Room 4`)** opening for Act 3 (plus Hallway opening for Act 2 Night and Living Room opening for Act 2 Afternoon).
- **Text legibility overhaul:** Upgraded dialogue font (`AGSFNT1.TTF`) to bold weight (`DejaVuSans-Bold`), enabled native AGS 1px automatic black outlines on dialogue (`Font 1`) and title/banner (`Font 2`) fonts in `tools/AgsProjectSync.cs`, redesigned `ShowBanner()` in `GameState.asc` with a translucent dark charcoal horizontal strip and gold trim lines, and brightened the pause menu `QUIT` button color (`63488` → palette coral red `12`).
- **3-layer object & furniture collision across all 6 playable rooms:** Carved obstacle cutouts into `*_walk.png` masks (Hallway comic bookcases & walls, Terrace table/chairs/pots/trash bin, Bedroom bed/toy box/desk, Living Room coffee table & floor lamp, Bathroom buckets/washer/sink, Kitchen counter/table/fridge), added `*_walkbehind.png` masks with `walkBehindBaselines` wired via `tools/AgsProjectSync.cs` (Terrace table/chairs & trash bin, Living Room coffee table/toolbox, Bathroom pedestal sink), enabled compact foot-level `Solid` blocking on `cAdria` & `cEliott` in `GlobalScript.asc`, synced all `Walk`/`ChangeRoom`/`hotspotDefs` coordinates in `room3.asc`–`room8.asc` & `tools/generate_art.py`, added `--masks-only` mode plus automated walk-point verification to `tools/generate_art.py`, and set explicit table/trash-bin baselines on Terrace objects (`room5.asc`).
- Softened Act 3 Kitchen floor scorch marks (`prop_scorch_marks.png`) from solid horizontal bars into organic perspective-angled translucent soot smudges in `tools/generate_art.py`.

### Fixed
- **Interaction double-fire bug:** Removed redundant `AnyClick` event bindings on hotspots, objects, and characters in `tools/AgsProjectSync.cs` so `RunInteraction(eModeInteract)` no longer invokes `*_AnyClick()` twice (which previously re-triggered the terrace door on the Act 2→3 transition and stranded Adrià back on the Terrace).
- Replaced blocking modal `DisplayAt()` / `Display()` calls in the Prologue (`room2.asc`) and Act transition banners (`room3.asc`) with non-blocking timed overlays (`ShowBanner`).
- Fixed `gPendingItem` `UseInv` race condition in `VerbUI.asc` / `GlobalScript.asc` by deferring cleanup to the next `repeatedly_execute()` tick via `gClearPendingNextTick`.
- Locked the Kitchen terrace door throughout Act 3 (`room3.asc`) so players cannot walk back out after locking the airfryer outside at the end of Act 2.
- Guarded `LoseInventory` calls for `iToyGoku`, `iToyBatman`, and `iToyRedCar` in `room3.asc` with `HasInventory` checks (and guarded `ActiveInventory` in `VerbUI.asc`) to eliminate runtime warnings.
- Fixed Kitchen airfryer proportions (`32×31px` with tabletop contact shadow), redrew the power cord (`22×26px`) so it physically exits the airfryer's lower-right side and drapes over the table edge into a crisp 2-prong Euro plug, and realigned `oAirfryer`, `oCable`, `oManual`, `oCroquettesPlate`, `oTerraceAirfryer`, and `kitchen_hotspots.png` (`tools/generate_art.py`, `tools/playtest.py`).
- **Pickupable room items now visibly disappear when taken:** Added pixel-matched clean-patch overlays for the Bathroom towel (`oPatchNoTowel` leaving an empty chrome bar over tiles), Bedroom toys & red car (`oPatchNoToys` emptying the toy box and restoring the rug), Living Room coffee-table tool (`oPatchNoTool`), and Kitchen tea towel (`oPatchNoCloth`) & metal pot (`oPatchNoPot`) across all 5 lighting modes; added a visible-then-vanishing Bathroom slipper prop (`oSlipper`); and hid `oSobrassadaPlate` on pickup (`tools/generate_art.py --patches-only`, `room3.asc`, `room5.asc`, `room6.asc`, `room7.asc`, `room8.asc`).
- Fixed `living_hotspots.png` draw order so `hToolbox` takes priority over `hBookshelves` on the left half of the toolbox.
- Fixed Kitchen object bottom-left Y coordinates (`oAirfryer`, `oManual`, `oCroquettesPlate`, `oCable`), `kitchen_hotspots.png`, and Living Room walkable mask (`living_walk.png`) / door entry coordinates (`room4.asc`, `room7.asc`).
- Redrew `prop_sobrassada.png` as a `24×14` ceramic plate with contact shadow and aligned both `oSobrassadaPlate` (`276, 96`) and `oTerraceAirfryer` (`273, 97`) squarely onto the round Terrace tabletop (`tools/generate_art.py --props-only`, `tools/playtest.py`).

## [0.1.0] - 2026-12-26

### Added
- Complete playable **Adventure Game Studio (AGS) 3.6.3** point-and-click game (`480x270`, 16:9, 32-bit TrueColor, integer scaling, UTF-8) with a 100% English codebase.
- **4-language localization** (`ca`, `es`, `en`, `fr`) with 223 keys per language, TTF glyph coverage validation, `$SAVEGAMEDIR$/settings.json` persistence, and authentic Catalan dialect contrast (Adrià: Barcelona Poble-sec / Eliott: Palma Mallorcan).
- **Classic 9-verb SCUMM-lite interface** (`VerbUI.asc`): dynamic localized verbs, 2×4 scrollable inventory grid, right-click smart *Look At*, and dual-character switching (Adrià & Eliott from Act 2+ via `TAB` or top-left portraits).
- **Full story across 9 rooms & zero soft-locks:** Language selector, Prologue smash cut & 12-frame melting blood-red title, 3 Acts across 6 playable rooms (Kitchen with 5 lighting variants, *2001/Christine/Gremlins/The Thing* Hallway, La Seu Terrace, Eliott's Bedroom, Living Room, Bathroom), Puzzle 3.2 both-inside-kitchen climax reconciliation, and 2 playable Epilogue endings (Final A & Final B).
- **Hybrid replaceable art pipeline (`art/` & `tools/generate_art.py`):** 6 AI-generated LucasArts-style room backgrounds pixelized to `480x188` with lighting variants, 8-bit indexed room masks, 172 pixel-art sprites (Adrià bald with Act 1 singed right eyebrow; Eliott golden-blond with Final B cyborg variant), 16 inventory icons, UI assets, non-destructive default mode, and `art/README.md`.
- **Synthesized 80s/90s audio (`tools/generate_audio.py`):** 5 dynamic synth BGM `.ogg` tracks (tempo escalates with `gKitchenTemp`) and 14 Foley SFX `.ogg` files bundled `InGameEXE`.
- **Topical LucasArts-style scrolling credits (`locales/credits.json`, `room9.asc`):** 17 story-flavored roles in all 4 languages with centralized placeholder names, hold-to-fast-forward/skip controls, and interactive Wallapop 1–5 star post-credits `PING!` gag.
- **Cross-platform build & release pipeline:** `tools/AgsProjectSync.cs`, `tools/compile_locales.py`, `tools/build.py`, `tools/package_windows.py` (`AttachDataToExe=True` producing `AIRFRYER-Windows.zip` and `AIRFRYER-Linux-Data.zip`), `.github/workflows/release.yml`, `AGENTS.md`, and `README.md`.

[Unreleased]: https://github.com/jcorrius/airfryer-game/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/jcorrius/airfryer-game/releases/tag/v0.1.0
