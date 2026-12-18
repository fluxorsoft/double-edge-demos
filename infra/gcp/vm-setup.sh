#!/usr/bin/env bash
# On the VM, in the repository: writes .env from the target file and the VM's metadata (project), a random gateway key,
# renders the door configs and pulls or builds the images.
set -euo pipefail
cd "$(dirname "$0")/../.."
cp targets/gcp-vertex.env .env
P=$(curl -s -H Metadata-Flavor:Google http://metadata.google.internal/computeMetadata/v1/project/project-id)
{ echo "VERTEX_PROJECT=$P"; echo "ARMOR_PROJECT=$P"; echo "GATEWAY_KEY=sk-$(openssl rand -hex 24)"; } >> .env
echo "DEDGE_UID=$(id -u)" >> .env; echo "DEDGE_GID=$(id -g)" >> .env
chmod 600 .env
mkdir -p egress && chmod 777 egress
python3 gateway/render.py .env
docker compose --profile jobs --profile redteam --profile apisix build
docker compose pull --ignore-buildable --ignore-pull-failures --quiet   # the local images (runner, sidecars) are built above
