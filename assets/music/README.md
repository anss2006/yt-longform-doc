# Coreplane Documentary Music Stems

Drop verified **CC0 / Public Domain / Royalty-Free (commercial-safe, zero CC-NC)** ambient documentary music tracks here.

`src/audio_mix.py` automatically detects stems by chapter mood and smoothly cosine-crossfades (`1.8s`) across chapter boundaries, falling back to the built-in procedural underscore for any mood without a file.

## Supported Filenames

- `tension.mp3` (or `.wav`, `.m4a`, `.flac`, `.ogg`) — dark pulsing tension / crisis scenes
- `curious.mp3` — understated investigative / origin scenes
- `build.mp3` — momentum / engineering sprint scenes
- `resolve.mp3` — reflective / legacy closing scenes
- `calm.mp3` — neutral breathing passages
- `default.mp3` — optional universal fallback stem
