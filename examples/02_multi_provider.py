"""02_multi_provider.py — demonstrate cross-provider routing and fallback.

If OpenAI is rate-limited or down, the client automatically retries with Anthropic.
A $0.50 budget ceiling protects against runaway costs.
"""

from promptforge import LLMClient
from promptforge.providers import AnthropicProvider, OpenAIProvider

client = LLMClient(
    providers=[OpenAIProvider(), AnthropicProvider()],
    fallback=True,
    budget_usd=0.50,
)

# OpenAI handles this — model prefix "gpt-" routes to OpenAIProvider.
r1 = client.complete("Name one trait of a good platform engineer.", model="gpt-4o-mini")
print(f"[{r1.provider}] {r1.text}")

# Anthropic handles this — model prefix "claude-" routes to AnthropicProvider.
r2 = client.complete("Name one trait of a good platform engineer.", model="claude-haiku-4-5")
print(f"[{r2.provider}] {r2.text}")

print()
print("=== Usage summary ===")
import json

print(json.dumps(client.tracker.summary(), indent=2))
