"""03_eval_suite.py — run the support ticket extraction eval suite.

This is the demo that ships in CI. It loads a YAML suite, runs all 13 cases against
the extraction prompt, and prints a markdown report.

Run:
    export OPENAI_API_KEY=...
    export PROMPTFORGE_MAX_COST_USD=0.50   # optional kill-switch
    python examples/03_eval_suite.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Make the local `prompts/` directory importable.
sys.path.insert(0, str(Path(__file__).parent.parent))

from promptforge import EvalSuite, LLMClient  # noqa: E402
from promptforge.eval.report import to_markdown  # noqa: E402
from promptforge.providers import OpenAIProvider  # noqa: E402
from prompts.extract_ticket import PROMPT  # noqa: E402

budget = float(os.environ.get("PROMPTFORGE_MAX_COST_USD", "0.50"))
client = LLMClient(providers=[OpenAIProvider()], budget_usd=budget)

suite = EvalSuite.from_yaml(
    "evals/support_ticket_extraction.yaml",
    prompt=PROMPT,
    client=client,
)
result = suite.run()

print(to_markdown(result))
print(f"\n(Total spend this run: ${client.tracker.total_cost_usd:.4f})", file=sys.stderr)
sys.exit(0 if result.passed == result.total else 1)
