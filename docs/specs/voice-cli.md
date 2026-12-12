# Spec: single `voice` CLI (issue #13)

Replaces `generate_voice.sh`, `use_voice.sh` and `split-words.py` with one Python CLI. Supersedes #4 to #12. Vocabulary is defined in `GLOSSARY.md` (Voice, Voice description, Reference clip, Line, Marker).

## Decisions

- Package `voice-tools`, entry point `voice` (`[project.scripts] voice = "voice_tools.cli:main"`), `python -m voice_tools` also works. Build backend: hatchling. Installed with `uv tool install -e .`. Runtime dependency: numpy only. pytest in a dev dependency group; tests run with `uv run pytest`. `requires-python >=3.10`.
- mlx-audio is called by subprocess (`mlx_audio.tts.generate` on `PATH`), never imported. It stays a separate uv tool.
- The three old scripts and `tests/*.sh` are deleted in the final commit of the same PR, after the manual smoke run below passes.
- Playback is off by default. `--play` passes `--play` through to mlx-audio.
- Exit codes: 0 success. 2 usage error: a rejected argument or value, meaning argparse's own errors and every check under Input validation (bad `--name`, empty `--text` or `--description`, out-of-range `--temperature`, `--top-p` or `--min-gap`, too few tokens, neither `--name` nor `--out`). 1 refusal or failure: every check against files or the environment (missing or empty reference clip, overwrite guard, path safety, unwritable output, unreadable or wrong-format WAV, `mlx_audio.tts.generate` missing or failing, segment-count mismatch).
- Overwrite guard everywhere: refuse (exit 1) before any slow step unless `-f/--force`.
- A voice exists if and only if its directory contains `audio.wav`.
- No `~/Voices` default or environment variable.
- `split` follows the marker convention: the first and last tokens of the line are throwaway marker words (for example `START` and `END`). They stay in the recording to absorb model artifacts at its edges and are discarded; every token between them is a clip. There is no option to turn this off.

## What a voice contains

`audio.wav` and `transcript.txt` (together, the reference clip) and `voice.txt` (the voice description). One small `Voice` type owns this layout for both `design` and `speak`. Because a voice exists only when `audio.wav` exists, writes are ordered so a crash cannot leave a mismatched voice: generation finishes in the scratch directory first (so a failed run touches nothing), then any old `audio.wav` is removed (`-f` case), then `transcript.txt` and `voice.txt` are written, and `audio.wav` is moved in last. A crash in between leaves a directory that is simply not a voice. `transcript.txt` is stripped on read, and "non-empty" is judged after stripping.

## Input validation (all commands)

- `--name` (when given): non-empty, no path separator, not `.` or `..`. Use `--out` for paths.
- `--text` (design, speak, split) must yield a non-empty line; `split` and `--split-to` additionally need at least 3 tokens (see Markers under `split`).
- `--temperature` finite and >= 0; `--top-p` in (0, 1]. These are chosen bounds, not taken from mlx-audio.
- `--min-gap` must be finite and > 0 (exit 2). On `speak` it is also a usage error (exit 2) without `--split-to`.
- Every option value reaches the child in the `--opt=VALUE` form (`--text=`, `--instruct=`, `--ref_text=`, `--ref_audio=`, `--output_path=`, one argv element each) so a value starting with `-` is not parsed as a flag. For the `voice` CLI itself, argparse needs the same form: write `--text=-n`; the README says so.

## Path safety

Even with `-f`, refuse any output path that resolves to an input or into the voice being used: `speak --out` and every `--split-to` clip may not resolve to any file inside the `--voice` directory (`audio.wav`, `transcript.txt`, `voice.txt` or anything else); `split` clips may not resolve to `RECORDING`; `--split-to` clips may not resolve to `FILE`. (A token named `audio` split into the voice's own directory is the case this catches.) Targets that already exist are compared by file identity (`os.path.samefile`), otherwise by resolved path, because the filesystem may be case-insensitive.

## Commands

### `voice design [--name N] [--out DIR] --text T [--description D] [--temperature F] [--top-p F] [--play] [-f]`
- The voice's directory is `--out DIR` if given, used verbatim, otherwise `N`, also verbatim. (The old script turned spaces into underscores in both; that is a deliberate change.) A relative path resolves against the current directory; an absolute path is used as given.
- At least one of `--name` and `--out` is required (exit 2 otherwise); if both are given, `--out` is used.
- The parent of the voice's directory is created before generation (the scratch directory needs it), so the parent must be writable even when the target would be. If generation fails, only the scratch directory is removed.
- `--description` defaults to the existing default description, with the typo fixed ("sincerity", #11). An empty description is rejected (#10).
- Model `mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16`; defaults temperature 0.9, top-p 0.78.
- Writes the voice in the order given under "What a voice contains".

### `voice speak --voice DIR --text T --out FILE [--temperature F] [--top-p F] [--play] [-f] [--split-to DIR] [--min-gap S]`
- Requires `DIR/audio.wav` and `DIR/transcript.txt`, both non-empty. Refuses an existing `FILE` without `-f`. Creates the parent of `FILE`; fails early if it is not writable.
- Model `mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16`; own defaults temperature 0.5, top-p 0.85.
- With `--split-to DIR2`: tokenize the line first, check the output clips against the overwrite and path-safety rules, generate, move to `FILE`, then split `FILE` into `DIR2` with the same function as `voice split`. `--min-gap` defaults to 0.12. If the segment count mismatches, `FILE` is kept, the exit code is 1, and the message prints the detected segment timings and the exact `voice split FILE --out DIR2 --text=... --min-gap ...` command to retry, with the line shell-quoted so it can be copied and run.

### `voice split RECORDING --out DIR --text T [--min-gap 0.12] [-f]`
- `--text` is the only source of words (no `--words`, no default).
- Tokenization: split on whitespace; drop tokens with no letters or digits (pause-only tokens such as `-`); lowercase and keep letters and digits only. Duplicates among the word tokens (markers excluded) are numbered: `left.wav`, `left_02.wav`, `left_03.wav`. A token containing a digit or an internal non-letter (`3.5`, `U.S.`, `well-known`; apostrophes as in `don't` are exempt) prints a warning on stderr, because the model may say it as several words and the count would then mismatch. The README says to use plain words.
- Markers: after the tokenization above, the first and last tokens are markers and produce no file. At least 3 tokens are required (a marker pair and one word); fewer is a usage error (exit 2). Expected segments = number of tokens including the markers; any mismatch exits 1 and reports the detected timings.
- Reads with `with wave.open(...)` (#8); catches `wave.Error` (exit 1). Requires mono 16-bit (#7). A recording with no complete 10 ms frame exits 1 instead of raising on an empty array.
- Detection, padding, fade and gain are ported unchanged from `split-words.py`: 10 ms frames; a frame is voiced if its RMS exceeds max(6% of the peak frame RMS, 1e-4); a gap of at least `--min-gap` seconds ends a segment; segments of 0.08 s or less are dropped; each clip gets 50 ms of padding either side, a 10 ms linear fade in and out, and a gain, applied before the fade, that matches the RMS of each padded clip to the mean RMS of the padded word clips (markers excluded); output is mono 16-bit at the recording's sample rate (scaling by 32767, clipped to [-1, 1]).
- All clips are computed before any file is written, so a segmentation or format failure cannot leave partial output (a write failure partway, such as a full disk, can; the next run then refuses without `-f`). A clip with zero RMS skips gain instead of dividing by zero (#12). `DIR` is created if missing (#6). Existing clips refuse without `-f`, checked before the recording is read or segmented.

## Shared generation step

Per run: a private scratch dir named `.voice-tmp-*` created inside the destination's parent directory (the voice's parent for `design`, `FILE`'s parent for `speak`) so the final move is a same-filesystem rename, removed afterwards. Invoke `mlx_audio.tts.generate` with the flags the scripts pass today (`--lang_code English --join_audio --output_path <scratch> --temperature --top_p`, plus `--instruct` for design or `--ref_audio/--ref_text` for speak, plus `--play` only when requested). Exactly one `*.wav` must result, otherwise exit 1 (#9). The child's exit status is checked. If `mlx_audio.tts.generate` is not on `PATH`, exit 1 with a message saying so.

## Layout

```
pyproject.toml
src/voice_tools/{__init__,__main__,cli,voice,generate,split,tokens}.py
tests/            # pytest; bash tests removed
docs/smoke-test.md
```

## Tests (pytest, fake `mlx_audio.tts.generate` executable on `PATH` running the real CLI)

**Core** (everything tied to #4 to #12, plus the guards):
- overwrite refusal and `-f` for design, speak and split; refusal happens before generation and leaves the existing `audio.wav` and `transcript.txt` contents untouched
- `--name "a b"` and `--out "a b"` both write a directory named `a b`, verbatim
- a fresh `design` and a `speak` to a new output file both succeed; `-f` replaces the voice's audio (design) or the output file (speak); a refused `speak` leaves the existing output untouched
- missing or empty reference clip exits 1; missing value and unknown flag exit 2
- `--play` absent by default, present when requested
- zero or two WAVs produced, and child failure, exit 1
- `--text=-n`, `-e` and `--x` reach the child intact as one argv element, and `design --text=-n` writes `-n` verbatim to `transcript.txt`
- entry points: `python -m voice_tools --help` and `voice --help` exit 0 (replaces `tests/check_shebang.sh`, which has no equivalent once the scripts are gone)
- `design -f` over an existing voice: a failed generation leaves the old voice untouched
- split on synthesized WAVs: happy path (markers discarded), fewer than 3 tokens exits 2, silent recording, stereo, 8-bit, missing output dir, token-count mismatch
- zero-RMS guard tested directly on the normalising function (a silent recording never reaches it)
- an output path resolving to an input or to any file inside the `--voice` directory (including `transcript.txt`) is refused even with `-f`
- empty name, empty text, empty description, name with a separator or equal to `.`; `--min-gap` of 0, negative or NaN

**Extended** (cut first if time is short): empty WAV, duplicate and pause-only tokens, digit and hyphen warnings, `speak --split-to` end to end and its mismatch message.

## Manual smoke run (before deleting the old scripts)

Follow `docs/smoke-test.md`: one `design`, one `speak`, and `speak --split-to` with `"START - Up! Down! Left! Right! END"` against the real model. This is the only check on real-model segmentation, since every automated test uses synthesized WAVs.

## Stress-test merge

Four decisions came out of the operator (cost) and adversary (failure) reviews.

| Conflict | Decision |
|---|---|
| Operator advised cutting `speak --split-to` from v1; the user chose to keep it. | Kept, moved to its own chunk (4) so it can slip without blocking the rest. |
| Adversary rated dropping the START/END markers the riskiest change. | The user first dropped the markers, then reinstated them as an official convention. The smoke run checks real-model edges. |
| Operator: about 25 tests will outweigh the code. Adversary: many edge cases need coverage. | Split into Core (tied to #4 to #12 and the guards) and Extended, which is cut first. |
| Operator wanted the old scripts kept until a real run passes, and also gone in the same PR so old and new never coexist. | Both: the smoke run happens before merge, and deletion is the PR's final commit. |

## Issue mapping

| Issue | Where it is satisfied |
|---|---|
| #4 echo mangles `-n`/`-e` | argv list, `--opt=value` form, file writes; core test |
| #5 no argv validation | argparse |
| #6 output dir missing | `split` creates it |
| #7 assumes 16-bit mono | format check, tests |
| #8 wave handle not closed | `with` |
| #9 `find | head` | exactly-one-WAV rule |
| #10 dead VOICE check | `--description`, empty rejected |
| #11 typo | default description |
| #12 divide by zero | zero-RMS guard, direct test |

## README

Rewrite: install (`uv tool install -e .`), the three commands, what a voice contains (three files), `--play`, overwrite rule, `--text=-n` form, plain-words advice, `split` and `--split-to` with the retry command, and the START/END marker convention with an example line. Remove the "both scripts play" claim (playback is now opt-in) and the `~/Voices` convention with its `cd ~/Voices` example (there is no default location). Note that `--name` and `--out` are now used verbatim (the old scripts replaced spaces with underscores), and that aliases or symlinks to the old scripts break.

## Chunks

1. Package skeleton (pyproject, hatchling, entry points), `Voice` type, tokenizer, validation, generation runner, fake-executable test harness.
2. `split` plus tests.
3. `design` and `speak` (without `--split-to`) plus tests.
4. `speak --split-to` plus tests.
5. Smoke run, then delete old scripts and bash tests, README, close #4 to #12.

## Not in scope

Seeds or reproducible generation, a default voices directory, forced alignment, turning the marker convention off, changing models or language.

## Confirmed and unconfirmed

- CONFIRMED (read in mlx-audio v0.6.10 `generate.py`): the flags `--model --text --instruct --lang_code --output_path --join_audio --play --ref_audio --ref_text --temperature --top_p` exist; with `--join_audio` the output is `<scratch>/audio.wav`, int16; failed generation exits 1; `--play` blocks until playback ends; without `--stream`, `--join_audio` writes only `<prefix>.wav` (`mlx_audio/tts/generate.py` lines 383 and 466 to 474), so the exactly-one rule is a defensive check. CONFIRMED in CPython 3.12.13 `argparse.py` lines 2338 to 2364: `--text=-n` is accepted and `--text -n` is not; other Python versions were not read.
- CONFIRMED by the smoke run of 2026-12-11 (all six steps of `docs/smoke-test.md` passed against the real models with mlx-audio v0.6.10):
  - `uv tool install -e .` leaves out the dev dependency group; the tool's environment has numpy and no pytest.
  - The generated WAV is mono 16-bit at 24 kHz. That held for every WAV the run wrote: the voice's `audio.wav`, the `speak` outputs and the split clips.
  - For `"START - Up! Down! Left! Right! END"` the markers absorbed the edge artifacts. `split` found the expected six segments at the default `--min-gap` of 0.12. The four clips (0.33 to 0.50 s) each played one clean word, with no clipping or clicks heard. This is one line on one run, judged by ear.
