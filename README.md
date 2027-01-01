# AIRFRYER: The Point & Click Adventure

A 1990s LucasArts-style point-and-click comedy-horror adventure game built with **Adventure Game Studio (AGS) 3.6.3** (`480x270`, 16:9, 32-bit TrueColor, integer scaling, UTF-8).

Based on the original Catalan Bible, Screenplay, and GDD in [`reference/`](reference/).

## Download & Play

Pre-built releases are published on GitHub Releases:
- **[Latest Release](https://github.com/jcorrius/airfryer-game/releases/latest)**
  - **`AIRFRYER-Windows.zip`** — Standalone Windows build (`AIRFRYER.exe` with game data attached + `SDL2.dll` + `winsetup.exe` + ending shock videos `ending_a.ogv` & `ending_b.ogv`). Extract and run `AIRFRYER.exe`.
  - **`AIRFRYER-Linux-x86_64.tar.gz`** — Self-contained portable Linux / Steam Deck bundle (AGS 3.6.3.17 `ags64` + 5 `.so` libraries + `AIRFRYER.ags` + `ending_{a,b}.ogv`, no system `ags` required). Extract and run `./AIRFRYER`.
  - **`AIRFRYER-Linux-Data.zip`** — Cross-platform AGS data pack for native Linux / macOS AGS 3.6.3+ runtimes (`AIRFRYER.ags` + `ending_a.ogv` & `ending_b.ogv`; run `ags AIRFRYER.ags`).
  - **`AIRFRYER-Web.zip`** — Offline AGS 3.6.3 Emscripten/WebAssembly browser bundle (`index.html` w/ `IDBFS` local saves & HTML5 Gamepad API bridge, `ags.js`, `ags.wasm`, `AIRFRYER.ags`, `ending_{a,b}.ogv`). Serve `web/` locally with `python3 -m http.server 8080` (no remote Pages/itch.io deployment).
- **Additional local source-build outputs (`dist/`):** `dist/AIRFRYER.AppDir/` (plus optional `dist/AIRFRYER-x86_64.AppImage` when `appimagetool` is installed) and unpacked `dist/web/` (preview via `python3 tools/serve_web.py`).

### Installing AGS 3.6.3+ (Linux & macOS)

> **Note:** Pre-built **AGS 3.6.3+** packages are required. To edit `Game.agf` itself, the **AGS Editor** ([AGS website](https://www.adventuregamestudio.co.uk/site/ags/) / [GitHub Releases](https://github.com/adventuregamestudio/ags/releases)) is Windows-only and runs on Linux/macOS via [Wine](https://www.winehq.org/).

- **Fedora Linux:** Install the official `ags` package ([Fedora Packages: `ags`](https://packages.fedoraproject.org/pkgs/ags/ags/)):
  ```bash
  sudo dnf install ags
  ```
- **Debian / Ubuntu Linux:** `ags` is not in the default Debian repositories, so grab the official `.deb` (`ags_<version>_amd64.deb` or `_i386.deb`) from the [official AGS GitHub Releases](https://github.com/adventuregamestudio/ags/releases) page:
  ```bash
  # After downloading ags_<version>_amd64.deb from the releases page above:
  sudo apt install ./ags_*_amd64.deb
  ```
  Alternatively, extract the portable `ags_<version>_linux.tar.gz` release archive and run `./ags AIRFRYER.ags`. To build from source instead, see the official [AGS Linux build guide](https://github.com/adventuregamestudio/ags/blob/master/debian/README.md) and [CMake guide](https://github.com/adventuregamestudio/ags/blob/master/CMAKE.md).
- **macOS:** Official AGS GitHub Releases do not currently ship a pre-built macOS binary. Two options:
  1. **Build the native `AGS.app` with CMake (official):** Install Xcode Command Line Tools (`xcode-select --install`) and [CMake](https://cmake.org/download/) (`brew install cmake`), per the official [AGS macOS build guide](https://github.com/adventuregamestudio/ags/blob/master/OSX/README.md) and [CMake guide](https://github.com/adventuregamestudio/ags/blob/master/CMAKE.md):
     ```bash
     git clone --depth 1 --branch v3.6.3.17 https://github.com/adventuregamestudio/ags.git
     cd ags && mkdir build_Release && cd build_Release
     cmake -DCMAKE_BUILD_TYPE=Release ..
     cmake --build . -j $(sysctl -n hw.ncpu)
     ./AGS.app/Contents/MacOS/AGS /path/to/AIRFRYER/AIRFRYER.ags
     ```
  2. **No-compile alternatives:** Extract `AIRFRYER-Windows.zip` and run `AIRFRYER.exe` via [Wine](https://www.winehq.org/) (`brew install --cask wine-stable`) / [CrossOver](https://www.codeweavers.com/crossover), or play the data pack in [ScummVM](https://www.scummvm.org/) (`brew install --cask scummvm`, requires a recent build with AGS 3.6.3 support).

## Highlights

- **100% English Codebase:** All AGS script modules, room scripts, enums, flags, and build scripts are written in English.
- **4 Languages, Two-Screen Startup & Persistent Settings:** **Català (`ca`)** *(Barcelona Poble-sec vs. Palma Mallorcan dialect contrast)*, **Castellano (`es`)**, **English (`en`)**, **Français (`fr`)** — opens on a clean **Language Select** screen followed by an animated localized **Main Menu** (pulsing crimson Airfryer eye & heat wisps, `CONTINUE`, `NEW GAME`, `LOAD GAME`, `SETTINGS`, `HELP`, `QUIT`, version badge, and persistent `ENDINGS: X/2` counter). `ESC` → **Settings** also persists **Text Speed** (`Slow` / `Normal` / `Fast` / `Click`), **Music & SFX Volume** (`0–100%`), **Display Mode** (`Windowed` / `Fullscreen`), **CRT Scanlines** (`ON` / `OFF`), and **Controls** (`CLASSIC (9 VERBS)` / `SMART CLICK`) in `$SAVEGAMEDIR$/settings.json`.
- **Classic 9-Verb Brushed-Steel SCUMM-Lite UI:** Brushed-steel appliance console panel with VFD mint-green highlights, dynamic localized verbs, 2×4 scrollable inventory, topic-based father–son `TALK TO` dialogue menu (`gTalkMenu`, keys `1–4`, with graduated 3-step hints from nudge → clue → direct answer), right-click smart *Look At*, room-named 6-slot Save/Load with `40×22` room thumbnails & Auto-Save checkpoint, `F1` **Help & Shortcuts** overlay, illustrated **Yellowed Manual** popup (`OPEN` on manual), readable **Wallapop seller chat** (`OPEN` on smartphone), dual-character switching (**Adrià** — bald, beard stubble, twin hoop earrings, **Eliott** — tousled golden-honey blond hair, navy tee) from Act 2+ via `TAB` or top-left portraits, custom action animations (pickup/crouch, steam recoil, Act 3.3 pot smash), classic two-sided open/close doors, 3-layer walk & walk-behind collision, pickupable items that vanish cleanly from rooms, and zero soft-locks.
- **Full Story, Polish & Extras:** Deadpan *Fargo*-style opening card, Prologue smash cut & melting title, full-screen LucasArts-style chapter title cards, Act 1 Hallway night beat (*"A taula i al llit... / Al primer crit!"*), 3 Acts across 6 rooms (Palma penthouse Kitchen with openable Act 1 freezer, plug/unplug airfryer cord, animated running faucet water & Foley SFX, swaying terrace curtain, rattling Act 3 shelf jars/mugs, pulsing heat vignette & 4-layer convection vortex climax; *2001/Christine/Gremlins/The Thing* Hallway with unified blinking 7-segment digital clock; La Seu Terrace with twinkling starry night & gliding morning swifts; Eliott's Bedroom with Mic idle/walk views & repeatable bed drop; Living Room with 5-channel CRT TV, *Plats Bruts* / *Pixies: Live Concert* VHS / HAL-9000 channels, ambient screen glow & crooked frame straightening patch; Bathroom), Hotspot Highlighter (`Space`/`H`), 14 bespoke item combos, Monkey Island rubber-chicken pirate sting & short-horror-movie Easter eggs, **2 playable Epilogue endings** (Final A & Final B) with updated **Ogg Theora ending shock videos**, richer synthesized 80s/90s synth music (smooth 24-tick crossfades across temperature tiers) + 4 ambient room beds + 27 Foley SFX (`36` OGG clips), **topical LucasArts-style scrolling credits** (`locales/credits.json`), and the interactive Wallapop post-credits `PING!` gag.

## Easily Replaceable Art, Videos & Credits

- **Art:** Replace any PNG directly in [`art/`](art/) — see [`art/README.md`](art/README.md) for exact dimensions, room mask color indices, and non-destructive CLI flags. `tools/generate_art.py` preserves existing art by default.
- **Ending Videos:** Replace or regenerate `video/ending_a.ogv` and `video/ending_b.ogv` — see [`video/README.md`](video/README.md) for AGS 3.6.3 Ogg Theora encoding rules and `tools/generate_videos.py`.
- **Credits & Beta Testers:** Edit the `"name"` fields in [`locales/credits.json`](locales/credits.json) (one line per role) and add friends' names to `beta_testers.names`, then rebuild.
- **Game Version:** Edit the single line in [`VERSION`](VERSION) and run `python3 tools/build.py` to update the version shown on the Language Select screen, Main Menu, `ESC` pause menu, EXE metadata, and packaged `README.txt` files.
- **Changelog:** See [`CHANGELOG.md`](CHANGELOG.md) for release history and `[Unreleased]` changes.
- **AI Contributor Context:** See [`AGENTS.md`](AGENTS.md) for full architecture notes, AGS 3.6.3 invariants, and workflows.

## Play / Edit / Rebuild from Source

- **Play on Linux:**
  ```bash
  /usr/bin/ags ags-project/Compiled/Data/AIRFRYER.ags
  # Or using the self-contained AppDir (no system ags required):
  dist/AIRFRYER.AppDir/AppRun
  ```
- **Preview Web build locally (`http://127.0.0.1:8080/`):**
  ```bash
  python3 tools/serve_web.py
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
- **Automated End-to-End Playtest:**
  ```bash
  python3 tools/playtest.py
  ```

### Build Artifacts (`dist/`)

Generated locally by `python3 tools/build.py` (git-ignored):

| Artifact | Target | Contents |
| --- | --- | --- |
| `dist/AIRFRYER-Windows.zip` | Windows standalone | `AIRFRYER.exe` (data attached), `SDL2.dll`, `winsetup.exe`, `ending_{a,b}.ogv`, `README.txt` |
| `dist/AIRFRYER-Linux-Data.zip` | Cross-platform AGS data pack | `AIRFRYER.ags`, `acsetup.cfg`, `ending_{a,b}.ogv`, `README.txt` *(requires system `ags` 3.6.3+)* |
| `dist/AIRFRYER-Linux-x86_64.tar.gz` | Portable Linux / Steam Deck | `./AIRFRYER` launcher, bundled AGS 3.6.3.17 `ags64` + 5 `.so` libs, `AIRFRYER.ags`, `ending_{a,b}.ogv`, icon, desktop entry, licenses, `README.txt` |
| `dist/AIRFRYER.AppDir/` *(+ optional `dist/AIRFRYER-x86_64.AppImage`)* | Linux AppDir / AppImage | Ready to run via `AppRun` or pack into `.AppImage` when `appimagetool` is installed |
| `dist/web/` & `dist/AIRFRYER-Web.zip` | Local Web / Emscripten (WASM) | `index.html` (`IDBFS` saves + HTML5 Gamepad bridge), `my_game_files.js`, `ags.js`, `ags.wasm`, `AIRFRYER.ags`, `acsetup.cfg`, `ending_{a,b}.ogv` |

## Controls

- **Left-click:** Walk / execute selected verb / use item *(double-click an open door for instant exit; double-click manual/phone to open; hold in credits to fast-forward)*
- **Keyboard cursor / Steam Deck / Gamepad:** `Arrows` / `WASD` to move cursor *(hold `Shift` for faster speed)*, `Enter` / `E` to left-click, `Backspace` / `Q` to right-click *(Web build includes an HTML5 Gamepad API bridge mapping left stick/D-pad, `A`/`B`/`X`/`Y`, `Start`, and `LB`/`RB`)*
- **Mouse wheel:** Scroll inventory when carrying more than 8 items
- **Right-click:** Smart *Look At* / cancel selected item *(in credits: skip to post-credits gag)*
- **1–9:** Select the 9 SCUMM verbs directly *(keys `1–4` pick topics inside the `TALK TO` menu)*
- **Space / H:** Toggle hotspot & exit highlights
- **TAB** *(Act 2+)*: Switch between Adrià and Eliott (or click top-left portraits)
- **ESC:** Pause menu (Resume / New Game / Save / Load with room thumbnails / Settings incl. CRT Scanlines & Smart Click / Quit); closes active talk/overlay menus, returns from Main Menu to Language Select, and exits from Language Select
- **F1:** Help & Shortcuts overlay
- **F5 / F9:** Quick Save / Quick Load *(Act transitions also auto-save to the dedicated Auto-Save slot in Load Game)*

## Credits

Original story & screenplay: **Jesús Corrius i Llavina**
