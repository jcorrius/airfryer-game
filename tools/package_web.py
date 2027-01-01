#!/usr/bin/env python3
"""Packages a purely local AGS 3.6.3 Web / Emscripten build into dist/web/ and dist/AIRFRYER-Web.zip."""

import argparse
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGS_WEB_DIR = os.environ.get(
    "AGS_WEB_DIR",
    "/home/jesus/.wine_ags/drive_c/Program Files (x86)/Adventure Game Studio 3.6.3/Web",
)
DATA_DIR = os.path.join(ROOT, "ags-project", "Compiled", "Data")
VIDEO_DIR = os.path.join(ROOT, "video")
DIST_DIR = os.path.join(ROOT, "dist")
WEB_DIR = os.path.join(DIST_DIR, "web")
WEB_ZIP_PATH = os.path.join(DIST_DIR, "AIRFRYER-Web.zip")

HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#10080a">
<title>AIRFRYER: The Point &amp; Click Adventure (__VERSION__)</title>
<style>
  :root {
    --bg: #0c0608;
    --panel: #1a1f28;
    --border: #3a4252;
    --accent: #52f2a8;
    --crimson: #e53935;
    --text: #dee6f6;
    --muted: #8b95a8;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%;
    background: radial-gradient(circle at 50% 25%, #2a0d12 0%, var(--bg) 68%);
    color: var(--text);
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    overflow: hidden;
  }
  .topbar {
    position: fixed; top: 0; left: 0; right: 0; height: 34px;
    background: linear-gradient(180deg, #252b36 0%, #151922 100%);
    border-bottom: 1px solid var(--border);
    display: flex; align-items: center; justify-content: space-between;
    padding: 0 12px; z-index: 20; font-size: 12px;
  }
  .brand { display: flex; align-items: center; gap: 8px; font-weight: 700; letter-spacing: 0.08em; }
  .brand .led { width: 8px; height: 8px; border-radius: 50%; background: var(--crimson); box-shadow: 0 0 8px var(--crimson); }
  .ver { color: var(--accent); font-weight: 600; font-size: 11px; }
  .topbar-actions { display: flex; align-items: center; gap: 8px; }
  .btn {
    appearance: none; background: #222936; color: var(--text);
    border: 1px solid var(--border); border-radius: 3px;
    padding: 4px 10px; font: inherit; font-size: 11px; cursor: pointer;
  }
  .btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
  .btn:disabled { opacity: 0.45; cursor: default; }
  .stage {
    position: fixed; top: 34px; left: 0; right: 0; bottom: 24px;
    display: flex; align-items: center; justify-content: center;
    background: #000;
  }
  canvas.emscripten {
    display: block; width: 100%; height: 100%;
    max-width: 100%; max-height: 100%; object-fit: contain;
    border: 0; background: #000; outline: none;
    image-rendering: -moz-crisp-edges;
    image-rendering: pixelated;
    image-rendering: crisp-edges;
  }
  .footer {
    position: fixed; left: 0; right: 0; bottom: 0; height: 24px;
    background: #12161d; border-top: 1px solid #262d38;
    color: var(--muted); font-size: 10px;
    display: flex; align-items: center; justify-content: center; gap: 14px;
    z-index: 20; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 0 10px;
  }
  .footer b { color: var(--accent); font-weight: 600; }
  #overlayStatus {
    position: fixed; inset: 34px 0 24px 0;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
    background: rgba(12, 6, 8, 0.92); color: var(--text); z-index: 15; text-align: center;
  }
  #overlayStatus.hidden { display: none; }
  .spinner {
    width: 36px; height: 36px; border-radius: 50%;
    border: 3px solid #35181c; border-top-color: var(--crimson);
    animation: spin 0.9s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  #status { font-size: 13px; color: var(--accent); }
  #textmsgs { font-size: 12px; color: var(--muted); }
  .modal {
    display: none; position: fixed; inset: 0;
    background: rgba(0, 0, 0, 0.65); z-index: 50;
    align-items: center; justify-content: center;
  }
  .modal.open { display: flex; }
  .modal-card {
    background: var(--panel); border: 1px solid var(--border);
    box-shadow: 0 16px 48px rgba(0,0,0,0.65); border-radius: 4px;
    width: min(360px, 90vw); padding: 16px 18px;
  }
  .modal-head {
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--border); padding-bottom: 8px; margin-bottom: 12px;
    font-size: 13px; font-weight: 700; color: var(--accent);
  }
  .modal-close { cursor: pointer; font-size: 18px; color: var(--muted); line-height: 1; }
  .modal-close:hover { color: var(--text); }
  .modal-body { display: flex; flex-direction: column; gap: 10px; font-size: 12px; }
  .modal-body .btn { padding: 8px 12px; font-size: 12px; }
</style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="led"></span>
      <span>AIRFRYER</span>
      <span class="ver">__VERSION__</span>
    </div>
    <div class="topbar-actions">
      <span id="padBadge" class="ver" style="color:#8b95a8;">LOCAL WEB</span>
      <button class="btn" id="btnToggleFS" type="button" disabled>Fullscreen</button>
      <button class="btn" id="gearBtn" type="button">Options</button>
    </div>
  </header>

  <main class="stage">
    <canvas class="emscripten" id="canvas" oncontextmenu="event.preventDefault()" tabindex="-1"></canvas>
  </main>

  <div id="overlayStatus">
    <div class="spinner" id="bcup"></div>
    <div id="status">Downloading...</div>
    <div id="textmsgs"></div>
  </div>

  <div class="modal" id="cfgModal">
    <div class="modal-card">
      <div class="modal-head">
        <span>AIRFRYER Web Options</span>
        <span id="cfgClose" class="modal-close">&times;</span>
      </div>
      <div class="modal-body">
        <button class="btn" id="btnClearPF" type="button">Clear persistent saves &amp; settings</button>
        <p style="margin:4px 0 0;color:#8b95a8;font-size:11px;line-height:1.45;">
          Saves persist locally in browser IndexedDB.<br>
          Gamepad: Left stick/D-pad moves cursor, <b>A</b>=Click, <b>B</b>=Look/Cancel, <b>X</b>=Highlights, <b>Y</b>=Switch, <b>Start</b>=Pause.
        </p>
      </div>
    </div>
  </div>

  <footer class="footer">
    <span><b>Mouse</b> Left=Act &middot; Right=Look/Cancel</span>
    <span><b>Keyboard</b> Arrows/WASD+Shift &middot; Enter/E=Click &middot; Backspace/Q=Look &middot; 1-9 Verbs &middot; Space/H Highlights &middot; TAB Switch &middot; ESC Menu</span>
  </footer>

  <script src="my_game_files.js"></script>
  <script>
    var saved_games_path = "/home/web_user/saved_games",
        file_being_loaded = "",
        file_read_count = 0,
        file_total_count = 1,
        game_file = "",
        t_rs_id = 0;

    var btnClearPF = document.getElementById("btnClearPF"),
        btnToggleFS = document.getElementById("btnToggleFS"),
        cfgModal = document.getElementById("cfgModal"),
        gearBtn = document.getElementById("gearBtn"),
        cfgClose = document.getElementById("cfgClose"),
        overlayStatus = document.getElementById("overlayStatus"),
        statusElement = document.getElementById("status"),
        bcupElement = document.getElementById("bcup"),
        padBadge = document.getElementById("padBadge");

    function fscrExitHandler() {
      if (Module._ext_get_windowed && Module._ext_get_windowed() === 0) {
        Module._ext_toggle_fullscreen();
        Module.canvas.dispatchEvent(new Event("resize"));
      }
    }
    function fscrChangeHandler() { if (!document.fullscreenElement) fscrExitHandler(); }
    function initializeFullscreenControlHandling() {
      if ("webkitFullscreenEnabled" in document && !Module._ext_fullscreen_supported()) {
        if (document.webkitFullscreenEnabled) {
          btnToggleFS.onclick = function() {
            if (!game_file) return;
            if (document.fullscreenElement) document.exitFullscreen && document.exitFullscreen();
            else { document.getElementById("canvas").requestFullscreen(); closeCfg(); Module.canvas.dispatchEvent(new Event("resize")); }
          };
        } else {
          btnToggleFS.hidden = true;
        }
      } else {
        document.addEventListener("fullscreenchange", fscrChangeHandler);
        btnToggleFS.onclick = function() {
          if (!game_file) return;
          Module._ext_toggle_fullscreen();
          closeCfg();
          Module.canvas.dispatchEvent(new Event("resize"));
        };
      }
    }
    function closeCfg() { cfgModal.classList.remove("open"); }
    function force_rmdir(e) {
      FS.readdir(e).forEach(function(n) {
        if (n !== "." && n !== "..") {
          var l = e + "/" + n;
          if (FS.analyzePath(l).object.isFolder) { force_rmdir(l); FS.rmdir(l); }
          else FS.unlink(l);
        }
      });
    }
    function delete_saved_games() {
      var e = FS.readdir(saved_games_path), err = false;
      for (var i = 0; i < e.length; i++) {
        var l = e[i];
        if (l !== "." && l !== "..") {
          var t = saved_games_path + "/" + l;
          if (FS.analyzePath(t).object.isFolder) {
            try { force_rmdir(t); } catch (ex) { console.log(ex); err = true; }
            try { FS.rmdir(t); } catch (ex) { console.log(ex); err = true; }
          }
        }
      }
      return err;
    }
    gearBtn.onclick = function() { cfgModal.classList.add("open"); };
    cfgClose.onclick = closeCfg;
    cfgModal.onclick = function(e) { if (e.target === cfgModal) closeCfg(); };
    btnClearPF.onclick = function() {
      if (window.confirm("Delete all locally saved games and settings?")) {
        if (delete_saved_games()) alert("Some errors occurred removing files. Reload and retry.");
        else { Module.FS_syncfs(false, function(){}); alert("Saved files cleared."); }
      }
    };
    document.getElementById("canvas").addEventListener("mouseenter", function() { window.focus(); });
    document.getElementById("canvas").addEventListener("click", function() { window.focus(); });
    window.onload = function() { window.focus(); };

    function writeMsgOnCanvas(msg) { document.getElementById("textmsgs").textContent = msg; }
    function hideAll() {
      btnToggleFS.disabled = false;
      closeCfg();
      overlayStatus.classList.add("hidden");
      writeMsgOnCanvas("");
    }
    function mountSavedGamesDir(cb) {
      Module.FS_mkdir(saved_games_path);
      Module.FS_mount(IDBFS, {}, saved_games_path);
      Module.FS_syncfs(true, cb);
    }
    function doPostRun() {
      initializeFullscreenControlHandling();
      mountSavedGamesDir(function() {
        if (typeof gamefiles === "undefined" || !gamefiles.length) return;
        file_total_count = gamefiles.length;
        for (var i = 0; i < file_total_count; i++) {
          if (gamefiles[i] !== "winsetup.exe" && (gamefiles[i].endsWith(".exe") || gamefiles[i].endsWith(".ags"))) {
            game_file = gamefiles[i];
            break;
          }
        }
        (function loadNext(name) {
          file_being_loaded = name;
          writeMsgOnCanvas("loading " + name + "...");
          var xhr = new XMLHttpRequest();
          xhr.open("GET", name, true);
          xhr.responseType = "arraybuffer";
          xhr.onprogress = function(ev) {
            if (ev.lengthComputable) writeMsgOnCanvas("loading " + file_being_loaded + " " + Math.round(ev.loaded / ev.total * 100) + "%");
          };
          xhr.onload = function() {
            if (xhr.status < 200 || xhr.status >= 300 || !xhr.response) {
              overlayStatus.classList.remove("hidden");
              statusElement.textContent = "Failed to load " + name + " (HTTP " + xhr.status + ")";
              bcupElement.style.display = "none";
              return;
            }
            Module.FS_createDataFile("/", gamefiles[file_read_count], new Uint8Array(xhr.response), true, true, true);
            file_read_count += 1;
            if (file_read_count === file_total_count) {
              hideAll();
              Module.callMain(["/" + game_file, "--windowed"]);
            } else {
              loadNext(gamefiles[file_read_count]);
            }
          };
          xhr.onerror = function() {
            overlayStatus.classList.remove("hidden");
            statusElement.textContent = "Network error loading " + name;
            bcupElement.style.display = "none";
          };
          xhr.send(null);
        })(gamefiles[0]);
      });
    }

    // HTML5 Gamepad API -> keyboard cursor bridge (pairs with VerbUI.asc keyboard cursor)
    (function setupGamepadBridge() {
      var prev = {};
      var map = [
        { name: "ArrowLeft",  key: "ArrowLeft",  code: "ArrowLeft",  keyCode: 37 },
        { name: "ArrowRight", key: "ArrowRight", code: "ArrowRight", keyCode: 39 },
        { name: "ArrowUp",    key: "ArrowUp",    code: "ArrowUp",    keyCode: 38 },
        { name: "ArrowDown",  key: "ArrowDown",  code: "ArrowDown",  keyCode: 40 },
        { name: "Enter",      key: "Enter",      code: "Enter",      keyCode: 13 },
        { name: "Backspace",  key: "Backspace",  code: "Backspace",  keyCode: 8  },
        { name: "h",          key: "h",          code: "KeyH",       keyCode: 72 },
        { name: "Tab",        key: "Tab",        code: "Tab",        keyCode: 9  },
        { name: "Escape",     key: "Escape",     code: "Escape",     keyCode: 27 },
        { name: "Shift",      key: "Shift",      code: "ShiftLeft",  keyCode: 16 }
      ];
      function emitKey(def, down) {
        var ev = new KeyboardEvent(down ? "keydown" : "keyup", {
          key: def.key, code: def.code, keyCode: def.keyCode, which: def.keyCode,
          bubbles: true, cancelable: true
        });
        document.getElementById("canvas").dispatchEvent(ev);
      }
      function releaseAll() {
        for (var j = 0; j < map.length; j++) {
          var def = map[j];
          if (prev[def.name]) {
            prev[def.name] = false;
            emitKey(def, false);
          }
        }
      }
      function btn(gp, i) { return !!(gp.buttons && gp.buttons[i] && gp.buttons[i].pressed); }
      function poll() {
        var pads = navigator.getGamepads ? navigator.getGamepads() : [];
        var gp = null;
        for (var i = 0; i < pads.length; i++) { if (pads[i]) { gp = pads[i]; break; } }
        if (gp) {
          padBadge.textContent = "GAMEPAD READY";
          padBadge.style.color = "#52f2a8";
          var ax = gp.axes && gp.axes.length > 0 ? gp.axes[0] : 0;
          var ay = gp.axes && gp.axes.length > 1 ? gp.axes[1] : 0;
          var state = {
            ArrowLeft:  btn(gp, 14) || ax < -0.35,
            ArrowRight: btn(gp, 15) || ax > 0.35,
            ArrowUp:    btn(gp, 12) || ay < -0.35,
            ArrowDown:  btn(gp, 13) || ay > 0.35,
            Enter:      btn(gp, 0),
            Backspace:  btn(gp, 1),
            h:          btn(gp, 2),
            Tab:        btn(gp, 3),
            Escape:     btn(gp, 9),
            Shift:      btn(gp, 4) || btn(gp, 5)
          };
          for (var j = 0; j < map.length; j++) {
            var def = map[j];
            var cur = !!state[def.name];
            if (cur !== !!prev[def.name]) {
              prev[def.name] = cur;
              emitKey(def, cur);
            }
          }
        } else {
          releaseAll();
          padBadge.textContent = "LOCAL WEB";
          padBadge.style.color = "#8b95a8";
        }
        requestAnimationFrame(poll);
      }
      requestAnimationFrame(poll);
    })();

    var Module = {
      arguments: [],
      preRun: [],
      postRun: [doPostRun],
      print: function() { console.log(Array.prototype.slice.call(arguments).join(" ")); },
      printErr: function() { console.error(Array.prototype.slice.call(arguments).join(" ")); },
      canvas: (function() {
        var c = document.getElementById("canvas");
        window.addEventListener("resize", function() {
          if (!game_file) return;
          clearTimeout(t_rs_id);
          t_rs_id = setTimeout(function() {
            var w = Module._ext_gfxmode_get_width(), h = Module._ext_gfxmode_get_height();
            if (c.width !== w || c.height !== h) {
              c.width = w; c.height = h;
              c.dispatchEvent(new Event("resize"));
            }
          }, 200);
        }, true);
        c.addEventListener("webglcontextlost", function(e) {
          alert("WebGL context lost. Reload the page.");
          e.preventDefault();
        }, false);
        return c;
      })(),
      setStatus: function(text) {
        if (!Module.setStatus.last) Module.setStatus.last = { time: Date.now(), text: "" };
        if (text === Module.setStatus.last.text) return;
        var m = text.match(/([^(]+)\((\d+(\.\d+)?)\/(\d+)\)/);
        var now = Date.now();
        writeMsgOnCanvas(text);
        if (m && now - Module.setStatus.last.time < 30) return;
        Module.setStatus.last.time = now;
        Module.setStatus.last.text = text;
        statusElement.textContent = m ? m[1] : text;
      },
      totalDependencies: 0,
      monitorRunDependencies: function(left) {
        bcupElement.style.display = left ? "block" : "none";
        this.totalDependencies = Math.max(this.totalDependencies, left);
        Module.setStatus(left ? "Preparing... (" + (this.totalDependencies - left) + "/" + this.totalDependencies + ")" : "All downloads complete.");
      }
    };
    window.onerror = function() {
      overlayStatus.classList.remove("hidden");
      statusElement.textContent = "Runtime error — check browser console";
      bcupElement.style.display = "none";
    };
  </script>
  <script src="ags.js" async></script>
</body>
</html>
"""


def read_version():
    ver_path = os.path.join(ROOT, "VERSION")
    if os.path.exists(ver_path):
        with open(ver_path, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if raw:
            return raw if raw.lower().startswith("v") else f"v{raw}"
    return "v0.1.0"


def write_web_acsetup(src_cfg, dst_cfg):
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
        elif section == "graphics" and s.startswith("windowed="):
            ln = "windowed=1"
        out.append(ln)
    with open(dst_cfg, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def verify_web():
    errors = []
    required = ["index.html", "my_game_files.js", "ags.js", "ags.wasm", "AIRFRYER.ags", "acsetup.cfg"]
    ogvs = sorted(f for f in os.listdir(VIDEO_DIR) if f.lower().endswith(".ogv")) if os.path.isdir(VIDEO_DIR) else []
    required.extend(ogvs)
    for fn in required:
        p = os.path.join(WEB_DIR, fn)
        if not os.path.isfile(p) or os.path.getsize(p) == 0:
            errors.append(f"Missing or empty web file: dist/web/{fn}")
    mf = os.path.join(WEB_DIR, "my_game_files.js")
    if os.path.isfile(mf):
        mtxt = open(mf, encoding="utf-8").read()
        for fn in ["AIRFRYER.ags", "acsetup.cfg"] + ogvs:
            if f'"{fn}"' not in mtxt:
                errors.append(f"my_game_files.js missing entry: {fn}")
    idx = os.path.join(WEB_DIR, "index.html")
    if os.path.isfile(idx):
        itxt = open(idx, encoding="utf-8").read()
        for ref in ("my_game_files.js", "ags.js", "IDBFS", "object-fit: contain"):
            if ref not in itxt:
                errors.append(f"index.html missing required reference: {ref}")
        if "window.dispatchEvent(ev)" in itxt and 'document.getElementById("canvas").dispatchEvent(ev)' in itxt:
            errors.append("index.html double-dispatches gamepad KeyboardEvent on both window and canvas")
    if not os.path.isfile(WEB_ZIP_PATH):
        errors.append("Missing dist/AIRFRYER-Web.zip")
    if errors:
        print("[package_web FAIL]", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)
    print(f"[package_web verify OK] dist/web/ ({len(required)} files) & dist/AIRFRYER-Web.zip valid.")


def build_web():
    assert os.path.isdir(AGS_WEB_DIR), f"Missing AGS Web runtime directory: {AGS_WEB_DIR}"
    assert os.path.isfile(os.path.join(DATA_DIR, "AIRFRYER.ags")), "Missing Compiled/Data/AIRFRYER.ags"
    if os.path.isdir(WEB_DIR):
        shutil.rmtree(WEB_DIR)
    os.makedirs(WEB_DIR, exist_ok=True)

    for fn in ("ags.js", "ags.wasm"):
        shutil.copy2(os.path.join(AGS_WEB_DIR, fn), os.path.join(WEB_DIR, fn))
    shutil.copy2(os.path.join(DATA_DIR, "AIRFRYER.ags"), os.path.join(WEB_DIR, "AIRFRYER.ags"))
    write_web_acsetup(os.path.join(DATA_DIR, "acsetup.cfg"), os.path.join(WEB_DIR, "acsetup.cfg"))

    gamefiles = ["AIRFRYER.ags", "acsetup.cfg"]
    if os.path.isdir(VIDEO_DIR):
        for fn in sorted(f for f in os.listdir(VIDEO_DIR) if f.lower().endswith(".ogv")):
            shutil.copy2(os.path.join(VIDEO_DIR, fn), os.path.join(WEB_DIR, fn))
            gamefiles.append(fn)

    with open(os.path.join(WEB_DIR, "my_game_files.js"), "w", encoding="utf-8", newline="\n") as f:
        items = ", ".join(f'"{g}"' for g in gamefiles)
        f.write(f"var gamefiles = [{items}];\n")

    html = HTML_TEMPLATE.replace("__VERSION__", read_version())
    with open(os.path.join(WEB_DIR, "index.html"), "w", encoding="utf-8", newline="\n") as f:
        f.write(html)

    with zipfile.ZipFile(WEB_ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fn in sorted(os.listdir(WEB_DIR)):
            full = os.path.join(WEB_DIR, fn)
            if os.path.isfile(full):
                zf.write(full, arcname=os.path.join("web", fn))

    print(f"[package_web OK] {WEB_DIR} ({len(gamefiles)} game files + runtime)")
    print(f"[package_web OK] {WEB_ZIP_PATH} ({os.path.getsize(WEB_ZIP_PATH) / (1024 * 1024):.2f} MB)")


def main():
    parser = argparse.ArgumentParser(description="Package local AIRFRYER Web/Emscripten build.")
    parser.add_argument("--verify", action="store_true", help="Verify dist/web/ and dist/AIRFRYER-Web.zip.")
    args = parser.parse_args()
    if args.verify:
        verify_web()
    else:
        build_web()


if __name__ == "__main__":
    main()
