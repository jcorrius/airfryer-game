#!/usr/bin/env python3
"""Packages Compiled/Windows/ and Compiled/Data/ into downloadable release ZIPs."""

import os
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIN_DIR = os.path.join(ROOT, "ags-project", "Compiled", "Windows")
DATA_DIR = os.path.join(ROOT, "ags-project", "Compiled", "Data")
VIDEO_DIR = os.path.join(ROOT, "video")
DIST_DIR = os.path.join(ROOT, "dist")
WIN_ZIP_PATH = os.path.join(DIST_DIR, "AIRFRYER-Windows.zip")
LINUX_ZIP_PATH = os.path.join(DIST_DIR, "AIRFRYER-Linux-Data.zip")

WIN_README = """AIRFRYER: The Point & Click Adventure (Windows)
===============================================

Engine: Adventure Game Studio 3.6.3 (480x270 16:9 pixel art, integer scaled)
Languages: Català (Poble-sec vs Palma Mallorcan), Castellano, English, Français

HOW TO PLAY
-----------
1. Extract all files in this zip to a folder.
2. Run AIRFRYER.exe (or winsetup.exe to adjust display/audio settings).

CONTROLS
--------
- Left-click: Walk / execute selected verb / use item (double-click open door = quick exit; double-click manual/phone = open)
- Keyboard cursor / gamepad: Arrows / WASD (hold Shift = fast), Enter / E = Left-click, Backspace / Q = Right-click
- Mouse wheel: Scroll inventory (>8 items)
- Right-click: Smart Look At / cancel selected item
- 1-9: Select the 9 verbs directly (1-4 inside the TALK TO dialogue menu)
- Space / H: Highlight active hotspots & exits
- TAB (Act 2+): Switch between Adrià and Eliott (or click top-left portraits)
- ESC: Pause menu (Save / Load with thumbnails / Settings incl. CRT Scanlines & Smart Click / Quit)
- F1: Help & Shortcuts
- F5 / F9: Quick Save / Quick Load

Credits & Original Story: Jesús Corrius i Llavina
"""

LINUX_README = """AIRFRYER: The Point & Click Adventure (Linux / AGS Data Pack)
=============================================================

Requires Adventure Game Studio 3.6.3+ interpreter (`ags`).

HOW TO PLAY
-----------
1. Extract all files to a folder.
2. Run: ags AIRFRYER.ags

CONTROLS
--------
- Left-click: Walk / execute selected verb / use item (double-click open door = quick exit; double-click manual/phone = open)
- Keyboard cursor / gamepad: Arrows / WASD (hold Shift = fast), Enter / E = Left-click, Backspace / Q = Right-click
- Mouse wheel: Scroll inventory (>8 items)
- Right-click: Smart Look At / cancel selected item
- 1-9: Select the 9 verbs directly (1-4 inside the TALK TO dialogue menu)
- Space / H: Highlight active hotspots & exits
- TAB (Act 2+): Switch between Adrià and Eliott (or click top-left portraits)
- ESC: Pause menu (Save / Load with thumbnails / Settings incl. CRT Scanlines & Smart Click / Quit)
- F1: Help & Shortcuts
- F5 / F9: Quick Save / Quick Load

Credits & Original Story: Jesús Corrius i Llavina
"""


def read_version():
    ver_path = os.path.join(ROOT, "VERSION")
    if os.path.exists(ver_path):
        with open(ver_path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if raw:
            return raw if raw.lower().startswith("v") else f"v{raw}"
    return "v0.1.0"


def main():
    assert os.path.isdir(WIN_DIR), f"Missing Windows build directory: {WIN_DIR}"
    os.makedirs(DIST_DIR, exist_ok=True)
    ver = read_version()
    win_readme = WIN_README.replace(
        "AIRFRYER: The Point & Click Adventure (Windows)",
        f"AIRFRYER: The Point & Click Adventure {ver} (Windows)",
    )
    linux_readme = LINUX_README.replace(
        "AIRFRYER: The Point & Click Adventure (Linux / AGS Data Pack)",
        f"AIRFRYER: The Point & Click Adventure {ver} (Linux / AGS Data Pack)",
    )

    exe_path = os.path.join(WIN_DIR, "AIRFRYER.exe")
    assert os.path.isfile(exe_path), f"Missing Windows executable: {exe_path}"

    # Copy cross-platform Ogg Theora ending videos alongside both Windows & Linux builds
    if os.path.isdir(VIDEO_DIR):
        ogvs = sorted(f for f in os.listdir(VIDEO_DIR) if f.lower().endswith(".ogv"))
        for fname in ogvs:
            src = os.path.join(VIDEO_DIR, fname)
            shutil.copy2(src, os.path.join(WIN_DIR, fname))
            if os.path.isdir(DATA_DIR):
                shutil.copy2(src, os.path.join(DATA_DIR, fname))
        if ogvs:
            print(f"  [video] bundled {len(ogvs)} OGV clip(s): {', '.join(ogvs)}")

    exe_size = os.path.getsize(exe_path)
    data_attached = exe_size > 4_500_000
    print(f"  [win] AIRFRYER.exe size: {exe_size / (1024*1024):.2f} MB (data attached: {data_attached})")

    with zipfile.ZipFile(WIN_ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in sorted(os.listdir(WIN_DIR)):
            # Skip redundant standalone .ags inside Windows zip when game data is embedded in AIRFRYER.exe
            if data_attached and name.lower().endswith(".ags"):
                continue
            full = os.path.join(WIN_DIR, name)
            if os.path.isfile(full):
                zf.write(full, arcname=os.path.join("AIRFRYER", name))
        zf.writestr(os.path.join("AIRFRYER", "README.txt"), win_readme)
    print(f"[package OK] {WIN_ZIP_PATH} ({os.path.getsize(WIN_ZIP_PATH) / (1024*1024):.2f} MB)")

    if os.path.isdir(DATA_DIR):
        with zipfile.ZipFile(LINUX_ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for name in sorted(os.listdir(DATA_DIR)):
                full = os.path.join(DATA_DIR, name)
                if os.path.isfile(full):
                    zf.write(full, arcname=os.path.join("AIRFRYER", name))
            zf.writestr(os.path.join("AIRFRYER", "README.txt"), linux_readme)
        print(f"[package OK] {LINUX_ZIP_PATH} ({os.path.getsize(LINUX_ZIP_PATH) / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()
