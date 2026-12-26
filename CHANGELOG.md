# Changelog

All notable changes to **AIRFRYER: The Point & Click Adventure** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

> **Note:** Changes are recorded under `[Unreleased]` first. `VERSION` is only bumped and a new release tagged when explicitly requested.

## [Unreleased]

### Added
- Single-source `VERSION` file displayed on the startup/language menu (`gLangSelect`), `ESC` pause menu (`gPauseMenu`), `Game.agf` EXE metadata, and packaged release `README.txt` files.
- Dedicated **Beta Testers** section in `locales/credits.json` (`beta_testers.heading` in all 4 languages + `beta_testers.names` list) rendered dynamically in the scrolling credits crawl (`room9.asc`).
- `CHANGELOG.md` and explicit-only versioning policy in `AGENTS.md`.

## [0.1.0] - 2026-12-26

### Added
- Complete playable **Adventure Game Studio (AGS) 3.6.3** point-and-click game (`480x270`, 16:9, 32-bit TrueColor, integer scaling, UTF-8) with a 100% English codebase.
- **4-language localization** (`ca`, `es`, `en`, `fr`) with 223 keys per language, TTF glyph coverage validation, `$SAVEGAMEDIR$/settings.json` persistence, and authentic Catalan dialect contrast (Adrià: Barcelona Poble-sec / Eliott: Palma Mallorcan).
- **Classic 9-verb SCUMM-lite interface** (`VerbUI.asc`): dynamic localized verbs, 2×4 scrollable inventory grid, right-click smart *Look At*, and dual-character switching (Adrià & Eliott from Act 2+ via `TAB` or top-left portraits).
- **Full story across 9 rooms & zero soft-locks:** Language selector, Prologue smash cut & 12-frame melting blood-red title, 3 Acts across 6 playable rooms (Kitchen with 5 lighting variants, *2001/Christine/Gremlins/The Thing* Hallway, La Seu Terrace, Eliott's Bedroom, Living Room, Bathroom), Puzzle 3.2 both-inside-kitchen climax reconciliation, and 2 playable Epilogue endings (Final A & Final B).
- **Hybrid replaceable art pipeline (`art/` & `tools/generate_art.py`):** 6 AI-generated LucasArts-style room backgrounds pixelized to `480x188` with lighting variants, 8-bit indexed room masks, 172 pixel-art sprites (Adrià bald with Act 1 singed right eyebrow; Eliott golden-blond with Final B cyborg variant), 16 inventory icons, UI assets, non-destructive default mode, and `art/README.md`.
- **Synthesized 80s/90s audio (`tools/generate_audio.py`):** 5 dynamic synth BGM `.ogg` tracks (tempo escalates with `gKitchenTemp`) and 14 Foley SFX `.ogg` files bundled `InGameEXE`.
- **Topical LucasArts-style scrolling credits (`locales/credits.json`, `room9.asc`):** 17 story-flavored roles in all 4 languages with centralized placeholder names, hold-to-fast-forward/skip controls, and interactive Wallapop 1–5 star post-credits `PING!` gag.
- **Cross-platform build & release pipeline:** `tools/AgsProjectSync.cs`, `tools/compile_locales.py`, `tools/build.py`, `tools/package_windows.py` (`AttachDataToExe=True` producing `AIRFRYER-Windows.zip` and `AIRFRYER-Linux-Data.zip`), `.github/workflows/release.yml`, `AGENTS.md`, and `README.md`.

[Unreleased]: https://github.com/jcorrius/airfryer-game/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/jcorrius/airfryer-game/releases/tag/v0.1.0
