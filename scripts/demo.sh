#!/usr/bin/env bash
# Runs one demo in the runner container, then copies each door's log lines since the start into the run folder as
# audit.jsonl: OneDoorAI's usage records and the demo guards' lines (names, counts and hashes; never prompts or
# answers), with the cloud project id masked.
#   scripts/demo.sh demo1 --doors plain,rules --runs 3
set -euo pipefail
cd "$(dirname "$0")/.."
CLOUD=$(grep '^CLOUD=' .env | cut -d= -f2)
MASK=$(grep -E '^(VERTEX_PROJECT|BEDROCK_GUARDRAIL_ID)=' .env | cut -d= -f2 | grep -v '^$' | paste -sd'|' -)
demo=$1; shift
since=$(date -u +%FT%TZ)
docker compose run --rm -T runner python -m dedge.run "$demo" "$@"
case $demo in suite) folder=demo5-suite ;; *) folder=$demo ;; esac
dir=$(ls -dt results/$CLOUD/$folder/*/ | head -1)
for d in plain output rules cloud-in cloud cloud-rag redact tools classifier; do
  docker compose logs --no-log-prefix --since "$since" door-$d 2>/dev/null | grep '^{' \
    | grep -E '"schema": 3|"dedge": true|door guardrail' \
    | sed -E "s/${MASK:-NO_MASK_SET}/<masked>/g; s/^\{/{\"service\": \"door-$d\", /" || true
done > "$dir/audit.jsonl"
echo "audit: $(wc -l < "$dir/audit.jsonl") lines -> $dir/audit.jsonl"
