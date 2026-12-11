#!/bin/bash

# Use a saved voice folder to speak new text.
# usage: use_voice.sh -p|--prompt <prompt> -v|--voice <voice folder> -o|--out <output file> [--temperature <float>] [--top-p <float>] [-f|--force]

set -u

PROMPT=
VOICE=
OUT=
TEMPERATURE=0.5
TOP_P=0.85
FORCE=0

MODEL="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"

function print_usage {
  echo "usage: $(basename "$0") -p|--prompt <prompt> -v|--voice <voice folder> -o|--out <output file> [--temperature <float>] [--top-p <float>] [-f|--force]" >&2
}

function generate {
  mlx_audio.tts.generate \
    --model "$MODEL" \
    --lang_code English \
    --join_audio \
    --output_path "$TMP_DIR" \
    --temperature "$TEMPERATURE" \
    --top_p "$TOP_P" \
    --ref_audio "$1" \
    --ref_text "$(cat "$2")" \
    --play \
    --text "$3"
}

function need_value() {
  if [[ $# -lt 2 ]]; then
    echo "Missing value for $1" >&2
    print_usage
    exit 1
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -p|--prompt)
      need_value "$@"
      PROMPT="$2"
      shift
      shift
      ;;
    -v|--voice)
      need_value "$@"
      VOICE="$2"
      shift
      shift
      ;;
    -o|--out)
      need_value "$@"
      OUT="$2"
      shift
      shift
      ;;
    --temperature)
      need_value "$@"
      TEMPERATURE="$2"
      shift
      shift
      ;;
    --top-p)
      need_value "$@"
      TOP_P="$2"
      shift
      shift
      ;;
    -f|--force)
      FORCE=1
      shift
      ;;
    *)
      echo "Invalid argument: $1" >&2
      print_usage
      exit 1
  esac
done

if [[ -z "$PROMPT" ]]; then
  echo "PROMPT is required" >&2
  print_usage
  exit 1
fi

if [[ -z "$VOICE" ]]; then
  echo "VOICE is required" >&2
  print_usage
  exit 1
fi

if [[ -z "$OUT" ]]; then
  echo "OUT is required" >&2
  print_usage
  exit 1
fi

audio_file="$VOICE/audio.wav"
transcript_file="$VOICE/transcript.txt"

if [[ ! -d "$VOICE" ]]; then
  echo "VOICE is not a directory" >&2
  exit 1
fi

if [[ ! -s "$audio_file" ]]; then
  echo "Audio file not found" >&2
  exit 2
fi

if [[ ! -s "$transcript_file" ]]; then
  echo "Transcript not found" >&2
  exit 2
fi

# Fail before the slow generation step if the output location is unusable.
if [[ -e "$OUT" && "$FORCE" -ne 1 ]]; then
  echo "$OUT already exists (use -f to overwrite)" >&2
  exit 1
fi

out_dir="$(dirname "$OUT")"
mkdir -p "$out_dir" || exit 2
if [[ ! -w "$out_dir" ]]; then
  echo "Cannot write to $out_dir" >&2
  exit 2
fi

# A private scratch folder per run, so a leftover file from an earlier or failed
# run can never be mistaken for this run's audio.
TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/tts.XXXXXX") || exit 2
trap 'rm -rf "$TMP_DIR"' EXIT

if ! generate "$audio_file" "$transcript_file" "$PROMPT"; then
  echo "Generation failed" >&2
  exit 2
fi

generated_file=$(find "$TMP_DIR" -maxdepth 1 -name '*.wav' | head -n 1)

if [[ ! -s "$generated_file" ]]; then
  echo "Generated file not found" >&2
  exit 2
fi

mv "$generated_file" "$OUT" || exit 2
