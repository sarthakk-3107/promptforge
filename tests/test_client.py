"""Tests for LLMClient: routing, fallback, budget enforcement, and tracker."""

from __future__ import annotations

import pytest

from promptforge.client import BudgetExceededError, LLMClient
from .conftest import FakeProvider

def test_client_routes_to_first_provider():
    p = FakeProvider(responses=["hello"])
    client = LLMClient(providers=[p])
    r = client.complete("hi", model="gpt-4o-mini")
    assert r.text == "hello"
    assert client.tracker.call_count == 1


def test_client_fallback_on_error():
    primary = FakeProvider(responses=["should-not-see"], raise_on_call=0)
    backup = FakeProvider(name="backup", responses=["from-backup"])
    client = LLMClient(providers=[primary, backup], fallback=True)
    r = client.complete("hi", model="gpt-4o-mini")
    assert r.text == "from-backup"


def test_client_raises_when_all_providers_fail():
    p1 = FakeProvider(raise_on_call=0)
    p2 = FakeProvider(name="p2", raise_on_call=0)
    client = LLMClient(providers=[p1, p2], fallback=True)
    with pytest.raises(RuntimeError, match="All providers failed"):
        client.complete("hi", model="gpt-4o-mini")


def test_client_requires_providers():
    with pytest.raises(ValueError):
        LLMClient(providers=[])


def test_budget_enforcement():
    # Each call costs 0.00001; set budget tiny so second call fails.
    p = FakeProvider(responses=["a", "b"])
    client = LLMClient(providers=[p], budget_usd=0.000005)
    client.complete("one", model="gpt-4o-mini")  # spends 0.00001 — already over
    with pytest.raises(BudgetExceededError):
        client.complete("two", model="gpt-4o-mini")


def test_tracker_aggregates_across_calls():
    p = FakeProvider(responses=["a", "b", "c"])
    client = LLMClient(providers=[p])
    for _ in range(3):
        client.complete("x", model="gpt-4o-mini")
    summary = client.tracker.summary()
    assert summary["calls"] == 3
    assert summary["total_cost_usd"] > 0
