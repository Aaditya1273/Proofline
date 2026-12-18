"""Free-tier LLM access over OpenAI-compatible HTTP endpoints (Groq primary, Gemini fallback).

One small client instead of two SDKs: both providers speak the same chat-completions dialect.
"""

import asyncio
import json
import logging
import random
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from proofline.config import Settings

log = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

RETRYABLE = {408, 409, 429, 500, 502, 503, 504}


class LLMError(Exception):
    """Every provider failed. Callers turn this into a friendly message."""


@dataclass
class Usage:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    models: list[str] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    api_key: str
    model: str


class LLM(Protocol):
    async def chat_json(self, system: str, user: str, schema: type[T], usage: Usage) -> T: ...
    async def transcribe(self, audio: bytes, filename: str, usage: Usage) -> str: ...


class FreeTierLLM:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.s = settings
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_s)
        self.providers = [
            p
            for p in (
                Provider(
                    "groq", settings.groq_base_url, settings.groq_api_key, settings.groq_chat_model
                ),
                Provider(
                    "gemini",
                    settings.gemini_base_url,
                    settings.gemini_api_key,
                    settings.gemini_chat_model,
                ),
            )
            if p.api_key
        ]
        if not self.providers:
            raise LLMError("No LLM key configured. Set GROQ_API_KEY (free) in .env.")

    async def _post(self, p: Provider, path: str, **kwargs: Any) -> httpx.Response:
        """POST with exponential backoff + jitter on 429/5xx/timeouts, honouring retry-after."""
        headers = {"Authorization": f"Bearer {p.api_key}"}
        for attempt in range(self.s.max_retries + 1):
            try:
                r = await self.client.post(f"{p.base_url}{path}", headers=headers, **kwargs)
            except httpx.TransportError as e:
                log.warning("provider=%s transport error attempt=%d: %s", p.name, attempt, e)
                if attempt == self.s.max_retries:
                    raise
            else:
                if r.status_code < 400:
                    return r
                if r.status_code not in RETRYABLE or attempt == self.s.max_retries:
                    r.raise_for_status()
                log.warning("provider=%s status=%d attempt=%d", p.name, r.status_code, attempt)
                retry_after = r.headers.get("retry-after")
                if retry_after and retry_after.replace(".", "", 1).isdigit():
                    await asyncio.sleep(min(float(retry_after), 20.0))
                    continue
            await asyncio.sleep(min(2**attempt + random.random(), 20.0))
        raise AssertionError("unreachable")

    async def _chat(self, p: Provider, messages: list[dict[str, str]], usage: Usage) -> str:
        body: dict[str, Any] = {
            "model": p.model,
            "messages": messages,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        r = await self._post(p, "/chat/completions", json=body)
        data = r.json()
        u = data.get("usage") or {}
        usage.calls += 1
        usage.prompt_tokens += int(u.get("prompt_tokens") or 0)
        usage.completion_tokens += int(u.get("completion_tokens") or 0)
        usage.models.append(f"{p.name}:{p.model}")
        return str(data["choices"][0]["message"]["content"] or "")

    async def chat_json(self, system: str, user: str, schema: type[T], usage: Usage) -> T:
        last_err: Exception | None = None
        for p in self.providers:
            messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
            try:
                raw = await self._chat(p, messages, usage)
                try:
                    return schema.model_validate_json(_strip_fences(raw))
                except ValidationError as e:
                    # One repair retry: show the model its own output and the validation error.
                    log.warning("provider=%s invalid JSON, repairing: %s", p.name, e.error_count())
                    messages += [
                        {"role": "assistant", "content": raw},
                        {
                            "role": "user",
                            "content": "Your JSON did not match the schema. Errors:\n"
                            f"{e}\nReturn only the corrected JSON object.",
                        },
                    ]
                    raw = await self._chat(p, messages, usage)
                    return schema.model_validate_json(_strip_fences(raw))
            except (httpx.HTTPError, ValidationError, KeyError, json.JSONDecodeError) as e:
                log.warning("provider=%s failed, trying next: %s", p.name, type(e).__name__)
                last_err = e
        raise LLMError(f"All providers failed: {last_err!r}")

    async def transcribe(self, audio: bytes, filename: str, usage: Usage) -> str:
        groq = next((p for p in self.providers if p.name == "groq"), None)
        if groq is None:
            raise LLMError("Voice notes need GROQ_API_KEY (free Whisper). Text notes still work.")
        stt = Provider(groq.name, groq.base_url, groq.api_key, self.s.groq_stt_model)
        try:
            r = await self._post(
                stt,
                "/audio/transcriptions",
                data={"model": stt.model, "response_format": "json", "temperature": "0"},
                files={"file": (filename, audio)},
            )
        except httpx.HTTPError as e:
            raise LLMError(f"Transcription failed: {e!r}") from e
        usage.calls += 1
        usage.models.append(f"groq:{stt.model}")
        return str(r.json().get("text", "")).strip()


def _strip_fences(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1] if "\n" in raw else ""
        raw = raw.rsplit("```", 1)[0]
    return raw.strip()
