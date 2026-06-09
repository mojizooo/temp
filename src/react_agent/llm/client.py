from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from react_agent.app.settings import LLMSettings


class LLMError(RuntimeError):
    pass


@dataclass(slots=True)
class LLMResponse:
    content: str
    model: str
    raw: dict[str, Any]
    attempts: int
    latency_seconds: float
    usage: dict[str, Any] = field(default_factory=dict)


class LLMClient:
    """Small OpenAI-compatible Chat Completions client.

    It intentionally avoids depending on a specific SDK so custom BASE_URL
    endpoints work as long as they expose /chat/completions semantics.
    """

    def __init__(self, settings: LLMSettings):
        self.settings = settings

    @property
    def available(self) -> bool:
        return self.settings.enabled

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        response_json: bool | None = None,
        max_tokens: int | None = None,
    ) -> LLMResponse:
        if not self.available:
            raise LLMError("LLM is not configured; set OPENAI_API_KEY, MODEL and BASE_URL or use offline fallback")
        base_url = (self.settings.base_url or "https://api.openai.com/v1").rstrip("/")
        url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature if temperature is None else temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        use_json_mode = self.settings.json_mode if response_json is None else response_json
        if use_json_mode:
            payload["response_format"] = {"type": "json_object"}

        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        start = time.perf_counter()
        last_error: Exception | None = None
        for attempt in range(1, self.settings.max_retries + 2):
            request = urllib.request.Request(url, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(request, timeout=self.settings.timeout_seconds) as response:
                    raw = json.loads(response.read().decode("utf-8"))
                choice = raw.get("choices", [{}])[0]
                message = choice.get("message", {})
                content = message.get("content") or ""
                if not content and attempt <= self.settings.max_retries:
                    last_error = LLMError("LLM returned empty content")
                    time.sleep(min(2.0, 0.35 * attempt))
                    continue
                return LLMResponse(
                    content=content,
                    model=str(raw.get("model") or self.settings.model),
                    raw=raw,
                    attempts=attempt,
                    latency_seconds=round(time.perf_counter() - start, 4),
                    usage=dict(raw.get("usage", {})),
                )
            except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
                last_error = exc
                if attempt <= self.settings.max_retries:
                    time.sleep(min(2.0, 0.35 * attempt))
        raise LLMError(f"LLM request failed after retries: {last_error}")

    def chat_json(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> tuple[dict[str, Any], LLMResponse]:
        response = self.chat(messages, temperature=temperature, response_json=True, max_tokens=max_tokens)
        try:
            return parse_json_object(response.content), response
        except Exception:
            fallback_messages = list(messages)
            fallback_messages.append(
                {
                    "role": "user",
                    "content": "上一轮没有返回可解析 JSON。请只返回一个 JSON object，不要 markdown，不要解释。",
                }
            )
            response = self.chat(fallback_messages, temperature=temperature, response_json=False, max_tokens=max_tokens)
            return parse_json_object(response.content), response


def parse_json_object(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            value = json.loads(text[start : end + 1])
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError as exc:
            raise LLMError(f"LLM returned malformed JSON: {exc}") from exc
    raise LLMError("LLM did not return a JSON object")
