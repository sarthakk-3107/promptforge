"""Tests for the Prompt class: rendering, parsing, validation."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from promptforge.prompt import Prompt, PromptValidationError


class In(BaseModel):
    name: str


class Out(BaseModel):
    greeting: str
    length: int


PROMPT = Prompt(
    name="greet",
    version="v1",
    input_schema=In,
    output_schema=Out,
    template="Greet {name}. Return JSON.",
)


def test_id_format():
    assert PROMPT.id == "greet@v1"


def test_render_validates_input_type():
    with pytest.raises(TypeError):
        PROMPT.render({"name": "Alice"})  # dict, not In instance


def test_render_fills_template():
    rendered = PROMPT.render(In(name="Alice"))
    assert rendered == "Greet Alice. Return JSON."


def test_parse_clean_json():
    out = PROMPT.parse('{"greeting": "hi", "length": 2}')
    assert out.greeting == "hi"
    assert out.length == 2


def test_parse_strips_code_fence():
    out = PROMPT.parse('```json\n{"greeting": "hi", "length": 2}\n```')
    assert out.greeting == "hi"


def test_parse_extracts_embedded_json():
    out = PROMPT.parse('Here you go: {"greeting": "hi", "length": 2}. Done!')
    assert out.greeting == "hi"


def test_parse_raises_on_invalid_json():
    with pytest.raises(PromptValidationError):
        PROMPT.parse("not json at all")


def test_parse_raises_on_schema_violation():
    with pytest.raises(PromptValidationError):
        PROMPT.parse('{"greeting": "hi"}')  # missing `length`
