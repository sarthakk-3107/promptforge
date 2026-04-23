"""EvalSuite — declarative eval runner for prompts.

Loads a YAML suite definition, runs each case against a prompt, and collects
per-case assertion results for downstream reporting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from promptforge.eval.judges import (
    Assertion,
    AssertionResult,
    AssertContains,
    AssertCostBelow,
    AssertLatencyBelow,
    AssertMatches,
    AssertSchemaMatch,
    LLMJudge,
)

if TYPE_CHECKING:
    from promptforge.client import LLMClient
    from promptforge.prompt import Prompt


@dataclass
class EvalCase:
    """A single evaluation case."""

    id: str
    inputs: dict[str, Any]
    expected: dict[str, Any] = field(default_factory=dict)
    assertions: list[Assertion] = field(default_factory=list)


@dataclass
class EvalResult:
    """Result of running a single case."""

    case_id: str
    passed: bool
    assertion_results: list[AssertionResult]
    latency_ms: float
    cost_usd: float
    error: str | None = None

    @property
    def pass_rate(self) -> float:
        if not self.assertion_results:
            return 0.0
        return sum(1 for a in self.assertion_results if a.passed) / len(self.assertion_results)


@dataclass
class SuiteResult:
    """Aggregate result of an eval suite run."""

    suite_name: str
    prompt_id: str
    model: str
    results: list[EvalResult]
    total_cost_usd: float
    total_latency_ms: float

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def avg_latency_ms(self) -> float:
        return self.total_latency_ms / self.total if self.total else 0.0


class EvalSuite:
    """Runs a set of eval cases against a prompt.

    Example:
        suite = EvalSuite.from_yaml("evals/support.yaml", prompt=extract, client=client)
        result = suite.run()
        print(f"{result.passed}/{result.total} passed")
    """

    def __init__(
        self,
        name: str,
        cases: list[EvalCase],
        *,
        prompt: Prompt,
        client: LLMClient,
        model: str,
    ) -> None:
        self.name = name
        self.cases = cases
        self.prompt = prompt
        self.client = client
        self.model = model

    @classmethod
    def from_yaml(
        cls,
        path: str | Path,
        *,
        prompt: Prompt,
        client: LLMClient,
    ) -> EvalSuite:
        raw = yaml.safe_load(Path(path).read_text())
        name = raw.get("name", Path(path).stem)
        model = raw.get("model", "gpt-4o-mini")

        cases: list[EvalCase] = []
        for c in raw.get("cases", []):
            assertions = [
                _build_assertion(a, client=client) for a in c.get("assertions", [])
            ]
            cases.append(
                EvalCase(
                    id=c["id"],
                    inputs=c.get("input", {}),
                    expected=c.get("expected", {}),
                    assertions=assertions,
                )
            )

        return cls(name=name, cases=cases, prompt=prompt, client=client, model=model)

    def run(self) -> SuiteResult:
        results: list[EvalResult] = []

        for case in self.cases:
            try:
                input_obj = self.prompt.input_schema.model_validate(case.inputs)
                rendered = self.prompt.render(input_obj)
                response = self.client.complete(
                    rendered, model=self.model, system=self.prompt.system
                )

                try:
                    output = self.prompt.parse(response.text)
                except Exception:  # noqa: BLE001
                    output = None

                context = {
                    "inputs": input_obj,
                    "response": response,
                    "output": output,
                    "expected": case.expected,
                }

                assertion_results = [a.check(context) for a in case.assertions]
                case_passed = all(a.passed for a in assertion_results)

                results.append(
                    EvalResult(
                        case_id=case.id,
                        passed=case_passed,
                        assertion_results=assertion_results,
                        latency_ms=response.latency_ms,
                        cost_usd=response.cost_usd,
                    )
                )
            except Exception as e:  # noqa: BLE001
                results.append(
                    EvalResult(
                        case_id=case.id,
                        passed=False,
                        assertion_results=[],
                        latency_ms=0.0,
                        cost_usd=0.0,
                        error=str(e),
                    )
                )

        return SuiteResult(
            suite_name=self.name,
            prompt_id=self.prompt.id,
            model=self.model,
            results=results,
            total_cost_usd=sum(r.cost_usd for r in results),
            total_latency_ms=sum(r.latency_ms for r in results),
        )


def _build_assertion(spec: dict[str, Any], *, client: LLMClient) -> Assertion:
    """Instantiate an Assertion from its YAML spec."""
    kind = spec["type"]
    if kind == "schema_match":
        return AssertSchemaMatch()
    if kind == "contains":
        return AssertContains(spec["value"], case_sensitive=spec.get("case_sensitive", False))
    if kind == "matches":
        return AssertMatches(spec["pattern"])
    if kind == "latency_below_ms":
        return AssertLatencyBelow(float(spec["value"]))
    if kind == "cost_below_usd":
        return AssertCostBelow(float(spec["value"]))
    if kind == "llm_judge":
        return LLMJudge(
            spec["criteria"],
            client=client,
            model=spec.get("model", "gpt-4o-mini"),
            threshold=int(spec.get("threshold", 4)),
        )
    raise ValueError(f"Unknown assertion type: {kind!r}")
