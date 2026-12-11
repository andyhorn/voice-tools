#! /bin/bash

# Use a recorded voice and generate new audio.
# usage: ./use_voice.sh -p|--prompt <prompt> -v|--voice <voice> -o|--out <output name> --temperature <temperature [float]> --top-p <top-p [float]> 

PROMPT=
VOICE=
OUT=
TEMPERATURE=0.5
TOP_P=0.85

TMP_DIR="$HOME/.tmp_tts"
MODEL="mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16"

mkdir -p "$TMP_DIR"

function print_usage {
  echo "usage: ./use_voice.sh -p|--prompt <prompt> -v|--voice <voice> -o|--out <output name> --temperature <temperature [float]> --top-p <top-p [float]>"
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

while [[ $# -gt 0 ]]; do
  case "$1" in
    -p|--prompt)
      PROMPT="$2"
      shift
      shift
      ;;
    -v|--voice)
      VOICE="$2"
      shift
      shift
      ;;
    -o|--out)
      OUT="$2"
      shift
      shift
      ;;
    --temperature)
      TEMPERATURE=$2
      shift
      shift
      ;;
    --top-p)
      TOP_P=$2
      shift
      shift
      ;;
    *)
      echo "Invalid argument: $1"
      print_usage
      exit 1
  esac
done

if [[ -z "$PROMPT" ]]; then
  echo "PROMPT is required"
  print_usage
  exit 1
fi

if [[ -z "$VOICE" ]]; then
  echo "VOICE is required"
  print_usage
  exit 1
fi

if [[ -z "$OUT" ]]; then
  echo "OUT is required"
  exit 1
fi

audio_file="$VOICE/audio.wav"
transcript_file="$VOICE/transcript.txt"

if [[ ! -d "$VOICE" ]]; then
  echo "VOICE is not a directory"
  exit 1
fi

if [[ ! -s "$audio_file" ]]; then
  echo "Audio file not found"
  exit 2
fi

if [[ ! -s "$transcript_file" ]]; then
  echo "Transcript not found"
  exit 2
fi

generate "$audio_file" "$transcript_file" "$PROMPT"
generated_file=$(find "$TMP_DIR"/*.wav | head -n 1)

if [[ -s "$generated_file" ]]; then
  mv "$generated_file" "$OUT"
  rm -r "$TMP_DIR"
else
  echo "Generated file not found"
  exit 2
fi
