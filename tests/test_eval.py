"""Tests for the eval framework: assertions, suite runner, reporting."""

from __future__ import annotations

from pathlib import Path


from promptforge.client import LLMClient
from promptforge.eval.judges import (
    AssertContains,
    AssertCostBelow,
    AssertLatencyBelow,
    AssertMatches,
    AssertSchemaMatch,
)
from promptforge.eval.report import to_json, to_markdown
from promptforge.eval.suite import EvalSuite
from promptforge.providers.base import Response
from .conftest import FakeProvider


def _make_response(text: str = "hello world", latency: float = 100.0, cost: float = 0.0001) -> Response:
    return Response(
        text=text, model="test", provider="fake",
        tokens_in=10, tokens_out=5, cost_usd=cost, latency_ms=latency,
    )


def test_assert_contains_passes():
    r = AssertContains("hello").check({"response": _make_response("Hello world")})
    assert r.passed


def test_assert_contains_fails():
    r = AssertContains("goodbye").check({"response": _make_response("hello world")})
    assert not r.passed


def test_assert_matches_regex():
    assert AssertMatches(r"\bworld\b").check({"response": _make_response("hello world")}).passed
    assert not AssertMatches(r"\bmoon\b").check({"response": _make_response("hello world")}).passed


def test_assert_latency_below():
    assert AssertLatencyBelow(200).check({"response": _make_response(latency=100)}).passed
    assert not AssertLatencyBelow(50).check({"response": _make_response(latency=100)}).passed


def test_assert_cost_below():
    assert AssertCostBelow(0.001).check({"response": _make_response(cost=0.0001)}).passed
    assert not AssertCostBelow(0.00005).check({"response": _make_response(cost=0.0001)}).passed


def test_assert_schema_match():
    from pydantic import BaseModel

    class Out(BaseModel):
        k: str

    r = AssertSchemaMatch().check({"output": Out(k="v"), "expected": {"k": "v"}})
    assert r.passed

    r = AssertSchemaMatch().check({"output": Out(k="v"), "expected": {"k": "other"}})
    assert not r.passed


def test_suite_runs_end_to_end(tmp_path: Path):
    """Full integration: load YAML, run cases against fake provider, produce report."""
    from pydantic import BaseModel

    from promptforge.prompt import Prompt

    class In(BaseModel):
        q: str

    class Out(BaseModel):
        a: str

    prompt = Prompt(
        name="qa", version="v1", input_schema=In, output_schema=Out,
        template="Answer: {q}",
    )

    # Write a minimal suite.
    suite_path = tmp_path / "suite.yaml"
    suite_path.write_text(
        """
name: qa_suite
model: gpt-4o-mini
cases:
  - id: c1
    input: { q: "ping" }
    expected: { a: "pong" }
    assertions:
      - type: schema_match
      - type: cost_below_usd
        value: 1.0
"""
    )

    provider = FakeProvider(responses=['{"a": "pong"}'])
    client = LLMClient(providers=[provider])

    suite = EvalSuite.from_yaml(suite_path, prompt=prompt, client=client)
    result = suite.run()

    assert result.total == 1
    assert result.passed == 1
    assert result.pass_rate == 1.0

    # Report generation works.
    md = to_markdown(result)
    assert "c1" in md
    assert "1/1 passed" in md

    js = to_json(result)
    assert '"passed": 1' in js
