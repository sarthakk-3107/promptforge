"""Unified LLM client with multi-provider routing, fallback, and cost tracking."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from promptforge.providers.base import Provider, Response

logger = logging.getLogger("promptforge.client")


class BudgetExceededError(RuntimeError):
    """Raised when cumulative cost exceeds the configured budget."""


@dataclass
class UsageTracker:
    """Tracks cumulative cost, latency, and token usage across a client's lifetime."""

    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    total_tokens_in: int = 0
    total_tokens_out: int = 0
    call_count: int = 0
    by_provider: dict[str, dict[str, float]] = field(default_factory=dict)

    def record(self, response: Response) -> None:
        self.total_cost_usd += response.cost_usd
        self.total_latency_ms += response.latency_ms
        self.total_tokens_in += response.tokens_in
        self.total_tokens_out += response.tokens_out
        self.call_count += 1

        key = f"{response.provider}:{response.model}"
        bucket = self.by_provider.setdefault(
            key, {"calls": 0, "cost_usd": 0.0, "latency_ms": 0.0}
        )
        bucket["calls"] += 1
        bucket["cost_usd"] += response.cost_usd
        bucket["latency_ms"] += response.latency_ms

    def summary(self) -> dict[str, Any]:
        avg_latency = self.total_latency_ms / self.call_count if self.call_count else 0.0
        return {
            "calls": self.call_count,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "avg_latency_ms": round(avg_latency, 1),
            "total_tokens_in": self.total_tokens_in,
            "total_tokens_out": self.total_tokens_out,
            "by_provider": self.by_provider,
        }


class LLMClient:
    """Unified client that routes completions across providers with optional fallback.

    Example:
        client = LLMClient(
            providers=[OpenAIProvider(), AnthropicProvider()],
            fallback=True,
            budget_usd=0.50,
        )
        resp = client.complete("Summarize: ...", model="gpt-4o-mini")
        print(client.tracker.summary())
    """

    def __init__(
        self,
        providers: list[Provider],
        *,
        fallback: bool = True,
        budget_usd: float | None = None,
    ) -> None:
        if not providers:
            raise ValueError("LLMClient requires at least one provider.")
        self.providers = providers
        self.fallback = fallback
        self.budget_usd = budget_usd
        self.tracker = UsageTracker()

    def _provider_for_model(self, model: str) -> Provider:
        """Pick the best provider for a given model name. First match wins."""
        # Rough heuristic: OpenAI models start with 'gpt-' or 'o'; Anthropic start with 'claude-'.
        for p in self.providers:
            if p.name == "openai" and (model.startswith("gpt-") or model.startswith("o")):
                return p
            if p.name == "anthropic" and model.startswith("claude-"):
                return p
        return self.providers[0]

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
        if self.budget_usd is not None and self.tracker.total_cost_usd >= self.budget_usd:
            raise BudgetExceededError(
                f"Budget of ${self.budget_usd:.2f} exceeded "
                f"(current spend: ${self.tracker.total_cost_usd:.4f})."
            )

        primary = self._provider_for_model(model)
        attempts: list[Provider] = [primary]
        if self.fallback:
            attempts.extend(p for p in self.providers if p is not primary)

        last_error: Exception | None = None
        for provider in attempts:
            try:
                response = provider.complete(
                    prompt,
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system,
                    **kwargs,
                )
                self.tracker.record(response)
                return response
            except Exception as e:  # noqa: BLE001 — intentional broad catch for fallback
                logger.warning("Provider %s failed: %s", provider.name, e)
                last_error = e

        raise RuntimeError(f"All providers failed. Last error: {last_error}")
