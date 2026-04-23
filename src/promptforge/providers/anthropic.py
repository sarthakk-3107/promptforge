"""Anthropic provider. Wraps the official SDK into the promptforge Response contract."""

from __future__ import annotations

import os
import time
from typing import Any

from anthropic import Anthropic

from promptforge.providers.base import Provider, Response

# Pricing per 1M tokens. Update as Anthropic announces new models/prices.
_PRICING: dict[str, tuple[float, float]] = {
    "claude-haiku-4-5": (1.00, 5.00),
    "claude-sonnet-4-5": (3.00, 15.00),
    "claude-opus-4-5": (15.00, 75.00),
}


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, api_key: str | None = None, client: Anthropic | None = None) -> None:
        self._client = client or Anthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
        )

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
        t0 = time.perf_counter()
        resp = self._client.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system or "",
            messages=[{"role": "user", "content": prompt}],
            **kwargs,
        )
        latency_ms = (time.perf_counter() - t0) * 1000

        text = resp.content[0].text if resp.content else ""
        tokens_in = resp.usage.input_tokens
        tokens_out = resp.usage.output_tokens

        return Response(
            text=text,
            model=model,
            provider=self.name,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            cost_usd=self.estimate_cost(model, tokens_in, tokens_out),
            latency_ms=latency_ms,
            raw=resp.model_dump() if hasattr(resp, "model_dump") else None,
        )

    def estimate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        # Match by prefix so "claude-sonnet-4-5-20250929" still hits "claude-sonnet-4-5".
        for key, (in_rate, out_rate) in _PRICING.items():
            if model.startswith(key):
                return (tokens_in * in_rate + tokens_out * out_rate) / 1_000_000
        return 0.0
