"""Abstract provider interface. All concrete providers return a unified Response."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass
class Response:
    """Normalized response from any LLM provider."""

    text: str
    model: str
    provider: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: float
    raw: dict[str, Any] | None = None

    @property
    def total_tokens(self) -> int:
        return self.tokens_in + self.tokens_out


class Provider(ABC):
    """Base class for all LLM providers."""

    name: str = "base"

    @abstractmethod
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
        """Run a completion and return a normalized Response."""
        ...

    @abstractmethod
    def estimate_cost(self, model: str, tokens_in: int, tokens_out: int) -> float:
        """Return estimated cost in USD for a given token count."""
        ...
