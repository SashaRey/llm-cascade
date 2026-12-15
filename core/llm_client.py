"""OpenAI-совместимый клиент чат-комплетций на стандартной библиотеке.

Без внешних зависимостей: urllib + json. Возвращает контент, usage от
провайдера и латентность; при ошибке сети/API — результат с error,
чтобы вызывающий код мог перейти на заглушку.
"""

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional

from core.contracts import UsageSource


@dataclass
class LLMResult:
    content: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    cached_input_tokens: int
    latency_ms: int
    usage_source: UsageSource
    success: bool = True
    error: Optional[str] = None


def chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    messages: list,
    timeout_s: float = 60.0,
    max_tokens: int = 1024,
    temperature: float = 0.0,
) -> LLMResult:
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as response:
            data = json.loads(response.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"] or ""
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError) as exc:
        latency_ms = int((time.perf_counter() - start) * 1000)
        print(f"⛔ Ошибка API ({model}): {exc}")
        return LLMResult(
            content="",
            model=model,
            prompt_tokens=0,
            completion_tokens=0,
            cached_input_tokens=0,
            latency_ms=latency_ms,
            usage_source=UsageSource.UNAVAILABLE,
            success=False,
            error=str(exc),
        )

    latency_ms = int((time.perf_counter() - start) * 1000)
    usage = data.get("usage") or {}
    prompt_tokens = int(usage.get("prompt_tokens", 0))
    completion_tokens = int(usage.get("completion_tokens", 0))
    cached_tokens = int(
        (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    )

    return LLMResult(
        content=content,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cached_input_tokens=cached_tokens,
        latency_ms=latency_ms,
        usage_source=UsageSource.PROVIDER if usage else UsageSource.ESTIMATED,
    )
