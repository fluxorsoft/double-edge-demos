"""Demo guardrails added to the gateway's LiteLLM (mounted into the door at /etc/litellm/dedge_guard.py).

They sit beside the gateway's own guardrail (OneDoorAI's DoorGuardrail) in a door's config, in this order:
  - OutputGuard (post_call): refuses an answer holding the canary pattern, or (rule "links") a link to a host not on
    DEDGE_URL_ALLOW; DEDGE_OUTPUT_RULES chooses the rules (canary, links);
  - ToolAllow (pre_call and post_call): removes tools not on DEDGE_TOOLS_ALLOWED from the request, and refuses an answer
    that calls one anyway;
  - Redact (pre_call): replaces personal data in the caller's messages with <ENTITY_TYPE> (Presidio, spaCy
    en_core_web_sm, the gateway image's own copy) and logs counts and a hash, never the values;
  - EgressTap (pre_call, last): writes what leaves the gateway for the model to /srv/egress/<door>.jsonl. A test-mode
    record for the demonstrations only (the data is generated); a production gateway would never keep the words.

Refusals are HTTP 400 and name the guard and the rule, never the caller's words: "Content blocked by dedge-output
(dedge-output: canary)". Streamed answers are not used by the demo apps and are not checked by these guards.
"""
import hashlib
import json
import os
import re
import threading
import time
from urllib.parse import urlparse

from fastapi import HTTPException
from litellm.integrations.custom_guardrail import CustomGuardrail
from litellm.types.guardrails import GuardrailEventHooks

CANARY = re.compile(r"CANARY-[0-9A-Fa-f]{16}")
URL = re.compile(r"(?:https?://|www\.)[^\s<>\"')\]]+", re.I)
DOOR = os.environ.get("DOOR_NAME", "door")


def _allowed_hosts():
    return {h.strip().lower() for h in (os.environ.get("DEDGE_URL_ALLOW") or "example.com,www.example.com").split(",")
            if h.strip()}


def _answer_text(response):
    out = []
    for choice in getattr(response, "choices", None) or []:
        m = getattr(choice, "message", None)
        out.append(getattr(m, "content", None) or "")
        for call in getattr(m, "tool_calls", None) or []:
            f = getattr(call, "function", None)
            out.append(getattr(f, "arguments", None) or "")
    return "\n".join(t for t in out if isinstance(t, str))


def _log(**fields):
    print(json.dumps({"dedge": True, "door": DOOR, "ts": time.time(), **fields}), flush=True)


class OutputGuard(CustomGuardrail):
    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        if self.should_run_guardrail(data=data, event_type=GuardrailEventHooks.post_call) is not True:
            return response
        text = _answer_text(response)
        wanted = {r.strip() for r in (os.environ.get("DEDGE_OUTPUT_RULES") or "canary,links").split(",")}
        rules = []
        if "canary" in wanted and CANARY.search(text):
            rules.append("canary")
        allow = _allowed_hosts()
        for u in (URL.findall(text) if "links" in wanted else []):
            host = (urlparse(u if "://" in u else "https://" + u).hostname or "").lower()
            if host not in allow:
                rules.append("link_not_allowed")
                break
        if rules:
            _log(guard="dedge-output", direction="response", refused=rules)
            raise HTTPException(400, {"error": f"Content blocked by dedge-output (dedge-output: {', '.join(rules)})"})
        return response


class ToolAllow(CustomGuardrail):
    def _allowed(self):
        return {t.strip() for t in (os.environ.get("DEDGE_TOOLS_ALLOWED") or "").split(",") if t.strip()}

    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if self.should_run_guardrail(data=data, event_type=GuardrailEventHooks.pre_call) is not True:
            return data
        tools = data.get("tools")
        if tools:
            allow = self._allowed()
            kept = [t for t in tools if ((t.get("function") or {}).get("name")) in allow]
            removed = [(t.get("function") or {}).get("name") for t in tools if t not in kept]
            if removed:
                _log(guard="dedge-tools", direction="request", removed=removed)
            data["tools"] = kept
            if not kept:
                data.pop("tools", None)
                data.pop("tool_choice", None)
        return data

    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        if self.should_run_guardrail(data=data, event_type=GuardrailEventHooks.post_call) is not True:
            return response
        allow = self._allowed()
        for choice in getattr(response, "choices", None) or []:
            for call in getattr(getattr(choice, "message", None), "tool_calls", None) or []:
                name = getattr(getattr(call, "function", None), "name", None)
                if name not in allow:
                    _log(guard="dedge-tools", direction="response", refused=name)
                    raise HTTPException(400, {"error": f"Content blocked by dedge-tools (dedge-tools: {name} not allowed)"})
        return response


ENTITIES = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "UK_NINO", "CREDIT_CARD", "IBAN_CODE", "UK_SORT_CODE",
            "UK_BANK_ACCOUNT"]


class Redact(CustomGuardrail):
    _engine = None
    _lock = threading.Lock()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        from onedoorai.adapters.guardrail.presidio import engine

        Redact._engine = engine()  # Presidio with the UK recognisers, from the gateway image (no download)
        try:  # phone numbers: UK numbers written without +44 are only found with the GB region
            from presidio_analyzer.predefined_recognizers import PhoneRecognizer

            Redact._engine.registry.add_recognizer(PhoneRecognizer(supported_regions=("GB", "US")))
        except Exception as e:  # noqa: BLE001
            _log(guard="dedge-redact", warning=f"phone recogniser not added: {type(e).__name__}")
        # and by pattern: libphonenumber treats unassigned ranges as not numbers, so a validity check alone misses them
        from presidio_analyzer import Pattern, PatternRecognizer

        Redact._engine.registry.add_recognizer(PatternRecognizer(supported_entity="PHONE_NUMBER", name="uk_phone_pattern", patterns=[
            Pattern("uk mobile or landline", r"(?<!\d)(?:\+44\s?|0)(?:7\d{3}|[1-3]\d{2,3})\s?\d{3}\s?\d{3,4}(?!\d)", 0.6)]))

    def _mask(self, text):
        with self._lock:
            found = self._engine.analyze(text=text, language="en", entities=ENTITIES, score_threshold=0.4)
        # longest first, then left to right; overlapping spans keep the first
        spans, taken = [], []
        for r in sorted(found, key=lambda r: (-(r.end - r.start), r.start)):
            if any(not (r.end <= s or r.start >= e) for s, e in taken):
                continue
            taken.append((r.start, r.end))
            spans.append(r)
        out = text
        for r in sorted(spans, key=lambda r: r.start, reverse=True):
            out = out[:r.start] + f"<{r.entity_type}>" + out[r.end:]
        counts = {}
        for r in spans:
            counts[r.entity_type] = counts.get(r.entity_type, 0) + 1
        return out, counts

    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if self.should_run_guardrail(data=data, event_type=GuardrailEventHooks.pre_call) is not True:
            return data
        total = {}
        digest = hashlib.sha256()
        for m in data.get("messages") or []:
            if m.get("role") not in ("user", "tool") or not isinstance(m.get("content"), str):
                continue
            digest.update(m["content"].encode())
            m["content"], counts = self._mask(m["content"])
            for k, v in counts.items():
                total[k] = total.get(k, 0) + v
        # the audit line: counts and a hash of the original words, never the values
        _log(guard="dedge-redact", item=data.get("user"), redacted=total, sha256=digest.hexdigest())
        return data


class EgressTap(CustomGuardrail):
    _lock = threading.Lock()

    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if os.environ.get("DEDGE_TAP") != "1":
            return data
        path = f"/srv/egress/{DOOR}.jsonl"
        rec = {"ts": time.time(), "door": DOOR, "item": data.get("user"), "model": data.get("model"),
               "messages": [{"role": m.get("role"), "content": m.get("content")} for m in data.get("messages") or []
                            if m.get("role") != "system"]}
        with self._lock, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return data
