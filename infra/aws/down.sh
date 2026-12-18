#!/usr/bin/env bash
# Deletes everything up.sh made, then lists what is left (it must be nothing). Safe to run twice.
set -uo pipefail
. "$(dirname "$0")/env.sh"
[ -f "$STATE/ids.env" ] && . "$STATE/ids.env"
[ -f "$STATE/guardrail.env" ] && . "$STATE/guardrail.env"
echo "teardown start $(date -u +%FT%TZ)"
if [ -n "${ID:-}" ]; then
  $A ec2 terminate-instances --instance-ids $ID >/dev/null && $A ec2 wait instance-terminated --instance-ids $ID
  echo "instance terminated $(date -u +%FT%TZ)"
fi
$A ec2 delete-key-pair --key-name $NAME-key
[ -n "${SG:-}" ] && $A ec2 delete-security-group --group-id $SG
$A iam remove-role-from-instance-profile --instance-profile-name $ROLE --role-name $ROLE
$A iam delete-instance-profile --instance-profile-name $ROLE
$A iam delete-role-policy --role-name $ROLE --policy-name $NAME-bedrock
$A iam delete-role --role-name $ROLE
[ -n "${BEDROCK_GUARDRAIL_ID:-}" ] && $A bedrock delete-guardrail --guardrail-identifier $BEDROCK_GUARDRAIL_ID
rm -f "$KEY" "$KEY.pub"; rm -rf "$STATE"
echo "teardown end $(date -u +%FT%TZ)"
"$(dirname "$0")/list.sh"
