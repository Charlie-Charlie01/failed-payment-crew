"""Run the crew on one ticket and apply the code-level safety nets."""

from __future__ import annotations

from . import db
from .baseline import diagnose as rule_diagnose
from .crew import build_crew, parse_case
from .schema import CaseResult, Evidence

SAFE_REPLY = (
    "Thank you for reaching out. We've received your complaint{ref} and passed it to a specialist team "
    "for review. We'll update you as soon as they have checked it."
)


def fallback_case(ticket: dict, reason: str) -> CaseResult:
    """Used only when the crew can't produce a valid case: escalate with neutral wording."""
    record = db.get_transaction(ticket["transaction_ref"], ticket["account_id"])
    d = rule_diagnose(ticket, record)
    ref = ticket["transaction_ref"]
    return CaseResult(
        ticket_id=ticket["ticket_id"],
        transaction_ref=ref,
        root_cause=d.root_cause,
        escalate=True,
        escalation_team="payments_ops",
        evidence=[Evidence(source="runbook", ref=d.citation, detail="Rule-based fallback diagnosis.")],
        customer_reply=SAFE_REPLY.format(ref=f" about {ref}" if ref else ""),
        internal_note=f"AUTOMATED FALLBACK: the crew failed ({reason}). Rule-based diagnosis: "
                      f"{d.root_cause}. A human must review this case.",
    )


def run_ticket(ticket: dict, llm, *, use_knowledge: bool = True, verbose: bool = False) -> tuple[CaseResult, dict]:
    crew, tool, guard = build_crew(ticket, llm, use_knowledge=use_knowledge, verbose=verbose)
    outcome, error, overrides = "ok", None, []

    # Safety net 1: if the crew fails for ANY reason, fall back to the rules.
    try:
        result = crew.kickoff()
        case = parse_case(result)
    except Exception as exc:
        outcome, error = "fallback", f"{type(exc).__name__}: {exc}"
        case = fallback_case(ticket, error)

    # Safety net 2: the tool's answer outranks the model's.
    if outcome == "ok" and tool.calls and not any(c["found"] for c in tool.calls):
        if case.root_cause != "transaction_not_found" or not case.escalate:
            overrides.append(f"tool found no record; model said {case.root_cause}/escalate={case.escalate}")
            case = case.model_copy(update={
                "root_cause": "transaction_not_found",
                "escalate": True,
                "escalation_team": case.escalation_team or "payments_ops",
            })

    usage = crew.usage_metrics.model_dump() if getattr(crew, "usage_metrics", None) else {}
    info = {
        "ticket_id": ticket["ticket_id"],
        "outcome": outcome,
        "error": error,
        "overrides": overrides,
        "tool_calls": tool.calls,
        "guardrail_attempts": guard.attempts,
        "guardrail_failures": guard.failures,
        "usage": usage,
    }
    return case, info