"""Feed CaseResult good and bad data and see what it accepts."""

import json

from pydantic import ValidationError

from failed_payment_crew.schema import CaseResult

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


def attempt(label: str, data: dict) -> None:
    try:
        CaseResult.model_validate(data)
        print(f"{label}: accepted")
    except ValidationError as exc:
        err = exc.errors()[0]
        print(f"{label}: REJECTED  field={err['loc']}  reason={err['msg'][:60]}")


attempt("1 good case       ", good)
attempt("2 made-up cause   ", {**good, "root_cause": "bank_was_slow"})
attempt("3 no evidence     ", {**good, "evidence": []})
attempt("4 missing reply   ", {k: v for k, v in good.items() if k != "customer_reply"})
attempt("5 evidence source ", {**good, "evidence": [{"source": "my_gut", "ref": "x", "detail": "trust me"}]})
attempt("6 escalate=maybe  ", {**good, "escalate": "maybe"})
attempt("7 not found, calm ", {**good, "root_cause": "transaction_not_found", "escalate": False})

# What an AI really returns is TEXT. Turn JSON text into a checked object:
raw_text = json.dumps(good)
case = CaseResult.model_validate_json(raw_text)
print("\nFrom JSON text ->", type(case).__name__, "| root_cause =", case.root_cause,
      "| escalation_team =", case.escalation_team)