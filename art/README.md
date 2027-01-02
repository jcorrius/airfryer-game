# Art Replacement Guide (`art/`)

Every visual asset in **AIRFRYER** is stored as a standalone PNG in `art/` and linked cleanly into AGS (`ags-project/acsprset.spr`) with relative `..\art\...` `SourceFile` paths.

`tools/generate_art.py` is **non-destructive by default** — it preserves all existing PNGs in `art/` and only generates missing files unless you pass `--force` or one of the scoped flags (`--characters-only`, `--reprocess-backgrounds`, `--chapters-only`, `--masks-only`, `--ui-only`, `--patches-only`, `--doors-only`, `--props-only`).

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
| Room 1 (Language Select & Main Menu) | `bg_language.png`, `bg_main_menu.png` |
| Room 2 (Prologue) | `bg_intro.png` |
| Room 3 (Kitchen) | `kitchen_sunset.png`, `kitchen_night.png`, `kitchen_afternoon.png`, `kitchen_overdrive.png`, `kitchen_soot_morning.png` |
| Room 4 (Hallway) | `hallway_normal.png`, `hallway_red_night.png` |
| Room 5 (Terrace) | `terrace_night.png` *(23:40 starry Palma night via `make_terrace_night()`)*, `terrace_morning.png` *(bright daytime / Epilogue frame)* |
| Room 6 (Eliott's Bedroom) | `bedroom_day.png` |
| Room 7 (Living Room) | `living_room_day.png` |
| Room 8 (Bathroom) | `bathroom_day.png` |
| Room 9 (Credits) | `bg_credits.png` |
| Room 10 (Chapter Card) | `bg_chapter_0.png`..`bg_chapter_4.png` *(full `480x270` ornate intertitle frames)* |

> **Ending Video Close-ups:** Bespoke 16:9 illustrations for the Final A and Final B shock-ending videos live in `art/raw/ending_a_closeup.png` and `art/raw/ending_b_closeup.png` — see [`../video/README.md`](../video/README.md).

### 2. Replace Character Sprites & Portraits
Keep **RGBA 32-bit PNG** with transparent background and run `python3 tools/build.py` (or use **Re-import from source** inside Windows AGS Editor).

- **Canon Appearance:** **Adrià** is **bald** with short beard stubble, twin silver hoop earrings in his left ear, black rock-band tee with crimson motif, green right-wrist band, and olive-khaki shorts (right eyebrow singed from Act 1 onward); **Eliott** has tousled medium-length golden-honey blond hair with swept bangs and ear-length locks, big dark eyes, navy-blue graphic tee, khaki shorts, and red sneakers.
- **Character Sheets (`art/sprites/`):**
  - `vAdriaWalk_{down,left,right,up}_{0..3}.png` (~28×56 px)
  - `vAdriaTalk_{down,left,right,up}_{0..2}.png`
  - `vAdriaSingedWalk_{down,left,right,up}_{0..3}.png`
  - `vAdriaSingedTalk_{down,left,right,up}_{0..2}.png`
  - `vEliottWalk_{down,left,right,up}_{0..3}.png` (~20×40 px)
  - `vEliottTalk_{down,left,right,up}_{0..2}.png`
  - `vEliottBandagedWalk_{down,left,right,up}_{0..3}.png`
  - `vEliottMicWalk_{down,left,right,up}_{0..3}.png`, `vEliottMicIdle_{down,left,right,up}_{0..3}.png`, `vEliottBandagedIdle_{down,left,right,up}_{0..3}.png`
  - `vAdriaIdle_{down,left,right,up}_{0..3}.png`, `vAdriaSingedIdle_{down,left,right,up}_{0..3}.png`, `vAdriaSweatIdle_{down,left,right,up}_{0..3}.png`, `vEliottIdle_{down,left,right,up}_{0..3}.png`
  - `vEliottCyborgTalk_{down,left,right,up}_{0..2}.png` *(Final B: chest basket + glowing red eyes)*
  - `adria_action_{0..2}_{0..3}.png` (`vAdriaAction`: pickup, steam recoil, Act 3.3 pot smash), `adria_drill_{0..3}.png` (`vAdriaDrill`: Act 2 Living Room wall drilling), `eliott_action_0_{0..3}.png` (`vEliottAction`: crouch pickup)
  - `eliott_trapped.png`, `eliott_cyborg.png`
- **Character Switch Portraits (`art/ui/`, 28×28 px):**
  - `portrait_adria_on.png`, `portrait_adria_off.png`
  - `portrait_eliott_on.png`, `portrait_eliott_off.png`
- **Brushed-Steel Dialogue Topic Menu (`art/ui/`):**
  - `talk_menu_bg.png` (480×82 px), `talk_btn_idle.png` (460×17 px), `talk_btn_hover.png` (460×17 px)

### 3. Replace Props, FX, Items & UI
- **Airfryer & Props (`art/sprites/`):** `airfryer_{off,red_eye,cooking,open_trap,overdrive,destroyed,wink}_*.png`, `fx_menu_airfryer_{0..3}.png`, `fx_kitchen_curtain_{0..3}.png`, `fx_shelf_mugs_{0..3}.png`, `fx_kitchen_sink_{cloth,towel,pot}_{0..5}.png` (`vKitchenSinkAction`), `fx_bath_sink_{cloth,towel,pot}_{0..5}.png` (`vBathSinkAction`), `prop_living_screwdriver.png`, `prop_cable_unplugged.png`, `prop_cable_plugged.png`, `prop_wall_outlet{,_1..4}.png`, `prop_scorch_marks.png`, `prop_cockroach_{0,1}.png`, `prop_red_hot_latch.png`, `fx_steam_cloud.png`, `fx_electric_sparks_{0..3}.png`, `fx_heat_vignette.png`, `fx_terrace_stars_{0..3}.png`, `fx_terrace_birds_{0..3}.png`, `fx_trash_led.png`, `prop_manual.png`, `prop_mic_plush.png` *(TV3 Mic puppet plushie)*, `prop_slipper.png`, `prop_sobrassada.png`, `prop_croquettes.png`, `prop_flying_manual.png`, `flying_manual_{0..7}.png`, `convection_vortex_{0..5}.png`, `vortex_page_{0..5}.png`, `faucet_water_{0..3}.png`, `hallway_clock*_{0,1}.png`, `tv_{static,plats,pixies,vegeta,hal}_{0..3}.png`, `fx_tv_glow_{blue,red}.png`, `patch_living_frame_straight.png`, `title_melt_{00..11}.png` (320×90 px).
- **Act 1 Freezer, Doors & Pickup Patches (`art/sprites/`):**
  - Openable freezer: `door_kitchen_freezer_open_{0..4}.png`, `prop_freezer_broth.png`, `prop_freezer_peas.png`, `prop_freezer_croquettes.png`.
  - Two-sided door overlays: `door_{bath_hall,bedroom_hall}_open.png`, `door_hall_eliott_open_{0,1}.png`, `door_hall_{bath,kitchen}_closed_{0,1}.png`, `door_kitchen_hall_closed_{0..4}.png`, `door_kitchen_terrace_open_{0..4}.png`, `door_terrace_sliding_closed_{0,1}.png`.
  - Clean pickup patches: `patch_bath_no_towel.png`, `patch_bedroom_no_toys.png`, `patch_living_no_tool.png`, `patch_kitchen_no_cloth_{0..4}.png`, `patch_kitchen_no_pot_{0..4}.png`, `patch_kitchen_no_pot_wall_{0..4}.png`.
- **Inventory Icons (`art/items/`, 40×24 px, 18 total, extracted from `art/raw/items_sheet_{1,2,3}.png`):** `item_manual.png`, `item_croquettes.png`, `item_kitchen_cloth.png`, `item_wet_cloth.png` *(+ `item_wet_towel.png` alternate when soaked from the bath towel)*, `item_toy_goku.png`, `item_toy_batman.png`, `item_toy_red_car.png`, `item_golden_sculpture.png`, `item_mic_plush.png`, `item_screwdriver.png`, `item_slipper.png`, `item_bathroom_towel.png`, `item_smartphone.png`, `item_metal_pot.png`, `item_pot_with_water.png`, `item_sobrassada_toast.png`, `item_rubber_chicken.png`, `item_wrapped_airfryer.png` *(+ `item_wrapped_airfryer_towel.png` alternate when wrapped in the bath towel)*. In-room props (`oFreezerOpen`, `oFreezerBroth`, `oFreezerPeas`, `vAirfryer` base) are extracted from `art/raw/props_sheet_1.png`, with 1:1 room matches (`oFreezerCroquettes`, `oManual`, `oMicPlush`, `oSlipper`, `oSobrassadaPlate`) pulled from `items_sheet_{1,2}.png`.
- **Cursors (`art/ui/`, 15×15 px):** `cursor_cross.png`, `cursor_cross_hi.png`, `cursor_pointer.png`.
- **Brushed-Steel UI Panels & Buttons (`art/ui/`):** `verb_bar_bg.png`, `btn_verb_{idle,hover,active}.png`, `btn_inv_{up,down}{,_hi}.png`, `btn_menu{,_hi}.png`, `hud_temp_bg.png`, `pause_menu_bg.png` (`220×194`), `saveload_bg.png` (`356×236`), `settings_bg.png` (`300×228`), `info_overlay_bg.png` (`360×222`), `manual_popup_bg.png` (`320×234`), `wallapop_bg.png` (`260×186`), `walla_btn_{send,close}_{idle,hover}.png`, `menu_btn_{idle,hover}.png`, `slot_btn_{idle,hover}.png`, `thumb_empty.png` (`40×22`), `fx_scanlines.png` (`480×270`).

### 4. Room Masks (`art/masks/`, 480×270 8-bit indexed PNG)
Every room has 4 mask files (`<room>_{walk,walkbehind,hotspots,regions}.png`). Active `walkbehind` masks with baselines provide depth occlusion in the Kitchen (peninsula counter), Terrace (table/chairs & trash bin), Living Room (coffee table), and Bathroom (pedestal sink). `--verify` checks that every hotspot `walkX`/`walkY` sits on a walkable pixel. Pixel palette index = area/hotspot ID:
- **Kitchen (`kitchen_hotspots.png`):** `1` hallway door, `2` terrace sliding door, `3` wood table, `4` airfryer, `5` sink counter, `6` freezer, `7` faucet, `8` stove, `9` oven, `10` shelves, `11` kitchen cloth.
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
python3 tools/generate_art.py --chapters-only          # Regenerate Room 10 chapter card backgrounds
python3 tools/generate_art.py --masks-only             # Regenerate all room walk/walkbehind/hotspot/region masks
python3 tools/generate_art.py --ui-only                # Regenerate brushed-steel UI panels, buttons & cursors
python3 tools/generate_art.py --patches-only           # Regenerate clean pickup patch overlays
python3 tools/generate_art.py --doors-only             # Regenerate two-sided door overlay sprites
python3 tools/generate_art.py --props-only             # Regenerate props, freezer items & FX sprites
python3 tools/generate_art.py --force                  # Overwrite ALL generated art PNGs
python3 tools/generate_art.py --verify                 # Validate manifest, PNG dimensions/modes & hotspot walk points
```
