#!/bin/bash

# Design a new voice from a text description and save it as a voice folder.
# usage: generate_voice.sh -n <name> -v <voice description> -p <prompt> [-o <folder>] [--temperature <float>] [--top-p <float>] [-f|--force]

set -u

MODEL="mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"

NAME=
INSTRUCT="A friendly, pleasant female voice, spoken with sincerety."
PROMPT=
OUT=
TEMPERATURE=0.9
TOP_P=0.78
FORCE=0

function print_usage() {
  echo "usage: $(basename "$0") -n <name> -v <voice description> -p <prompt> [-o <folder>] [--temperature <float>] [--top-p <float>] [-f|--force]" >&2
}

function generate() {
  mlx_audio.tts.generate \
   --model "$MODEL" \
   --lang_code English \
   --join_audio \
   --instruct "$INSTRUCT" \
   --output_path "$TMP_DIR" \
   --temperature "$TEMPERATURE" \
   --top_p "$TOP_P" \
   --play \
   --text "$PROMPT"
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
    -n|--name)
      need_value "$@"
      NAME="$2"
      shift
      shift
      ;;
    -v|--voice)
      need_value "$@"
      INSTRUCT="$2"
      shift
      shift
      ;;
    -p|--prompt)
      need_value "$@"
      PROMPT="$2"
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
      echo "Unknown option: $1" >&2
      print_usage
      exit 1
      ;;
  esac
done

if [[ -z "$NAME" ]]; then
  echo "NAME is required" >&2
  print_usage
  exit 1
fi

if [[ -z "$INSTRUCT" ]]; then
  echo "VOICE is required" >&2
  print_usage
  exit 1
fi

if [[ -z "$PROMPT" ]]; then
  echo "PROMPT is required" >&2
  print_usage
  exit 1
fi

# The voice folder defaults to the name; spaces become underscores.
directory="${OUT:-$NAME}"
directory="${directory// /_}"

# Fail before the slow generation step rather than replace a saved voice.
if [[ -e "$directory/audio.wav" && "$FORCE" -ne 1 ]]; then
  echo "Voice already exists at $directory (use -f to overwrite)" >&2
  exit 1
fi

# A private scratch folder per run, so a leftover file from an earlier or failed
# run can never be mistaken for this run's audio.
TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/tts.XXXXXX") || exit 2
trap 'rm -rf "$TMP_DIR"' EXIT

if ! generate; then
  echo "Generation failed" >&2
  exit 2
fi

GENERATED_FILE=$(find "$TMP_DIR" -maxdepth 1 -name '*.wav' | head -n 1)

if [[ ! -s "$GENERATED_FILE" ]]; then
  echo "Generated file not found" >&2
  exit 2
fi

mkdir -p "$directory" || exit 2
mv "$GENERATED_FILE" "$directory/audio.wav" || exit 2
echo "$PROMPT" > "$directory/transcript.txt"
echo "$INSTRUCT" > "$directory/voice.txt"
echo "$TOP_P" > "$directory/top-p.txt"
echo "$TEMPERATURE" > "$directory/temperature.txt"
