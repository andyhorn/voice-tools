#!/usr/bin/env bash
set -u
shopt -s nullglob
cd "$(dirname "$0")/.."
status=0
for f in *.py *.sh; do
  line=$(head -n1 "$f")
  case "$line" in
    '#!/usr/bin/env '*|'#!/bin/bash'|'#!/bin/sh') ;;
    *) echo "FAIL: $f has shebang: $line"; status=1 ;;
  esac
done
[ $status -eq 0 ] && echo "PASS"
exit $status
