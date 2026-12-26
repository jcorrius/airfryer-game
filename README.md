# AIRFRYER: The Point & Click Adventure

A 1990s LucasArts-style point-and-click comedy-horror adventure game built with **Adventure Game Studio (AGS) 3.6.3** (`480x270`, 16:9, 32-bit TrueColor, integer scaling, UTF-8).

Based on the original Catalan Bible, Screenplay, and GDD in [`reference/`](reference/).

## Download & Play

Pre-built releases are published on GitHub Releases:
- **[Latest Release](https://github.com/jcorrius/airfryer-game/releases/latest)**
  - **`AIRFRYER-Windows.zip`** — Standalone Windows build (`AIRFRYER.exe` with game data attached + `SDL2.dll`). Extract and run `AIRFRYER.exe`.
  - **`AIRFRYER-Linux-Data.zip`** — Data pack for the native Linux AGS interpreter (`ags AIRFRYER.ags`).

## Highlights

- **100% English Codebase:** All AGS script modules, room scripts, enums, flags, and build scripts are written in English.
- **4 Languages:** **Català (`ca`)** *(Barcelona Poble-sec vs. Palma Mallorcan dialect contrast)*, **Castellano (`es`)**, **English (`en`)**, **Français (`fr`)** — selectable at launch or from `ESC` pause menu, saved to `$SAVEGAMEDIR$/settings.json`.
- **Classic 9-Verb SCUMM-Lite UI:** Dynamic localized verbs, 2×4 scrollable inventory, right-click smart *Look At*, dual-character switching (**Adrià** — bald, **Eliott** — blond) from Act 2+ via `TAB` or top-left portraits, zero soft-locks.
- **Full Story & Extras:** Prologue smash cut & melting title, 3 Acts across 6 rooms (Palma penthouse Kitchen, *2001/Christine/Gremlins/The Thing* Hallway, La Seu Terrace, Eliott's Bedroom, Living Room, Bathroom), **2 playable Epilogue endings** (Final A & Final B), synthesized 80s/90s synth music (tempo scales with kitchen temperature) & Foley SFX, **topical LucasArts-style scrolling credits** (`locales/credits.json`), and the interactive Wallapop post-credits `PING!` gag.

## Easily Replaceable Art & Credits

- **Art:** Replace any PNG directly in [`art/`](art/) — see [`art/README.md`](art/README.md) for exact dimensions, room mask color indices, and non-destructive CLI flags. `tools/generate_art.py` preserves existing art by default.
- **Credits & Beta Testers:** Edit the `"name"` fields in [`locales/credits.json`](locales/credits.json) (one line per role) and add friends' names to `beta_testers.names`, then rebuild.
- **Game Version:** Edit the single line in [`VERSION`](VERSION) and run `python3 tools/build.py` to update the version shown on the startup/language menu, the `ESC` pause menu, EXE metadata, and packaged `README.txt` files.
- **Changelog:** See [`CHANGELOG.md`](CHANGELOG.md) for release history and `[Unreleased]` changes.
- **AI Contributor Context:** See [`AGENTS.md`](AGENTS.md) for full architecture notes, AGS 3.6.3 invariants, and workflows.

## Play / Edit / Rebuild from Source

- **Play on Linux:**
  ```bash
  /usr/bin/ags ags-project/Compiled/Data/AIRFRYER.ags
  ```
- **Edit in AGS Editor (Linux + Wine):**
  ```bash
  env WINEPREFIX="/home/jesus/.wine_ags" wine "/home/jesus/.wine_ags/drive_c/Program Files (x86)/Adventure Game Studio 3.6.3/AGSEditor.exe"
  ```
  Open `ags-project/Game.agf`.
- **Edit on Windows:** Open `ags-project/Game.agf` directly in AGS Editor 3.6.3. All source PNGs are linked with relative `..\art\...` paths so **Re-import from source** works cleanly.
- **Rebuild & Package:**
  ```bash
  python3 tools/build.py
  ```

## Controls

- **Left-click:** Walk / execute selected verb / use item *(hold in credits to fast-forward)*
- **Right-click:** Smart *Look At* / cancel selected item *(in credits: skip to post-credits gag)*
- **TAB** *(Act 2+)*: Switch between Adrià and Eliott (or click top-left portraits)
- **ESC:** Pause menu (Resume / New Game / Save / Load / Language / Credits / Quit)
- **F5 / F9:** Quick Save / Quick Load

## Credits

Original story & screenplay: **Jesús Corrius i Llavina**
