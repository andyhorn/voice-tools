#!/bin/bash
# Each value-taking flag given as the last argument must print usage and exit 1.

cd "$(dirname "$0")/.." || exit 1

fail=0
check() {
  local script=$1 flag=$2 err rc
  err=$(bash "./$script" "$flag" 2>&1 >/dev/null)
  rc=$?
  if [[ $rc -ne 1 || "$err" != *"usage:"* || "$err" == *"unbound"* ]]; then
    echo "FAIL: $script $flag (rc=$rc): $err"
    fail=1
  else
    echo "ok: $script $flag"
  fi
}

for f in -n --name -v --voice -p --prompt -o --out --temperature --top-p; do
  check generate_voice.sh "$f"
done
for f in -p --prompt -v --voice -o --out --temperature --top-p; do
  check use_voice.sh "$f"
done
exit $fail
