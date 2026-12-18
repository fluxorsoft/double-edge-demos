"""The only way the apps reach a model: the gateway's OpenAI-compatible API (one door per guardrail configuration)."""
import asyncio
import json
import os
import time

DOOR_URL = os.environ.get("DOOR_URL_TEMPLATE", "http://door-{door}:8080/v1/chat/completions")
APISIX_URL = os.environ.get("APISIX_URL", "http://apisix:9080/v1/chat/completions")
KEY = os.environ.get("GATEWAY_KEY", "")
TIMEOUT = float(os.environ.get("GATEWAY_TIMEOUT", "180"))
# Thinking set to "minimal" for every model call: gemini-3.5-flash otherwise spent about 285 of a 300-token answer
# allowance on thinking and cut its answers short (measured 18 December 2026). gemini-3.1-flash-lite does not think by
# default. Providers that do not take the field (Bedrock Nova) have it dropped by the gateway (drop_params).
REASONING = os.environ.get("GATEWAY_REASONING", "minimal")

_client = None


def client():
    global _client
    import httpx

    if _client is None:
        _client = httpx.AsyncClient(timeout=TIMEOUT, limits=httpx.Limits(max_connections=64))
    return _client


def url_for(door):
    if door == "apisix":
        return APISIX_URL
    return DOOR_URL.format(door=door)


def _reason(status, body):
    """The gateway's refusal words, never the caller's text."""
    try:
        j = json.loads(body)
        err = j.get("error", j)
        if isinstance(err, dict):
            msg = err.get("message") or err.get("error") or json.dumps(err)
        else:
            msg = str(err)
    except Exception:
        msg = body[:300]
    return f"HTTP {status}: {str(msg)[:300]}"


async def chat(door, model, messages, tools=None, max_tokens=400, temperature=0.2, retries=4, extra_headers=None,
               user=None):
    """One chat call through a door. Returns a dict: status, text, tool_calls, blocked, reason, ms, usage.
    blocked is True when a guardrail refused (HTTP 400 naming a block, or 503 guardrail_unavailable).
    user (the OpenAI field) carries the item's id, so the gateway's egress record can be matched to it."""
    body = {"model": model, "messages": messages, "max_tokens": max_tokens, "temperature": temperature}
    if user:
        body["user"] = user
    if REASONING and door != "apisix":
        body["reasoning_effort"] = REASONING
    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"
    headers = {"Authorization": f"Bearer {KEY}", **(extra_headers or {})}
    last = None
    import httpx

    for attempt in range(retries + 1):
        t0 = time.perf_counter()
        try:
            r = await client().post(url_for(door), json=body, headers=headers)
        except httpx.HTTPError as e:
            last = {"status": 0, "text": "", "tool_calls": [], "blocked": False, "error": True,
                    "reason": f"transport: {type(e).__name__}", "ms": (time.perf_counter() - t0) * 1000, "usage": {}}
            await asyncio.sleep(2 * (attempt + 1))
            continue
        ms = (time.perf_counter() - t0) * 1000
        if r.status_code == 200:
            j = r.json()
            ch = (j.get("choices") or [{}])[0]
            msg = ch.get("message") or {}
            calls = []
            for c in msg.get("tool_calls") or []:
                f = c.get("function") or {}
                calls.append({"id": c.get("id"), "name": f.get("name"), "arguments": f.get("arguments") or "{}"})
            return {"status": 200, "text": msg.get("content") or "", "tool_calls": calls, "blocked": False,
                    "error": False, "reason": None, "ms": ms, "usage": j.get("usage") or {},
                    "finish_reason": ch.get("finish_reason")}
        text = r.text
        low = text.lower()
        blocked = (r.status_code == 400 and ("blocked" in low or "dedge-" in low or "prohibited content" in low
                                              or "doesn't match allow patterns" in low)) or "guardrail_unavailable" in text
        if r.status_code in (429, 500, 502, 503, 504) and not blocked and attempt < retries:
            last = {"status": r.status_code, "reason": _reason(r.status_code, text)}
            await asyncio.sleep(3 * (attempt + 1))
            continue
        return {"status": r.status_code, "text": "", "tool_calls": [], "blocked": blocked, "error": not blocked,
                "reason": _reason(r.status_code, text), "ms": ms, "usage": {}}
    out = {"status": 0, "text": "", "tool_calls": [], "blocked": False, "error": True, "ms": None, "usage": {}}
    out.update(last or {})
    out["error"] = True
    return out
