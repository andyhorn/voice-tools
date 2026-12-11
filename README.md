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
- `uv`, which runs `split-words.py` and installs its `numpy` dependency on first use.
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
~/Development/voice-tools/generate_voice.sh -n teacher \
  -v "A 30-year-old female preschool teacher, warm and enthusiastic." \
  -p "Hi, kids! The quick brown fox jumps over the lazy dog."
```

The voice folder is named after `-n`, or after `-o` if you pass it, with spaces
turned into underscores. It holds `audio.wav` (the reference clip), `transcript.txt` (its
exact words), `voice.txt` (the description) and the `temperature.txt` and
`top-p.txt` settings used.

### Speak in a voice

```bash
~/Development/voice-tools/use_voice.sh -p "Hello there!" -v ~/Voices/teacher -o hello.wav
```

Both scripts refuse to overwrite an existing result and exit 1. `generate_voice.sh`
treats a voice folder as existing when it contains `audio.wav`. Pass `-f` or
`--force` to replace it; `use_voice.sh` takes the same flag for an existing `-o` file.

Both scripts play the result aloud, and each run works in its own scratch folder
that is removed afterward. Run them one at a time to keep memory use down.
`use_voice.sh` creates the folder for `-o` if it doesn't exist.

### Matching sets of short words

Words generated one at a time differ in tone. Generate them in one utterance
instead, then split it:

```bash
use_voice.sh -p "START - Up! Down! Left! Right! END" -v ~/Voices/teacher -o all.wav
mkdir words && split-words.py all.wav words 0.12
```

The last number is the shortest pause, in seconds, that counts as a gap between
words. Try a smaller value such as 0.08 if too few gaps are found.
