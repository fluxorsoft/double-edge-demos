#!/bin/bash
# VM startup (Debian 12): Docker Engine and the Compose plugin from Docker's own repository.
set -e
if ! command -v docker >/dev/null; then
  apt-get update -q && apt-get install -y -q ca-certificates curl git python3-yaml
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian bookworm stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -q && apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-compose-plugin docker-buildx-plugin
  for u in dedge admin; do id "$u" >/dev/null 2>&1 && usermod -aG docker "$u"; done; true
fi
touch /var/run/dedge-ready
