#!/usr/bin/env bash
# On the EC2 instance, in the repository: writes .env from the target file, the guardrail's id (guardrail.env, copied
# from infra/aws/.state by you) and a random gateway key; renders the door configs; builds and pulls the images.
set -euo pipefail
cd "$(dirname "$0")/../.."
cp targets/aws-bedrock.env .env
cat guardrail.env >> .env
{ echo "GATEWAY_KEY=sk-$(openssl rand -hex 24)"; echo "COMPOSE_FILE=compose.yaml:compose.aws.yaml"; } >> .env
echo "DEDGE_UID=$(id -u)" >> .env; echo "DEDGE_GID=$(id -g)" >> .env
chmod 600 .env
mkdir -p egress && chmod 777 egress
python3 gateway/render.py .env
docker compose --profile jobs build
docker compose pull --ignore-buildable --ignore-pull-failures --quiet   # the local images (runner, sidecars) are built above
