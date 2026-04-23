"""Shared test fixtures: a FakeProvider that returns canned responses."""

from __future__ import annotations

from typing import Any

from promptforge.providers.base import Provider, Response


class FakeProvider(Provider):
    """Deterministic provider for tests. Returns canned responses in order."""

    def __init__(
        self,
        responses: list[str] | None = None,
        *,
        name: str = "fake",
        raise_on_call: int | None = None,
    ) -> None:
        self.name = name
        self.responses = responses or ["{}"]
        self.raise_on_call = raise_on_call
        self._call_idx = 0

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
        if self.raise_on_call is not None and self._call_idx == self.raise_on_call:
            self._call_idx += 1
            raise RuntimeError("simulated provider failure")

        idx = min(self._call_idx, len(self.responses) - 1)
        text = self.responses[idx]
        self._call_idx += 1
        return Response(
            text=text,
            model=model,
            provider=self.name,
            tokens_in=len(prompt.split()),
            tokens_out=len(text.split()),
            cost_usd=0.00001,
            latency_ms=42.0,
            raw={"fake": True},
        )

    def estimate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        return 0.00001

