"""
promptforge — prompt versioning, multi-provider LLM routing, and eval-in-CI.

Public API:
    - LLMClient: unified client that routes across providers with fallback.
    - Prompt: versioned prompt with Pydantic-validated I/O.
    - EvalSuite: declarative eval runner for prompts.
    - LLMJudge, AssertContains, AssertSchemaMatch, AssertLatencyBelow, AssertCostBelow.
"""

from promptforge.client import LLMClient
from promptforge.prompt import Prompt
from promptforge.providers.base import Response
from promptforge.eval.suite import EvalSuite, EvalCase, EvalResult
from promptforge.eval.judges import (
    LLMJudge,
    AssertContains,
    AssertSchemaMatch,
    AssertLatencyBelow,
    AssertCostBelow,
)

__version__ = "0.1.0"

__all__ = [
    "LLMClient",
    "Prompt",
    "Response",
    "EvalSuite",
    "EvalCase",
    "EvalResult",
    "LLMJudge",
    "AssertContains",
    "AssertSchemaMatch",
    "AssertLatencyBelow",
    "AssertCostBelow",
]
