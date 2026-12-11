# voice-tools

A command-line tool, `voice`, for generating speech locally on Apple Silicon with
[mlx-audio](https://github.com/Blaizzy/mlx-audio) and Qwen3-TTS. You describe a
voice in words, save it, and then use it to speak new lines. Nothing leaves
your Mac.

## Requirements

- `mlx-audio` installed so that `mlx_audio.tts.generate` is on your `PATH`
  (`uv tool install --python 3.12 mlx-audio`). `voice` runs it as a separate
  program and does not import it.
- The Qwen3-TTS 1.7B VoiceDesign and Base models, which download from Hugging
  Face the first time you use them.
- [`uv`](https://docs.astral.sh/uv/).

## Install

From a checkout of this repository:

```bash
uv tool install -e .
```

This puts `voice` on your `PATH`; if your shell can't find it, run
`uv tool update-shell` to add uv's tool directory to `PATH`. From the checkout,
`uv run python -m voice_tools` works too. The install is editable: it runs the
code in this checkout, so code changes take effect without reinstalling, and
moving or deleting the checkout breaks `voice`.

## Commands

| Command | Purpose |
|---|---|
| `voice design` | Design a new voice from a voice description and save it. |
| `voice speak` | Speak a line in a saved voice, and optionally split it into word clips. |
| `voice split` | Split a recording of a line into one clip per word. |

`voice COMMAND --help` lists every option. Run one command at a time to keep
memory use down.

### Design a voice

```bash
voice design --name teacher \
  --description "A 30-year-old female preschool teacher, warm and enthusiastic." \
  --text "Hi, kids! The quick brown fox jumps over the lazy dog." --play
```

This creates the directory `teacher` in the current directory. Pass `--out DIR`
to put the voice somewhere else; `--out` wins if you pass both. `--name` and
`--out` are used exactly as written, spaces included. There is no default
voices directory. `--description` defaults to "A friendly, pleasant female
voice, spoken with sincerity." `--temperature` defaults to 0.9 and `--top-p`
to 0.78.

A voice is a directory holding three files:

| File | Contents |
|---|---|
| `audio.wav` | The reference clip's audio. |
| `transcript.txt` | The exact words of the reference clip. |
| `voice.txt` | The voice description it was designed from. |

A directory is a voice only if it contains `audio.wav`. `audio.wav` is written
last, so an interrupted run leaves a directory that is not a voice.

### Speak in a voice

```bash
voice speak --voice teacher --text "Hello there!" --out hello.wav --play
```

`--temperature` defaults to 0.5 and `--top-p` to 0.85. The directory for
`--out` is created if it doesn't exist. `--out` may not point at a file
directly inside the voice's directory, even with `-f`.

### Matching sets of short words

Words generated one at a time differ in tone. Generate them in one line instead
and split it into clips:

```bash
voice speak --voice teacher --text "START - Up! Down! Left! Right! END" \
  --out all.wav --split-to words
```

This keeps the whole recording in `all.wav` and writes `up.wav`, `down.wav`,
`left.wav` and `right.wav` to `words`.

**Markers.** The first and last words of the line (`START` and `END` above) are
markers. The model often clips or adds noise at the very start and end of a
recording; the markers take that damage and are then discarded. Every word
between them becomes a clip, so a line needs at least three words. Use plain
words between the markers:

- A word with a digit or punctuation inside it, such as `3.5`, `U.S.` or
  `well-known`, prints a warning. The model may say it as several words, and
  then the clip count won't match. Apostrophes, as in `don't`, are fine, and
  punctuation at either end, as in `Up!`, is ignored.
- A token with no letters or digits, such as `-`, makes no clip and is not
  counted as a word (it may still help the model pause).
- A repeated word is numbered: `left.wav`, `left_02.wav`, `left_03.wav`.

Clip names are the words in lower case with punctuation removed.

**Gaps.** A pause of at least `--min-gap` seconds (default 0.12) separates two
words. If the number of segments found doesn't match the line, nothing is
written to `words`, `all.wav` is kept, and the command exits 1. Its message
lists the segment timings and a `voice split` command to retry with another
`--min-gap`, without generating again. For example:

```bash
voice split all.wav --out=words '--text=START - Up! Down! Left! Right! END' --min-gap=0.12
```

Lower `--min-gap` (for example 0.08) if too few gaps are found; raise it if
words are split in two.

### Split a recording you already have

```bash
voice split all.wav --out words --text "START - Up! Down! Left! Right! END"
```

`--text` is the only source of the words. The recording must be a mono 16-bit
WAV. `words` is created if it doesn't exist.

## Common behaviour

- **Overwriting.** Every command refuses to replace an existing voice, output
  file or clip, and exits 1 before any slow step. Pass `-f` or `--force` to
  replace it. Even with `-f`, an output may not overwrite an input: `speak`
  will not write into the voice directory it is reading, and a clip may not
  replace the recording it was cut from.
- **Playback** is off by default. On `design` and `speak`, `--play` plays the
  audio as it is generated.
- **Text starting with `-`**: write it with `=`, as in `--text=-n`.
  `--text -n` is read as a missing value.
- **Exit codes.** 0 means success. 2 means a usage error: a missing or invalid
  argument, such as an empty `--text` or a `--top-p` outside (0, 1]. 1 means a
  refusal or failure: an existing output, a missing reference clip, an
  unreadable WAV, a failed generation, or a segment-count mismatch.

## Upgrading from the old scripts

`voice` replaces `generate_voice.sh`, `use_voice.sh` and `split-words.py`, which
have been removed. Aliases or symlinks to those scripts will break.

- `generate_voice.sh -n/-v/-p/-o` is `voice design --name/--description/--text/--out`.
- `use_voice.sh -p/-v/-o` is `voice speak --text/--voice/--out`.
- `split-words.py REC OUTDIR GAP` is `voice split REC --out OUTDIR --text "..." --min-gap GAP`.

Other changes:

- `--name` and `--out` are used verbatim. `generate_voice.sh` turned spaces
  into underscores.
- Nothing plays unless you pass `--play`.
- New voices no longer get `temperature.txt` and `top-p.txt`. Old voices that
  have them still work.
- There is no `~/Voices` convention. Pass the path you want.

## Development

```bash
uv run pytest
```

The tests run the real CLI (`python -m voice_tools`, plus a check of the
`voice` entry point) against a fake `mlx_audio.tts.generate`, so they never
load a model. `docs/smoke-test.md` is the manual check against
the real model.
