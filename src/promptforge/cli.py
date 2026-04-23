"""Command-line interface for promptforge.

Usage:
    promptforge eval --suite evals/support.yaml --prompt prompts/extract_ticket.py --output results.md
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

from promptforge.client import LLMClient, BudgetExceededError
from promptforge.eval.suite import EvalSuite
from promptforge.eval.report import to_json, to_markdown
from promptforge.providers import AnthropicProvider, OpenAIProvider
from promptforge.prompt import Prompt


def _load_prompt(path: str) -> Prompt:
    """Dynamically import a module and grab its `PROMPT` export."""
    p = Path(path)
    spec = importlib.util.spec_from_file_location(p.stem, p)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load prompt module: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "PROMPT"):
        raise RuntimeError(f"Prompt module {path} must export a `PROMPT` object.")
    return module.PROMPT


def cmd_eval(args: argparse.Namespace) -> int:
    providers: list = []
    import os

    if os.environ.get("OPENAI_API_KEY"):
        providers.append(OpenAIProvider())
    if os.environ.get("ANTHROPIC_API_KEY"):
        providers.append(AnthropicProvider())

    if not providers:
        print("ERROR: Set OPENAI_API_KEY and/or ANTHROPIC_API_KEY.", file=sys.stderr)
        return 2

    budget = (
        float(os.environ["PROMPTFORGE_MAX_COST_USD"])
        if os.environ.get("PROMPTFORGE_MAX_COST_USD")
        else None
    )
    client = LLMClient(providers=providers, fallback=args.fallback, budget_usd=budget)

    prompt = _load_prompt(args.prompt)
    suite = EvalSuite.from_yaml(args.suite, prompt=prompt, client=client)

    try:
        result = suite.run()
    except BudgetExceededError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 3

    md = to_markdown(result)
    js = to_json(result)

    if args.output:
        Path(args.output).write_text(md)
    if args.json_output:
        Path(args.json_output).write_text(js)

    print(md)
    print(f"\nTotal spend this run: ${client.tracker.total_cost_usd:.4f}", file=sys.stderr)

    # Exit non-zero if any case failed — lets CI fail the PR check.
    return 0 if result.passed == result.total else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="promptforge")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_eval = sub.add_parser("eval", help="Run an eval suite.")
    p_eval.add_argument("--suite", required=True, help="Path to YAML suite file.")
    p_eval.add_argument("--prompt", required=True, help="Path to Python file exporting PROMPT.")
    p_eval.add_argument("--output", help="Write markdown report to this path.")
    p_eval.add_argument("--json-output", help="Write JSON report to this path.")
    p_eval.add_argument(
        "--no-fallback", dest="fallback", action="store_false", help="Disable provider fallback."
    )
    p_eval.set_defaults(fallback=True)

    args = parser.parse_args(argv)

    if args.cmd == "eval":
        return cmd_eval(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
