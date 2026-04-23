"""OpenAI provider. Wraps the official SDK into the promptforge Response contract."""

from __future__ import annotations

import os
import time
from typing import Any

from openai import OpenAI

from promptforge.providers.base import Provider, Response

# Pricing per 1M tokens (as of late 2025 — update as needed).
# Source: https://openai.com/api/pricing/
_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "gpt-4.1": (2.00, 8.00),
}


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, api_key: str | None = None, client: OpenAI | None = None) -> None:
        self._client = client or OpenAI(api_key=api_key or os.environ.get("OPENAI_API_KEY"))

    def complete(
        self,
        prompt: str,
        *,
        model: str,
        max_tokens: int = 1024,
        temperature: float = 0.0,
        system: str | None = None,
        **kwargs: Any,
    ) -> Response:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        t0 = time.perf_counter()
        resp = self._client.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )
        latency_ms = (time.perf_counter() - t0) * 1000

        usage = resp.usage
        tokens_in = usage.prompt_tokens if usage else 0
        tokens_out = usage.completion_tokens if usage else 0

        return Response(
            text=resp.choices[0].message.content or "",
            model=model,
            provider=self.name,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self.estimate_cost(model, tokens_in, tokens_out),
            latency_ms=latency_ms,
            raw=resp.model_dump() if hasattr(resp, "model_dump") else None,
        )

    def estimate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        if model not in _PRICING:
            return 0.0
        in_rate, out_rate = _PRICING[model]
        return (tokens_in * in_rate + tokens_out * out_rate) / 1_000_000
