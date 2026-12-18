#!/usr/bin/env bash
# Lists anything left from the demo: by label, by name prefix, and the service account's roles. Empty means clean.
. "$(dirname "$0")/env.sh"
echo "== instances";        $G compute instances list --filter "labels.purpose=whitepaper-demo OR name~^$NAME" --format "value(name,zone,status)"
echo "== disks";            $G compute disks list --filter "name~^$NAME" --format "value(name,zone)"
echo "== firewall rules";   $G compute firewall-rules list --filter "name~^$NAME" --format "value(name)"
echo "== networks";         $G compute networks list --filter "name~^$NAME" --format "value(name)"
echo "== addresses";        $G compute addresses list --filter "name~^$NAME" --format "value(name)"
echo "== service accounts"; $G iam service-accounts list --filter "email~^$NAME" --format "value(email)"
echo "== role bindings";    $G projects get-iam-policy $PROJECT --flatten bindings[].members \
                              --filter "bindings.members~serviceAccount:$NAME" --format "value(bindings.role)"
echo "== Model Armor templates ($REGION)"; CLOUDSDK_API_ENDPOINT_OVERRIDES_MODELARMOR=https://modelarmor.$REGION.rep.googleapis.com/ $G model-armor templates list --location $REGION --format "value(name)" 2>&1 | sed 's#projects/[^/]*/#projects/<project>/#'
echo "== end of list"
