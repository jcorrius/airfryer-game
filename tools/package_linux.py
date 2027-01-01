#!/usr/bin/env python3
"""Packages a self-contained portable Linux bundle, AppDir, and optional AppImage (local only)."""

import argparse
import os
import shutil
import subprocess
import sys
import tarfile

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGS_LINUX_DIR = os.environ.get(
    "AGS_LINUX_DIR",
    "/home/jesus/.wine_ags/drive_c/Program Files (x86)/Adventure Game Studio 3.6.3/Linux",
)
DATA_DIR = os.path.join(ROOT, "ags-project", "Compiled", "Data")
VIDEO_DIR = os.path.join(ROOT, "video")
ICON_SRC = os.path.join(ROOT, "art", "sprites", "airfryer_red_eye_0.png")
DIST_DIR = os.path.join(ROOT, "dist")
APPDIR = os.path.join(DIST_DIR, "AIRFRYER.AppDir")
TAR_PATH = os.path.join(DIST_DIR, "AIRFRYER-Linux-x86_64.tar.gz")
APPIMAGE_PATH = os.path.join(DIST_DIR, "AIRFRYER-x86_64.AppImage")

PORTABLE_README = """AIRFRYER: The Point & Click Adventure {ver} (Portable Linux x86_64)
=================================================================

Self-contained build bundling AGS 3.6.3.17 (64-bit) + shared libraries + ending videos.
No system `ags` installation required.

HOW TO PLAY
-----------
1. Extract this archive anywhere (including Steam Deck Desktop Mode).
2. Run: ./AIRFRYER
   (On Steam Deck, add `AIRFRYER` as a non-Steam game in Gaming Mode.)

CONTROLS
--------
- Mouse: Left-click = walk/act | Right-click = Look At / cancel | Wheel = scroll inventory
- Keyboard cursor / Steam Deck / Gamepad:
  - Arrows / WASD (hold Shift for fast cursor)
  - Enter / E = Left-click | Backspace / Q = Right-click
  - 1-9 = Verbs (1-4 inside TALK TO menu) | Space / H = Highlights
  - TAB = Switch Adrià/Eliott (Act 2+) | ESC = Pause / Settings | F1 = Help | F5/F9 = Quick Save/Load

Credits & Original Story: Jesús Corrius i Llavina
"""

DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=AIRFRYER
GenericName=Point & Click Adventure
Comment=1990s LucasArts-style comedy-horror adventure
Exec=AppRun
Icon=airfryer
Categories=Game;AdventureGame;
Terminal=false
"""

APPRUN_SCRIPT = """#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LD_LIBRARY_PATH="$HERE/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$HERE/usr/bin/ags64" "$HERE/usr/share/airfryer/AIRFRYER.ags" "$@"
"""

PORTABLE_LAUNCHER = """#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LD_LIBRARY_PATH="$HERE/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$HERE/bin/ags64" "$HERE/data/AIRFRYER.ags" "$@"
"""


def read_version():
    ver_path = os.path.join(ROOT, "VERSION")
    if os.path.exists(ver_path):
        with open(ver_path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if raw:
            return raw if raw.lower().startswith("v") else f"v{raw}"
    return "v0.1.0"


def write_linux_acsetup(src_cfg, dst_cfg):
    with open(src_cfg, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()
    section = ""
    out = []
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s[1:-1].lower()
        elif section == "graphics" and s.startswith("driver="):
            ln = "driver=OGL"
        out.append(ln)
    with open(dst_cfg, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def generate_icon(out_path):
    assert os.path.isfile(ICON_SRC), f"Missing icon source sprite: {ICON_SRC}"
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle([8, 8, 247, 247], radius=36, fill=(22, 10, 14, 255), outline=(229, 57, 53, 255), width=6)
    src = Image.open(ICON_SRC).convert("RGBA")
    scale = min(192 / src.width, 192 / src.height)
    tw = max(1, int(round(src.width * scale)))
    th = max(1, int(round(src.height * scale)))
    resized = src.resize((tw, th), Image.NEAREST)
    canvas.alpha_composite(resized, ((256 - tw) // 2, (256 - th) // 2))
    canvas.save(out_path, "PNG")


def verify_linux():
    errors = []
    req_files = [
        ("AppRun", True),
        ("airfryer.desktop", False),
        ("airfryer.png", False),
        (".DirIcon", False),
        ("usr/bin/ags64", True),
        ("usr/share/airfryer/AIRFRYER.ags", False),
        ("usr/share/airfryer/acsetup.cfg", False),
    ]
    ogvs = sorted(f for f in os.listdir(VIDEO_DIR) if f.lower().endswith(".ogv")) if os.path.isdir(VIDEO_DIR) else []
    for fn in ogvs:
        req_files.append((f"usr/share/airfryer/{fn}", False))
    for rel, must_exec in req_files:
        p = os.path.join(APPDIR, rel)
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            errors.append(f"Missing or empty AppDir file: {rel}")
        elif must_exec and os.name != "nt" and not os.access(p, os.X_OK):
            errors.append(f"AppDir file not executable: {rel}")
    icon_p = os.path.join(APPDIR, "airfryer.png")
    if os.path.isfile(icon_p):
        im = Image.open(icon_p).convert("RGBA")
        crop = im.crop((64, 64, 192, 192))
        bg = (22, 10, 14, 255)
        if crop.tobytes() == bytes(bg) * (crop.width * crop.height):
            errors.append("airfryer.png center region is blank (no artwork rendered)")
    lib_dir = os.path.join(APPDIR, "usr", "lib")
    libs = [f for f in os.listdir(lib_dir) if ".so" in f] if os.path.isdir(lib_dir) else []
    if not libs:
        errors.append("No shared libraries bundled under usr/lib/")
    if not os.path.isfile(TAR_PATH):
        errors.append("Missing dist/AIRFRYER-Linux-x86_64.tar.gz")
    else:
        try:
            with tarfile.open(TAR_PATH, "r:gz") as tf:
                names = tf.getnames()
                for needed in ("AIRFRYER/AIRFRYER", "AIRFRYER/bin/ags64", "AIRFRYER/data/AIRFRYER.ags", "AIRFRYER/data/acsetup.cfg"):
                    if needed not in names:
                        errors.append(f"Tarball missing {needed}")
                for fn in ogvs:
                    if f"AIRFRYER/data/{fn}" not in names:
                        errors.append(f"Tarball missing AIRFRYER/data/{fn}")
                if not any(n.startswith("AIRFRYER/lib64/") and ".so" in n for n in names):
                    errors.append("Tarball missing shared libraries under AIRFRYER/lib64/")
                for ti in tf.getmembers():
                    if ti.name in ("AIRFRYER/AIRFRYER", "AIRFRYER/bin/ags64") and not (ti.mode & 0o111):
                        errors.append(f"Tarball entry missing executable bit: {ti.name}")
        except Exception as ex:
            errors.append(f"Failed reading tarball: {ex}")
    if errors:
        print("[package_linux FAIL]", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[package_linux verify OK] AppDir ({len(libs)} bundled libs) & AIRFRYER-Linux-x86_64.tar.gz valid.")


def build_linux():
    assert os.path.isdir(AGS_LINUX_DIR), f"Missing AGS Linux runtime directory: {AGS_LINUX_DIR}"
    assert os.path.isfile(os.path.join(DATA_DIR, "AIRFRYER.ags")), "Missing Compiled/Data/AIRFRYER.ags"
    os.makedirs(DIST_DIR, exist_ok=True)
    if os.path.isdir(APPDIR):
        shutil.rmtree(APPDIR)

    usr_bin = os.path.join(APPDIR, "usr", "bin")
    usr_lib = os.path.join(APPDIR, "usr", "lib")
    usr_data = os.path.join(APPDIR, "usr", "share", "airfryer")
    usr_lic = os.path.join(APPDIR, "usr", "share", "licenses", "ags")
    for d in (usr_bin, usr_lib, usr_data, usr_lic):
        os.makedirs(d, exist_ok=True)

    ags_dst = os.path.join(usr_bin, "ags64")
    shutil.copy2(os.path.join(AGS_LINUX_DIR, "ags64"), ags_dst)
    os.chmod(ags_dst, 0o755)

    for fn in sorted(os.listdir(os.path.join(AGS_LINUX_DIR, "lib64"))):
        src = os.path.join(AGS_LINUX_DIR, "lib64", fn)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(usr_lib, fn))

    lic_src_dir = os.path.join(AGS_LINUX_DIR, "licenses")
    if os.path.isdir(lic_src_dir):
        for fn in sorted(os.listdir(lic_src_dir)):
            src = os.path.join(lic_src_dir, fn)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(usr_lic, fn))

    shutil.copy2(os.path.join(DATA_DIR, "AIRFRYER.ags"), os.path.join(usr_data, "AIRFRYER.ags"))
    write_linux_acsetup(os.path.join(DATA_DIR, "acsetup.cfg"), os.path.join(usr_data, "acsetup.cfg"))
    if os.path.isdir(VIDEO_DIR):
        for fn in sorted(f for f in os.listdir(VIDEO_DIR) if f.lower().endswith(".ogv")):
            shutil.copy2(os.path.join(VIDEO_DIR, fn), os.path.join(usr_data, fn))

    icon_path = os.path.join(APPDIR, "airfryer.png")
    generate_icon(icon_path)
    shutil.copy2(icon_path, os.path.join(APPDIR, ".DirIcon"))

    desktop_path = os.path.join(APPDIR, "airfryer.desktop")
    with open(desktop_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(DESKTOP_ENTRY)

    apprun_path = os.path.join(APPDIR, "AppRun")
    with open(apprun_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(APPRUN_SCRIPT)
    os.chmod(apprun_path, 0o755)

    # Portable self-contained tarball (preserves 0755 executable permissions)
    ver = read_version()
    stage = os.path.join(DIST_DIR, "_linux_portable_stage")
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    p_root = os.path.join(stage, "AIRFRYER")
    os.makedirs(os.path.join(p_root, "bin"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "lib64"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "data"), exist_ok=True)
    os.makedirs(os.path.join(p_root, "licenses"), exist_ok=True)

    launcher_path = os.path.join(p_root, "AIRFRYER")
    with open(launcher_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(PORTABLE_LAUNCHER)
    os.chmod(launcher_path, 0o755)

    shutil.copy2(ags_dst, os.path.join(p_root, "bin", "ags64"))
    os.chmod(os.path.join(p_root, "bin", "ags64"), 0o755)
    for fn in sorted(os.listdir(usr_lib)):
        shutil.copy2(os.path.join(usr_lib, fn), os.path.join(p_root, "lib64", fn))
    for fn in sorted(os.listdir(usr_data)):
        shutil.copy2(os.path.join(usr_data, fn), os.path.join(p_root, "data", fn))
    for fn in sorted(os.listdir(usr_lic)):
        shutil.copy2(os.path.join(usr_lic, fn), os.path.join(p_root, "licenses", fn))
    shutil.copy2(icon_path, os.path.join(p_root, "airfryer.png"))
    with open(os.path.join(p_root, "airfryer.desktop"), "w", encoding="utf-8", newline="\n") as f:
        f.write(DESKTOP_ENTRY.replace("Exec=AppRun", "Exec=./AIRFRYER"))
    with open(os.path.join(p_root, "README.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(PORTABLE_README.format(ver=ver))

    with tarfile.open(TAR_PATH, "w:gz") as tf:
        for dirpath, _, filenames in os.walk(p_root):
            for fn in sorted(filenames):
                full = os.path.join(dirpath, fn)
                arcname = os.path.relpath(full, stage).replace("\\", "/")
                ti = tf.gettarinfo(full, arcname=arcname)
                ti.mode = 0o755 if arcname in ("AIRFRYER/AIRFRYER", "AIRFRYER/bin/ags64") else 0o644
                ti.uid = 0
                ti.gid = 0
                ti.uname = ""
                ti.gname = ""
                with open(full, "rb") as fh:
                    tf.addfile(ti, fh)
    shutil.rmtree(stage)

    print(f"[package_linux OK] {APPDIR}")
    print(f"[package_linux OK] {TAR_PATH} ({os.path.getsize(TAR_PATH) / (1024 * 1024):.2f} MB)")

    appimagetool = os.environ.get("APPIMAGETOOL") or shutil.which("appimagetool")
    if appimagetool:
        env = os.environ.copy()
        env.setdefault("ARCH", "x86_64")
        subprocess.run([appimagetool, APPDIR, APPIMAGE_PATH], env=env, check=True)
        print(f"[package_linux OK] {APPIMAGE_PATH} ({os.path.getsize(APPIMAGE_PATH) / (1024 * 1024):.2f} MB)")
    else:
        print("[package_linux note] appimagetool not found on PATH; AppDir & portable tarball are ready locally.")


def main():
    parser = argparse.ArgumentParser(description="Package local self-contained Linux AppDir & tarball.")
    parser.add_argument("--verify", action="store_true", help="Verify AppDir and portable tarball integrity.")
    args = parser.parse_args()
    if args.verify:
        verify_linux()
    else:
        build_linux()


if __name__ == "__main__":
    main()
