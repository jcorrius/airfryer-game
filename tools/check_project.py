#!/usr/bin/env python3
"""
Static integrity & GUI font-overflow validator for AIRFRYER (AGS 3.6.3).

Verifies:
1. Zero UTF-8 BOMs across all ags-project/*.ash and *.asc scripts.
2. 100% import/export global variable parity across headers and scripts.
3. 100% Audio clip parity between tools/AgsProjectSync.cs and ags-project/Audio/*.ogg.
4. 100% Room hotspot & clickable object handler parity against art/manifest.json.
5. 100% Hotspot & walk-behind mask parity against art/manifest.json.
6. 100% Walkable coordinate validity for Walk / TransitionToRoom / ChangeRoom / StartChapterTransition.
7. Zero ShakeScreenBackground(delay, ...) calls with delay < 2 (AGS 3.6.3 fatal runtime error).
8. Zero GUI single-line & multi-line text overflows across all 4 languages (AGSFNT0..3.TTF).
"""

import glob
import json
import os
import re
import sys

import numpy as np
from PIL import Image, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJ = os.path.join(ROOT, "ags-project")
LOCALES_DIR = os.path.join(ROOT, "locales")
MANIFEST_PATH = os.path.join(ROOT, "art", "manifest.json")
SYNC_CS_PATH = os.path.join(ROOT, "tools", "AgsProjectSync.cs")
LANGS = ("ca", "es", "en", "fr")


def check_boms(errors):
    scripts = sorted(glob.glob(os.path.join(PROJ, "*.ash")) + glob.glob(os.path.join(PROJ, "*.asc")))
    for p in scripts:
        with open(p, "rb") as f:
            if f.read(3) == b"\xef\xbb\xbf":
                errors.append(f"UTF-8 BOM detected: {os.path.relpath(p, ROOT)}")


def check_imports_exports(errors):
    imports = {}
    exports = {}
    fn_ret = r"(?!void\b|int\s+\w+\(|bool\s+\w+\(|String\s+\w+\(|Character\*\s+\w+\(|DynamicSprite\*\s+\w+\()"
    pat_imp = re.compile(rf"^\s*import\s+{fn_ret}([\w\*]+)\s+(\w+)\s*;", re.M)
    pat_exp = re.compile(r"^\s*export\s+(\w+)\s*;", re.M)

    for p in sorted(glob.glob(os.path.join(PROJ, "*.ash"))):
        text = open(p, encoding="utf-8").read()
        for m in pat_imp.finditer(text):
            imports[m.group(2)] = os.path.basename(p)
    for p in sorted(glob.glob(os.path.join(PROJ, "*.asc"))):
        text = open(p, encoding="utf-8").read()
        for m in pat_exp.finditer(text):
            exports[m.group(1)] = os.path.basename(p)

    for name in sorted(set(imports) - set(exports)):
        errors.append(f"Global variable imported in {imports[name]} but never exported: {name}")
    for name in sorted(set(exports) - set(imports)):
        errors.append(f"Global variable exported in {exports[name]} but never imported: {name}")


def check_audio_parity(errors):
    sync_cs = open(SYNC_CS_PATH, encoding="utf-8").read()
    sync_audio = set(re.findall(r'file\s*=\s*"([^"]+\.ogg)"', sync_cs))
    audio_dir = os.path.join(PROJ, "Audio")
    disk_audio = {f for f in os.listdir(audio_dir) if f.lower().endswith(".ogg")} if os.path.isdir(audio_dir) else set()
    for missing in sorted(sync_audio - disk_audio):
        errors.append(f"Audio clip listed in AgsProjectSync.cs missing on disk: ags-project/Audio/{missing}")
    for extra in sorted(disk_audio - sync_audio):
        errors.append(f"Audio clip on disk missing from AgsProjectSync.cs: ags-project/Audio/{extra}")


def check_rooms_and_masks(manifest, errors):
    walk_masks = {}
    for r in manifest["rooms"]:
        rnum = r["number"]
        asc_path = os.path.join(PROJ, f"room{rnum}.asc")
        if not os.path.isfile(asc_path):
            errors.append(f"Missing room script: ags-project/room{rnum}.asc")
            continue
        asc = open(asc_path, encoding="utf-8").read()

        defined_hs = {h["name"] for h in r["hotspotDefs"]}
        defined_obj = {o["name"] for o in r["objects"]}
        for fn in re.findall(r"\bfunction\s+([ho]\w+?)_(?:AnyClick|UseInv)\s*\(", asc):
            if fn.startswith("h") and fn not in defined_hs:
                errors.append(f"Orphan hotspot handler in room{rnum}.asc: {fn}")
            if fn.startswith("o") and fn not in defined_obj:
                errors.append(f"Orphan object handler in room{rnum}.asc: {fn}")
        for h in r["hotspotDefs"]:
            if f"function {h['name']}_AnyClick" not in asc:
                errors.append(f"Missing hotspot handler in room{rnum}.asc: {h['name']}_AnyClick")
        for o in r["objects"]:
            if o["clickable"] and f"function {o['name']}_AnyClick" not in asc:
                errors.append(f"Missing clickable object handler in room{rnum}.asc: {o['name']}_AnyClick")

        hs_arr = np.array(Image.open(os.path.join(ROOT, r["hotspots"])))
        wb_arr = np.array(Image.open(os.path.join(ROOT, r["walkbehind"])))
        wk_arr = np.array(Image.open(os.path.join(ROOT, r["walk"])))
        walk_masks[rnum] = wk_arr

        if 3 <= rnum <= 8:
            wh, ww = wk_arr.shape
            for h in r["hotspotDefs"]:
                wx, wy = int(h.get("walkX", 0)), int(h.get("walkY", 0))
                if wx > 0 or wy > 0:
                    if not (0 <= wx < ww and 0 <= wy < wh):
                        errors.append(f"Room {rnum} hotspot {h['name']} walkTo out of bounds: ({wx},{wy})")
                    elif int(wk_arr[wy, wx]) == 0:
                        errors.append(f"Room {rnum} hotspot {h['name']} walkTo non-walkable: ({wx},{wy})")

        mask_ids = {int(x) for x in np.unique(hs_arr) if x > 0}
        def_ids = {int(h["id"]) for h in r["hotspotDefs"]}
        if mask_ids != def_ids:
            errors.append(
                f"Room {rnum} hotspot mask mismatch: mask_only={sorted(mask_ids - def_ids)}, "
                f"def_only={sorted(def_ids - mask_ids)}"
            )
        wb_ids = {int(x) for x in np.unique(wb_arr) if x > 0}
        wb_defs = {int(k) for k in (r.get("walkBehindBaselines") or {}).keys()}
        if wb_ids != wb_defs:
            errors.append(
                f"Room {rnum} walk-behind mask mismatch: mask_only={sorted(wb_ids - wb_defs)}, "
                f"def_only={sorted(wb_defs - wb_ids)}"
            )
        if rnum == 3:
            overlap_y, overlap_x = np.where((wk_arr[128:, :] > 0) & (wb_arr[128:, :] > 0))
            if len(overlap_y) > 0:
                errors.append(
                    f"Room 3 kitchen_walk overlaps kitchen_walkbehind at y>=128 "
                    f"(first hit at ({int(overlap_x[0])},{int(overlap_y[0]) + 128}))"
                )
            y128_x = np.where(wk_arr[128, :] > 0)[0]
            if len(y128_x) > 0 and int(y128_x.max()) > 315:
                errors.append(
                    f"Room 3 kitchen_walk at y==128 reaches x={int(y128_x.max())} (>315), "
                    f"risking character clipping against counter edge at x=329"
                )
        if rnum == 5:
            for stf in range(4):
                sp = os.path.join(ROOT, "art", "sprites", f"fx_terrace_stars_{stf}.png")
                if not os.path.isfile(sp):
                    errors.append(f"Missing Terrace star sprite: {sp}")
                    continue
                sa = np.array(Image.open(sp).convert("RGBA"))
                sh, sw = sa.shape[:2]
                if sw > 330 or sh > 36:
                    errors.append(f"Terrace star sprite fx_terrace_stars_{stf}.png exceeds 330x36: {sw}x{sh}")
                    continue
                ys, xs = np.where(sa[:, :, 3] > 0)
                if len(xs) > 0 and int(xs.max()) >= 329:
                    errors.append(f"Terrace star sprite fx_terrace_stars_{stf}.png reaches x={int(xs.max())} (>=329, house wall)")
                hits = [(int(x), int(y)) for x, y in zip(xs, ys) if wb_arr[y, x] == 3]
                if hits:
                    errors.append(
                        f"Terrace star sprite fx_terrace_stars_{stf}.png overlaps walkbehind region 3 "
                        f"at {hits[0]} ({len(hits)} pixel(s))"
                    )
    return walk_masks


def check_walk_coords_and_shakes(walk_masks, errors):
    def check_pt(src, room, x, y, kind):
        arr = walk_masks.get(room)
        if arr is None:
            errors.append(f"Invalid room {room} at {src} [{kind}]")
            return
        h, w = arr.shape
        if not (0 <= x < w and 0 <= y < h):
            errors.append(f"Out-of-bounds walk point at {src}: room={room} ({x},{y}) [{kind}]")
            return
        if int(arr[y, x]) == 0:
            errors.append(f"Non-walkable point at {src}: room={room} ({x},{y}) [{kind}]")

    for p in sorted(glob.glob(os.path.join(PROJ, "*.asc"))):
        base = os.path.basename(p)
        if any(x in base for x in ("Locale", "CreditsData", "PlaytestBot")):
            continue
        m_rm = re.search(r"room(\d+)\.asc$", base)
        cur_room = int(m_rm.group(1)) if m_rm else None
        lines = open(p, encoding="utf-8").read().splitlines()
        for i, ln in enumerate(lines, 1):
            # Invariant #14: ShakeScreenBackground(delay, ...) requires delay >= 2
            for sm in re.finditer(r"\bShakeScreenBackground\(\s*(-?\d+)\s*,", ln):
                if int(sm.group(1)) < 2:
                    errors.append(f"ShakeScreenBackground delay < 2 at {base}:{i}: {ln.strip()}")
            # Room walk coordinates
            for wm in re.finditer(r"\b(player|cAdria|cEliott)\.Walk\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\)", ln):
                if wm.group(5) == "eAnywhere":
                    continue
                room_for_walk = cur_room
                if base == "GlobalScript.asc":
                    room_for_walk = 3
                if room_for_walk and 3 <= room_for_walk <= 8:
                    check_pt(f"{base}:{i}", room_for_walk, int(wm.group(2)), int(wm.group(3)), f"{wm.group(1)}.Walk")
            for tm in re.finditer(r"\bTransitionToRoom\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", ln):
                check_pt(f"{base}:{i}", int(tm.group(1)), int(tm.group(2)), int(tm.group(3)), "TransitionToRoom")
            for cm in re.finditer(r"\b(player|cAdria|cEliott)\.ChangeRoom\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", ln):
                r = int(cm.group(2))
                if 3 <= r <= 8:
                    check_pt(f"{base}:{i}", r, int(cm.group(3)), int(cm.group(4)), f"{cm.group(1)}.ChangeRoom")
            for chm in re.finditer(r"\bStartChapterTransition\(\s*\w+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*\w+\s*,\s*(\d+)\s*,\s*(\d+)", ln):
                r = int(chm.group(1))
                check_pt(f"{base}:{i}", r, int(chm.group(2)), int(chm.group(3)), "Chapter Adria")
                check_pt(f"{base}:{i}", r, int(chm.group(4)), int(chm.group(5)), "Chapter Eliott")


def check_gui_text_fit(errors):
    f0 = ImageFont.truetype(os.path.join(PROJ, "AGSFNT0.TTF"), 9)
    f1 = ImageFont.truetype(os.path.join(PROJ, "AGSFNT1.TTF"), 10)
    f2 = ImageFont.truetype(os.path.join(PROJ, "AGSFNT2.TTF"), 12)
    f3 = ImageFont.truetype(os.path.join(PROJ, "AGSFNT3.TTF"), 8)

    locales = {l: json.load(open(os.path.join(LOCALES_DIR, f"{l}.json"), encoding="utf-8")) for l in LANGS}

    single_checks = [
        ("ui.verb_walk", f3, 70, "verb btn 74px"),
        ("ui.verb_open", f3, 70, "verb btn 74px"),
        ("ui.verb_close", f3, 70, "verb btn 74px"),
        ("ui.verb_pickup", f3, 70, "verb btn 74px"),
        ("ui.verb_look", f3, 70, "verb btn 74px"),
        ("ui.verb_talk", f3, 70, "verb btn 74px"),
        ("ui.verb_use", f3, 70, "verb btn 74px"),
        ("ui.verb_give", f3, 70, "verb btn 74px"),
        ("ui.verb_pull", f3, 70, "verb btn 74px"),
        ("ui.menu_resume", f0, 174, "menu btn 180px"),
        ("ui.menu_continue", f0, 174, "menu btn 180px"),
        ("ui.menu_new_game", f0, 174, "menu btn 180px"),
        ("ui.menu_save", f0, 174, "menu btn 180px"),
        ("ui.menu_load", f0, 174, "menu btn 180px"),
        ("ui.menu_settings", f0, 174, "menu btn 180px"),
        ("ui.menu_help", f0, 174, "menu btn 180px"),
        ("ui.menu_quit", f0, 174, "menu btn 180px"),
        ("ui.menu_back", f0, 114, "cancel/back btn 120px"),
        ("ui.menu_close", f0, 174, "close btn 180px"),
        ("ui.wallapop_send", f0, 106, "walla send 110px"),
        ("ui.lang_title", f2, 396, "lang title 400px"),
        ("ui.main_subtitle", f1, 396, "main subtitle 400px"),
        ("ui.help_title", f2, 324, "info title 328px"),
        ("ui.wallapop_chat_title", f2, 324, "info title 328px"),
    ]
    for path, font, max_w, desc in single_checks:
        sec, k = path.split(".")
        for l in LANGS:
            val = locales[l][sec][k]
            w = font.getlength(val)
            if w > max_w:
                errors.append(f"Text overflow [{l}] {path} ({desc}): {w:.1f}px > {max_w}px ({val!r})")

    def wrapped_height(font, text, max_w, line_spacing=2):
        bbox = font.getbbox("Ag")
        line_h = (bbox[3] - bbox[1]) + line_spacing
        lines = 0
        for para in text.split("\n"):
            if not para.strip():
                lines += 1
                continue
            cur = ""
            for w in para.split(" "):
                cand = (cur + " " + w).strip() if cur else w
                if font.getlength(cand) <= max_w:
                    cur = cand
                else:
                    lines += 1
                    cur = w
            if cur:
                lines += 1
        return lines * line_h

    multi_checks = [
        ("ui.prologue_true_story", f1, 432, 140),
        ("ui.help_body", f0, 324, 148),
        ("ui.wallapop_chat_body", f0, 324, 148),
        ("ui.manual_caption", f0, 284, 34),
        ("ui.wallapop_rate_prompt", f0, 236, 40),
        ("ui.wallapop_review_text", f0, 236, 36),
        ("ui.postcredits_rate", f0, 236, 40),
        ("ui.postcredits_both", f0, 236, 36),
        ("ui.postcredits_hint_a", f0, 236, 36),
        ("ui.postcredits_hint_b", f0, 236, 36),
    ]
    for path, font, max_w, max_h in multi_checks:
        sec, k = path.split(".")
        for l in LANGS:
            val = locales[l][sec][k]
            h = wrapped_height(font, val, max_w)
            if h > max_h:
                errors.append(f"Multiline overflow [{l}] {path}: ~{h}px > {max_h}px")

    for l in LANGS:
        d = locales[l]
        u = d["ui"]
        t_str = f"{u['temp_label']} 78 C"
        if f3.getlength(t_str) > 68:
            errors.append(f"HUD temp overflow [{l}]: {f3.getlength(t_str):.1f}px > 68px ({t_str!r})")
        for s in (
            f"{u['set_text_speed']}: {u['set_speed_click']}",
            f"{u['set_music_vol']}: 100%",
            f"{u['set_sfx_vol']}: 100%",
            f"{u['set_display']}: {u['set_fullscreen']}",
            f"{u['set_crt']}: {u['set_on']}",
            f"{u['set_crt']}: {u['set_off']}",
            f"{u['set_controls']}: {u['set_ctrl_classic']}",
            f"{u['set_controls']}: {u['set_ctrl_smart']}",
            f"{u['menu_language']}: CASTELLANO",
        ):
            if f0.getlength(s) > 260:
                errors.append(f"Settings overflow [{l}]: {f0.getlength(s):.1f}px > 260px ({s!r})")
        if f0.getlength(u["autosave_readonly"]) > 260:
            errors.append(f"Auto-Save readonly overflow [{l}]: {f0.getlength(u['autosave_readonly']):.1f}px > 260px ({u['autosave_readonly']!r})")
        for tk in (
            "talk_topic_hint", "talk_topic_hint_2", "talk_topic_hint_3",
            "talk_topic_family_0", "talk_topic_family_1",
            "talk_topic_family_2", "talk_topic_family_3", "talk_topic_family_3_pre",
            "talk_topic_airfryer", "talk_topic_exit",
        ):
            tv = u[tk]
            if f0.getlength(tv) > 444:
                errors.append(f"Talk menu topic overflow [{l}] ui.{tk}: {f0.getlength(tv):.1f}px > 444px ({tv!r})")
        rooms = [v for k, v in u.items() if k.startswith("room_")]
        for rname in rooms:
            qs = f"{u['menu_slot']} 1: {u['quicksave_label']} - {rname}"
            if f0.getlength(qs) > 260:
                errors.append(f"QuickSave slot overflow [{l}]: {f0.getlength(qs):.1f}px > 260px ({qs!r})")
            au = f"{u['autosave_label']} - {u['act_label']} 4 ({rname})"
            if f0.getlength(au) > 260:
                errors.append(f"Auto-Save slot overflow [{l}]: {f0.getlength(au):.1f}px > 260px ({au!r})")
        longest_item = max(d["items"].values(), key=lambda x: f3.getlength(x))
        longest_hs = max(d["hotspots"].values(), key=lambda x: f3.getlength(x))
        longest_verb = max((u["verb_use"], u["verb_give"]), key=lambda x: f3.getlength(x))
        al = f"{longest_verb} {longest_item} {u['prep_with']} {longest_hs}"
        if f3.getlength(al) > 450:
            errors.append(f"Action line overflow [{l}]: {f3.getlength(al):.1f}px > 450px ({al!r})")


def check_locale_format_parity(errors):
    locales = {l: json.load(open(os.path.join(LOCALES_DIR, f"{l}.json"), encoding="utf-8")) for l in LANGS}
    base = locales[LANGS[0]]
    for sec, entries in base.items():
        if not isinstance(entries, dict):
            continue
        for k, base_val in entries.items():
            if not isinstance(base_val, str):
                continue
            expected = sorted(re.findall(r"%[sd]", base_val))
            for l in LANGS[1:]:
                val = locales[l].get(sec, {}).get(k)
                if not isinstance(val, str):
                    continue
                actual = sorted(re.findall(r"%[sd]", val))
                if actual != expected:
                    errors.append(
                        f"Format specifier mismatch [{l}] {sec}.{k}: expected={expected} actual={actual}"
                    )


def main():
    errors = []
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    check_boms(errors)
    check_imports_exports(errors)
    check_audio_parity(errors)
    walk_masks = check_rooms_and_masks(manifest, errors)
    check_walk_coords_and_shakes(walk_masks, errors)
    check_locale_format_parity(errors)
    check_gui_text_fit(errors)

    if errors:
        print(f"[check_project FAIL] {len(errors)} issue(s) found:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        sys.exit(1)
    print(f"[check_project OK] BOMs, globals, audio, masks, handlers, walk coords, format parity, ShakeScreen & 4-lang GUI fit valid.")


if __name__ == "__main__":
    main()
