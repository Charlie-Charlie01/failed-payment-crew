"""Lesson 8: run the four-agent crew on one ticket.

    python scripts\\run_crew.py t001 [--no-knowledge] [--verbose]
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

from crewai import LLM  # noqa: E402

from failed_payment_crew.crew import build_crew, parse_case  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
names = [a for a in sys.argv[1:] if not a.startswith("--")]
ticket_id = names[0] if names else "t001"
use_knowledge = "--no-knowledge" not in sys.argv
verbose = "--verbose" in sys.argv

ticket = json.loads((ROOT / "data" / "tickets" / f"{ticket_id}.json").read_text(encoding="utf-8"))
llm = LLM(model=os.getenv("MODEL", "openai/gpt-5-mini"), reasoning_effort=os.getenv("REASONING_EFFORT", "low"))

crew, tool, guard = build_crew(ticket, llm, use_knowledge=use_knowledge, verbose=verbose)
result = crew.kickoff()
case = parse_case(result)

print("\n=== FINAL CASE ===")
print(case.model_dump_json(indent=2))
print("\n=== TOOL CALLS ===", tool.calls)
print("=== GUARDRAIL ATTEMPTS ===", guard.attempts)
for i, problems in enumerate(guard.failures, 1):
    print(f"  attempt {i} was rejected:")
    for p in problems:
        print("   -", p)
print("=== KNOWLEDGE ===", "on" if use_knowledge else "off")
print("=== TOKENS ===", crew.usage_metrics)