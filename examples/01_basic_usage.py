"""01_basic_usage.py — the 20-second tour.

Run:
    export OPENAI_API_KEY=...
    python examples/01_basic_usage.py
"""

from promptforge import LLMClient
from promptforge.providers import OpenAIProvider

client = LLMClient(providers=[OpenAIProvider()])

response = client.complete(
    "In one sentence, what is a feature store?",
    model="gpt-4o-mini",
)

print(response.text)
print()
print(f"Cost: ${response.cost_usd:.6f}")
print(f"Latency: {response.latency_ms:.0f}ms")
print(f"Tokens: {response.tokens_in} in / {response.tokens_out} out")
