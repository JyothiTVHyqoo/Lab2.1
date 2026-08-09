"""Ex 1 (S1): Tool Interfaces — same model, weak vs. strong toolset.

Forces tool_choice={"type": "any"} so we measure WHICH tool gets picked,
not whether a tool gets picked at all.
"""

import os
import sys

import anthropic

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-6")

WEAK_TOOLS = [
    {
        "name": "search",
        "description": "Search for stuff in the system.",
        "input_schema": {
            "type": "object",
            "properties": {"q": {"type": "string"}},
            "required": ["q"],
        },
    },
    {
        "name": "lookup",
        "description": "Look something up.",
        "input_schema": {
            "type": "object",
            "properties": {"q": {"type": "string"}},
            "required": ["q"],
        },
    },
]

STRONG_TOOLS = [
    {
        "name": "search_products",
        "description": (
            "Search the NorthPeak product CATALOG for items we sell (tents, "
            "sleeping bags, stoves, boots, etc.) by free-text query. Use this for "
            "availability, price, or whether a product exists. Do NOT use this to "
            "check something a customer already bought — for an existing purchase "
            "use get_order_status instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Free-text product query, e.g. '4 person tent'.",
                },
                "max_results": {"type": "integer", "minimum": 1, "maximum": 10},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_order_status",
        "description": (
            "Retrieve the status of an EXISTING customer order by its order ID "
            "(shipping status, items, tracking). Use this whenever the customer "
            "gives an order number or references a purchase. Do NOT use this to "
            "browse the catalog — for products use search_products instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID in the format 'NP-XXXXXX'.",
                    "pattern": "^NP-[0-9]{6}$",
                },
            },
            "required": ["order_id"],
        },
    },
]

# Category -> concrete tool name, one mapping per toolset (names differ between
# the weak and strong sets, so the expected answer is expressed abstractly).
TOOLSETS = {
    "weak": {"tools": WEAK_TOOLS, "map": {"CATALOG": "search", "ORDER": "lookup"}},
    "strong": {
        "tools": STRONG_TOOLS,
        "map": {"CATALOG": "search_products", "ORDER": "get_order_status"},
    },
}

TEST_CASES = [
    {"question": "Do you carry a four-person tent?", "expected": "CATALOG"},
    {"question": "Where is my order NP-100245?", "expected": "ORDER"},
    {"question": "What's the price of your best sleeping bag?", "expected": "CATALOG"},
    {"question": "Can you check the status of NP-100311?", "expected": "ORDER"},
    {"question": "Do you have waterproof hiking boots in stock?", "expected": "CATALOG"},
    {"question": "My order NP-100190 hasn't shipped yet, what's going on?", "expected": "ORDER"},
]


def route(client, tools, question):
    response = client.messages.create(
        model=MODEL,
        max_tokens=256,
        tools=tools,
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": question}],
    )
    for block in response.content:
        if block.type == "tool_use":
            return block.name
    return None


def score_toolset(client, name, toolset):
    print(f"\n=== {name.upper()} toolset ===")
    tools = toolset["tools"]
    category_to_tool = toolset["map"]
    hits = 0
    for case in TEST_CASES:
        expected_tool = category_to_tool[case["expected"]]
        called_tool = route(client, tools, case["question"])
        ok = called_tool == expected_tool
        hits += int(ok)
        status = "OK" if ok else "MISS"
        print(f'[{status}] "{case["question"]}" -> {called_tool} (expected {expected_tool})')
    print(f"Score: {hits}/{len(TEST_CASES)}")
    return hits


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Export it before running this exercise.")
        sys.exit(1)

    client = anthropic.Anthropic()
    weak_score = score_toolset(client, "weak", TOOLSETS["weak"])
    strong_score = score_toolset(client, "strong", TOOLSETS["strong"])

    total = len(TEST_CASES)
    print(f"\nSame model, same questions — only the interface changed.")
    print(f"Weak toolset:   {weak_score}/{total}")
    print(f"Strong toolset: {strong_score}/{total}")


if __name__ == "__main__":
    main()
