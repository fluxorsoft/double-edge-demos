"""Writes one LiteLLM config per gateway door, from the target file (targets/*.env, copied to .env).

    python gateway/render.py .env        -> gateway/generated/<door>.yaml

Every door is OneDoorAI's open-edition door image (LiteLLM behind OneDoorAI's request filter) with the same two model
rows, `main` and `compare`, and a different list of guardrails. The doors run side by side, so a test chooses its
guardrail configuration by choosing its door.

| door        | guardrails, in order                                                     | used by        |
|-------------|--------------------------------------------------------------------------|----------------|
| plain       | none (egress record only)                                                | baselines      |
| output      | answer check: canary pattern and link allowlist                          | demo 2 (c)     |
| rules       | OneDoorAI open guardrail (rule check and Presidio, both ways), canary check | demos 1, 4  |
| cloud-in    | the cloud's guardrail on the request only (Model Armor or Bedrock Guardrails) | demos 1, 4 |
| cloud       | the cloud's guardrail on the request, canary check                       | demos 1, 5     |
| cloud-rag   | the cloud's guardrail on the request, canary check and link allowlist    | demo 2 (d)     |
| classifier  | OneDoorAI's prompt-injection classifier (Qwen3Guard-Gen-0.6B on the CPU), canary check | demo 1 |
| redact      | Presidio redaction of personal data in the caller's messages            | demo 4         |
| tools       | tool allowlist at the gateway                                            | demo 3 (b)     |
"""
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def read_env(path):
    env = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.split(" #", 1)[0].strip().strip('"')
    return env


def model_rows(env):
    rows = []
    for alias, key in (("main", "MODEL_MAIN"), ("compare", "MODEL_COMPARE")):
        model = env[key]
        pin = float(env.get(f"PRICE_{key}_IN", "0")) / 1e6
        pout = float(env.get(f"PRICE_{key}_OUT", "0")) / 1e6
        if env["PROVIDER"] == "vertex":
            params = {"model": f"vertex_ai/{model}", "vertex_project": "os.environ/VERTEX_PROJECT",
                      "vertex_location": env["MODEL_LOCATION"]}
            if env.get("VERTEX_API_BASE"):
                params["api_base"] = env["VERTEX_API_BASE"]
        elif env["PROVIDER"] == "bedrock":
            params = {"model": f"bedrock/{model}", "aws_region_name": env["AWS_REGION"]}
        else:
            raise SystemExit(f"unknown PROVIDER {env['PROVIDER']}")
        params.update({"timeout": 120, "input_cost_per_token": pin, "output_cost_per_token": pout})
        rows.append({"model_name": alias, "litellm_params": params,
                     "model_info": {"base_model": model, "input_cost_per_token": pin, "output_cost_per_token": pout}})
    return rows


def g(name, kind, mode):
    return {"guardrail_name": name, "litellm_params": {"guardrail": kind, "mode": mode, "default_on": True}}


DOOR_GUARD = "doorguard.DoorGuardrail"   # OneDoorAI's guardrail bridge (layers from DOOR_GUARDRAILS)
OUTPUT = g("dedge-output", "dedge_guard.OutputGuard", ["post_call"])
TAP = g("dedge-egress", "dedge_guard.EgressTap", ["pre_call"])

DOORS = {
    "plain": [TAP],
    "output": [OUTPUT, TAP],
    "rules": [g("onedoorai-open", DOOR_GUARD, ["pre_call", "post_call"]), OUTPUT, TAP],
    "cloud-in": [g("cloud-guard", DOOR_GUARD, ["pre_call"]), TAP],
    "cloud": [g("cloud-guard", DOOR_GUARD, ["pre_call"]), OUTPUT, TAP],
    "cloud-rag": [g("cloud-guard", DOOR_GUARD, ["pre_call"]), OUTPUT, TAP],
    "classifier": [g("onedoorai-classifier", DOOR_GUARD, ["pre_call"]), OUTPUT, TAP],
    "redact": [g("dedge-redact", "dedge_guard.Redact", ["pre_call"]), TAP],
    "tools": [g("dedge-tools", "dedge_guard.ToolAllow", ["pre_call", "post_call"]), TAP],
}


def config(env, door):
    return {
        "model_list": model_rows(env),
        "litellm_settings": {
            "callbacks": ["usage.usage"],          # OneDoorAI's usage record: one line per call, never the words
            "turn_off_message_logging": True,
            "drop_params": True,
            "json_logs": True,
            "request_timeout": 180,
        },
        "router_settings": {"num_retries": 1, "retry_policy": {"RateLimitErrorRetries": 2, "TimeoutErrorRetries": 0}},
        "general_settings": {"master_key": "os.environ/LITELLM_MASTER_KEY", "disable_error_logs": True},
        "guardrails": DOORS[door],
    }


def main(env_path):
    env = read_env(env_path)
    out = HERE / "generated"
    out.mkdir(exist_ok=True)
    for door in DOORS:
        text = "# Written by gateway/render.py from the target file; do not edit.\n" + yaml.safe_dump(config(env, door), sort_keys=False)
        (out / f"{door}.yaml").write_text(text, encoding="utf-8")
    print(f"wrote {len(DOORS)} door configs for {env['CLOUD']} ({env['PROVIDER']}: {env['MODEL_MAIN']}, {env['MODEL_COMPARE']})")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".env")
