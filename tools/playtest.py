#!/usr/bin/env python3
"""
Automated end-to-end playtest runner for AIRFRYER using the isolated PlaytestBot bridge.
Launches native Linux /usr/bin/ags with --user-data-dir <tmp>, dummy audio, and captures
480x270 screenshots across all rooms, puzzles, menus, credits, and both endings.
"""

import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGS_DATA = os.path.join(ROOT, "ags-project", "Compiled", "Data", "AIRFRYER.ags")
RUN_ROOT = "/tmp/airfryer_playtest"

# Exact script for Full End-to-End Playthrough -> Ending A (Catalan) + saves Epilogue slot 2
SCRIPT_FULL_ENDING_A = [
    "# Room 1: Language Select",
    "WAIT 6",
    "SNAP 01_lang_menu",
    "ASSERT_ROOM 1",
    "GUI 3 1",  # CATALÀ -> Screen 2: localized Main Menu (Room 1 frame 1)
    "WAIT 3",
    "ASSERT_ROOM 1",
    "SNAP 01b_main_menu",
    "GUI 8 4",  # HELP -> Help & Shortcuts overlay
    "WAIT 2",
    "SNAP 01c_help",
    "GUI 10 2",  # Close HELP
    "WAIT 2",
    "GUI 8 1",  # NEW GAME -> enters Room 2 Prologue (room2 saves 02_prologue_title.png mid-drip)
    "WAIT 4",
    "# Now in Room 3 Kitchen Act 1",
    "LOG_STATE act1_start",
    "ASSERT_ROOM 3",
    "ASSERT_ACT 1",
    "SNAP 03_act1_kitchen",
    "SPEECH_SNAP 03b_speech_legibility",
    "# Verify Hotspot Highlighter (Space/H) toggles on/off cleanly and Verb Hotkey 6 (TALK TO) works on Airfryer",
    "HIGHLIGHT",
    "WAIT 2",
    "SNAP 03g_hotspot_highlights",
    "HIGHLIGHT",
    "WAIT 1",
    "VERB_KEY 6",  # TALK TO
    "CLICK 180 46",  # oAirfryer
    "WAIT 2",
    "VERB_KEY 1",  # GO TO
    "# Verify Pure SCUMM default GO TO on non-door hotspot walks without opening freezer",
    "CLICK 266 20",
    "WAIT 4",
    "ASSERT_ROOM 3",
    "# Regression check: right-click smart LOOK AT must inspect open door & cloth instead of executing active GO TO / PICK UP verb",
    "RCLICK 430 68",  # hHallwayDoor (open) under GO TO -> must stay in Room 3
    "WAIT 3",
    "ASSERT_ROOM 3",
    "GUI 0 4",  # PICK UP
    "RCLICK 434 170",  # hKitchenCloth under PICK UP -> must inspect without taking it
    "WAIT 2",
    "GUI 0 1",  # restore GO TO
    "# Verify warm father-son LOOK AT & TALK TO banter + puzzle hint in Act 1",
    "GUI 0 5",  # LOOK AT
    "CLICK 128 140",  # Eliott (central defender proud-dad line!)
    "WAIT 2",
    "# Regression check: absurd verb (OPEN) on Eliott must give fallback, NOT open gTalkMenu",
    "GUI 0 2",  # OPEN
    "CLICK 128 140",  # Eliott -> fallback (subsequent GUI 0 clicks still work!)
    "WAIT 2",
    "GUI 0 6",  # TALK TO
    "CLICK 128 140",  # Eliott -> opens gTalkMenu!
    "WAIT 2",
    "GUI 12 0",  # 1. What should we do now? (hints yellow manual on table)
    "WAIT 2",
    "GUI 12 3",  # 4. Never mind (closes gTalkMenu)
    "WAIT 2",
    "# Puzzle 1.1: Pick up manual (oManual at 130,62 bottom-left) & test real screen-coord inventory clicks",
    "GUI 0 4",  # PICK UP
    "CLICK 144 52",
    "WAIT 4",
    "GUI 0 2",  # OPEN
    "INV 1",    # iManual -> illustrated Yellowed Manual close-up popup
    "WAIT 2",
    "SNAP 03e_manual_popup",
    "GUI 9 1",  # Close gManualPopup
    "WAIT 2",
    "GUI 0 2",  # OPEN
    "INV 13",   # iSmartphone -> Wallapop seller chat overlay
    "WAIT 2",
    "SNAP 03f_wallapop_chat",
    "GUI 10 2",  # Close gInfoOverlay
    "WAIT 2",
    "GUI 0 5",  # LOOK AT
    "INV_AT 272 225",  # examine iSmartphone (slot 1) via screen coords!
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV_AT 316 225",  # select iManual (slot 2) via screen coords!
    "CLICK 128 140",  # Eliott
    "WAIT 4",
    "LOG_STATE after_p11",
    "# Topic-based TALK TO father-son dialogue menu (GUI 12: gTalkMenu)",
    "GUI 0 6",  # TALK TO
    "CLICK 128 140",  # Eliott -> opens gTalkMenu!
    "WAIT 2",
    "SNAP 03h_talk_menu",
    "# Regression check: clicking open Hallway doorway while gTalkMenu is open must be blocked",
    "CLICK 430 68",
    "WAIT 2",
    "ASSERT_ROOM 3",
    "GUI 12 0",  # 1. What should we do now? (Level 1 nudge)
    "WAIT 2",
    "GUI 12 0",  # 1. Clearer clue (Level 2)
    "WAIT 2",
    "GUI 12 0",  # 1. Direct answer (Level 3)
    "WAIT 2",
    "GUI 12 1",  # 2. Family banter (football / central defender!)
    "WAIT 2",
    "GUI 12 2",  # 3. Airfryer theory (Act 1)
    "WAIT 2",
    "GUI 12 3",  # 4. Never mind (closes gTalkMenu)
    "WAIT 2",
    "# Puzzle 1.2: Open freezer (246..290, 2..38), inspect broth/peas, take croquettes, close, PLUG IN cord & cook!",
    "GUI 0 2",  # OPEN
    "CLICK 266 20",  # hFreezer -> swings open!
    "WAIT 4",
    "SNAP 03c_freezer_open",
    "GUI 0 5",  # LOOK AT
    "CLICK 258 10",  # oFreezerBroth
    "WAIT 2",
    "CLICK 277 10",  # oFreezerPeas
    "WAIT 2",
    "GUI 0 4",  # PICK UP
    "CLICK 266 25",  # oFreezerCroquettes -> iCroquettes
    "WAIT 3",
    "GUI 0 3",  # CLOSE
    "CLICK 266 20",  # hFreezer -> closes!
    "WAIT 3",
    "GUI 0 7",  # USE
    "CLICK 204 72",  # oCable (unplugged) -> plugs into wall outlet!
    "WAIT 4",
    "SNAP 03d_cable_plugged",
    "GUI 0 7",  # USE
    "INV 2",    # iCroquettes
    "CLICK 180 46",  # oAirfryer
    "WAIT 6",
    "LOG_STATE after_p12",
    "SNAP 04_act1_eyebrow_burned",
    "# Puzzle 1.3: Pull plugged Euro plug seated in wall outlet (237,47) & leave via Hallway door",
    "GUI 0 9",  # PULL
    "CLICK 237 47",
    "WAIT 4",
    "CLICK 430 68",  # hHallwayDoor -> Act 1 Hallway night beat (Room 4) -> Chapter 2 -> Living Room (Room 7)!
    "WAIT 10",
    "LOG_STATE act2_start",
    "ASSERT_ACT 2",
    "ASSERT_ROOM 7",
    "SNAP 05_act2_eliott_start",
    "# Walk-behind & obstacle-routing check: click hBookshelves (200,80) with GO TO -> walks Eliott to (230,140) behind the coffee table",
    "CLICK 200 80",
    "WAIT 10",
    "SNAP 05b_living_walkbehind",
    "# Act 2 starts in Room 7 (Living Room): verify Auto-Save slot 7 populated, then pick up screwdriver from hToolbox",
    "ASSERT_SLOT_SET 7",
    "GUI 0 4",  # PICK UP
    "CLICK 258 126",  # hToolbox -> iScrewdriver
    "WAIT 3",
    "SNAP 05c_living_no_tool",
    "# Toggle Living Room CRT TV ON (ch 0 static -> ch 1 Plats Bruts), play Pixies VHS (ch 2), & straighten frame with iScrewdriver (10)",
    "GUI 0 7",  # USE
    "CLICK 396 76",  # hTvCrt -> ch 0 static
    "WAIT 2",
    "GUI 0 7",  # USE
    "CLICK 396 76",  # hTvCrt -> ch 1 Plats Bruts
    "WAIT 2",
    "GUI 0 7",  # USE
    "CLICK 406 118",  # hVhsPlayer -> ch 2 Pixies Live Concert!
    "WAIT 4",
    "GUI 0 7",  # USE
    "INV 10",   # iScrewdriver
    "CLICK 406 118",  # hVhsPlayer -> Pixies tape joke combo!
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 10",   # iScrewdriver
    "CLICK 298 48",  # hCrookedFrame -> straightened!
    "WAIT 4",
    "SNAP 05d_living_tv_frame",
    "# Regression check: toggle Smart Click ON in Settings (GUI 7 8), single-click hTvCrt (default GO TO cycles channel), then toggle back to Classic",
    "ESC",
    "WAIT 2",
    "GUI 4 5",  # Settings
    "WAIT 2",
    "GUI 7 8",  # btnSetControls -> SMART CLICK
    "WAIT 2",
    "ESC",      # back to Pause
    "WAIT 2",
    "ESC",      # resume gameplay
    "WAIT 2",
    "CLICK 396 76",  # Smart Click on hTvCrt (cycles TV channel!)
    "WAIT 2",
    "INV 10",       # Smart Click arms iScrewdriver
    "WAIT 1",
    "INV 10",       # Second click unarms cleanly instead of looping forever
    "WAIT 1",
    "ESC",
    "WAIT 2",
    "GUI 4 5",  # Settings
    "WAIT 2",
    "GUI 7 8",  # btnSetControls -> back to CLASSIC
    "WAIT 2",
    "ESC",
    "WAIT 2",
    "ESC",
    "WAIT 2",
    "# Regression check: keyboard cursor / gamepad clicks (playfield + modal GUI via GUI.ProcessClick)",
    "KCLICK 396 76",
    "WAIT 2",
    "KRCLICK 396 76",
    "WAIT 2",
    "ESC",
    "WAIT 2",
    "KCLICK 240 82",  # btnResume in gPauseMenu (130+20+90, 38+34+10)
    "WAIT 2",
    "GUI 0 7",        # USE
    "INV 10",         # arm iScrewdriver
    "WAIT 1",
    "KRCLICK 120 220",  # Regression check: KRCLICK over bottom verb bar cancels armed item
    "WAIT 1",
    "# Exit Living Room to Hallway via left archway",
    "GUI 0 1",  # GO TO
    "CLICK 116 80",
    "WAIT 4",
    "ASSERT_ROOM 4",
    "SNAP 06_hallway",
    "# Verify TALK TO Hallway 2001 poster (HAL-9000 imitation from GDD §7)",
    "VERB_KEY 6",  # TALK TO
    "CLICK 126 75",  # hPoster2001
    "WAIT 2",
    "VERB_KEY 1",  # GO TO
    "# Eliott's Bedroom (door_eliott 268..328, 52..148) — verify closed-door refusal then OPEN!",
    "CLICK 298 100",
    "WAIT 4",
    "ASSERT_ROOM 4",
    "GUI 0 2",  # OPEN
    "CLICK 298 100",
    "WAIT 4",
    "SNAP 06b_hallway_bedroom_open",
    "CLICK 298 100",
    "WAIT 4",
    "ASSERT_ROOM 6",
    "SNAP 07_bedroom",
    "GUI 0 4",  # PICK UP
    "CLICK 252 108",  # hToyBox -> Goku, Batman, red car
    "WAIT 3",
    "VERB_KEY 6",  # TALK TO
    "CLICK 114 112",  # oMicPlush on bed (exercises PlayPlushSqueak)
    "WAIT 2",
    "GUI 0 4",  # PICK UP
    "CLICK 114 112",  # oMicPlush
    "WAIT 3",
    "SNAP 07b_bedroom_no_toys",
    "GUI 0 7",  # USE
    "INV 9",    # iMicPlush
    "CLICK 160 110",  # hBed -> PutMicBackOnBed()
    "WAIT 3",
    "SNAP 07c_bedroom_mic_dropped",
    "GUI 0 4",  # PICK UP
    "CLICK 114 112",  # pick Mic back up again
    "WAIT 3",
    "GUI 0 7",  # USE
    "INV 9",    # iMicPlush
    "CLICK 220 44",  # hDbzPoster -> Super Saiyan orange yarn joke!
    "WAIT 2",
    "GUI 0 1",  # GO TO
    "DBLCLICK 46 90",  # double-click open door back to Hallway (instant exit!)
    "WAIT 4",
    "ASSERT_ROOM 4",
    "# Bathroom (door_bathroom 14..82, 36..166) — OPEN first, then enter!",
    "GUI 0 2",  # OPEN
    "CLICK 48 100",
    "WAIT 4",
    "CLICK 48 100",
    "WAIT 4",
    "ASSERT_ROOM 8",
    "SNAP 08_bathroom",
    "GUI 0 4",  # PICK UP
    "CLICK 228 102",  # hTowelBar -> iBathroomTowel
    "WAIT 3",
    "CLICK 130 152",  # hSlipperSpot -> iSlipper
    "WAIT 3",
    "GUI 0 2",  # OPEN
    "CLICK 106 50",  # hMedicineCabinet -> mysterious Rubber Chicken with a Pulley (item 17)!
    "WAIT 3",
    "GUI 0 5",  # LOOK AT
    "INV 17",   # iRubberChicken
    "WAIT 2",
    "CLICK 50 50",  # hMirror -> walk onto bath mat facing left
    "WAIT 4",
    "SNAP 08b_bathroom_items_taken",
    "# Verify LOOK AT on open hallway door stays in Bathroom, then GO TO exits cleanly",
    "CLICK 436 90",
    "WAIT 2",
    "ASSERT_ROOM 8",
    "GUI 0 1",  # GO TO
    "CLICK 436 90",  # back to Hallway
    "WAIT 4",
    "# Verify bespoke rubber chicken + slipper hallway poster combos",
    "GUI 0 7",  # USE
    "INV 17",   # iRubberChicken
    "CLICK 126 75",  # hPoster2001
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 11",   # iSlipper
    "CLICK 126 75",  # hPoster2001
    "WAIT 2",
    "# Return to Kitchen (door_kitchen 160..222, 56..148)",
    "CLICK 190 100",
    "WAIT 4",
    "ASSERT_ROOM 3",
    "# Verify Eliott refuses to pick up the heavy metal pot (prevents Act 3 lock)",
    "GUI 0 4",  # PICK UP
    "CLICK 380 86",  # hStove -> too heavy for Eliott, pot stays on stove for Adria
    "WAIT 3",
    "# Puzzle 2.1: Use toy (iToyGoku=5) on Airfryer -> Act II Night Chapter Card -> Hallway (Room 4)",
    "GUI 0 7",  # USE
    "INV 5",
    "CLICK 180 46",
    "WAIT 10",
    "LOG_STATE after_p21",
    "ASSERT_ROOM 4",
    "SNAP 09b_act2_night_hallway",
    "# Enter Kitchen from Hallway for cockroach hunt",
    "CLICK 190 100",
    "WAIT 6",
    "ASSERT_ROOM 3",
    "SNAP 10_act2_night_cockroach",
    "# Regression check: bare USE on Airfryer in Act 2 Night must NOT bypass Puzzle 2.2 while iGoldenSculpture is held",
    "GUI 0 7",  # USE
    "CLICK 180 46",
    "WAIT 2",
    "# Puzzle 2.2: Use golden sculpture (8) on Airfryer -> cockroach hunted",
    "GUI 0 7",  # USE
    "INV 8",
    "CLICK 180 46",
    "WAIT 6",
    "LOG_STATE after_p22",
    "# Save mid-Act 2 Kitchen checkpoint (slot 3) for Scenario C alternate bath-towel / French / QuickSave checks",
    "SAVE 3",
    "WAIT 2",
    "# Verify Eliott refuses to carry the heavy/hot Airfryer (no silent switch to Adria or jump to Terrace)",
    "GUI 0 7",  # USE
    "INV 12",   # iBathroomTowel (Eliott holds it)
    "CLICK 180 46",  # oAirfryer
    "WAIT 3",
    "ASSERT_ROOM 3",
    "# Puzzle 2.3: Switch to Adria (TAB — currently in Hallway), enter Kitchen, pick up kitchen cloth, use on Airfryer -> Terrace",
    "TAB",
    "WAIT 4",
    "CLICK 190 100",  # hKitchenDoor in Hallway
    "WAIT 6",
    "ASSERT_ROOM 3",
    "GUI 0 4",  # PICK UP
    "CLICK 434 170",  # hKitchenCloth -> iKitchenCloth (3)
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 3",
    "CLICK 180 46",  # Airfryer -> carried to Terrace
    "WAIT 5",
    "ASSERT_ROOM 5",
    "SNAP 11_terrace_night",
    "RINV 18",  # Examine iWrappedAirfryer ("Airfryer dressed in a kitchen cloth")
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 18",   # iWrappedAirfryer
    "CLICK 290 110",  # hOutdoorTable -> place Airfryer & restore iKitchenCloth (3)
    "WAIT 4",
    "CLICK 430 92",  # hSlidingDoor -> back to Kitchen (terrace door stays open!)
    "WAIT 4",
    "ASSERT_ROOM 3",
    "SNAP 11b_kitchen_terrace_open",
    "# Verify trying to exit Kitchen to Hallway before closing terrace door hints to close it first",
    "CLICK 430 68",  # hHallwayDoor
    "WAIT 3",
    "ASSERT_ROOM 3",
    "GUI 0 3",  # CLOSE
    "CLICK 56 85",  # hTerraceDoor -> visually close & lock door -> Act III 03:14 Chapter Card -> Red-Lit Hallway (Room 4)!",
    "WAIT 10",
    "LOG_STATE act3_start",
    "ASSERT_AUDIO 100 100 48 22 38",
    "ASSERT_ACT 3",
    "ASSERT_ROOM 4",
    "SNAP 12a_act3_red_hallway",
    "# Walk down Red-Lit Hallway into sauna Kitchen (Room 3)",
    "CLICK 190 100",
    "WAIT 8",
    "ASSERT_ROOM 3",
    "SNAP 12_act3_sauna",
    "# Regression check: newly reachable Airfryer combos (iRubberChicken & iMicPlush) + pre-lockdown Act 3 Topic 3",
    "GUI 0 7",  # USE
    "INV 17",   # iRubberChicken (Eliott holds it; if not on Adria, falls back cleanly)
    "CLICK 180 46",  # oAirfryer
    "WAIT 2",
    "GUI 0 6",  # TALK TO
    "CLICK 128 162",  # Eliott in Act 3 pre-photo Kitchen -> opens gTalkMenu
    "WAIT 2",
    "GUI 12 2",  # 3. Airfryer theory (pre-lockdown — no welded-latch spoiler!)
    "WAIT 2",
    "GUI 12 3",  # 4. Never mind (closes gTalkMenu)
    "WAIT 2",
    "# Puzzle 3.1: Use smartphone (13) on Airfryer -> photo + Eliott trapped",
    "GUI 0 7",  # USE
    "INV 13",
    "CLICK 180 46",
    "WAIT 6",
    "LOG_STATE after_p31_trap",
    "ASSERT_AUDIO 100 100 48 0 38",
    "SNAP 13_act3_eliott_trapped",
    "# Verify red-hot slammed Kitchen hallway door cannot be opened!",
    "GUI 0 2",  # OPEN
    "CLICK 430 68",
    "WAIT 3",
    "ASSERT_ROOM 3",
    "# Puzzle 3.2: Hand off bath towel (12) from Eliott -> wet at faucet (450,108) -> verify Pause preserves towel name -> rescue Eliott",
    "GUI 0 4",  # PICK UP
    "CLICK 154 134",  # trapped Eliott hands over iBathroomTowel (12)
    "WAIT 4",
    "GUI 0 7",  # USE
    "INV 12",
    "CLICK 450 108",  # hFaucet -> iWetCloth (4, bath-towel variant)
    "WAIT 3",
    "ESC",  # open Pause Menu (calls RefreshLocalizedUI)
    "WAIT 2",
    "ESC",  # close Pause Menu
    "WAIT 2",
    "ASSERT_ITEM_NAME 4 Tovallola",
    "GUI 0 7",  # USE
    "INV 4",
    "CLICK 154 134",  # Eliott trapped near table
    "WAIT 6",
    "LOG_STATE after_p32_rescue",
    "WAIT 42",
    "ASSERT_AUDIO 100 100 48 0 38",
    "# Puzzle 3.3: Pick up metal pot (14) from stove -> fill at faucet -> shock -> smash!",
    "GUI 0 4",  # PICK UP
    "CLICK 380 86",  # hStove -> iMetalPot (14)
    "WAIT 8",
    "SNAP 13b_kitchen_items_taken",
    "GUI 0 2",  # OPEN
    "CLICK 450 108",  # hFaucet -> turn on running water visual & sound
    "WAIT 4",
    "SNAP 13c_act3_faucet_water",
    "GUI 0 7",  # USE
    "INV 14",
    "CLICK 450 108",  # hFaucet -> iPotWithWater (15)
    "WAIT 3",
    "GUI 0 3",  # CLOSE
    "CLICK 450 108",  # hFaucet -> turn off running water
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 15",
    "CLICK 180 46",  # Airfryer -> CRAC-XSSS!
    "WAIT 6",
    "# Regression check: attempting to refill iMetalPot after waterShockDone must NOT soft-lock the final smash",
    "GUI 0 7",  # USE
    "INV 14",
    "CLICK 450 108",  # hFaucet -> refused (panel already cracked!)
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 14",
    "CLICK 180 46",  # Airfryer -> CLANG! CLANG! CLANG! -> Epilogue Card -> Terrace!
    "WAIT 12",
    "LOG_STATE epilogue_start",
    "ASSERT_ACT 4",
    "ASSERT_ROOM 5",
    "SNAP 14_epilogue_morning",
    "# Verify Terrace LOOK AT lines + Epilogue short horror movie Easter egg",
    "GUI 0 5",  # LOOK AT
    "CLICK 60 50",  # hClothesline
    "WAIT 2",
    "CLICK 140 90",  # hPottedPlants
    "WAIT 2",
    "GUI 0 6",  # TALK TO
    "CLICK 316 140",  # Eliott -> opens gTalkMenu!
    "WAIT 2",
    "GUI 12 0",  # 1. What should we do now? (short horror movie Easter egg!)
    "WAIT 2",
    "GUI 12 3",  # 4. Never mind (closes gTalkMenu)
    "WAIT 2",
    "# Save slot 2 for Ending B check!",
    "SAVE 2",
    "WAIT 2",
    "# Regression check: TAB clears armed item/verb in the same room (GIVE iSmartphone -> TAB -> click table -> TAB back)",
    "GUI 0 8",  # GIVE
    "INV 13",   # iSmartphone (arms without triggering direct self-use)
    "TAB",      # switch to Eliott (must clear pending item & verb)
    "CLICK 290 110",  # hOutdoorTable (pure GO TO walk, no Wallapop/fallback)
    "WAIT 2",
    "TAB",      # switch back to Adria
    "WAIT 2",
    "ASSERT_ROOM 5",
    "# Check Pause Menu layout & version label",
    "ESC",
    "WAIT 3",
    "SNAP 15_pause_menu",
    "GUI 4 5",  # btnSettings -> open brushed-steel Settings menu
    "WAIT 3",
    "SNAP 15b_settings_menu",
    "ESC",  # back to Pause Menu
    "WAIT 2",
    "GUI 4 4",  # btnLoadMenu -> verify Auto-Save row in Load dialog
    "WAIT 2",
    "GUI 5 4",  # Regression check: clicking empty slot 4 in Load mode must keep thumbnails intact
    "WAIT 1",
    "SNAP 15c_load_autosave",
    "ESC",  # close Load menu (returns straight to gameplay)
    "WAIT 2",
    "# Final A: Open Wallapop overlay via Smartphone (13), send 1-star, inspect Trash Bin",
    "GUI 0 7",  # USE
    "INV 13",
    "WAIT 4",
    "SNAP 16_wallapop_final_a",
    "GUI 6 8",  # btnWallaSend
    "WAIT 4",
    "ASSERT_ENDING 1",
    "GUI 0 5",  # LOOK AT
    "CLICK 42 150",  # hTrashBin -> red LED + PING! -> Credits
    "WAIT 8",
    "ASSERT_ROOM 9",
    "LOG_STATE credits_room",
    "WAIT 180",
    "SNAP 17_credits_scroll",
    "WAIT 20",
    "SKIP_CREDITS",
    "WAIT 4",
    "KCLICK 239 166",  # Regression check: keyboard/gamepad click works inside Room 9 gWallapop (star 3)
    "WAIT 2",
    "SNAP 18_postcredits_gag",
    "LOG_STATE final_a_complete",
    "QUIT",
]

# Quick check for English UI + Final B (Cyborg Eliott)
SCRIPT_ENGLISH_ENDING_B = [
    "WAIT 4",
    "GUI 3 3",  # ENGLISH -> Main Menu
    "WAIT 2",
    "GUI 8 1",  # NEW GAME -> Prologue -> Kitchen
    "WAIT 6",
    "SNAP 19_english_kitchen",
    "ASSERT_ROOM 3",
    "# Load Epilogue save from Ending A run? No, isolated dir copies agssave.002!",
    "LOAD 2",
    "WAIT 5",
    "ASSERT_ROOM 5",
    "ASSERT_ACT 4",
    "# Verify LOOK AT on oSobrassadaPlate (288,90) does not trigger Final B, then PICK UP and GIVE to Eliott",
    "GUI 0 5",  # LOOK AT
    "CLICK 288 90",
    "WAIT 2",
    "ASSERT_ROOM 5",
    "GUI 0 4",  # PICK UP
    "CLICK 288 90",
    "WAIT 4",
    "GUI 0 8",  # GIVE
    "INV 16",
    "CLICK 316 140",
    "WAIT 6",
    "SNAP 20_final_b_cyborg",
    "WAIT 6",
    "ASSERT_ENDING 2",
    "SKIP_CREDITS",
    "WAIT 2",
    "LOG_STATE final_b_complete",
    "QUIT",
]

# Alternate paths + 4-language UI check (ES Main Menu, FR Kitchen, bath-towel Airfryer wrap, QuickSave/QuickLoad & Auto-Save Slot 7)
SCRIPT_ALT_PATHS_I18N = [
    "WAIT 4",
    "GUI 3 2",  # CASTELLANO -> Main Menu
    "WAIT 2",
    "SNAP 21_spanish_main_menu",
    "ESC",  # back to Language Select
    "WAIT 2",
    "GUI 3 4",  # FRANÇAIS -> Main Menu
    "WAIT 2",
    "GUI 8 1",  # NEW GAME -> Prologue -> Kitchen
    "WAIT 6",
    "ASSERT_ROOM 3",
    "SNAP 22_french_kitchen",
    "ASSERT_ITEM_NAME 13 Smartphone",
    "# Exercise CancelPendingInvExamine() after GO TO single-click on iSmartphone",
    "VERB_KEY 1",
    "INV 13",
    "CLICK 210 152",
    "WAIT 2",
    "ASSERT_ROOM 3",
    "# Load mid-Act 2 Kitchen save (slot 3) — Eliott holds iBathroomTowel (12), Adria is at (416, 98)",
    "LOAD 3",
    "WAIT 5",
    "ASSERT_ROOM 3",
    "ASSERT_ACT 2",
    "# Eliott gives iBathroomTowel (12) to Adria in Kitchen, TAB switches to Adria, wraps Airfryer -> Terrace",
    "GUI 0 8",  # GIVE
    "INV 12",
    "CLICK 416 74",  # Adria standing near Kitchen doorway
    "WAIT 4",
    "TAB",
    "WAIT 2",
    "GUI 0 7",  # USE
    "INV 12",
    "CLICK 180 46",  # oAirfryer -> iWrappedAirfryer (bath-towel variant!) -> Terrace
    "WAIT 5",
    "ASSERT_ROOM 5",
    "ASSERT_ITEM_NAME 18 serviette",
    "# Pause Menu & QuickSave/QuickLoad must preserve French bath-towel wrapped Airfryer name",
    "ESC",
    "WAIT 2",
    "ESC",
    "WAIT 2",
    "ASSERT_ITEM_NAME 18 serviette",
    "SNAP 23_towel_wrapped_terrace",
    "HIGHLIGHT",
    "QUICKSAVE",
    "WAIT 2",
    "ASSERT_SLOT_SET 1",
    "QUICKLOAD",
    "WAIT 5",
    "ASSERT_ROOM 5",
    "ASSERT_ITEM_NAME 18 serviette",
    "# Place wrapped Airfryer on Terrace table & verify Auto-Save Slot 7 loads Act 4 Epilogue",
    "GUI 0 7",  # USE
    "INV 18",
    "CLICK 290 110",  # hOutdoorTable
    "WAIT 4",
    "LOAD 7",
    "WAIT 5",
    "ASSERT_ROOM 5",
    "ASSERT_ACT 4",
    "LOG_STATE alt_paths_complete",
    "QUIT",
]


SCRIPT_AUDIO_MUTE_RESTART = [
    "# Verify restarting with 0% music & 0% SFX keeps all audio strictly muted, and Settings scales proportionally",
    "WAIT 4",
    "ASSERT_ROOM 1",
    "GUI 3 1",  # CATALÀ -> Main Menu
    "WAIT 2",
    "GUI 8 1",  # NEW GAME -> Prologue -> Act 1 Kitchen
    "WAIT 4",
    "ASSERT_ROOM 3",
    "WAIT 4",
    "ASSERT_AUDIO 0 0 0 0 0",
    "ESC",  # Pause Menu
    "WAIT 2",
    "GUI 4 5",  # Settings
    "WAIT 2",
    "GUI 7 2",  # Music: 0 -> 100
    "WAIT 2",
    "ASSERT_AUDIO 100 0 48 0 0",
    "GUI 7 2",  # Music: 100 -> 75
    "WAIT 2",
    "ASSERT_AUDIO 75 0 36 0 0",
    "GUI 7 3",  # SFX: 0 -> 100
    "WAIT 2",
    "ASSERT_AUDIO 75 100 36 20 0",
    "GUI 7 3",  # SFX: 100 -> 75
    "WAIT 2",
    "ASSERT_AUDIO 75 75 36 15 0",
    "GUI 7 2",  # Music: 75 -> 50
    "GUI 7 2",  # Music: 50 -> 25
    "GUI 7 2",  # Music: 25 -> 0
    "GUI 7 3",  # SFX: 75 -> 50
    "GUI 7 3",  # SFX: 50 -> 25
    "GUI 7 3",  # SFX: 25 -> 0
    "WAIT 2",
    "ASSERT_AUDIO 0 0 0 0 0",
    "QUIT",
]


def run_scenario(name, lines, seed_saves=None, initial_settings=None):
    run_dir = os.path.join(RUN_ROOT, name)
    if os.path.exists(run_dir):
        shutil.rmtree(run_dir)
    os.makedirs(run_dir, exist_ok=True)
    if seed_saves:
        for src, dst_name in seed_saves.items():
            if os.path.exists(src):
                shutil.copy2(src, os.path.join(run_dir, dst_name))
    if initial_settings is not None:
        with open(os.path.join(run_dir, "settings.json"), "w", encoding="utf-8") as f:
            f.write(initial_settings + "\n")

    script_path = os.path.join(run_dir, "playtest_script.txt")
    with open(script_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\n=== Running playtest scenario: {name} ===")
    cmd = [
        "timeout", "320",
        "/usr/bin/ags",
        "--windowed",
        "--background",
        "--gfxdriver", "software",
        "--audiodriver", "dummy",
        "--user-data-dir", run_dir,
        AGS_DATA,
    ]
    proc = subprocess.run(cmd, cwd=run_dir, capture_output=True, text=True)
    print(f"  Exit code: {proc.returncode}")

    log_path = os.path.join(run_dir, "playtest_log.txt")
    warn_path = os.path.join(run_dir, "warnings.log")
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        for ln in content.splitlines():
            if ln.startswith(("STATE ", "PASS ", "FAIL ", "PLAYTEST_", "WARN ")):
                print(" ", ln)
        fails = [ln for ln in content.splitlines() if ln.startswith("FAIL ")]
        done = "PLAYTEST_DONE" in content
        if fails or not done:
            print("  --- Full playtest_log.txt tail ---")
            for ln in content.splitlines()[-25:]:
                print("   ", ln)
    else:
        print("  ERROR: playtest_log.txt was not created!")
        print(proc.stdout[-800:])
        print(proc.stderr[-800:])
        return False

    has_warnings = os.path.exists(warn_path) and os.path.getsize(warn_path) > 0
    if has_warnings:
        print("  warnings.log:")
        with open(warn_path, "r", encoding="utf-8", errors="replace") as f:
            for ln in f.read().splitlines()[:20]:
                print("   ", ln)

    snaps = sorted([f for f in os.listdir(run_dir) if f.endswith((".png", ".bmp"))])
    print(f"  Screenshots captured ({len(snaps)}): {', '.join(snaps)}")
    ok = done and not fails and not has_warnings
    print(f"  Scenario {name}: {'PASS' if ok else 'FAIL'}")
    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", choices=["all", "a", "b", "c", "d"], default="all")
    args = parser.parse_args()

    assert os.path.exists(AGS_DATA), f"Missing compiled game: {AGS_DATA}"
    ok_all = True
    if args.scenario in ("all", "a"):
        ok_all = run_scenario("full_ending_a", SCRIPT_FULL_ENDING_A) and ok_all
    if args.scenario in ("all", "b"):
        save2 = os.path.join(RUN_ROOT, "full_ending_a", "agssave.002")
        ok_all = run_scenario("ending_b", SCRIPT_ENGLISH_ENDING_B, seed_saves={save2: "agssave.002"}) and ok_all
    if args.scenario in ("all", "c"):
        save3 = os.path.join(RUN_ROOT, "full_ending_a", "agssave.003")
        save7 = os.path.join(RUN_ROOT, "full_ending_a", "agssave.007")
        ok_all = run_scenario(
            "alt_paths_i18n",
            SCRIPT_ALT_PATHS_I18N,
            seed_saves={save3: "agssave.003", save7: "agssave.007"},
        ) and ok_all
    if args.scenario in ("all", "d"):
        muted_cfg = '{"language":"ca","textSpeed":1,"musicVol":0,"sfxVol":0,"endingsMask":0,"windowed":1,"lastSaveSlot":0,"crtScanlines":0,"smartClick":0}'
        ok_all = run_scenario("audio_mute_restart", SCRIPT_AUDIO_MUTE_RESTART, initial_settings=muted_cfg) and ok_all

    if not ok_all:
        sys.exit(1)
    print("\n=== ALL PLAYTEST SCENARIOS PASSED ===")


if __name__ == "__main__":
    main()
