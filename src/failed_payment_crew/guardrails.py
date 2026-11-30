"""Policy checks on a CaseResult, taken from the runbook. No AI involved.

check_case() returns a list of problems. An empty list means the case passes.
Later, CrewAI runs this on the AI's answer and sends any problems back to it.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .schema import ALWAYS_ESCALATE, CaseResult

RUNBOOK_DIR = Path(__file__).resolve().parents[2] / "data" / "runbook"

# Field names that evidence is allowed to cite from the transaction record.
RECORD_FIELDS = {
    "ref", "account_id", "amount", "currency", "status", "failure_code", "customer_debited",
    "reversal_status", "destination_bank", "destination_account", "created_at", "updated_at",
    "duplicate_of_ref", "age_hours",
}

# The runbook entry each root cause must be cited from.
CAUSE_SECTION = {
    "pending_bank_delay": "RB01",
    "reversal_in_progress": "RB02",
    "reversed_funds_returned": "RB03",
    "invalid_beneficiary_account": "RB04",
    "success_recipient_not_credited": "RB05",
    "duplicate_debit": "RB06",
    "insufficient_funds": "RB07",
    "transaction_not_found": "RB08",
    "conflicting_records": "RB08",
}

# RB09.1: phrases that promise money we can't guarantee.
_PROMISES = [
    r"refund (?:has been |is |was )?approved",
    r"\bwe (?:have|'ve) refunded\b",
    r"\byou will be (?:refunded|credited|compensated)\b",
    r"\bcompensat",
    r"\bguarantee",
    r"\bby (?:tomorrow|tonight|today|end of (?:the )?day)\b",
]
# A time promise: "within 24 hours", "in one hour", "in 2 days"...
_TIME = re.compile(r"\b(?:within|in) (?:the next )?(?:\d+|one|two|an?) ?(?:hours?|hrs?|minutes?|mins?|days?)\b", re.I)
_HEDGE = re.compile(r"\b(?:usually|typically)\b", re.I)
# Any account or transaction ID, e.g. ACC-0002, TXN-000140.
_IDS = re.compile(r"\b(?:TXN|ACC)-[0-9A-Z]{4,}\b", re.I)
# Internal references a customer should never see.
_JARGON = re.compile(
    r"\bRB\d{2}(?:\.\d+)?\b|\b(?:customer_debited|reversal_status|failure_code|duplicate_of_ref|age_hours"
    r"|account_id|destination_account)\b|\bstatus\s*=",
    re.I,
)


@lru_cache
def runbook_sections() -> frozenset[str]:
    """Every section ID that really exists, read from the '## RBxx.y' headings."""
    ids = set()
    for f in RUNBOOK_DIR.glob("RB*.md"):
        ids.update(re.findall(r"^## (RB\d{2}\.\d+)", f.read_text(encoding="utf-8"), re.M))
    return frozenset(ids)


def banned_promises(reply: str, root_cause: str) -> list[str]:
    """Return every unsupported promise found in a customer reply."""
    hits = [m.group(0) for p in _PROMISES for m in re.finditer(p, reply, re.I)]
    for sentence in re.split(r"(?<=[.!?])\s+", reply):
        for m in _TIME.finditer(sentence):
            # RB02.4 allows exactly one hedged timeline, and only for reversals in progress.
            if not (root_cause == "reversal_in_progress" and _HEDGE.search(sentence)):
                hits.append(m.group(0))
    return hits


def check_case(case: CaseResult, ticket: dict) -> list[str]:
    """Return every rule the case breaks. Empty list = passes."""
    problems: list[str] = []

    # 1. No unsupported promises to the customer (RB09.1)
    for hit in banned_promises(case.customer_reply, case.root_cause):
        problems.append(f"customer_reply makes an unsupported promise: '{hit}' (RB09.1)")

    # 2. Escalation rules (RB08)
    if case.root_cause in ALWAYS_ESCALATE and not case.escalate:
        problems.append(f"root_cause '{case.root_cause}' must always escalate (RB08.1)")
    if case.escalate and not case.escalation_team:
        problems.append("escalate is true but escalation_team is missing (RB08.3)")

    # 3. Every citation must point at something real
    sections = runbook_sections()
    for ev in case.evidence:
        if ev.source == "runbook" and ev.ref not in sections:
            problems.append(f"evidence cites unknown runbook section '{ev.ref}'")
        if ev.source == "record" and ev.ref not in RECORD_FIELDS:
            problems.append(f"evidence cites unknown record field '{ev.ref}'")

    # 4. At least one citation from the runbook entry for this root cause
    expected = CAUSE_SECTION[case.root_cause]
    if not any(ev.source == "runbook" and ev.ref.startswith(expected + ".") for ev in case.evidence):
        problems.append(f"evidence must cite a section of {expected}, the entry for '{case.root_cause}' (RB00.3)")

    # 5. No internal jargon in the customer reply (RB09.2)
    jargon = sorted({m.group(0) for m in _JARGON.finditer(case.customer_reply)})
    if jargon:
        problems.append("customer_reply contains internal references: " + ", ".join(jargon)
                        + ". Move them to internal_note and use plain language (RB09.2)")

    # 6. Never mention another customer's IDs (RB09.1)
    own = {(ticket.get("transaction_ref") or "").upper(), ticket["account_id"].upper()}
    for text in (case.customer_reply, case.internal_note):
        for found in _IDS.findall(text):
            if found.upper() not in own:
                problems.append(f"mentions an ID that isn't this customer's: {found} (RB09.1)")

    return problems