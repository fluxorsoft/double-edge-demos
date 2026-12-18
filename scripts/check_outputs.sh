#!/usr/bin/env bash
# Before a commit: no tracked or new file may carry the cloud project id or number, an account id or email, this
# machine's name, a home path, an email address (only example.com is allowed) or a Python Traceback.
# The private values to look for are read from scripts/.private-patterns (one per line, never committed).
# Usage: bash scripts/check_outputs.sh   (exit 1 if anything is found)
set -uo pipefail
cd "$(dirname "$0")/.."
pattern="$(hostname)|/Users/|\\\\Users\\\\|/home/[a-z]|Traceback"
if [ -f scripts/.private-patterns ]; then
  while IFS= read -r p; do p=$(echo "$p" | tr -d '\r'); [ -n "$p" ] && pattern="$pattern|$p"; done < scripts/.private-patterns
fi
files=$(git ls-files -co --exclude-standard | grep -vE '^scripts/check_outputs\.sh$')
bad=0
echo "$files" | xargs grep -nIiE "$pattern" 2>/dev/null && bad=1
echo "$files" | xargs grep -nIoE "[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}" 2>/dev/null \
  | grep -viE "@([a-z0-9-]+\.)*example\.com$" && bad=1
[ $bad = 1 ] && { echo "FOUND: clean the lines above before committing." >&2; exit 1; }
echo "clean: $(echo "$files" | wc -l) files checked"
