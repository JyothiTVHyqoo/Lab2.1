"""Ex 3 (S3): Selection Control with tool_choice.

A triage step is run under auto, any, and a forced tool_choice, showing
which mode reliably produces one clean classify_ticket call per ticket.
"""

import os
import sys

import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

CLASSIFY_TOOL = {
    "name": "classify_ticket",
    "description": "Classify a support ticket into exactly one routing category.",
    "input_schema": {
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "enum": ["order_issue", "product_question", "return_request", "other"],
            },
            "reason": {"type": "string"},
        },
        "required": ["category", "reason"],
    },
}

# A second tool the model can wander toward under auto/any, so the three
# modes visibly drift apart.
DRAFT_TOOL = {
    "name": "draft_customer_reply",
    "description": "Draft a reply message to send directly to the customer.",
    "input_schema": {
        "type": "object",
        "properties": {
            "reply_text": {"type": "string"},
        },
        "required": ["reply_text"],
    },
}

TOOLS = [CLASSIFY_TOOL, DRAFT_TOOL]

modes = {
    "auto": {"type": "auto"},
    "any": {"type": "any"},
    "FORCED": {"type": "tool", "name": "classify_ticket"},
}

SAMPLE_TICKETS = [
    "My order NP-100245 never arrived and it's been two weeks.",
    "Do you have this rain jacket in a size large?",
    "I want to return the boots I bought last month, they don't fit.",
    "Just wanted to say your gear is awesome, thanks!",
]


def run_ticket(client, tool_choice, ticket_text):
    response = client.messages.create(
        model=MODEL,
        max_tokens=256,
        tools=TOOLS,
        tool_choice=tool_choice,
        messages=[{"role": "user", "content": ticket_text}],
    )
    tool_calls = [b for b in response.content if b.type == "tool_use"]
    text_blocks = [b.text for b in response.content if b.type == "text"]

    if tool_calls:
        call = tool_calls[0]
        return f"tool={call.name} input={call.input}"
    if text_blocks:
        snippet = " ".join(text_blocks).strip()[:80]
        return f'text="{snippet}"'
    return "no content"


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Export it before running this exercise.")
        sys.exit(1)

    client = anthropic.Anthropic()
    for mode_name, tool_choice in modes.items():
        print(f"\n=== tool_choice: {mode_name} -> {tool_choice} ===")
        for ticket in SAMPLE_TICKETS:
            outcome = run_ticket(client, tool_choice, ticket)
            print(f'- "{ticket[:60]}" -> {outcome}')


if __name__ == "__main__":
    main()
