#! /bin/bash

# Generate a new voice model.
# usage: ./generate.sh <voice description> <name> <script> --temperature <temperature [float]> --top-p <top_p [float]> 

MODEL="mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"
TMP_DIR="$HOME/.tmp_tts"

NAME=
INSTRUCT="A friendly, pleasant female voice, spoken with sincerety."
PROMPT=
OUT=
TEMPERATURE=0.9
TOP_P=0.78

function print_usage() {
  echo "usage: ./generate.sh <voice description> <name> <script> --temperature <temperature [float]> --top-p <top_p [float]>"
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

function get_generated_filepath() {
  cmd "$(find "$TMP_DIR"*.wav | head -n 1)"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--name)
      NAME="$2"
      shift
      shift
      ;;
    -v|--voice)
      INSTRUCT="$2"
      shift
      shift
      ;;
    -p|--prompt)
      PROMPT="$2"
      shift
      shift
      ;;
    -o|--out)
      OUT="$2"
      shift
      shift
      ;;
    --temperature)
      TEMPERATURE="$2"
      shift
      shift
      ;;
    --top-p)
      TOP_P="$2"
      shift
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
  echo "NAME is required"
  print_usage
  exit 1
fi

if [[ -z "$INSTRUCT" ]]; then
  echo "VOICE is required"
  print_usage
  exit 1
fi

if [[ -z "$PROMPT" ]]; then
  echo "PROMPT is required"
  print_usage
  exit 1
fi

generate
GENERATED_FILE=$(find "$TMP_DIR"/*.wav | head -n 1)

if [[ -z "$GENERATED_FILE" ]]; then
  echo "Generated file not found"
  exit 2
else
  name="${OUT:-NAME}"
  directory="${name// /_}"
  
  audio_file="$directory/audio.wav"
  transcript_file="$directory/transcript.txt"
  voice_file="$directory/voice.txt"
  top_p_file="$directory/top-p.txt"
  temperature_file="$directory/temperature.txt"

  mkdir -p "$name"
  mv "$GENERATED_FILE" "$audio_file"
  echo "$PROMPT" > "$transcript_file"
  echo "$INSTRUCT" > "$voice_file"
  echo "$TOP_P" > "$top_p_file"
  echo "$TEMPERATURE" > "$temperature_file"
fi
