# Smoke test: `voice` against the real model

Run once after chunks 3 and 4 land and before the old scripts are deleted. It uses the real Qwen3-TTS models, so it downloads nothing new if you have used the old scripts, takes a few minutes, and plays audio. Run the commands one at a time to keep memory use down.

## Setup

```bash
# cd into the checkout (or worktree) of the PR branch that contains chunks 3 and 4
uv tool install -e .
cd "$(mktemp -d)"
pwd
```

## 1. Design a voice

```bash
voice design --name smoke --text "Hi, this is a smoke test." \
  --description "A calm, clear female voice." --play
echo "exit: $?"
ls smoke
```

Pass: exit 0; you hear the line; `ls smoke` shows exactly `audio.wav`, `transcript.txt` and `voice.txt`.

## 2. Overwrite guard

```bash
voice design --name smoke --text "Hi again." ; echo "exit: $?"
```

Pass: exit 1 with a message naming the existing voice, and it returns immediately without loading the model.

## 3. Speak

```bash
voice speak --voice smoke --text "Hello there!" --out hello.wav --play
echo "exit: $?"
voice speak --voice smoke --text "Hello there!" --out hello.wav ; echo "exit: $?"
```

Pass: first run exit 0, you hear it, `hello.wav` exists. Second run exits 1 (refuses to overwrite) immediately, without loading the model.

## 4. Speak and split with markers

```bash
voice speak --voice smoke --text "START - Up! Down! Left! Right! END" \
  --out all.wav --split-to words
echo "exit: $?"
ls words
for w in up down left right; do afplay words/$w.wav; done
```

Pass: exit 0; `words` holds exactly `up.wav`, `down.wav`, `left.wav` and `right.wav`; each plays one clean word with no click, breath or tail.

## 5. Re-split without regenerating

```bash
voice split all.wav --out words --text "START - Up! Down! Left! Right! END" ; echo "exit: $?"
voice split all.wav --out words --text "START - Up! Down! Left! Right! END" -f ; echo "exit: $?"
```

Pass: the first run exits 1 with a message naming the existing clips, before any segmentation. The second exits 0 within seconds, using the same default `--min-gap` that worked in step 4. If it instead exits 1 with a segment-count report, that is a mismatch rather than a guard failure: note the timings and retry with another `--min-gap`.

## 6. Dash-prefixed text

```bash
voice speak --voice smoke --text=-n --out dash.wav --play ; echo "exit: $?"
```

Pass: exit 0 and you hear the model say the text. A usage error (exit 2) means the `--text=-n` form needs revisiting. Exit 1 means the model produced no audio for that text, not a flag-parsing failure.

## Record the result

- Which steps passed.
- For step 4, whether the markers absorbed the edge artifacts: if `up` or `right` sounds clipped or has a click, note it.
- Any step where the exit code differed from the expectation.

If step 4 fails, do not delete the old scripts. Report the segment timings the command printed.
