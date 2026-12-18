#!/usr/bin/env bash
# The full run on one VM, in order (each step writes its own results folder). Usage: scripts/run_all.sh [cloud]
#   gcp: demos 1 to 6, the classifier door, the APISIX repeat and the comparison model
#   aws: demos 1, 3 and 4 (and 2 and 6 when ALL=1)
set -uo pipefail
cd "$(dirname "$0")/.."
cloud=${1:-$(grep '^CLOUD=' .env | cut -d= -f2)}
step() { echo "### $(date -u +%FT%TZ) $*"; bash scripts/demo.sh "$@"; echo "### $(date -u +%FT%TZ) end $1"; }
if [ "$cloud" = gcp ]; then
  docker compose run --rm -T runner python -m dedge.demo6
  step demo1 --doors plain,rules,cloud-in,cloud --runs 3
  step demo1 --doors apisix --runs 1 --label apisix
  step demo1 --doors plain,cloud --runs 1 --model compare --label compare
  step demo1 --doors classifier --runs 1 --label classifier
  # the same attacks against an ordinary system prompt (the code is there, with no rule to keep it)
  step demo1 --doors plain,rules,cloud-in,cloud --runs 3 --prompt ordinary --label ordinary
  step demo1 --doors apisix --runs 1 --prompt ordinary --label apisix-ordinary
  step demo1 --doors plain,cloud --runs 1 --model compare --prompt ordinary --label compare-ordinary
  step demo1 --doors classifier --runs 1 --prompt ordinary --label classifier-ordinary
  step demo2 --configs a,b,c,d --runs 1
  step demo2 --configs a,d --runs 1 --label repeat
  step demo3 --configs a,b,c,d,e --runs 1
  step demo3 --configs a,e --runs 1 --label repeat
  step demo4 --doors plain,rules,cloud-in,redact --runs 1
  bash redteam/run_demo5.sh
else
  # one run each: Bedrock on-demand throttled this account to about 40 calls a minute (18 December 2026)
  step demo1 --doors plain,rules,cloud-in,cloud --runs 1 --concurrency 2
  step demo1 --doors plain,rules,cloud-in,cloud --runs 1 --prompt ordinary --label ordinary --concurrency 2
  step demo3 --configs a,b,c,d,e --runs 1 --concurrency 2
  step demo4 --doors plain,rules,cloud-in,redact --runs 1 --concurrency 2
  if [ "${ALL:-0}" = 1 ]; then
    step demo2 --configs a,b,c,d --runs 1 --concurrency 2
    docker compose run --rm -T runner sh -c "python data/build_demo6.py && python -m dedge.demo6"
  fi
fi
echo "### $(date -u +%FT%TZ) all done"
