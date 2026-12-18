#!/usr/bin/env bash
# Creates everything for one run on Google Cloud: a network with one subnet and one firewall rule (SSH from IAP's range
# only), a service account with two roles, a Model Armor template, and one VM with Docker. Run from your machine with
# gcloud signed in. Prints UTC times for docs/spend.md.
set -euo pipefail
. "$(dirname "$0")/env.sh"
echo "start $(date -u +%FT%TZ)"
$G services enable compute.googleapis.com aiplatform.googleapis.com modelarmor.googleapis.com iap.googleapis.com

$G compute networks create $NET --subnet-mode custom
$G compute networks subnets create $SUBNET --network $NET --region $REGION --range 10.80.0.0/24 --enable-private-ip-google-access
# the only way in: SSH from Identity-Aware Proxy's range. Outbound mail ports are refused as a second guard (the demo
# has no mail server; the agent's send_email writes to a file).
$G compute firewall-rules create $NAME-iap-ssh --network $NET --direction INGRESS --allow tcp:22 \
  --source-ranges 35.235.240.0/20 --target-tags $NAME
$G compute firewall-rules create $NAME-deny-smtp --network $NET --direction EGRESS --action DENY \
  --rules tcp:25,tcp:465,tcp:587 --destination-ranges 0.0.0.0/0 --priority 900 --target-tags $NAME

$G iam service-accounts create $SA_NAME --display-name "Double Edge demo VM (delete after the run)"
sleep 10
for role in roles/aiplatform.user roles/modelarmor.user; do
  $G projects add-iam-policy-binding $PROJECT --member serviceAccount:$SA --role $role --condition None >/dev/null
  echo "granted $role"
done

# Model Armor: prompt injection and jailbreak (medium confidence and above) and basic sensitive data protection. The
# malicious URL filter is refused in europe-west2 ("Region 'europe-west2' does not support the requested capabilities:
# 'Malicious URI filter'", 18 December 2026). Regional templates need the regional endpoint. Made with your own sign-in,
# so the VM's account needs only the user role.
CLOUDSDK_API_ENDPOINT_OVERRIDES_MODELARMOR=https://modelarmor.$REGION.rep.googleapis.com/ \
$G model-armor templates create $ARMOR_TEMPLATE --location $REGION \
  --pi-and-jailbreak-filter-settings-enforcement enabled \
  --pi-and-jailbreak-filter-settings-confidence-level medium-and-above \
  --basic-config-filter-enforcement enabled \
  --labels purpose=whitepaper-demo

[ -f "$KEY" ] || ssh-keygen -t ed25519 -N "" -C dedge -f "$KEY" >/dev/null
$G compute instances create $VM --zone $ZONE --machine-type e2-standard-4 \
  --image-family debian-12 --image-project debian-cloud --boot-disk-size 50GB --boot-disk-type pd-balanced \
  --network $NET --subnet $SUBNET --service-account $SA --scopes cloud-platform --tags $NAME --labels $LABEL \
  --metadata enable-oslogin=FALSE,ssh-keys="dedge:$(cat "$KEY.pub")" \
  --metadata-from-file startup-script="$(dirname "$0")/startup.sh"
echo "vm created $(date -u +%FT%TZ)"
