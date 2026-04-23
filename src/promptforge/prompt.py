"""Prompt abstraction: versioned, templated, and Pydantic-validated I/O."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ValidationError

TInput = TypeVar("TInput", bound=BaseModel)
TOutput = TypeVar("TOutput", bound=BaseModel)


class PromptValidationError(ValueError):
    """Raised when LLM output fails to parse into the declared output schema."""


@dataclass
class Prompt(Generic[TInput, TOutput]):
    """A versioned prompt with typed inputs and outputs.

    The template uses Python f-string style placeholders: {field_name}.
    Outputs are expected to be JSON that parses cleanly into `output_schema`.

    Example:
        class In(BaseModel): message: str
        class Out(BaseModel): category: str; urgency: str

        extract = Prompt(
            name="support_ticket_extract",
            version="v1",
            input_schema=In,
            output_schema=Out,
            template="Extract category and urgency from: {message}. Return JSON.",
        )
        rendered = extract.render(In(message="..."))
    """

    name: str
    version: str
    input_schema: type[TInput]
    output_schema: type[TOutput]
    template: str
    system: str | None = None

    @property
    def id(self) -> str:
        return f"{self.name}@{self.version}"

    def render(self, inputs: TInput) -> str:
        """Validate inputs and render the template."""
        if not isinstance(inputs, self.input_schema):
            raise TypeError(
                f"Expected {self.input_schema.__name__}, got {type(inputs).__name__}"
            )
        return self.template.format(**inputs.model_dump())

    def parse(self, text: str) -> TOutput:
        """Parse LLM output into the declared output schema.

        Strips common LLM artifacts (code fences, leading/trailing prose) before parsing.
        """
        cleaned = _extract_json(text)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as e:
            raise PromptValidationError(
                f"Output for {self.id} is not valid JSON: {e}. Raw: {text[:200]!r}"
            ) from e

        try:
            return self.output_schema.model_validate(data)
        except ValidationError as e:
            raise PromptValidationError(
                f"Output for {self.id} failed schema validation: {e}"
            ) from e


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def _extract_json(text: str) -> str:
    """Best-effort extraction of a JSON blob from free-form LLM text."""
    text = text.strip()
    # Strip code fences if present.
    match = _FENCE_RE.search(text)
    if match:
        return match.group(1).strip()

    # Try to locate the outermost JSON object.
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def load_input_schema_from_dict(data: dict[str, Any], schema: type[TInput]) -> TInput:
    """Helper to load raw dict data into a typed input schema."""
    return schema.model_validate(data)
