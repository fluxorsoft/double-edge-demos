#!/usr/bin/env bash
# Deletes everything up.sh made, then lists what is left (it must be nothing). Safe to run twice.
set -uo pipefail
. "$(dirname "$0")/env.sh"
echo "teardown start $(date -u +%FT%TZ)"
[ -f /tmp/dedge-tunnel.pid ] && kill "$(cat /tmp/dedge-tunnel.pid)" 2>/dev/null; rm -f /tmp/dedge-tunnel.pid
$G compute instances delete $VM --zone $ZONE --delete-disks all
echo "vm deleted $(date -u +%FT%TZ)"
$G compute firewall-rules delete $NAME-iap-ssh $NAME-deny-smtp
$G compute networks subnets delete $SUBNET --region $REGION
$G compute networks delete $NET
CLOUDSDK_API_ENDPOINT_OVERRIDES_MODELARMOR=https://modelarmor.$REGION.rep.googleapis.com/ $G model-armor templates delete $ARMOR_TEMPLATE --location $REGION
for role in roles/aiplatform.user roles/modelarmor.user; do
  $G projects remove-iam-policy-binding $PROJECT --member serviceAccount:$SA --role $role --condition None >/dev/null && echo "removed $role"
done
$G iam service-accounts delete $SA
rm -f "$KEY" "$KEY.pub"
echo "teardown end $(date -u +%FT%TZ)"
"$(dirname "$0")/list.sh"
