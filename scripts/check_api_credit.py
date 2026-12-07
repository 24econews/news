"""Preflight: fail fast, with a clear message, if the Anthropic API can't be used.

Runs as the first real step of the daily workflow. It makes one tiny Haiku call
(max_tokens=1, a fraction of a cent). If the Console balance has run out, the
whole run stops here within a minute of starting — instead of failing midway
through the Argentina pipeline — and the failure alert names the cause.
"""

import os
import sys

import anthropic

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

try:
    client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1,
        messages=[{"role": "user", "content": "ping"}],
    )
except anthropic.APIStatusError as exc:
    text = str(exc)
    if "credit balance" in text.lower():
        reason = "Anthropic Console credit balance is too low — top up at console.anthropic.com (Billing)."
    else:
        reason = f"Anthropic API error {exc.status_code}: {text[:300]}"
    print(f"PREFLIGHT FAILED: {reason}", file=sys.stderr)
    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as f:
            f.write(f"reason={reason}\n")
    sys.exit(1)

print("Preflight OK: Anthropic API reachable and funded.")
