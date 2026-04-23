"""Support ticket extraction prompt.

Given a free-form customer message, extract:
- category: one of {billing, technical, account, feature_request, other}
- urgency: one of {low, medium, high}
- intent: one of {refund_request, bug_report, how_to, cancellation, question, complaint, other}
- sentiment: one of {positive, neutral, negative}
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from promptforge.prompt import Prompt


class TicketInput(BaseModel):
    message: str = Field(..., description="The raw customer support message.")


class TicketOutput(BaseModel):
    category: Literal["billing", "technical", "account", "feature_request", "other"]
    urgency: Literal["low", "medium", "high"]
    intent: Literal[
        "refund_request",
        "bug_report",
        "how_to",
        "cancellation",
        "question",
        "complaint",
        "other",
    ]
    sentiment: Literal["positive", "neutral", "negative"]


_SYSTEM = (
    "You are a customer support triage assistant. You extract structured metadata "
    "from customer messages. Always return valid JSON matching the requested schema. "
    "Never include prose outside the JSON object."
)


_TEMPLATE = """Extract structured metadata from this customer support message.

MESSAGE:
{message}

Return a single JSON object with exactly these fields:
- category: one of ["billing", "technical", "account", "feature_request", "other"]
- urgency: one of ["low", "medium", "high"]
- intent: one of ["refund_request", "bug_report", "how_to", "cancellation", "question", "complaint", "other"]
- sentiment: one of ["positive", "neutral", "negative"]

Return ONLY the JSON object, no other text."""


PROMPT = Prompt(
    name="support_ticket_extract",
    version="v1",
    input_schema=TicketInput,
    output_schema=TicketOutput,
    template=_TEMPLATE,
    system=_SYSTEM,
)
