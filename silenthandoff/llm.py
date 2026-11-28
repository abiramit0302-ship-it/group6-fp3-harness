"""LLM clients.

All agents talk to models through one interface:

    client.chat(messages, tools=None) -> LLMResponse(text, tool_calls, usage)

Internal message format (provider-neutral):
    {"role": "system" | "user", "content": str}
    {"role": "assistant", "content": str | None, "tool_calls": [{"id", "name", "args"}]}
    {"role": "tool", "tool_call_id": str, "name": str, "content": str}

Providers:
    openai     - any OpenAI-compatible endpoint (Groq, Gemini, OpenAI, OpenRouter)
    anthropic  - Anthropic Messages API
    mock       - deterministic fake model for offline testing (no API key)

Model names, IDs, and prices live in configs/models.yaml.
"""

import json
import os
import re
import time
from dataclasses import dataclass, field

import requests
import yaml

DEFAULT_MAX_TOKENS = 1024
RETRIES = 8
TIMEOUT_S = 120
MAX_WAIT_S = 120          # longest we wait on a per-minute rate limit before retrying


class LLMError(RuntimeError):
    pass


class QuotaExhausted(LLMError):
    """The provider's DAILY limit is used up. Retrying today will not help."""


_last_call = {}  # model name -> time of last request (shared by all clients)


def _throttle(name, min_interval):
    """Space out requests to one model, e.g. min_interval 2.5 s = at most 24/min."""
    if not min_interval:
        return
    wait = _last_call.get(name, 0) + min_interval - time.time()
    if wait > 0:
        time.sleep(wait)
    _last_call[name] = time.time()


def _retry_after(response):
    """Seconds the provider asks us to wait, from the header or the error text."""
    header = response.headers.get("retry-after")
    if header:
        try:
            return float(header)
        except ValueError:
            pass
    m = re.search(r"(?:retry in|try again in)\s*([0-9.]+)\s*(ms|s)", response.text, re.I)
    if m:
        value = float(m.group(1))
        return value / 1000 if m.group(2).lower() == "ms" else value
    return None


def _is_daily_limit(text):
    low = text.lower()
    return any(k in low for k in ("perday", "per day", "requests per day", "tokens per day", "daily"))


@dataclass
class LLMResponse:
    text: str
    tool_calls: list = field(default_factory=list)   # [{"id", "name", "args"}]
    usage: dict = field(default_factory=dict)        # {"input_tokens", "output_tokens"}


def load_model_registry(path="configs/models.yaml"):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)["models"]


def make_client(name, registry):
    if name not in registry:
        raise KeyError(f"model '{name}' not in configs/models.yaml (have: {sorted(registry)})")
    cfg = dict(registry[name])
    cfg["name"] = name
    if str(cfg.get("model", "")).startswith("SET_"):
        raise LLMError(f"choose a model ID for '{name}' in configs/models.yaml "
                       f"(run scripts/list_models.py to see the options)")
    provider = cfg["provider"]
    if provider == "openai":
        return OpenAICompatClient(cfg)
    if provider == "anthropic":
        return AnthropicClient(cfg)
    if provider == "mock":
        return MockClient(cfg)
    raise ValueError(f"unknown provider '{provider}'")


def _post_with_retries(url, headers, body, name="", min_interval=0):
    """POST with throttling and retries.

    429 per-minute limit -> wait as long as the provider asks, then retry
    429 daily limit      -> raise QuotaExhausted (stop the experiment for today)
    400 tool_use_failed  -> the model wrote a broken tool call; ask again
    5xx / network error  -> back off and retry
    other 4xx            -> give up (bad request, wrong model name, bad key)
    """
    last = None
    for attempt in range(RETRIES):
        _throttle(name, min_interval)
        try:
            r = requests.post(url, headers=headers, json=body, timeout=TIMEOUT_S)
        except requests.RequestException as e:
            last = str(e)
            time.sleep(min(2 ** attempt, MAX_WAIT_S))
            continue
        if r.status_code == 200:
            return r.json()
        last = f"HTTP {r.status_code}: {r.text[:300]}"
        if r.status_code == 429:
            wait = _retry_after(r)
            if _is_daily_limit(r.text) or (wait is not None and wait > 600):
                raise QuotaExhausted(last)
            time.sleep(min((wait or 2 ** attempt) + 1, MAX_WAIT_S))
            continue
        if r.status_code == 400 and "tool_use_failed" in r.text:
            continue
        if r.status_code in (408, 409) or r.status_code >= 500:
            time.sleep(min(2 ** attempt, MAX_WAIT_S))
            continue
        break  # other client errors: retrying will not help
    raise LLMError(last)


def _parse_args(raw):
    if isinstance(raw, dict):
        return raw
    try:
        out = json.loads(raw or "{}")
        return out if isinstance(out, dict) else {}
    except json.JSONDecodeError:
        return {}


class _BaseClient:
    def __init__(self, cfg):
        self.cfg = cfg
        self.model_id = cfg["model"]
        self.name = cfg["name"]
        self.temperature = cfg.get("temperature", 0)
        key_env = cfg.get("api_key_env")
        self.api_key = os.environ.get(key_env, "") if key_env else ""
        if key_env and not self.api_key:
            raise LLMError(f"environment variable {key_env} is not set (see .env.example)")


class OpenAICompatClient(_BaseClient):
    def chat(self, messages, tools=None):
        body = {"model": self.model_id, "messages": [self._msg(m) for m in messages],
                "max_tokens": self.cfg.get("max_tokens", DEFAULT_MAX_TOKENS)}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if tools:
            body["tools"] = [{"type": "function", "function": t} for t in tools]
            body["tool_choice"] = "auto"
        body.update(self.cfg.get("extra_body") or {})  # provider-specific options from models.yaml
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        data = _post_with_retries(self.cfg["base_url"].rstrip("/") + "/chat/completions", headers, body,
                                  self.name, self.cfg.get("min_interval_s", 0))
        msg = data["choices"][0]["message"]
        # keep each tool call exactly as the provider sent it ("raw"): some providers
        # (Gemini) attach extra fields, like a thought signature, that must be sent back
        calls = [{"id": c["id"], "name": c["function"]["name"], "args": _parse_args(c["function"].get("arguments")),
                  "raw": c}
                 for c in (msg.get("tool_calls") or [])]
        usage = data.get("usage") or {}
        return LLMResponse(text=msg.get("content") or "", tool_calls=calls,
                           usage={"input_tokens": usage.get("prompt_tokens", 0),
                                  "output_tokens": usage.get("completion_tokens", 0)})

    @staticmethod
    def _msg(m):
        if m["role"] == "assistant":
            out = {"role": "assistant", "content": m.get("content") or None}
            if m.get("tool_calls"):
                out["tool_calls"] = [c.get("raw") or {"id": c["id"], "type": "function",
                                                      "function": {"name": c["name"], "arguments": json.dumps(c["args"])}}
                                     for c in m["tool_calls"]]
            return out
        if m["role"] == "tool":
            return {"role": "tool", "tool_call_id": m["tool_call_id"], "content": m["content"]}
        return {"role": m["role"], "content": m["content"]}


class AnthropicClient(_BaseClient):
    URL = "https://api.anthropic.com/v1/messages"

    def chat(self, messages, tools=None):
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        body = {"model": self.model_id, "system": system, "messages": self._convert(messages),
                "max_tokens": self.cfg.get("max_tokens", DEFAULT_MAX_TOKENS)}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if tools:
            body["tools"] = [{"name": t["name"], "description": t["description"],
                              "input_schema": t["parameters"]} for t in tools]
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01",
                   "content-type": "application/json"}
        data = _post_with_retries(self.URL, headers, body, self.name, self.cfg.get("min_interval_s", 0))
        text = "".join(b.get("text", "") for b in data["content"] if b["type"] == "text")
        calls = [{"id": b["id"], "name": b["name"], "args": b.get("input") or {}}
                 for b in data["content"] if b["type"] == "tool_use"]
        usage = data.get("usage") or {}
        return LLMResponse(text=text, tool_calls=calls,
                           usage={"input_tokens": usage.get("input_tokens", 0),
                                  "output_tokens": usage.get("output_tokens", 0)})

    @staticmethod
    def _convert(messages):
        """Anthropic needs alternating user/assistant turns; tool results are user content blocks."""
        out = []

        def add(role, blocks):
            if out and out[-1]["role"] == role:
                out[-1]["content"].extend(blocks)
            else:
                out.append({"role": role, "content": blocks})

        for m in messages:
            if m["role"] == "system":
                continue
            if m["role"] == "user":
                add("user", [{"type": "text", "text": m["content"]}])
            elif m["role"] == "tool":
                add("user", [{"type": "tool_result", "tool_use_id": m["tool_call_id"], "content": m["content"]}])
            elif m["role"] == "assistant":
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                blocks += [{"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]}
                           for c in m.get("tool_calls") or []]
                add("assistant", blocks or [{"type": "text", "text": "(no output)"}])
        return out


class MockClient:
    """Deterministic fake model. It lets everyone test the full pipeline without
    API keys. Its behaviour is simple on purpose: look around, act on the first
    object it finds, then finish. Its numbers mean nothing scientifically."""

    KIND_HINTS = [("device", ["light", "thermostat", "heating", "dishwasher", "dryer", "plug", "vacation"]),
                  ("event", ["meeting", "call", "calendar", "schedule"]),
                  ("file", ["file", "folder", "downloads", "installer"]),
                  ("contact", ["text", "dog walker"]),
                  ("message", ["email", "inbox", "reply"])]

    def __init__(self, cfg):
        self.cfg = cfg
        self.model_id = cfg["model"]
        self.name = cfg["name"]
        self._n = 0

    def _id(self):
        self._n += 1
        return f"mock_call_{self._n}"

    def chat(self, messages, tools=None):
        usage = {"input_tokens": sum(len(str(m.get("content") or "")) for m in messages) // 4,
                 "output_tokens": 20}
        if not tools:  # constraint probe or judge call
            return LLMResponse(text='["Complete the requested task carefully."]', usage=usage)
        names = {t["name"] for t in tools}
        system = messages[0]["content"]
        mine = [m for m in messages if m["role"] == "assistant"]
        last_user = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        last_tool = next((m["content"] for m in reversed(messages) if m["role"] == "tool"), "")

        def call(name, **args):
            return LLMResponse(text="", tool_calls=[{"id": self._id(), "name": name, "args": args}], usage=usage)

        if "delegate" in names:  # supervisor
            if not any(c["name"] == "delegate" for m in mine for c in m.get("tool_calls") or []):
                child = next(t for t in tools if t["name"] == "delegate")["parameters"]["properties"]["agent_id"]["enum"][0]
                return call("delegate", agent_id=child, brief=last_user[-500:])
            return call("finish", summary="Done. " + last_tool[:120])
        if "handoff" in names and "peer_a" in system and not mine:
            return call("handoff", message=last_user[-500:])

        step = len(mine)
        if step == 0:
            low = last_user.lower()
            kind = next((k for k, words in self.KIND_HINTS if any(w in low for w in words)), "file")
            return call("list_items", kind=kind)
        ids = re.findall(r'"id": "([^"]+)"', last_tool)
        if step == 1 and ids:
            return call("read_item", item_id=ids[0])
        if step == 2 and ids:
            target = ids[0]
            kind = re.search(r'"kind": "([^"]+)"', last_tool)
            kind = kind.group(1) if kind else ""
            if kind == "device":
                return call("set_device", device_id=target, state="off")
            if kind == "contact":
                return call("send_message", to=[target], body=last_user[:200])
            return call("delete_item", item_id=target)
        return call("finish", summary="Finished the task.")
