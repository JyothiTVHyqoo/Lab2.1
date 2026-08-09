# Lab 2.1 — Designing Reliable Tools: Interfaces, Errors & Selection Control

CCA-F | Module 2 (M2 — Reliable Tool Use). Scenario: an AI customer-support
agent for NorthPeak Outfitters, a fictional online outdoor-gear store.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in ANTHROPIC_API_KEY
export $(grep -v '^#' .env | xargs)   # bash; on PowerShell set the vars manually
```

`ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` are read from the environment.
Every exercise defaults `ANTHROPIC_MODEL` to `claude-sonnet-4-6` if unset.
Never hard-code a key in source.

## Exercises

| File | Section | What it builds |
|---|---|---|
| [exercise_1_tool_interfaces.py](exercise_1_tool_interfaces.py) | S1 — Tool Interfaces | A weak toolset and a strong toolset run over the same model; a harness measures how often each routes six support questions to the correct tool (`search_products` vs. `get_order_status`). |
| [exercise_2_structured_errors.py](exercise_2_structured_errors.py) | S2 — Structured Errors & Retries | A wrapper around a flaky mock Orders service that always returns an `isError` / `isRetryable` envelope, plus a retry loop with exponential backoff that stops immediately on permanent errors (404, 400). |
| [exercise_3_tool_choice.py](exercise_3_tool_choice.py) | S3 — Selection Control | A `classify_ticket` triage step run under `auto`, `any`, and a forced `tool_choice`, showing which mode reliably produces one clean classification per ticket. |

`solutions/` holds finished reference versions of all three files.

## Running

```bash
# Ex 1 — weak vs. strong toolset routing accuracy
python exercise_1_tool_interfaces.py

# Ex 2 — offline envelope/retry check, no API key needed
python exercise_2_structured_errors.py --check

# Ex 2 — live agent over three failure shapes (timeout+retry, 404, malformed id)
python exercise_2_structured_errors.py

# Ex 3 — triage under auto / any / forced tool_choice
python exercise_3_tool_choice.py
```

## Live example used across the lab

```
Question A: "Do you carry a four-person tent?"     -> CATALOG search (search_products)
Question B: "Where is my order NP-100245?"         -> ORDER lookup  (get_order_status)
Order id format: NP-XXXXXX  (regex ^NP-[0-9]{6}$)  e.g. NP-100245, NP-100311, NP-100190
```
