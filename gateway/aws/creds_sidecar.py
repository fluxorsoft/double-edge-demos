"""Lets the door's Bedrock Guardrails layer use the EC2 instance profile, with no access keys anywhere.

OneDoorAI's Bedrock Guardrails adapter reads credentials from environment keys or from the ECS container-credentials
endpoint; it does not read the EC2 instance metadata service. This sidecar shares the door's network namespace, asks
the instance metadata service (IMDSv2) for the instance role's short-lived credentials, and serves them on
127.0.0.1:9911 in the ECS endpoint's shape. The door is told AWS_CONTAINER_CREDENTIALS_FULL_URI=http://127.0.0.1:9911/creds;
boto3 (LiteLLM's Bedrock calls) accepts the same loopback address. Credentials are fetched again before they expire.
"""
import json
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

IMDS = "http://169.254.169.254/latest"
_cache = {"body": None, "until": 0}


def imds(path, token):
    r = urllib.request.Request(f"{IMDS}{path}", headers={"X-aws-ec2-metadata-token": token})
    return urllib.request.urlopen(r, timeout=5).read().decode()


def credentials():
    if _cache["body"] and time.time() < _cache["until"]:
        return _cache["body"]
    t = urllib.request.Request(f"{IMDS}/api/token", method="PUT",
                               headers={"X-aws-ec2-metadata-token-ttl-seconds": "300"})
    token = urllib.request.urlopen(t, timeout=5).read().decode()
    role = imds("/meta-data/iam/security-credentials/", token).split()[0]
    c = json.loads(imds(f"/meta-data/iam/security-credentials/{role}", token))
    body = json.dumps({"AccessKeyId": c["AccessKeyId"], "SecretAccessKey": c["SecretAccessKey"], "Token": c["Token"],
                       "Expiration": c["Expiration"]}).encode()
    _cache.update(body=body, until=time.time() + 600)
    return body


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            body = credentials()
            self.send_response(200)
        except Exception as e:  # noqa: BLE001
            body = json.dumps({"error": type(e).__name__}).encode()
            self.send_response(500)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", 9911), Handler).serve_forever()
