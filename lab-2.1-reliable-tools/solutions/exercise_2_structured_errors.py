"""Ex 2 (S2): Structured Errors & Retries — flaky Orders service.

The tool wrapper never raises: every call comes back as an isError /
isRetryable envelope. A small retry loop backs off on transient failures
and stops immediately on permanent ones.

Run offline (no API key needed):
    python exercise_2_structured_errors.py --check

Run the live agent over three failure shapes:
    python exercise_2_structured_errors.py
"""

import os
import re
import sys
import time

import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")
ORDER_ID_PATTERN = re.compile(r"^NP-[0-9]{6}$")
RETRYABLE = {408, 429, 500, 502, 503, 504}


class ServiceError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


ORDERS_DB = {
    "NP-100245": {
        "order_id": "NP-100245",
        "status": "shipped",
        "items": ["4-Person Tent"],
        "tracking": "1Z999AA10123456784",
    },
    "NP-100311": {
        "order_id": "NP-100311",
        "status": "delivered",
        "items": ["Sleeping Bag"],
        "tracking": "1Z999AA10123456785",
    },
    "NP-100190": {
        "order_id": "NP-100190",
        "status": "processing",
        "items": ["Trail Boots"],
        "tracking": None,
    },
}

# Per-order queue of injected failures, consumed one per call before the
# mock service falls through to its normal success/404 behaviour.
FAILURE_QUEUES = {}


def reset_state():
    """Reset the flaky-service simulation to its default script."""
    FAILURE_QUEUES.clear()
    FAILURE_QUEUES["NP-100245"] = [504]  # first call times out, second succeeds


def orders_service(order_id):
    if not ORDER_ID_PATTERN.match(order_id):
        raise ServiceError(400, f"'{order_id}' is not a valid order id (expected NP-XXXXXX).")
    queue = FAILURE_QUEUES.get(order_id)
    if queue:
        status = queue.pop(0)
        raise ServiceError(status, f"Orders service returned {status} for {order_id}.")
    if order_id not in ORDERS_DB:
        raise ServiceError(404, f"No order found with id {order_id}.")
    return ORDERS_DB[order_id]


def call_order_tool(order_id):
    try:
        data = orders_service(order_id)
        return {"isError": False, **data}
    except ServiceError as err:
        return {
            "isError": True,
            "isRetryable": err.status in RETRYABLE,
            "status": err.status,
            "error": err.message,
        }


def run_with_retry(order_id, max_attempts=4):
    delay = 0.2
    for attempt in range(1, max_attempts + 1):
        result = call_order_tool(order_id)
        if not result["isError"]:
            return result
        if result["isRetryable"] and attempt < max_attempts:
            time.sleep(delay)
            delay *= 2  # exponential backoff
            continue
        return result  # permanent, or out of attempts -> stop


GET_ORDER_TOOL = {
    "name": "get_order_status",
    "description": (
        "Retrieve the status of an EXISTING customer order by its order ID "
        "(shipping status, items, tracking). Use this whenever the customer "
        "gives an order number. Do NOT use this to browse the catalog."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "Order ID in the format 'NP-XXXXXX', exactly as the customer gave it.",
            },
        },
        "required": ["order_id"],
    },
}


def blocks_to_params(blocks):
    out = []
    for block in blocks:
        if block.type == "text":
            out.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            out.append({"type": "tool_use", "id": block.id, "name": block.name, "input": block.input})
    return out


def run_agent_turn(client, user_message, max_rounds=4):
    messages = [{"role": "user", "content": user_message}]
    for _ in range(max_rounds):
        response = client.messages.create(
            model=MODEL,
            max_tokens=512,
            tools=[GET_ORDER_TOOL],
            tool_choice={"type": "auto"},
            messages=messages,
        )
        messages.append({"role": "assistant", "content": blocks_to_params(response.content)})

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        tool_results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            order_id = block.input.get("order_id", "")
            result = run_with_retry(order_id)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": str(result),
                    "is_error": result["isError"],
                }
            )
        messages.append({"role": "user", "content": tool_results})

    return "(no final answer within max_rounds)"


def self_check():
    reset_state()
    ok = run_with_retry("NP-100245")
    assert not ok["isError"], "expected NP-100245 to eventually succeed after the queued 504"
    print("[PASS] NP-100245 succeeds after one retryable 504")

    reset_state()
    not_found = run_with_retry("NP-999999")
    assert not_found["isError"] and not not_found["isRetryable"] and not_found["status"] == 404
    print("[PASS] NP-999999 is a non-retryable 404")

    reset_state()
    FAILURE_QUEUES["NP-100311"] = [503, 503]
    queued = call_order_tool("NP-100311")
    assert queued["isError"] and queued["isRetryable"] and queued["status"] == 503
    print("[PASS] a queued 503 is reported as retryable")

    reset_state()
    malformed = run_with_retry("100245")
    assert malformed["isError"] and not malformed["isRetryable"] and malformed["status"] == 400
    print("[PASS] a malformed id is a non-retryable 400")

    print("\nAll offline checks passed.")


def main():
    if "--check" in sys.argv:
        self_check()
        return

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Export it before running this exercise.")
        sys.exit(1)

    client = anthropic.Anthropic()
    cases = [
        ("A: transient timeout, then success", "Can you check the status of my order NP-100245?"),
        ("B: order not found (permanent)", "Where is my order NP-999999?"),
        ("C: malformed order id (permanent)", "My order id is 100245 — can you check its status?"),
    ]
    for label, message in cases:
        reset_state()
        print(f"\n=== {label} ===")
        print(f"customer: {message}")
        print(f"agent: {run_agent_turn(client, message)}")


if __name__ == "__main__":
    main()
