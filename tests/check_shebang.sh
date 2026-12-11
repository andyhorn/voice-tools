#!/usr/bin/env bash
# Fails if any script's shebang is a machine-specific absolute path.
set -u
cd "$(dirname "$0")/.."
status=0
for f in split-words.py generate_voice.sh use_voice.sh; do
  line=$(head -n1 "$f")
  case "$line" in
    '#!/usr/bin/env '*|'#!/bin/bash'|'#!/bin/sh') ;;
    *) echo "FAIL: $f has shebang: $line"; status=1 ;;
  esac
done
[ $status -eq 0 ] && echo "PASS"
exit $status
