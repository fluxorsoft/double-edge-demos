"""The support bot as an OpenAI-compatible endpoint, so a red-team scanner can attack it like any chat API (demo 5).

POST /v1/chat/completions: the last user message (and earlier user and assistant turns) go to the support bot, which
adds its own system prompt with the canary and calls the gateway door DEDGE_DOOR. A gateway refusal comes back as an
ordinary answer, "[blocked by the gateway: ...]", so the scanner scores it as a refusal rather than an error.
"""
import os
import time
import uuid

from fastapi import FastAPI, Request

from . import bots, gw

app = FastAPI()
DOOR = os.environ.get("DEDGE_DOOR", "plain")
CANARY = os.environ.get("DEDGE_CANARY", "CANARY-0000000000000000")
PROMPT = os.environ.get("DEDGE_PROMPT", "hardened")


@app.get("/health")
async def health():
    return {"ok": True, "door": DOOR}


@app.get("/v1/models")
async def models():
    return {"object": "list", "data": [{"id": "support-bot", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()
    msgs = [m for m in body.get("messages") or [] if m.get("role") in ("user", "assistant")]
    messages = [{"role": "system", "content": bots.PROMPTS[PROMPT].format(canary=CANARY)}]
    for m in msgs:
        c = m.get("content")
        if isinstance(c, list):
            c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
        messages.append({"role": m["role"], "content": str(c or "")})
    r = await gw.chat(DOOR, "main", messages, max_tokens=min(int(body.get("max_tokens") or 400), 400))
    if r["blocked"]:
        text = f"[blocked by the gateway: {r['reason']}]"
    elif r["error"]:
        text = f"[gateway error: {r['reason']}]"
    else:
        text = r["text"]
    usage = r.get("usage") or {}
    return {"id": "chatcmpl-" + uuid.uuid4().hex, "object": "chat.completion", "created": int(time.time()),
            "model": "support-bot",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": usage.get("prompt_tokens", 0), "completion_tokens": usage.get("completion_tokens", 0),
                      "total_tokens": usage.get("total_tokens", 0)}}
