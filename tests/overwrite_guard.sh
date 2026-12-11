#!/bin/bash
# Checks that generate_voice.sh and use_voice.sh refuse to overwrite existing
# targets unless -f/--force is given. Stubs mlx_audio.tts.generate, so no model is needed.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/bin"
cat > "$WORK/bin/mlx_audio.tts.generate" <<'STUB'
#!/bin/bash
while [[ $# -gt 0 ]]; do
  [[ "$1" == "--output_path" ]] && out="$2"
  shift
done
echo new-audio > "$out/audio_000.wav"
STUB
chmod +x "$WORK/bin/mlx_audio.tts.generate"
export PATH="$WORK/bin:$PATH" TMPDIR="$WORK"
cd "$WORK"

fail=0
check() { # description, condition-exit-code
  if [[ "$2" -eq 0 ]]; then echo "ok   - $1"; else echo "FAIL - $1"; fail=1; fi
}
content_is() { [[ "$(cat "$1")" == "$2" ]]; }

# generate_voice.sh
mkdir voice && echo old-audio > voice/audio.wav && echo old-prompt > voice/transcript.txt
"$ROOT/generate_voice.sh" -n voice -p "new prompt" >/dev/null 2>&1
check "generate refuses existing voice (non-zero exit)" $(( $? == 0 ))
content_is voice/audio.wav old-audio; check "generate leaves existing audio untouched" $?
content_is voice/transcript.txt old-prompt; check "generate leaves existing metadata untouched" $?

"$ROOT/generate_voice.sh" -n voice -p "new prompt" --force >/dev/null 2>&1
check "generate --force succeeds" $?
content_is voice/audio.wav new-audio; check "generate --force replaces audio" $?

"$ROOT/generate_voice.sh" -n fresh -p "p" >/dev/null 2>&1
check "generate succeeds for a new voice" $?

# refusal must happen before the slow generation step
cat > "$WORK/bin/mlx_audio.tts.generate" <<'STUB'
#!/bin/bash
touch "$GEN_MARKER"
STUB
export GEN_MARKER="$WORK/generated"
"$ROOT/generate_voice.sh" -n voice -p "x" >/dev/null 2>&1
[[ ! -e "$GEN_MARKER" ]]; check "generate refuses before running generation" $?
cat > "$WORK/bin/mlx_audio.tts.generate" <<'STUB'
#!/bin/bash
touch "$GEN_MARKER"
while [[ $# -gt 0 ]]; do [[ "$1" == "--output_path" ]] && out="$2"; shift; done
echo new-audio > "$out/audio_000.wav"
STUB

# use_voice.sh
echo old-out > out.wav
rm -f "$GEN_MARKER"
"$ROOT/use_voice.sh" -v voice -p hi -o out.wav >/dev/null 2>&1
check "use refuses existing output (non-zero exit)" $(( $? == 0 ))
content_is out.wav old-out; check "use leaves existing output untouched" $?
[[ ! -e "$GEN_MARKER" ]]; check "use refuses before running generation" $?

"$ROOT/use_voice.sh" -v voice -p hi -o out.wav -f >/dev/null 2>&1
check "use -f succeeds" $?
content_is out.wav new-audio; check "use -f replaces output" $?

"$ROOT/use_voice.sh" -v voice -p hi -o brand-new.wav >/dev/null 2>&1
check "use succeeds for a new output" $?

exit $fail
