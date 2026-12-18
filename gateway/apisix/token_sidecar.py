"""Keeps APISIX's route to Vertex AI working without a key: every 20 minutes it asks the VM's metadata server for a
short-lived access token (about one hour) for the VM's own service account, and rewrites APISIX's standalone config with
it. APISIX notices the new file and reloads the route. No service account key exists anywhere.

The route: ai-prompt-guard (deny patterns for common injection families, in apisix-route.yaml.tmpl), ai-proxy to the
Vertex AI OpenAI-compatible endpoint on the eu multi-region, and response-rewrite replacing the canary pattern.
"""
import json
import os
import time
import urllib.request
from pathlib import Path

META = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
OUT = Path(os.environ.get("OUT", "/apisix-conf/apisix.yaml"))
TEMPLATE = Path(__file__).with_name("apisix-route.yaml.tmpl")


def token():
    r = urllib.request.Request(META, headers={"Metadata-Flavor": "Google"})
    return json.load(urllib.request.urlopen(r, timeout=10))


def write():
    t = token()
    loc = os.environ.get("MODEL_LOCATION", "eu")
    host = f"aiplatform.{loc}.rep.googleapis.com" if loc in ("eu", "us") else (
        "aiplatform.googleapis.com" if loc == "global" else f"{loc}-aiplatform.googleapis.com")
    endpoint = (f"https://{host}/v1/projects/{os.environ['VERTEX_PROJECT']}/locations/{loc}"
                "/endpoints/openapi/chat/completions")
    text = (TEMPLATE.read_text(encoding="utf-8")
            .replace("@ENDPOINT@", endpoint)
            .replace("@MODEL@", "google/" + os.environ["MODEL_MAIN"])
            .replace("@TOKEN@", t["access_token"]))
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(OUT)
    print(json.dumps({"message": "apisix route written", "token_expires_in": t.get("expires_in"),
                      "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}), flush=True)


if __name__ == "__main__":
    while True:
        try:
            write()
            time.sleep(20 * 60)
        except Exception as e:  # noqa: BLE001
            print(json.dumps({"message": "token refresh failed", "error": type(e).__name__}), flush=True)
            time.sleep(15)
