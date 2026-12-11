# voice-tools

Shell and Python scripts for generating speech locally on Apple Silicon with
[mlx-audio](https://github.com/Blaizzy/mlx-audio) and Qwen3-TTS. You describe a
voice in words, save it, and then use it to speak new lines. Nothing leaves
your Mac.

## Requirements

- `mlx-audio` installed so that `mlx_audio.tts.generate` is on your `PATH`
  (`uv tool install --python 3.12 mlx-audio`).
- The Qwen3-TTS 1.7B VoiceDesign and Base models, which download from Hugging
  Face the first time you use them.
- `afplay` for playback. It ships with macOS.

## Scripts

| Script | Purpose |
|---|---|
| `generate_voice.sh` | Design a new voice from a text description. Creates a voice folder. |
| `use_voice.sh` | Speak new text in a saved voice folder. |
| `split-words.py` | Cut one recording of "START up down left right END" into four word files. |

Voices live in `~/Voices`, one folder each.

### Design a voice

```bash
cd ~/Voices
~/Development/voice-tools/generate_voice.sh -n teacher -o teacher \
  -v "A 30-year-old female preschool teacher, warm and enthusiastic." \
  -p "Hi, kids! The quick brown fox jumps over the lazy dog."
```

The voice folder holds `audio.wav` (the reference clip), `transcript.txt` (its
exact words), `voice.txt` (the description) and the `temperature.txt` and
`top-p.txt` settings used.

### Speak in a voice

```bash
~/Development/voice-tools/use_voice.sh -p "Hello there!" -v ~/Voices/teacher -o hello.wav
```

Create the directory for `-o` first. Both scripts play the result aloud, and
both use `~/.tmp_tts` as scratch space, so run them one at a time.

### Matching sets of short words

Words generated one at a time differ in tone. Generate them in one utterance
instead, then split it:

```bash
use_voice.sh -p "START - Up! Down! Left! Right! END" -v ~/Voices/teacher -o all.wav
mkdir words && split-words.py all.wav words 0.12
```

The last number is the shortest pause, in seconds, that counts as a gap between
words. Try a smaller value such as 0.08 if too few gaps are found.

## Known issues

- `generate_voice.sh`: without `-o`, the folder is named `NAME` literally.
  Always pass `-o`, and avoid spaces in it. `-n` is required but otherwise
  unused.
- `generate_voice.sh`: the usage text says `generate.sh`, and an unused helper
  calls a command named `cmd`, which doesn't exist.
- Both scripts take the first `.wav` they find in `~/.tmp_tts`, so a leftover
  file from a failed run can be picked up by mistake.
