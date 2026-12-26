# Art Replacement Guide (`art/`)

Every visual asset in **AIRFRYER** is stored as a standalone PNG in `art/` and linked cleanly into AGS (`ags-project/acsprset.spr`) with relative `..\art\...` `SourceFile` paths.

`tools/generate_art.py` is **non-destructive by default** — it preserves all existing PNGs in `art/` and only generates missing files unless you pass `--force`, `--characters-only`, or `--reprocess-backgrounds`.

## Quick Replacement Workflows

### 1. Replace a Room Background
- **Option A (raw 16:9 illustration → auto-pixelize + all lighting variants):**
  Replace `art/raw/bg_<room>.png` (e.g. `bg_kitchen.png`), then run:
  ```bash
  python3 tools/generate_art.py --reprocess-backgrounds
  python3 tools/build.py
  ```
- **Option B (direct hand-pixeled `480x188` art inside a `480x270` PNG):**
  Replace the specific file in `art/backgrounds/` directly (top `480x188` = playfield; bottom `82px` = dark SCUMM panel area), then run `python3 tools/build.py`.

| Room | File(s) in `art/backgrounds/` |
| :--- | :--- |
| Room 1 (Language Select) | `bg_language.png` |
| Room 2 (Prologue) | `bg_intro.png` |
| Room 3 (Kitchen) | `kitchen_sunset.png`, `kitchen_night.png`, `kitchen_afternoon.png`, `kitchen_overdrive.png`, `kitchen_soot_morning.png` |
| Room 4 (Hallway) | `hallway_normal.png`, `hallway_red_night.png` |
| Room 5 (Terrace) | `terrace_night.png`, `terrace_morning.png` |
| Room 6 (Eliott's Bedroom) | `bedroom_day.png` |
| Room 7 (Living Room) | `living_room_day.png` |
| Room 8 (Bathroom) | `bathroom_day.png` |
| Room 9 (Credits) | `bg_credits.png` |

### 2. Replace Character Sprites & Portraits
Keep **RGBA 32-bit PNG** with transparent background and run `python3 tools/build.py` (or use **Re-import from source** inside Windows AGS Editor).

- **Canon Appearance:** **Adrià** is **bald** (with his right eyebrow singed from Act 1 onward); **Eliott** is **blond**.
- **Character Sheets (`art/sprites/`):**
  - `vAdriaWalk_{down,left,right,up}_{0..3}.png` (~28×56 px)
  - `vAdriaTalk_{down,left,right,up}_{0..2}.png`
  - `vAdriaSingedWalk_{down,left,right,up}_{0..3}.png`
  - `vAdriaSingedTalk_{down,left,right,up}_{0..2}.png`
  - `vEliottWalk_{down,left,right,up}_{0..3}.png` (~20×40 px)
  - `vEliottTalk_{down,left,right,up}_{0..2}.png`
  - `vEliottBandagedWalk_{down,left,right,up}_{0..3}.png`
  - `vEliottCyborgTalk_{down,left,right,up}_{0..2}.png` *(Final B: chest basket + glowing red eyes)*
  - `eliott_trapped.png`, `eliott_cyborg.png`
- **Character Switch Portraits (`art/ui/`, 28×28 px):**
  - `portrait_adria_on.png`, `portrait_adria_off.png`
  - `portrait_eliott_on.png`, `portrait_eliott_off.png`

### 3. Replace Props, FX, Items & UI
- **Airfryer & Props (`art/sprites/`):** `airfryer_{off,red_eye,cooking,open_trap,overdrive,destroyed}_*.png`, `prop_cable_unplugged.png`, `prop_scorch_marks.png`, `prop_cockroach_{0,1}.png`, `prop_red_hot_latch.png`, `fx_steam_cloud.png`, `fx_trash_led.png`, `prop_manual.png`, `prop_mic_plush.png`, `prop_sobrassada.png`, `prop_croquettes.png`, `prop_flying_manual.png`, `title_melt_{00..11}.png` (320×90 px).
- **Inventory Icons (`art/items/`, 32×24 px):** `item_manual.png`, `item_croquettes.png`, `item_kitchen_cloth.png`, `item_wet_cloth.png`, `item_toy_goku.png`, `item_toy_batman.png`, `item_toy_red_car.png`, `item_golden_sculpture.png`, `item_mic_plush.png`, `item_screwdriver.png`, `item_slipper.png`, `item_bathroom_towel.png`, `item_smartphone.png`, `item_metal_pot.png`, `item_pot_with_water.png`, `item_sobrassada_toast.png`.
- **Cursors (`art/ui/`, 15×15 px):** `cursor_cross.png`, `cursor_cross_hi.png`.

### 4. Room Masks (`art/masks/`, 480×270 8-bit indexed PNG)
Every room has 4 mask files (`<room>_{walk,walkbehind,hotspots,regions}.png`). Pixel palette index = area/hotspot ID:
- **Kitchen (`kitchen_hotspots.png`):** `1` hallway door, `2` terrace sliding door, `3` wood table, `4` airfryer, `5` sink counter, `6` freezer, `7` faucet, `8` stove, `9` oven, `10` shelves.
- **Hallway (`hallway_hotspots.png`):** `1` 2001, `2` Christine, `3` Gremlins, `4` The Thing, `5` digital clock, `6` kitchen door, `7` Eliott door, `8` living door, `9` bathroom door, `10`/`11` comics shelves.
- **Terrace (`terrace_hotspots.png`):** `1` trash bin, `2` outdoor table, `3` clothesline, `4` Palma skyline, `5` sliding door, `6` potted plants.
- **Eliott Bedroom (`bedroom_hotspots.png`):** `1` toy box, `2` bed, `3` Mic plush spot, `4` DBZ poster, `5` window, `6` hallway door, `7` desk.
- **Living Room (`living_hotspots.png`):** `1` CRT TV, `2` VHS player, `3` VHS tapes, `4` toolbox, `5` bookshelves, `6` crooked frame, `7` hallway door, `8` sofa.
- **Bathroom (`bathroom_hotspots.png`):** `1` mirror, `2` medicine cabinet, `3` sink faucet, `4` towel bar, `5` cleaning bucket, `6` hallway door, `7` slipper spot, `8` washing machine.

## CLI Flags (`tools/generate_art.py`)
```bash
python3 tools/generate_art.py                          # Non-destructive: only fill missing PNGs + rebuild manifest
python3 tools/generate_art.py --characters-only        # Regenerate Adrià & Eliott sprites/portraits only
python3 tools/generate_art.py --reprocess-backgrounds  # Re-pixelize art/raw/bg_*.png + lighting variants
python3 tools/generate_art.py --force                  # Overwrite ALL generated art PNGs
python3 tools/generate_art.py --verify                 # Validate manifest & PNG dimensions/modes
```
