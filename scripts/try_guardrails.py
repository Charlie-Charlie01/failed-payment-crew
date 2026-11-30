"""Run the guardrails on good and bad cases."""

from failed_payment_crew.guardrails import check_case, runbook_sections
from failed_payment_crew.schema import CaseResult

ticket = {"ticket_id": "t001", "account_id": "ACC-1001", "transaction_ref": "TXN-000103"}

good = {
    "ticket_id": "t001",
    "transaction_ref": "TXN-000103",
    "root_cause": "pending_bank_delay",
    "escalate": False,
    "evidence": [
        {"source": "record", "ref": "status", "detail": "pending"},
        {"source": "runbook", "ref": "RB01.3", "detail": "under 24h, no escalation"},
    ],
    "customer_reply": "Your transfer is still being processed with the receiving bank.",
    "internal_note": "Pending 2.0h, under the 24h limit in RB01.3. No escalation.",
}


def run(label: str, **changes) -> None:
    case = CaseResult.model_validate({**good, **changes})
    problems = check_case(case, ticket)
    print(f"\n{label}: {'PASS' if not problems else 'BLOCKED'}")
    for p in problems:
        print("   -", p)


print("Runbook sections found:", len(runbook_sections()))

run("1 good case")
run("2 not found, no escalation", root_cause="transaction_not_found", escalate=False,
    evidence=[{"source": "runbook", "ref": "RB08.1", "detail": "reference not in records"}])
run("3 refund promise", customer_reply="Don't worry, you will be refunded within 24 hours.")
run("4 hedged timeline, reversal case", root_cause="reversal_in_progress",
    evidence=[{"source": "runbook", "ref": "RB02.4", "detail": "reversal started"}],
    customer_reply="Your transfer didn't go through and a reversal has started. "
                   "Reversals usually complete within 24 hours.")
run("5 same words, pending case",
    customer_reply="Your transfer is processing. Reversals usually complete within 24 hours.")
run("6 invented citation", evidence=[{"source": "runbook", "ref": "RB42.1", "detail": "made up"}])
run("7 jargon in reply", customer_reply="Your transfer is still processing with the bank. (status = pending; RB01.1)")
run("8 another customer's IDs", internal_note="Customer also asked about ACC-0002 and TXN-000140.")