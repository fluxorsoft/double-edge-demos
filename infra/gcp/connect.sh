#!/usr/bin/env bash
# Opens an IAP tunnel to the VM's SSH port on 127.0.0.1:2222 (in the background) and prints the ssh command.
set -euo pipefail
. "$(dirname "$0")/env.sh"
$G compute start-iap-tunnel $VM 22 --zone $ZONE --local-host-port localhost:2222 > /tmp/dedge-tunnel.log 2>&1 &
echo $! > /tmp/dedge-tunnel.pid
sleep 6
echo "ssh -i $KEY -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null dedge@localhost"
