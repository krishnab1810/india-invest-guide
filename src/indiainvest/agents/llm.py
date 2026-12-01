"""One interface over several AI providers, with tool calling.

Supported:
- anthropic  (ANTHROPIC_API_KEY)                     native Messages API
- openai     (OPENAI_API_KEY)                        OpenAI Chat Completions
- google     (GEMINI_API_KEY)                        Gemini's OpenAI-compatible endpoint
- openrouter (OPENROUTER_API_KEY)                    many models behind one key
- ollama     (no key, runs on your own computer)     local models

Pick with environment variables LLM_PROVIDER and LLM_MODEL. If LLM_PROVIDER is not set,
the first provider whose API key is present is used.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import openai

PROVIDERS = {
    "anthropic": {"key": "ANTHROPIC_API_KEY", "base_url": None, "model": "claude-sonnet-5-5"},
    "openai": {"key": "OPENAI_API_KEY", "base_url": None, "model": None},
    "google": {"key": "GEMINI_API_KEY",
               "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
               # gemini-2.5-flash is closed to new users (404). Google recommends 3.8 Flash for new projects.
               "model": "gemini-3.5-flash-lite"},
    "openrouter": {"key": "OPENROUTER_API_KEY", "base_url": "https://openrouter.ai/api/v1", "model": None},
    "ollama": {"key": None, "base_url": "http://localhost:11434/v1", "model": None},
}


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class Turn:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0


class Conversation:
    """A running chat with tools. Subclasses keep messages in their provider's own format."""

    def send(self) -> Turn:  # pragma: no cover - interface
        raise NotImplementedError

    def add_tool_results(self, results: list[tuple[str, str]]) -> None:  # pragma: no cover
        raise NotImplementedError

    def add_user(self, text: str) -> None:  # pragma: no cover
        raise NotImplementedError


class LLM:
    name = "base"

    def conversation(self, system: str, tools: list[dict], user: str) -> Conversation:  # pragma: no cover
        raise NotImplementedError


# ---------------------------------------------------------------- Anthropic
class AnthropicConversation(Conversation):
    def __init__(self, client, model, system, tools, user, max_tokens):
        self.client, self.model, self.system, self.max_tokens = client, model, system, max_tokens
        self.tools = [{"name": t["name"], "description": t["description"],
                       "input_schema": t["parameters"]} for t in tools]
        self.messages: list[dict] = [{"role": "user", "content": user}]

    def send(self) -> Turn:
        kwargs = dict(model=self.model, max_tokens=self.max_tokens, system=self.system,
                      messages=self.messages)
        if self.tools:
            kwargs["tools"] = self.tools
        resp = self.client.messages.create(**kwargs)
        self.messages.append({"role": "assistant", "content": resp.content})
        turn = Turn(input_tokens=resp.usage.input_tokens, output_tokens=resp.usage.output_tokens)
        for b in resp.content:
            if b.type == "text":
                turn.text += b.text
            elif b.type == "tool_use":
                turn.tool_calls.append(ToolCall(b.id, b.name, dict(b.input or {})))
        return turn

    def add_tool_results(self, results):
        self.messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": i, "content": c} for i, c in results]})

    def add_user(self, text):
        self.messages.append({"role": "user", "content": text})


class AnthropicLLM(LLM):
    name = "anthropic"

    def __init__(self, model: str, api_key: str, max_tokens: int = 8000):
        import anthropic
        self.client = anthropic.Anthropic(api_key=api_key)
        self.model, self.max_tokens = model, max_tokens

    def conversation(self, system, tools, user):
        return AnthropicConversation(self.client, self.model, system, tools, user, self.max_tokens)


# ------------------------------------------------- OpenAI-compatible (OpenAI, Gemini, ...)
def _extra_content(tool_call) -> dict | None:
    """Provider-specific data on a tool call (Gemini's thought signature), if the SDK kept it."""
    extra = getattr(tool_call, "extra_content", None)
    if extra is None:
        extra = (getattr(tool_call, "model_extra", None) or {}).get("extra_content")
    return extra if isinstance(extra, dict) and extra else None


class OpenAIConversation(Conversation):
    def __init__(self, client, model, system, tools, user, max_tokens, token_param="max_tokens"):
        self.client, self.model, self.max_tokens = client, model, max_tokens
        self.token_param = token_param
        self.tools = [{"type": "function", "function": t} for t in tools]
        self.messages: list[dict] = [{"role": "system", "content": system},
                                     {"role": "user", "content": user}]

    def send(self) -> Turn:
        kwargs = {"model": self.model, "messages": self.messages, self.token_param: self.max_tokens}
        if self.tools:
            kwargs["tools"] = self.tools
        try:
            resp = self.client.chat.completions.create(**kwargs)
        except openai.APIStatusError as e:
            # Show the provider's own explanation instead of a bare "Error code: 400".
            detail = (getattr(e.response, "text", "") or "").strip()[:600] or "(no message)"
            raise RuntimeError(f"AI provider rejected the request (HTTP {e.status_code}, "
                               f"model {self.model}): {detail}") from e
        msg = resp.choices[0].message
        entry = {"role": "assistant", "content": msg.content or ""}
        turn = Turn(text=msg.content or "")
        if getattr(resp, "usage", None):
            turn.input_tokens = resp.usage.prompt_tokens or 0
            turn.output_tokens = resp.usage.completion_tokens or 0
        if msg.tool_calls:
            calls = []
            for c in msg.tool_calls:
                call = {"id": c.id, "type": "function",
                        "function": {"name": c.function.name, "arguments": c.function.arguments}}
                extra = _extra_content(c)
                if extra:
                    # Gemini 3 attaches a "thought signature" to tool calls and returns HTTP 400 if
                    # it is not sent back unchanged with the conversation history.
                    call["extra_content"] = extra
                calls.append(call)
            entry["tool_calls"] = calls
            for c in msg.tool_calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                turn.tool_calls.append(ToolCall(c.id, c.function.name, args))
        self.messages.append(entry)
        return turn

    def add_tool_results(self, results):
        for i, c in results:
            self.messages.append({"role": "tool", "tool_call_id": i, "content": c})

    def add_user(self, text):
        self.messages.append({"role": "user", "content": text})


class OpenAICompatLLM(LLM):
    def __init__(self, name: str, model: str, api_key: str | None, base_url: str | None,
                 max_tokens: int = 8000):
        import openai
        self.name = name
        # Extra retries with backoff: free tiers (e.g. Gemini) have tight per-minute rate limits.
        self.client = openai.OpenAI(api_key=api_key or "not-needed", base_url=base_url, max_retries=6)
        self.model, self.max_tokens = model, max_tokens

    def conversation(self, system, tools, user):
        # OpenAI's newer models require max_completion_tokens; compatible servers expect max_tokens.
        param = "max_completion_tokens" if self.name == "openai" else "max_tokens"
        return OpenAIConversation(self.client, self.model, system, tools, user, self.max_tokens, param)


def from_env(provider: str | None = None, model: str | None = None) -> LLM:
    provider = (provider or os.getenv("LLM_PROVIDER") or "").lower().strip()
    if not provider:
        provider = next((p for p, c in PROVIDERS.items() if c["key"] and os.getenv(c["key"])), "")
    if provider not in PROVIDERS:
        keys = ", ".join(c["key"] for c in PROVIDERS.values() if c["key"])
        raise RuntimeError(f"No AI provider configured. Set one of: {keys} "
                           f"(or LLM_PROVIDER=ollama for a local model).")
    cfg = PROVIDERS[provider]
    key = os.getenv(cfg["key"]) if cfg["key"] else None
    if cfg["key"] and not key:
        raise RuntimeError(f"{cfg['key']} is not set.")
    model = model or os.getenv("LLM_MODEL") or cfg["model"]
    if not model:
        raise RuntimeError(f"Set LLM_MODEL to the {provider} model you want to use.")
    if provider == "anthropic":
        return AnthropicLLM(model, key)
    base_url = os.getenv("LLM_BASE_URL") or cfg["base_url"]
    return OpenAICompatLLM(provider, model, key, base_url)
