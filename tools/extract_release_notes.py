#!/usr/bin/env python3
"""
Extracts release notes for a given version from CHANGELOG.md and wraps them
in the complete AIRFRYER GitHub Release template (downloads, install, controls).
"""

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHANGELOG_PATH = os.path.join(ROOT, "CHANGELOG.md")
VERSION_PATH = os.path.join(ROOT, "VERSION")
REPO_URL = "https://github.com/jcorrius/airfryer-game"

TEMPLATE = """Release **{tag}** of **AIRFRYER: The Point & Click Adventure** — a 1990s LucasArts-style comedy-horror adventure built with **Adventure Game Studio (AGS) 3.6.3** (`480×270`, 16:9, 32-bit TrueColor, UTF-8).

## Downloads

| Package | Platform | Contents |
| --- | --- | --- |
| **`AIRFRYER-Windows.zip`** | Windows | Standalone `AIRFRYER.exe` (game data attached), `SDL2.dll`, `winsetup.exe`, `ending_a.ogv`, `ending_b.ogv`, `README.txt` |
| **`AIRFRYER-Linux-x86_64.tar.gz`** | Linux / Steam Deck (Portable) | Self-contained `./AIRFRYER` launcher, bundled AGS 3.6.3.17 `ags64` + 5 `.so` libraries, `AIRFRYER.ags`, `ending_a.ogv`, `ending_b.ogv`, icon, desktop entry, licenses, `README.txt` |
| **`AIRFRYER-Linux-Data.zip`** | Linux / macOS (Data Pack) | Cross-platform `AIRFRYER.ags` data pack, `ending_a.ogv`, `ending_b.ogv`, `README.txt` *(requires system `ags` 3.6.3+)* |
| **`AIRFRYER-Web.zip`** | Browser (Offline WASM Bundle) | AGS 3.6.3 Emscripten/WebAssembly build (`index.html` w/ `IDBFS` saves & HTML5 Gamepad bridge, `my_game_files.js`, `ags.js`, `ags.wasm`, `AIRFRYER.ags`, `acsetup.cfg`, `ending_a.ogv`, `ending_b.ogv`) |

---

## What's New in {tag}

{body}

---

## How to Run

### Windows
1. Download **`AIRFRYER-Windows.zip`** and extract it to a folder.
2. Keep `AIRFRYER.exe`, `SDL2.dll`, `ending_a.ogv`, and `ending_b.ogv` together in the same folder.
3. Double-click **`AIRFRYER.exe`** to play.

### Linux (Portable — Recommended)
1. Download **`AIRFRYER-Linux-x86_64.tar.gz`** and extract it anywhere (including Steam Deck Desktop Mode):
   ```bash
   tar -xzf AIRFRYER-Linux-x86_64.tar.gz
   cd AIRFRYER
   ./AIRFRYER
   ```
   *(No system `ags` installation required. On Steam Deck, add `./AIRFRYER` as a non-Steam game in Gaming Mode.)*

### Linux (Data Pack)
1. Download **`AIRFRYER-Linux-Data.zip`** and extract it to a folder (keeping `ending_a.ogv` and `ending_b.ogv` next to `AIRFRYER.ags`).
2. Install **AGS 3.6.3+**:
   - **Fedora:**
     ```bash
     sudo dnf install ags
     ```
   - **Debian / Ubuntu:** Download `ags_<version>_amd64.deb` (or `_i386.deb`) from [AGS GitHub Releases](https://github.com/adventuregamestudio/ags/releases) and install it:
     ```bash
     sudo apt install ./ags_*_amd64.deb
     ```
     Alternatively, extract the portable `ags_<version>_linux.tar.gz` archive from the same releases page and run `./ags AIRFRYER.ags`.
3. From inside the extracted game folder, launch the game:
   ```bash
   ags AIRFRYER.ags
   ```

### Web / Browser (Offline Bundle)
1. Download and extract **`AIRFRYER-Web.zip`**.
2. Serve the extracted `web/` folder locally over HTTP (required for WebAssembly & `IDBFS` saves):
   ```bash
   cd web
   python3 -m http.server 8080
   ```
3. Open **`http://127.0.0.1:8080/`** in a modern browser.

### macOS
Official AGS GitHub Releases do not currently include a pre-built macOS binary. Choose one of these options:
1. **Build the native `AGS.app` with CMake (official):** Install Xcode Command Line Tools (`xcode-select --install`) and [CMake](https://cmake.org/download/) (`brew install cmake`), then build AGS `v3.6.3.17`:
   ```bash
   git clone --depth 1 --branch v3.6.3.17 https://github.com/adventuregamestudio/ags.git
   cd ags && mkdir build_Release && cd build_Release
   cmake -DCMAKE_BUILD_TYPE=Release ..
   cmake --build . -j $(sysctl -n hw.ncpu)
   ./AGS.app/Contents/MacOS/AGS /path/to/AIRFRYER/AIRFRYER.ags
   ```
   *(Keep `ending_a.ogv` and `ending_b.ogv` in the same folder as `AIRFRYER.ags`.)*
2. **Wine / CrossOver (no compile):** Download and extract **`AIRFRYER-Windows.zip`** and run `AIRFRYER.exe` using [Wine](https://www.winehq.org/) (`brew install --cask wine-stable`) or [CrossOver](https://www.codeweavers.com/crossover).
3. **ScummVM (no compile):** Extract **`AIRFRYER-Linux-Data.zip`** and add the extracted folder in a recent [ScummVM](https://www.scummvm.org/) build (`brew install --cask scummvm`) with AGS 3.6.3 support.

---

## Controls
- **Left-click:** Walk / execute selected verb / use item *(double-click an open door for instant exit; double-click manual/phone to open; hold during credits to fast-forward)*
- **Keyboard cursor / Steam Deck / Gamepad:** `Arrows` / `WASD` to move cursor *(hold `Shift` for faster speed)*, `Enter` / `E` to left-click, `Backspace` / `Q` to right-click *(Web build includes an HTML5 Gamepad API bridge mapping left stick/D-pad, `A`/`B`/`X`/`Y`, `Start`, and `LB`/`RB`)*
- **Mouse wheel:** Scroll inventory when carrying more than 8 items
- **Right-click:** Smart *Look At* / cancel selected item *(during credits: skip to post-credits gag)*
- **1–9:** Select the 9 SCUMM verbs directly *(keys `1–4` pick topics inside the `TALK TO` menu)*
- **Space / H:** Toggle hotspot & exit highlights
- **TAB** *(Act 2+)*: Switch between Adrià and Eliott (or click the top-left portraits)
- **ESC:** Pause menu (Resume / New Game / Save / Load with `40×22` room thumbnails / Settings incl. `CRT Scanlines` & `Smart Click` / Quit); closes active overlays, returns from Main Menu to Language Select, and exits from Language Select
- **F1:** Help & Shortcuts overlay
- **F5 / F9:** Quick Save / Quick Load *(Main Menu `Continue` resumes your most recent save; Act transitions auto-save to the dedicated Auto-Save slot)*

---

See [`CHANGELOG.md`]({repo}/blob/{tag}/CHANGELOG.md) for the complete list of changes.
{compare_line}"""


def read_default_version():
    with open(VERSION_PATH, "r", encoding="utf-8") as f:
        return f.read().strip()


def extract_section(changelog_text, ver_clean):
    headings = list(re.finditer(r"^## \[([^\]]+)\](?:[^\n]*)$", changelog_text, re.M))
    target_idx = None
    for i, m in enumerate(headings):
        if m.group(1) == ver_clean:
            target_idx = i
            break
    if target_idx is None:
        raise ValueError(f"Section '## [{ver_clean}]' not found in CHANGELOG.md")

    start = headings[target_idx].end()
    if target_idx + 1 < len(headings):
        end = headings[target_idx + 1].start()
    else:
        # Stop before bottom link definitions if present
        m_links = re.search(r"^\[[^\]]+\]:\s+https?://", changelog_text[start:], re.M)
        end = start + m_links.start() if m_links else len(changelog_text)

    body = changelog_text[start:end].strip()
    if not body:
        raise ValueError(f"Section '## [{ver_clean}]' in CHANGELOG.md is empty")

    prev_ver = None
    for j in range(target_idx + 1, len(headings)):
        cand = headings[j].group(1)
        if cand.lower() != "unreleased":
            prev_ver = cand
            break
    return body, prev_ver


def main():
    parser = argparse.ArgumentParser(description="Extract GitHub Release notes from CHANGELOG.md")
    parser.add_argument("--version", help="Version to extract (e.g. 0.2.0 or v0.2.0; defaults to VERSION file)")
    parser.add_argument("--output", help="Write formatted release notes to this file path")
    parser.add_argument("--check", action="store_true", help="Validate CHANGELOG.md contains an entry for VERSION")
    args = parser.parse_args()

    raw_ver = args.version if args.version else read_default_version()
    ver_clean = raw_ver[1:] if raw_ver.lower().startswith("v") else raw_ver
    tag = f"v{ver_clean}"

    with open(CHANGELOG_PATH, "r", encoding="utf-8") as f:
        changelog_text = f.read()

    try:
        body, prev_ver = extract_section(changelog_text, ver_clean)
    except ValueError as exc:
        print(f"[release_notes FAIL] {exc}", file=sys.stderr)
        sys.exit(1)

    if args.check:
        prev_info = f" (prev=v{prev_ver})" if prev_ver else ""
        print(f"[release_notes OK] Found CHANGELOG section for {tag}{prev_info}, {len(body)} chars.")
        return

    compare_line = ""
    if prev_ver:
        compare_line = f"\n**Full Changelog:** {REPO_URL}/compare/v{prev_ver}...{tag}\n"

    rendered = TEMPLATE.format(tag=tag, body=body, repo=REPO_URL, compare_line=compare_line)
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(rendered)
        print(f"[release_notes OK] Wrote {args.output} for {tag}")
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    main()
