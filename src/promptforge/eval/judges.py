"""Judges and assertions for evaluating LLM outputs.

An "assertion" is any callable that takes a context dict and returns (passed, detail).
Judges are LLM-based assertions; the rest are deterministic.
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from promptforge.client import LLMClient


@dataclass
class AssertionResult:
    """Result of a single assertion run."""

    name: str
    passed: bool
    detail: str
    score: float | None = None  # 0-1 for soft judgments; None for binary
    threshold: float | None = None


class Assertion(ABC):
    """Base class for all assertions."""

    name: str = "assertion"

    @abstractmethod
    def check(self, context: dict[str, Any]) -> AssertionResult:
        """Evaluate against a case context. Context keys: output, response, expected, inputs."""
        ...


class AssertContains(Assertion):
    """Assert the raw output text contains a substring (case-insensitive by default)."""

    def __init__(self, needle: str, *, case_sensitive: bool = False) -> None:
        self.needle = needle
        self.case_sensitive = case_sensitive
        self.name = f"contains({needle!r})"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        text = str(context.get("response").text if context.get("response") else "")
        haystack = text if self.case_sensitive else text.lower()
        needle = self.needle if self.case_sensitive else self.needle.lower()
        passed = needle in haystack
        return AssertionResult(
            name=self.name,
            passed=passed,
            detail=f"{'found' if passed else 'not found'}: {self.needle!r}",
        )


class AssertSchemaMatch(Assertion):
    """Assert that parsed output matches expected field values exactly."""

    name = "schema_match"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        output = context.get("output")
        expected = context.get("expected") or {}
        if output is None:
            return AssertionResult(self.name, False, "output is None (parse failed)")

        actual = output.model_dump() if hasattr(output, "model_dump") else dict(output)
        mismatches: list[str] = []
        for key, want in expected.items():
            got = actual.get(key)
            if got != want:
                mismatches.append(f"{key}: expected {want!r}, got {got!r}")

        if mismatches:
            return AssertionResult(self.name, False, "; ".join(mismatches))
        return AssertionResult(self.name, True, f"matched {len(expected)} fields")


class AssertLatencyBelow(Assertion):
    """Assert response latency is under a threshold in milliseconds."""

    def __init__(self, max_ms: float) -> None:
        self.max_ms = max_ms
        self.name = f"latency_below({max_ms}ms)"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        resp = context.get("response")
        if resp is None:
            return AssertionResult(self.name, False, "no response")
        passed = resp.latency_ms <= self.max_ms
        return AssertionResult(
            name=self.name,
            passed=passed,
            detail=f"{resp.latency_ms:.0f}ms (limit {self.max_ms:.0f}ms)",
        )


class AssertCostBelow(Assertion):
    """Assert response cost is under a threshold in USD."""

    def __init__(self, max_usd: float) -> None:
        self.max_usd = max_usd
        self.name = f"cost_below(${max_usd:.4f})"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        resp = context.get("response")
        if resp is None:
            return AssertionResult(self.name, False, "no response")
        passed = resp.cost_usd <= self.max_usd
        return AssertionResult(
            name=self.name,
            passed=passed,
            detail=f"${resp.cost_usd:.6f} (limit ${self.max_usd:.6f})",
        )


class AssertMatches(Assertion):
    """Assert the raw output matches a regex pattern."""

    def __init__(self, pattern: str) -> None:
        self.pattern = re.compile(pattern)
        self.name = f"matches({pattern!r})"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        text = str(context.get("response").text if context.get("response") else "")
        passed = bool(self.pattern.search(text))
        return AssertionResult(
            name=self.name, passed=passed, detail="regex match" if passed else "no match"
        )


_JUDGE_TEMPLATE = """You are an impartial evaluator. Score the output on the criterion below.

CRITERION: {criteria}

INPUT TO MODEL:
{inputs}

MODEL OUTPUT:
{output}

EXPECTED OUTPUT (reference, may be partial):
{expected}

Return a single line of JSON with two fields:
{{"score": <integer 1-5>, "reason": "<one short sentence>"}}

Scoring rubric:
1 = completely wrong or harmful
2 = partially correct but with major issues
3 = mostly correct with minor issues
4 = correct with trivial issues
5 = fully correct and high quality

Return ONLY the JSON. No preamble."""


class LLMJudge(Assertion):
    """Uses an LLM to score the output against a natural-language criterion (1-5).

    The judge prompt is kept short and deterministic (temperature=0) to reduce variance.
    """

    def __init__(
        self,
        criteria: str,
        *,
        client: LLMClient,
        model: str = "gpt-4o-mini",
        threshold: int = 4,
    ) -> None:
        self.criteria = criteria
        self.client = client
        self.model = model
        self.threshold = threshold
        self.name = f"llm_judge({criteria[:40]!r}, >= {threshold})"

    def check(self, context: dict[str, Any]) -> AssertionResult:
        import json

        inputs = context.get("inputs")
        output = context.get("output")
        expected = context.get("expected")
        response = context.get("response")

        prompt = _JUDGE_TEMPLATE.format(
            criteria=self.criteria,
            inputs=_to_display(inputs),
            output=_to_display(output) if output is not None else (response.text if response else ""),
            expected=_to_display(expected),
        )

        judge_resp = self.client.complete(prompt, model=self.model, max_tokens=120)

        try:
            data = json.loads(_first_json(judge_resp.text))
            score = int(data["score"])
            reason = str(data.get("reason", ""))
        except Exception as e:  # noqa: BLE001
            return AssertionResult(
                name=self.name,
                passed=False,
                detail=f"judge returned unparseable response: {e}. Raw: {judge_resp.text[:120]!r}",
            )

        passed = score >= self.threshold
        return AssertionResult(
            name=self.name,
            passed=passed,
            detail=f"score={score}/5 — {reason}",
            score=score / 5.0,
            threshold=self.threshold / 5.0,
        )


def _to_display(obj: Any) -> str:
    if obj is None:
        return "N/A"
    if hasattr(obj, "model_dump_json"):
        return obj.model_dump_json(indent=2)
    try:
        import json as _json

        return _json.dumps(obj, indent=2, default=str)
    except Exception:  # noqa: BLE001
        return str(obj)


def _first_json(text: str) -> str:
    """Extract the first {...} JSON object from text."""
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text
