# Ending Shock Videos (`video/`)

Short Ogg Theora (`.ogv`) cinematic stings played right before the credits roll (Room 9) for **Final A** and **Final B**.

- `ending_a.ogv` — **Final A** (*Inside No. 9* / *2001* outdoor trash bin crimson LED sting, ~5.5s)
- `ending_b.ogv` — **Final B** (*HAL 9000* / *The Thing* Eliott chest-basket & twin crimson eyes reveal, ~6.5s)

## Encoding Requirements (Windows + Linux AGS 3.6.3 `TheoraPlayer`)

- **Container:** `.ogv` (Ogg)
- **Video codec:** `libtheora`, pixel format **`yuv420p`**, dimensions divisible by **16** (`480x272`)
- **Audio codec:** `libvorbis`, 44.1 kHz stereo

```bash
ffmpeg -y -framerate 24 -i frame_%04d.png -i audio.wav \
  -c:v libtheora -q:v 8 -pix_fmt yuv420p \
  -c:a libvorbis -ar 44100 -ac 2 -q:a 5 \
  video/ending_a.ogv
```

## Regenerating

`tools/generate_videos.py` never overwrites existing `.ogv` files unless passed `--force`:

```bash
python3 tools/generate_videos.py --force
python3 tools/generate_videos.py --verify
```

`tools/package_windows.py` automatically copies `video/*.ogv` alongside `AIRFRYER.exe` (Windows ZIP) and `AIRFRYER.ags` (Linux Data ZIP). If a video file is missing at runtime, `PlayEndingVideo()` falls back cleanly to the classic `PING!` before Credits.
