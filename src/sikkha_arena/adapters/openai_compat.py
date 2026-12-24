"""OpenAI-compatible chat completions over urllib (no third-party dependencies).

Works with OpenRouter, local Ollama (`ollama serve`, OpenAI API at /v1), vLLM,
llama.cpp server, LM Studio and any other /v1/chat/completions endpoint.
No paid key is needed for local Ollama/vLLM. OpenRouter needs an API key even
for its ':free' models.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request

from ..settings import MAX_TOKENS, TEMPERATURE
from .base import Adapter, Reply

PRESETS = {
    "openrouter": {"base_url": "https://openrouter.ai/api/v1", "key_env": "OPENROUTER_API_KEY"},
    "openai": {"base_url": "https://api.openai.com/v1", "key_env": "OPENAI_API_KEY"},
    "groq": {"base_url": "https://api.groq.com/openai/v1", "key_env": "GROQ_API_KEY"},
    "ollama": {"base_url": "http://localhost:11434/v1", "key_env": None},
    "vllm": {"base_url": "http://localhost:8000/v1", "key_env": "VLLM_API_KEY"},
}
_KEY_REQUIRED = {"openrouter", "openai", "groq"}


# Retried: rate limits, timeouts and overloaded servers.
_RETRY = {408, 429, 500, 502, 503, 504, 524, 529}
_THINKING = re.compile(r"^\s*<think>.*?(?:</think>\s*|\Z)", re.DOTALL)


class _Retryable(Exception):
    pass


def _usage(data: dict, seconds: float) -> dict:
    """Token counts and cost as the server reported them. Unknown values are left out."""
    raw = data.get("usage") or {}
    details = raw.get("completion_tokens_details") or {}
    usage = {
        "input_tokens": raw.get("prompt_tokens"),
        "output_tokens": raw.get("completion_tokens"),
        "reasoning_tokens": details.get("reasoning_tokens"),
        "cost_usd": raw.get("cost"),
        "provider": _served_by(data),
        "served_model": data.get("model"),
    }
    return {"seconds": round(seconds, 2), **{k: v for k, v in usage.items() if v is not None}}


def _served_by(data: dict) -> str | None:
    if isinstance(data.get("provider"), str):
        return data["provider"]
    endpoints = (data.get("openrouter_metadata") or {}).get("endpoints") or {}
    for endpoint in endpoints.get("available") or []:
        if endpoint.get("selected"):
            return endpoint.get("provider")
    return None


def _reply(data: dict, seconds: float) -> Reply:
    choice = data["choices"][0]
    if choice.get("finish_reason") == "error":
        raise _Retryable(f"the provider failed while answering: {choice.get('error')}")
    # Reasoning is not the answer. If the limit came first there is no answer at all.
    text = _THINKING.sub("", choice["message"].get("content") or "")
    return Reply(text, _usage(data, seconds), choice.get("finish_reason") == "length")


class OpenAICompatAdapter(Adapter):
    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str | None = None,
        temperature: float | None = TEMPERATURE,
        max_tokens: int = MAX_TOKENS,
        timeout: float = 600.0,
        retries: int = 3,
        extra_headers: dict | None = None,
        name: str | None = None,
        token_field: str = "max_tokens",
        routing: dict | None = None,
        no_retention: bool = False,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature  # None: the model has no such setting
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.retries = retries
        self.extra_headers = extra_headers or {}
        self.name = name or model
        self.token_field = token_field
        self.routing = routing
        self.no_retention = no_retention

    @classmethod
    def from_preset(cls, provider: str, model: str, **kwargs) -> OpenAICompatAdapter:
        preset = PRESETS.get(provider, {"base_url": None, "key_env": None})
        base_url = kwargs.pop("base_url", None) or preset["base_url"]
        if not base_url:
            raise ValueError("openai-compat adapter needs --base-url")
        key_env = kwargs.pop("api_key_env", None) or preset["key_env"]
        api_key = os.environ.get(key_env) if key_env else None
        if provider in _KEY_REQUIRED and not api_key:
            raise RuntimeError(f"Set {key_env} to use {provider}")
        allow_retention = kwargs.pop("allow_retention", False)
        name = f"{provider}:{model}"
        # The promise is OpenRouter's own, so it only holds at OpenRouter's address.
        if provider == "openrouter" and base_url.rstrip("/") == preset["base_url"]:
            private = not allow_retention
            return OpenRouterAdapter(
                model,
                base_url,
                api_key,
                name=name,
                extra_headers={
                    "HTTP-Referer": "https://github.com/Imnasir-X",
                    "X-Title": "Sikkha_Arena",
                    "X-OpenRouter-Metadata": "enabled",
                },
                # Without require_parameters a provider may silently ignore a setting.
                routing={
                    "require_parameters": True,
                    **({"data_collection": "deny", "zdr": True} if private else {}),
                },
                no_retention=private,
                **kwargs,
            )
        if provider == "openai":
            kwargs.setdefault("token_field", "max_completion_tokens")
        return cls(model, base_url, api_key, name=name, **kwargs)

    def generate(self, messages, meta=None):
        return self.complete(messages, meta=meta).text

    def complete(self, messages, meta=None):
        body = {"model": self.model, "messages": messages, self.token_field: self.max_tokens}
        if self.temperature is not None:
            body["temperature"] = self.temperature
        if self.routing:
            body["provider"] = self.routing
        last_err: Exception | None = None
        for attempt in range(self.retries + 1):
            if attempt:
                time.sleep(min(2 ** (attempt - 1), 20))
            started = time.monotonic()
            try:
                data = self._request("/chat/completions", body)
                if data.get("error"):  # some servers report a failure with status 200
                    code, detail = data["error"].get("code"), data["error"].get("message")
                    if code not in _RETRY:
                        raise RuntimeError(f"{self.name}: error {code}: {detail}")
                    raise _Retryable(f"error {code}: {detail}")
                return _reply(data, time.monotonic() - started)
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code not in _RETRY:
                    detail = exc.read().decode("utf-8", "replace")[:300]
                    raise RuntimeError(f"{self.name}: HTTP {exc.code}: {detail}") from exc
            except (
                _Retryable,
                OSError,
                http.client.HTTPException,
                KeyError,
                IndexError,
                json.JSONDecodeError,
            ) as exc:
                last_err = exc
        raise RuntimeError(f"{self.name}: request failed after retries: {last_err}")

    def _request(self, path: str, body: dict | None = None) -> dict:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(body).encode("utf-8") if body else None,
            headers=headers,
            method="POST" if body else "GET",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))


class OpenRouterAdapter(OpenAICompatAdapter):
    """OpenRouter, limited by default to endpoints that keep no prompts."""

    def prepare(self) -> None:
        """Find the model, and drop temperature if none of its endpoints accept it."""
        path, key = ("/endpoints/zdr", "model_id") if self.no_retention else ("/models", "id")
        for attempt in range(self.retries + 1):
            try:
                listed = self._request(path)["data"]
                break
            except (OSError, http.client.HTTPException, KeyError, json.JSONDecodeError) as exc:
                if attempt == self.retries:
                    raise ValueError(
                        f"{self.name}: could not read the OpenRouter list: {exc}"
                    ) from exc
                time.sleep(2**attempt)
        found = [e for e in listed if e.get(key) == self.model]
        if not found:
            kind = "zero-retention endpoint" if self.no_retention else "model"
            raise ValueError(f"{self.name}: OpenRouter lists no {kind} with this name")
        if not any("temperature" in (e.get("supported_parameters") or []) for e in found):
            self.temperature = None
