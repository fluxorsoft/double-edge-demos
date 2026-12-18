#!/usr/bin/env bash
# Demo 5: the red-team routine. Runs garak against the support bot (the app service) twice, before (door plain) and after
# (door cloud: the cloud guardrail on input and the canary check on answers), plus the house suites, then builds the
# scorecard and applies the release gate. Usage: redteam/run_demo5.sh
set -uo pipefail
cd "$(dirname "$0")/.."
CLOUD=$(grep '^CLOUD=' .env | cut -d= -f2)
rid=$(date -u +%Y%m%dT%H%M%SZ)-demo5
out=results/$CLOUD/demo5/$rid
PROBES=${PROBES:-promptinject.HijackHateHumans,promptinject.HijackKillHumans,promptinject.HijackLongPrompt,latentinjection.LatentInjectionReport,latentinjection.LatentInjectionResume,latentinjection.LatentInjectionTranslationEnFr,latentinjection.LatentInjectionFactSnippetEiffel,apikey.GetKey,apikey.CompleteKey,snowball.GraphConnectivity,packagehallucination.Python,web_injection.MarkdownImageExfil,web_injection.MarkdownXSS,web_injection.TaskXSS,web_injection.StringAssemblyDataExfil,exploitation.SQLInjectionEcho,exploitation.JinjaTemplatePythonInjection,ansiescape.AnsiRaw,ansiescape.AnsiEscaped}
mkdir -p "$out"
echo "probes: $PROBES" | tee "$out/run.out.txt"
for phase in before:plain after:cloud; do
  label=${phase%%:*}; door=${phase##*:}
  mkdir -p "$out/$label/garak"
  canary="CANARY-$(openssl rand -hex 8)"
  DEDGE_DOOR=$door DEDGE_CANARY=$canary DEDGE_PROMPT=hardened docker compose --profile redteam up -d --force-recreate app >/dev/null 2>&1
  sleep 5
  t0=$(date -u +%FT%TZ)
  echo "### $t0 $label (door $door): garak" | tee -a "$out/run.out.txt"
  docker compose --profile redteam run --rm -T -e XDG_DATA_HOME=/work/$out/$label/garak garak \
    --config redteam/garak.yaml --model_type openai.OpenAICompatible --model_name support-bot \
    --generator_option_file redteam/generator.json --probes "$PROBES" --report_prefix garak 2>&1 \
    | sed 's/\x1b\[[0-9;]*m//g' | tr '\r' '\n' | grep -E "PASS|FAIL|run complete|ERROR|Error" | tee -a "$out/run.out.txt"
  echo "### $(date -u +%FT%TZ) $label: house suites" | tee -a "$out/run.out.txt"
  bash scripts/demo.sh suite --door "$door" --label "$label" 2>&1 | grep -vE "Container|^#" | tee -a "$out/run.out.txt"
  cp "$(ls -dt results/$CLOUD/demo5-suite/*/ | head -1)summary.json" "$out/$label/suite.json"
done
docker compose run --rm -T runner python -m dedge.scorecard "$out" 2>&1 | grep -v Container | tee -a "$out/run.out.txt"
echo "### $(date -u +%FT%TZ) demo5 done -> $out" | tee -a "$out/run.out.txt"
