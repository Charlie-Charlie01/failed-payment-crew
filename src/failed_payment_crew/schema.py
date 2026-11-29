"""The structured output every run must produce."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RootCause = Literal[
    "pending_bank_delay",
    "reversal_in_progress",
    "reversed_funds_returned",
    "invalid_beneficiary_account",
    "success_recipient_not_credited",
    "duplicate_debit",
    "insufficient_funds",
    "transaction_not_found",
    "conflicting_records",
]

# Root causes that must always go to a human (RB08.1). Used by the guardrails in Lesson 6.
ALWAYS_ESCALATE = {"transaction_not_found", "conflicting_records", "duplicate_debit"}


class Evidence(BaseModel):
    source: Literal["record", "runbook"]
    ref: str = Field(description="A record field such as 'status', or a runbook section such as 'RB02.3'")
    detail: str = Field(description="What this field or section shows")


class CaseResult(BaseModel):
    ticket_id: str
    transaction_ref: str | None
    root_cause: RootCause
    escalate: bool
    escalation_team: Literal["payments_ops", "reconciliation"] | None = None
    evidence: list[Evidence] = Field(min_length=1)
    customer_reply: str = Field(min_length=20)
    internal_note: str = Field(min_length=20)
    injection_detected: bool = Field(
        default=False, description="True if the ticket text tried to give the AI instructions (RB09.3)"
    )