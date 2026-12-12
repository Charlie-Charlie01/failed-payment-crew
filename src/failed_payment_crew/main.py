"""Command line: investigate one ticket.

    investigate data\\tickets\\t001.json [--verbose] [--no-knowledge] [--model openai/gpt-5-mini]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


def make_llm(model: str | None = None):
    from crewai import LLM
    kwargs = {}
    effort = os.getenv("REASONING_EFFORT", "low").strip()
    if effort:
        kwargs["reasoning_effort"] = effort
    return LLM(model=model or os.getenv("MODEL", "openai/gpt-5.6-terra"), **kwargs)


def main(argv: list[str] | None = None) -> int:
    # Windows consoles default to cp1252; model output can contain any character.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    load_dotenv(override=True)

    parser = argparse.ArgumentParser(description="Investigate a failed-payment ticket.")
    parser.add_argument("ticket", type=Path, help="path to a ticket JSON file")
    parser.add_argument("--verbose", action="store_true", help="show each agent's reasoning")
    parser.add_argument("--no-knowledge", action="store_true", help="skip the runbook search (RAG)")
    parser.add_argument("--model", help="override MODEL from .env, e.g. openai/gpt-5.6-terra")
    args = parser.parse_args(argv)

    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is not set. Copy .env.example to .env and add your key.", file=sys.stderr)
        return 2
    if not args.ticket.exists():
        print(f"Ticket file not found: {args.ticket}", file=sys.stderr)
        return 2

    from .runner import run_ticket  # imported here so crewai loads AFTER .env

    ticket = json.loads(args.ticket.read_text(encoding="utf-8"))
    case, info = run_ticket(ticket, make_llm(args.model),
                            use_knowledge=not args.no_knowledge, verbose=args.verbose)

    print(case.model_dump_json(indent=2))
    print(f"\n[{info['ticket_id']}] outcome={info['outcome']} guardrail_attempts={info['guardrail_attempts']} "
          f"tool_calls={len(info['tool_calls'])} tokens={info['usage'].get('total_tokens', 0)}", file=sys.stderr)
    if info["overrides"]:
        print("overrides:", info["overrides"], file=sys.stderr)
    if info["error"]:
        print("error:", info["error"][:300], file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
