#!/usr/bin/env python3
"""Master cross-platform build pipeline for AIRFRYER (AGS 3.6.3 via Linux + Wine)."""

import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WINEPREFIX = "/home/jesus/.wine_ags"
AGS_DIR_WIN = r"C:\Program Files (x86)\Adventure Game Studio 3.6.3"
CSC_WIN = r"C:\windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"


def run(cmd, env=None, check=True, capture=False):
    print(">", " ".join(cmd))
    return subprocess.run(cmd, cwd=ROOT, env=env, check=check, text=True, capture_output=capture)


def win_env():
    e = os.environ.copy()
    e["WINEPREFIX"] = WINEPREFIX
    return e


def to_win_path(p):
    return "Z:" + os.path.abspath(p).replace("/", "\\")


def main():
    os.makedirs(os.path.join(ROOT, "tools", "bin"), exist_ok=True)
    env = win_env()

    # 1. Validate & compile locales
    run(["python3", "tools/compile_locales.py"])
    run(["python3", "tools/compile_locales.py", "--check"])

    # 2. Verify art assets, manifest, ending videos, audio & static project invariants
    run(["python3", "tools/generate_art.py", "--verify"])
    run(["python3", "tools/generate_videos.py", "--verify"])
    run(["python3", "tools/generate_audio.py", "--verify"])
    run(["python3", "tools/check_project.py"])

    # 3. Compile AgsProjectSync.cs (x86 .NET 4.0)
    sync_exe = os.path.join(ROOT, "tools", "bin", "AgsProjectSync.exe")
    sync_cs = os.path.join(ROOT, "tools", "AgsProjectSync.cs")
    run([
        "wine", CSC_WIN, "/nologo", "/platform:x86",
        f"/r:{AGS_DIR_WIN}\\AGS.Types.dll",
        f"/r:{AGS_DIR_WIN}\\AGS.Native.dll",
        "/r:System.Drawing.dll",
        "/r:System.Xml.dll",
        "/r:System.Web.Extensions.dll",
        f"/out:{to_win_path(sync_exe)}",
        to_win_path(sync_cs),
    ], env=env)

    # 4. Run AgsProjectSync.exe to sync sprites, views, items, audio, GUIs, scripts & 10 rooms
    proj_dir = os.path.join(ROOT, "ags-project")
    manifest = os.path.join(ROOT, "art", "manifest.json")
    run(["wine", to_win_path(sync_exe), to_win_path(proj_dir), to_win_path(manifest)], env=env)

    # 5. Force all room*.asc mtimes newer than room*.crm so AGSEditor compiles ALL room scripts
    future_t = time.time() + 5.0
    for fn in os.listdir(proj_dir):
        if fn.startswith("room") and fn.endswith(".asc"):
            os.utime(os.path.join(proj_dir, fn), (future_t, future_t))
    compiled_dir = os.path.join(proj_dir, "Compiled")
    if os.path.isdir(compiled_dir):
        shutil.rmtree(compiled_dir)

    # 6. Headless compile via AGSEditor.exe /compile
    agf = os.path.join(proj_dir, "Game.agf")
    res = run(["timeout", "90", "wine", f"{AGS_DIR_WIN}\\AGSEditor.exe", "/compile", to_win_path(agf)],
              env=env, check=False, capture=True)
    ags_lines = [ln for ln in (res.stdout + "\n" + res.stderr).splitlines() if "AGS:" in ln or "Error" in ln or "Warning" in ln]
    for ln in ags_lines:
        print(ln)
    if res.returncode != 0 or not any("compiled successfully" in ln.lower() for ln in ags_lines):
        print("BUILD FAILED!")
        sys.exit(1)

    # 7. Package Windows, Linux (Data + portable AppDir/tarball) & local Web builds
    run(["python3", "tools/package_windows.py"])
    run(["python3", "tools/package_linux.py"])
    run(["python3", "tools/package_web.py"])
    print("\n=== FULL AIRFRYER BUILD SUCCEEDED ===")


if __name__ == "__main__":
    main()
