# promptforge

> A lightweight Python SDK for **prompt versioning**, **multi-provider LLM routing**, and **automated eval-in-CI** — built so product engineers can ship LLM features without reinventing the infrastructure each time.

[![CI](https://github.com/sarthakadh/promptforge/actions/workflows/ci.yml/badge.svg)](https://github.com/sarthakadh/promptforge/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Why promptforge?

Every team building LLM features ends up writing the same four pieces of internal plumbing:

1. A **provider abstraction** so you can swap OpenAI for Anthropic without touching product code.
2. A **prompt registry** with versioning and typed I/O, so prompts don't drift across files.
3. An **eval harness** that catches quality regressions before they hit production.
4. A **CI hook** that runs the eval harness on every PR.

`promptforge` packages those four pieces into a single SDK with a clean public API. It's opinionated about the contract (normalized `Response`, Pydantic-validated prompts, declarative YAML suites) and unopinionated about the rest (swap providers, plug in your own judges, extend assertions).

### What you get

- 🔀 **One client, many providers** — route across Anthropic and OpenAI with automatic fallback, cost tracking, latency telemetry, and a per-run budget ceiling.
- 📝 **Prompts as versioned code** — declare inputs and outputs with Pydantic schemas. No more `f"""..."""` strings drifting across three files.
- ✅ **Eval-in-CI** — declarative YAML eval suites that combine deterministic assertions (schema match, regex, latency, cost) with LLM-as-Judge scoring for soft criteria.
- 💬 **PR comments, automatically** — the included GitHub Action runs the suite on every PR and posts a results table as a comment, so reviewers see accuracy/latency/cost deltas before merging.
- 💰 **Cost-aware by default** — every call tracks USD spend, and a budget cap kills runaway runs before they burn through your quota.

---

## 30-second quickstart

```bash
pip install promptforge-sdk
export OPENAI_API_KEY=sk-...
```

```python
from promptforge import LLMClient
from promptforge.providers import OpenAIProvider

client = LLMClient(providers=[OpenAIProvider()], budget_usd=0.10)

r = client.complete("In one sentence, what is a feature store?", model="gpt-4o-mini")
print(r.text)
print(f"Cost ${r.cost_usd:.6f} · Latency {r.latency_ms:.0f}ms")
```

---

## Concepts

### 1. Versioned prompts with typed I/O

Prompts are Python objects, not strings. You declare input and output schemas once, and the Prompt handles rendering and parsing.

```python
from pydantic import BaseModel
from typing import Literal
from promptforge import Prompt


class TicketInput(BaseModel):
    message: str


class TicketOutput(BaseModel):
    category: Literal["billing", "technical", "account", "feature_request", "other"]
    urgency: Literal["low", "medium", "high"]
    sentiment: Literal["positive", "neutral", "negative"]


extract = Prompt(
    name="support_ticket_extract",
    version="v1",
    input_schema=TicketInput,
    output_schema=TicketOutput,
    template="Extract metadata from: {message}. Return JSON.",
)

rendered = extract.render(TicketInput(message="My card was charged twice!"))
response = client.complete(rendered, model="gpt-4o-mini")
parsed = extract.parse(response.text)  # -> TicketOutput, Pydantic-validated
```

Because prompts are versioned and parsing is strict, "the model's output shape changed silently" stops happening.

### 2. Multi-provider routing with fallback

```python
from promptforge import LLMClient
from promptforge.providers import AnthropicProvider, OpenAIProvider

client = LLMClient(
    providers=[OpenAIProvider(), AnthropicProvider()],
    fallback=True,          # retry on other providers if primary fails
    budget_usd=0.50,        # hard stop if cumulative spend exceeds this
)

# Routes to OpenAI (model prefix "gpt-")
client.complete("...", model="gpt-4o-mini")

# Routes to Anthropic (model prefix "claude-")
client.complete("...", model="claude-haiku-4-5")

# Tracker is always on.
print(client.tracker.summary())
# {'calls': 2, 'total_cost_usd': 0.00012, 'avg_latency_ms': 780.0, ...}
```

### 3. Declarative eval suites

An eval suite is a YAML file. Each case is an input, optional expected values, and a list of assertions. Assertions can be deterministic (schema, regex, latency, cost) or LLM-judged for criteria that don't have a clean ground truth.

```yaml
# evals/support_ticket_extraction.yaml
name: support_ticket_extraction
model: gpt-4o-mini
cases:
  - id: urgent_double_charge
    input:
      message: "Card charged twice for October invoice. Refund ASAP."
    expected:
      category: billing
      urgency: high
    assertions:
      - type: schema_match
      - type: latency_below_ms
        value: 5000
      - type: cost_below_usd
        value: 0.001

  - id: ambiguous_complaint
    input:
      message: "Nothing is working. This is ridiculous."
    assertions:
      # No expected — use the LLM-as-Judge for soft criteria.
      - type: llm_judge
        criteria: "Categorizes as technical/account with negative sentiment. Urgency 'low' would be wrong."
        threshold: 4
```

Run it from Python:

```python
from promptforge import EvalSuite

suite = EvalSuite.from_yaml("evals/support_ticket_extraction.yaml", prompt=extract, client=client)
result = suite.run()
print(f"{result.passed}/{result.total} passed · ${result.total_cost_usd:.4f}")
```

Or from the CLI:

```bash
promptforge eval \
  --suite evals/support_ticket_extraction.yaml \
  --prompt prompts/extract_ticket.py \
  --output eval_report.md
```

### 4. PR comments on every change

Drop the included workflow into `.github/workflows/eval.yml`, add `OPENAI_API_KEY` as a repo secret, and every PR that touches `src/`, `prompts/`, or `evals/` gets this comment automatically:

```markdown
## ✅ Eval Suite: `support_ticket_extraction`

**Prompt:** `support_ticket_extract@v1` · **Model:** `gpt-4o-mini`

**12/13 passed** (92%) · **$0.0071** total · **1103ms** avg latency

| Case | Status | Assertions | Latency | Cost |
|---|---|---|---|---|
| `urgent_double_charge` | ✅ | 3/3 | 890ms | $0.00042 |
| `login_loop_bug` | ✅ | 3/3 | 1120ms | $0.00051 |
| `simple_how_to` | ✅ | 2/2 | 680ms | $0.00028 |
| `ambiguous_complaint` | ❌ | 1/2 | 990ms | $0.00046 |
| ... | | | | |
```

The action exits non-zero when cases fail, so merges are gated on evals the same way they're gated on unit tests.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Your Product Code                       │
│                                                              │
│    client.complete(prompt.render(inputs), model=...)         │
└──────────────┬────────────────────────────┬──────────────────┘
               │                            │
               ▼                            ▼
    ┌──────────────────┐       ┌───────────────────────┐
    │     Prompt       │       │      LLMClient        │
    │  - versioned     │       │  - routing            │
    │  - typed I/O     │       │  - fallback           │
    │  - validated     │       │  - tracker + budget   │
    └──────────────────┘       └──────────┬────────────┘
                                          │
                               ┌──────────┴─────────┐
                               ▼                    ▼
                        ┌─────────────┐      ┌─────────────┐
                        │   OpenAI    │      │  Anthropic  │
                        │  Provider   │      │   Provider  │
                        └─────────────┘      └─────────────┘

    ┌──────────────────────────────────────────────────┐
    │               EvalSuite (CI)                      │
    │  YAML → cases → run → assertions → markdown → PR  │
    └──────────────────────────────────────────────────┘
```

---

## Running the included demo

The repo ships with a complete working demo: a support-ticket-extraction prompt, 13 real eval cases covering happy paths, ambiguous inputs, and edge cases, and a CI workflow wired up to run it.

```bash
git clone https://github.com/sarthakadh/promptforge && cd promptforge
pip install -e ".[dev]"
export OPENAI_API_KEY=sk-...
export PROMPTFORGE_MAX_COST_USD=0.50
python examples/03_eval_suite.py
```

Typical run: ~13 cases · ~$0.001 · ~15 seconds.

---
![Eval output](docs_eval_screenshot.png)
## What the demo actually shows


Running the suite against `gpt-4o-mini` typically produces something like **9/13 passing on strict schema matches, but 13/13 on LLM-judged soft criteria.** That gap is not a bug — it's the whole point of the harness.

When I hand-labeled the 13 test cases, I assumed the "right" answer was obvious. It wasn't. Here's what the first real run surfaced:

| Case | My `expected` label | Model returned | What the harness caught |
|---|---|---|---|
| `cancellation_polite` | `category: account` | `category: billing` | Label ambiguity — cancellation arguably touches both |
| `simple_how_to` | `category: technical` | `category: feature_request` | Prompt weakness — the prompt doesn't distinguish "how do I use X" from "can you add X" |
| `feature_request` | `urgency: low` | `urgency: medium` | Defensible disagreement — reasonable people rate this differently |
| `positive_feedback` | `category: other` | `category: feature_request` | Genuine model error — this one is praise, not a request |

Three different failure modes, all exposed by one run. Without an eval harness you'd deploy a prompt that quietly mislabels 20-30% of tickets and only discover it through customer complaints.

**The takeaway:** for criteria with clean ground truth (schema shape, latency, cost, regex), use deterministic assertions. For criteria that don't (*"is this sentiment correctly classified as negative despite sarcasm?"*), use `llm_judge`. Mixing both in the same suite is what makes eval results actually trustworthy — the deterministic checks catch the regressions, and the judge checks catch the nuance.

In this demo, every `llm_judge` case passed (sarcasm, mixed-language, long-context, vague complaints, sparse input) because the judge is asked to grade whether the output is *defensible*, not whether it exactly matches a hand-written label. That's the right tool for soft criteria.

---

## Development

```bash
pip install -e ".[dev]"
pytest                    # unit tests (no API calls, fully mocked)
ruff check src tests      # lint
```

The test suite is fully mocked — it runs in CI without any API keys and covers client routing, fallback, budget enforcement, prompt parsing, assertion logic, and end-to-end suite execution.

---

## Roadmap

Shipped in v0.1:

- OpenAI + Anthropic providers
- Prompt versioning with Pydantic I/O
- LLM-as-Judge + 5 deterministic assertions
- YAML eval suites + markdown/JSON reports
- CLI + GitHub Action for PR comments
- Per-run budget caps

On deck for v0.2:

- AWS Bedrock and Azure OpenAI providers
- Prompt registry with remote storage (S3/GCS) for team workflows
- Regression comparison (baseline vs PR) in the PR comment
- Streamlit observability dashboard
- Async client for batched evals

---

## Why I built this

I've shipped two LLM eval harnesses previously — an LLM-as-Judge framework for a production RAG system and a red-team eval harness based on the Redwood Research AI-control threat model — and noticed I kept writing the same boilerplate: a provider abstraction, a versioned prompt object, an assertion library, a CI integration. `promptforge` packages that boilerplate so I (and hopefully others) don't have to write it again.

Feedback, issues, and PRs very welcome.

## License

MIT. See [LICENSE](LICENSE).
