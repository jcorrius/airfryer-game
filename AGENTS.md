# AGENTS.md — AI Contributor Guide for AIRFRYER

This file contains all project context, architecture invariants, build commands, and pitfalls needed for an AI agent (or human developer) to work effectively on **AIRFRYER: The Point & Click Adventure**.

---

## 1. Project Overview & Canon

- **Genre / Style:** 1990s LucasArts-style point-and-click comedy-horror adventure (*Day of the Tentacle*, *Monkey Island*, *Inside No. 9* tone).
- **Engine:** **Adventure Game Studio (AGS) 3.6.3**, `480x270` (16:9, 32-bit TrueColor, integer scaling, UTF-8).
- **Reference Documents (Catalan, read-only canon):**
  - `reference/01 - Bíblia i Escaleta (AIRFRYER).md`
  - `reference/02 - Guió Literari (AIRFRYER).md`
  - `reference/03 - GDD Aventura Gràfica (AIRFRYER - LucasArts Style).md`
- **Language Policy:**
  - **Codebase:** **100% English** — all `.ash`/`.asc` scripts, enums, structs, flags, hotspot/object/item/character IDs, comments, tool scripts, docs, and commit messages.
  - **Player-Facing Text:** **4 languages** (`ca`, `es`, `en`, `fr`) stored in `locales/*.json` and `locales/credits.json`.
  - **Catalan (`ca`) Dialect Contrast:** **Adrià** speaks central Barcelona / Poble-sec Catalan (*"de trinca"*, *"al Poble-sec"*, *"no diguis bajanades"*). **Eliott** speaks Palma Mallorcan with *article salat* (*es*, *sa*, *ses*, *idò*, *moix*, *encalentesc*).
- **Character Visual Canon:**
  - **Adrià** (45, Barcelona dad): **bald** with a smooth rounded scalp, warm tanned Mediterranean skin, short dark/salt-and-pepper beard stubble, **twin small silver hoop earrings on his left ear**, thick dark eyebrows (right eyebrow becomes a **charred singed stub** from Act 1 after the croquette blast!), **black graphic rock-band t-shirt** with stylized crimson-red chest motif, bright green wristband on his right wrist, olive-khaki shorts, dark sneakers.
  - **Eliott** (6, Palma boy): **medium-length tousled golden-honey blond hair** with soft side-swept/parted bangs and ear-length locks framing his face, big expressive dark-brown eyes, **navy/slate-blue graphic tee** with crisp white chest print, khaki/tan shorts, red sneakers. Plays **central defender** in soccer (referenced in father–son `LOOK AT` / `TALK TO` banter). Final B reveals an embedded steel airfryer basket in his chest and twin glowing red HAL-9000 pupils.
  - **Mic** (bedroom plush toy): **TV3 (Catalan TV) kids' puppet plushie** — round orange yarn hair/tufts, playful stitched puppet face, striped tee (do **not** draw it as a yellow duck).
- **Design Rules:**
  - **Zero soft-locks** (LucasArts golden rule): player cannot die or get stuck. Alternate solutions work (`iKitchenCloth` OR `iBathroomTowel` for heat handling; `iGoldenSculpture` OR croquette crumbs for cockroach bait).
  - **Character item ownership:** Enforce ownership symmetrically on both pickup and `GIVE` — Adrià cannot pick up Eliott's bedroom items (`iToyGoku`, `iToyBatman`, `iToyRedCar`, `iMicPlush`), and Eliott cannot pick up or receive the heavy kitchen pot (`iMetalPot`, `iPotWithWater`) so Adrià always has access to it in Act 3.
  - **Inventory deadlock prevention:**
    - **No `GIVE` to an uncontrollable character:** Gate `Adrià → Eliott` item transfers on `gCharacterSwitchUnlocked && gAct != 3` so plot items cannot be stranded on Eliott during Act 1 or the Act 3 lock-in.
    - **Guard set-based AGS inventory transforms:** `Character.AddInventory()` ignores duplicates, so always check `if (player.HasInventory(targetItem))` before calling `LoseInventory(sourceItem)` (e.g. soaking `iKitchenCloth` / `iBathroomTowel` into `iWetCloth` at sinks) to avoid silently destroying an alternate item.
    - **In-fiction handoffs & hints for shared Act 3 items:** For items Eliott may legitimately hold entering Act 3 (`iKitchenCloth`, `iBathroomTowel`, `iWetCloth`), keep `cEliott_AnyClick` handoff active when Adrià has none, include transformed states (`iWetCloth`, `iPotWithWater`) in `cAdria_AnyClick` transfers, match handoff dialogue to dry vs. already-wet state, and surface hints on both the empty pickup spot and `LOOK AT` on the partner. Keep defensive handoff checks for older saves.
    - **Regression audit:** Whenever editing item pickups, transfers, or Act transitions, audit every `AddInventory`/`LoseInventory`/`HasInventory` path across Acts 1–4 and add a regression check in `tools/playtest.py`.
  - **Puzzle 3.2 Design (Screenplay + GDD reconciliation):** Both Adrià and Eliott are trapped inside the kitchen (hallway door slams shut with fused red-hot latch). Soaking `iKitchenCloth` or `iBathroomTowel` at the sink faucet produces `iWetCloth`, used on Eliott to free his arm and trigger the convection vortex callback (*"Papa, papa... m'està fregint..."*) before Puzzle 3.3 (cold water pot + smashing the panel).

---

## 2. Repository Map

```text
airfryer-game/
├── reference/                  # Original Catalan Bible, Screenplay & GDD (read-only)
├── ags-project/                # Standard AGS 3.6.3 project (opens directly in Windows AGSEditor.exe)
│   ├── Game.agf                # AGS XML project (generated/synced by tools/AgsProjectSync.cs)
│   ├── acsprset.spr / sprindex.dat
│   ├── AGSFNT0..3.TTF          # DejaVuSans / DejaVuSans-Bold (UTF-8; AGSFNT3.TTF = 8pt bold console font)
│   ├── Constants.ash/.asc      # Auto-generated sprite & view IDs from art/manifest.json
│   ├── LocaleIds.ash/.asc      # Auto-generated LocaleKey enum from locales/*.json
│   ├── CreditsData.ash/.asc    # Auto-generated LucasArts credits from locales/credits.json
│   ├── Locale{CA,ES,EN,FR}.ash/.asc  # Auto-generated string switch tables
│   ├── Localization.ash/.asc   # L(key), SetLanguage(), $SAVEGAMEDIR$/settings.json persistence (incl. gWindowedMode, gCrtScanlines, gSmartClick)
│   ├── AudioDirector.ash/.asc  # Dynamic 80s synth BGM tiers & Foley SFX helpers
│   ├── GameState.ash/.asc      # gAct, gActiveCharacter, gKitchenTemp, gTvChannel, AirfryerState, GameFlags, StartChapterTransition, ShowHotspotHighlights, CleanupTransientSprites/SafeQuitGame
│   ├── CulturalGags.ash/.asc   # 2001, Christine, Gremlins, The Thing, Crumb/Burns, LucasArts meta
│   ├── AirfryerLogic.ash/.asc  # Airfryer FSM visuals/audio & item examine logic
│   ├── Menus.ash/.asc          # Two-screen startup (gLangSelect -> gMainMenu), ESC pause menu, room-named 6-slot Save/Load + Auto-Save slot 7 (btnSlotAuto), Settings (gSettings), topic-based father-son Talk menu (gTalkMenu, GUI 12), F1 Help & Wallapop chat (gInfoOverlay), manual popup (gManualPopup), Wallapop review overlay
│   ├── PlaytestBot.ash/.asc    # Automated end-to-end playtest bridge (both endings + screenshots)
│   ├── VerbUI.ash/.asc         # 480x270 SCUMM 9-verb panel, action line, 2x4 inventory
│   ├── GlobalScript.ash/.asc   # Entry point, input routing, character interactions
│   ├── room1..room10.crm/.asc  # Lang, Intro, Kitchen, Hallway, Terrace, Bedroom, Living, Bath, Credits, ChapterCard
│   └── Audio/                  # 40 OGG music, ambience & Foley SFX files (7 44.1 kHz stereo BGM + 4 Ambient + 29 SFX, bundled InGameEXE)
├── art/                        # Editable PNG sources (linked via ..\art\... in Game.agf)
│   ├── README.md               # Artist guide + hotspot mask color-index legend
│   ├── raw/                    # Source 16:9 room illustrations (bg_*.png) & ending close-ups (ending_{a,b}_closeup.png)
│   ├── backgrounds/            # 480x270 canvases (top 480x188 playfield) + lighting variants
│   ├── masks/                  # 480x270 8-bit indexed PNG masks (walk, walkbehind, hotspots, regions)
│   ├── sprites/                # Character sheets, Airfryer FSM, props, FX, 12-frame melting title
│   ├── items/                  # 18 inventory icons (40x24 RGBA PNG, extracted from art/raw/items_sheet_{1,2,3}.png; incl. item_rubber_chicken.png, item_wrapped_airfryer.png & alt item_wrapped_airfryer_towel.png, item_wet_towel.png)
│   ├── ui/                     # Cursors (15x15 incl. cursor_pointer.png), portraits (28x28), brushed-steel console & menu panels (pause_menu_bg, saveload_bg, settings_bg, info_overlay_bg, manual_popup_bg, wallapop_bg, talk_menu_bg, talk_btn_{idle,hover}, hud_temp_bg, thumb_empty, fx_scanlines)
│   └── manifest.json           # Single source of truth for sprite IDs, views, items & rooms
├── video/                      # ending_a.ogv, ending_b.ogv, README.md — 480x272 Ogg Theora shock-ending stings
├── audio/src/                  # Intermediate WAVs from tools/generate_audio.py
├── VERSION                     # Single-source game version displayed in menus & Game.agf metadata
├── CHANGELOG.md                # Release history & [Unreleased] log (kept updated on every change)
├── locales/
│   ├── ca.json, es.json, en.json, fr.json  # 571 UI/item/hotspot/dialogue keys each
│   └── credits.json            # Topical LucasArts-style credits + beta_testers list
├── tools/
│   ├── build.py                # Master pipeline: locales -> art verify -> sync -> compile -> package
│   ├── compile_locales.py      # Validates key parity & TTF glyphs; generates Locale* & CreditsData
│   ├── check_project.py        # Static checks: BOMs, globals, audio, masks, handlers, walk coords, ShakeScreen & 4-lang GUI fit
│   ├── extract_release_notes.py # Extracts CHANGELOG.md section into full GitHub Release notes markdown
│   ├── generate_art.py         # Non-destructive by default; --characters-only / --reprocess-backgrounds / --chapters-only / --masks-only / --ui-only / --patches-only / --doors-only / --props-only / --force / --verify
│   ├── generate_audio.py       # Synthesizes 7 44.1 kHz stereo BGM tracks + 4 Ambient beds + 29 Foley/sting SFX (.ogg via ffmpeg); --sfx-only / --verify
│   ├── generate_videos.py      # Renders ending_a.ogv & ending_b.ogv (480x272 yuv420p Theora + 44.1 kHz Vorbis); --force / --verify
│   ├── playtest.py             # Automated headless playtest runner for Final A & Final B (fails on non-empty warnings.log)
│   ├── AgsProjectSync.cs       # x86 .NET 4.0 tool using AGS.Types.dll & AGS.Native.dll
│   ├── package_windows.py      # Builds dist/AIRFRYER-Windows.zip & dist/AIRFRYER-Linux-Data.zip
│   ├── package_linux.py        # Builds self-contained dist/AIRFRYER.AppDir/, AIRFRYER-Linux-x86_64.tar.gz & optional AppImage
│   ├── package_web.py          # Builds local AGS 3.6.3 Web/Emscripten dist/web/ & dist/AIRFRYER-Web.zip (w/ Gamepad bridge)
│   └── serve_web.py            # Local-only 127.0.0.1 HTTP preview server for dist/web/
├── .gitattributes              # Cross-platform LF/CRLF rules, binary media/OGV/AGS flags, linguist-generated hints
├── .github/workflows/
│   ├── ci.yml                  # Fast Ubuntu push/PR validation workflow
│   └── release.yml             # Tag-triggered Windows build & changelog-driven GitHub Release workflow
├── dist/                       # Git-ignored local build artifacts (Windows ZIP, Linux Data ZIP, portable Linux tar.gz + AppDir / optional AppImage, Web dir + ZIP)
└── README.md                   # User-facing documentation & downloads
```

---

## 3. Essential Commands

- **Full rebuild & package (Linux + Wine):**
  ```bash
  python3 tools/build.py
  ```
- **Run compiled game natively on Linux:**
  ```bash
  /usr/bin/ags /home/jesus/git/airfryer-game/ags-project/Compiled/Data/AIRFRYER.ags
  # Or self-contained AppDir (no system ags required):
  dist/AIRFRYER.AppDir/AppRun
  ```
- **Headless Linux smoke test:**
  ```bash
  rm -f warnings.log && timeout 4 /usr/bin/ags --windowed --log-stdout=all:info ags-project/Compiled/Data/AIRFRYER.ags
  ```
- **Open project in AGS Editor (Linux via Wine):**
  ```bash
  env WINEPREFIX="/home/jesus/.wine_ags" wine "/home/jesus/.wine_ags/drive_c/Program Files (x86)/Adventure Game Studio 3.6.3/AGSEditor.exe"
  ```
- **Open project on Windows:** Open `ags-project/Game.agf` directly in AGS Editor 3.6.3.
- **Validation checks only:**
  ```bash
  python3 tools/compile_locales.py --check
  python3 tools/generate_art.py --verify
  python3 tools/generate_videos.py --verify
  python3 tools/generate_audio.py --verify
  python3 tools/check_project.py
  python3 tools/extract_release_notes.py --check
  python3 tools/package_linux.py --verify
  python3 tools/package_web.py --verify
  python3 tools/serve_web.py --check
  ```
- **Local Web preview server (127.0.0.1 only):**
  ```bash
  python3 tools/serve_web.py
  ```
- **Automated end-to-end playtest suite (both endings + screenshots):**
  ```bash
  python3 tools/playtest.py
  ```

---

## 4. AGS 3.6.3 Technical Invariants & Pitfalls (Do NOT Break)

1. **UTF-8 NO BOM on all `.ash` / `.asc` files:** A BOM (`\xEF\xBB\xBF`) causes AGS compiler error `Parse error: unexpected '?' at line 1`. Always write scripts with UTF-8 without BOM (`encoding="utf-8"` in Python or `new UTF8Encoding(false)` in C#).
2. **Explicit `export` for shared global variables:** Functions export automatically, **globals do not**. Every `import` variable in a `.ash` header must have a matching `export varName;` in its `.asc` file (see `GameState.asc`, `Localization.asc`, `VerbUI.asc`), or native AGS fails at runtime with `unresolved import`.
3. **Script dependency order in `<Scripts>`:** AGS compiles each `.asc` with only *preceding* `.ash` headers in scope. Keep `GlobalScript` **last** (order is managed in `tools/AgsProjectSync.cs`).
4. **Room script mtime forcing:** `AGSEditor.exe /compile` skips compiling `roomN.asc` if `roomN.crm` has a newer mtime (leaving `roominst == null` → runtime `SIGSEGV`). `tools/build.py` intentionally bumps `room1.asc`–`room10.asc` mtimes ahead of `room*.crm` right after `AgsProjectSync.exe` runs.
5. **AGS event suffix names have NO leading underscore:** Use `Load`, `RepExec`, `AfterFadeIn`, `Leave`, `Look`, `Interact`, `Talk`, `AnyClick`, `PickUp`, `UseInv` (never `_Load`).
6. **No initializers on global object pointers:** Write `AudioChannel* gBgmChannel;` (NOT `= null;`).
7. **No method chaining off static calls:** Store `Character* ch = Character.GetAtScreenXY(...)` before calling `ch.RunInteraction(...)`.
8. **`AudioClip` indexing & BGM crossfades:** `ID` is 0-indexed (`0..39`), `Index` is 1-indexed (`1..40` because `0` collides with `(None)` in `AudioClipTypeConverter`). All 40 OGG clips use `BundlingType = InGameEXE`. `Music` (`TypeID=2`) sets `MaxChannels=2` in `Game.agf` to support smooth 40-tick equal-power BGM crossfades.
9. **Single-EXE Windows packaging:** `AttachDataToExe` is set to `True` in `tools/AgsProjectSync.cs` so `Compiled/Windows/AIRFRYER.exe` bundles the game data internally alongside `SDL2.dll`. `tools/package_windows.py` also copies `video/*.ogv` alongside both `AIRFRYER.exe` and `AIRFRYER.ags`. Do not hand-edit binary `acsprset.spr` or `room*.crm`; always regenerate via `AgsProjectSync.exe`.
10. **Ogg Theora Video Encoding (`TheoraPlayer` compatibility):** Ending videos must be `.ogv` with `libtheora`, pixel format **`yuv420p`**, dimensions divisible by **16** (`480x272`), and 44.1 kHz stereo `libvorbis` audio. Always play via `PlayEndingVideo()` (which checks `$INSTALLDIR$` and falls back cleanly to a `PING!` sting if missing).
11. **`RunInteraction()` is deferred, not synchronous:** `Character`/`Object`/`Hotspot.RunInteraction()` queues execution until *after* `on_mouse_click()` returns. Never mutate and synchronously restore `gCurrentVerb` or `gRightClickLook` in the same click handler; defer restoration to `GlobalScript.asc:repeatedly_execute()` via `FinishRightClickLook()` / `gClearPendingNextTick`.
12. **Transient `DynamicSprite` / `Overlay` lifecycle:** Allocate room-transient sprites (`room9.asc` credits, `room10.asc` chapter cards) via `AllocTransientSprite()` / `ShowTransientOverlay()` and exit the game exclusively through `SafeQuitGame()` (never raw `QuitGame(0)`). Otherwise AGS writes `Dynamic sprite N was never deleted` into `warnings.log`, which fails `tools/playtest.py`.
13. **GUI input & `[` line-break safety:** Keep `GUIHandleOnlyLeftMouseButton=True` in `Game.agf` (prevents right-clicking GUI buttons from triggering them) and `Clickable=False` on `gHudTemp` (so top-right playfield clicks pass through). Never place literal `[` characters in localized UI/credits strings — AGS interprets `[` as a forced line break (enforced by `tools/compile_locales.py --check`).
14. **`ShakeScreenBackground(delay, amount, length)` requires `delay >= 2`:** Passing `delay < 2` throws a fatal AGS 3.6.3 runtime error (`invalid delay parameter`). Never hide engine API calls behind `!Playtest_IsActive()` so `tools/playtest.py` exercises every live code path.
15. **Never call `Character.SetIdleView()` while `LockView()` is active:** AGS 3.6.3 emits `[WARN] SetCharacterIdle called while character view locked with SetCharacterView; idle ignored` into `warnings.log`, which fails `tools/playtest.py`. Skip `SetIdleView()` on locked branches (`gFlags.eliottTrapped`, `eEndingCyborgB`) inside `UpdateCharacterViews()`.
16. **`Game.SetAudioTypeVolume()` is NOT a master gain multiplier in AGS 3.6.3:** Any explicit `AudioChannel.Volume = N` assignment overrides a `0%` mute, and `eVolExistingAndFuture` overwrites active channels with raw percentages (boosting mixed channels like BGM `48` up to `75`!). Always use `eVolSetFutureDefault`, route every channel volume through `ScaleMusicVol()` / `ScaleSfxVol()` (`PlaySfxClip()`), and call `SyncAudioVolumes()` on startup, restore, and Settings changes.
17. **Keep `Music` `AudioClipType` (`TypeID=2`) free of speech-ducking & legacy mode:** Default `Game.agf` sets `VolumeReductionWhileSpeechPlaying=30` and `BackwardsCompatibilityType=True` on Music — crushing text-only dialogue BGM and interfering with 2-channel crossfades. `tools/AgsProjectSync.cs` enforces `MaxChannels=2`, `BackwardsCompatibilityType=False`, and `VolumeReductionWhileSpeechPlaying=0`. Always play BGM at `eAudioPriorityVeryHigh` with the `UpdateMusicFade()` watchdog so SFX can never evict it.

---

## 5. Common Maintenance Tasks

- **Replace art without losing custom work:** Edit/replace PNGs in `art/` (see `art/README.md`) and run `python3 tools/build.py`. `generate_art.py` never overwrites existing files unless explicitly given `--force`, `--characters-only`, `--reprocess-backgrounds`, or one of the scoped flags listed in `art/README.md`.
- **Replace or regenerate ending videos:** See `video/README.md`; replace `art/raw/ending_{a,b}_closeup.png` and run `python3 tools/generate_videos.py --force` (or drop custom `.ogv` files into `video/`) followed by `python3 tools/generate_videos.py --verify` and `python3 tools/build.py`.
- **Replace credits names & beta testers:** Edit the `"name"` fields in `locales/credits.json` (one line per role) and add friend names to `beta_testers.names`, then run `python3 tools/build.py`.
- **Versioning & Changelog Policy (Strict):**
  - **Always update `CHANGELOG.md` under `## [Unreleased]`** for every code, content, art, audio, or tooling change.
  - **Do NOT bump `VERSION`, create git tags, or publish a GitHub Release unless the user explicitly asks for a new version.** When requested, promote `[Unreleased]` entries under `## [X.Y.Z] - YYYY-MM-DD`, bump `VERSION`, rebuild, commit, tag, and publish.
- **Documentation & Regression-Prevention Policy (Strict):**
  - **Keep `AGENTS.md` current:** Whenever fixing a non-trivial bug, record any newly discovered AGS 3.6.3 pitfall or invariant in Section 4. Whenever adding features, scripts, rooms, assets, audio clips, or locale keys, update the Repository Map counts, Visual Canon, and Design Rules.
  - **Keep player/artist docs current:** Whenever changing player-facing features, controls, assets, or replacement workflows, update `README.md`, `art/README.md`, `video/README.md`, and the `WIN_README` / `LINUX_README` templates in `tools/package_windows.py` in the same change.
  - **Lock in bug fixes with regression checks:** Whenever fixing a gameplay, input, inventory, or state-machine bug, add or update an assertion in `tools/playtest.py` (or the relevant `tools/*.py --verify/--check` validator) so the bug cannot silently return.
- **Update game version (only when requested):** Edit the single line in `VERSION` (e.g. `0.2.0`) and run `python3 tools/build.py` — updates the startup/language menu, `ESC` pause menu, `Game.agf` metadata, and packaged `README.txt` automatically.
- **Edit or add localized dialogue:** Update all 4 files (`locales/ca.json`, `locales/es.json`, `locales/en.json`, `locales/fr.json`), run `python3 tools/compile_locales.py --check` to confirm 100% key parity & TTF glyph coverage, then run `python3 tools/build.py`.
- **Publish a new GitHub Release:** Tag `vX.Y.Z` (`git tag -a vX.Y.Z -m "..." && git push origin vX.Y.Z`) or run `gh release create` with `dist/AIRFRYER-Windows.zip`, `dist/AIRFRYER-Linux-Data.zip`, `dist/AIRFRYER-Linux-x86_64.tar.gz`, `dist/AIRFRYER-Web.zip`, and optional `dist/AIRFRYER-x86_64.AppImage`.
