"""The one custom tool: look up a transaction for the ticket's own account."""

from __future__ import annotations

import json

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

from . import db


class LookupInput(BaseModel):
    ref: str = Field(description="The transaction reference from the ticket, e.g. TXN-000123. Empty string if none.")


class LookupTransactionTool(BaseTool):
    # What the AI sees: a name, a description, and the shape of the input.
    name: str = "lookup_transaction"
    description: str = (
        "Look up one transaction by reference for the customer who raised this ticket. "
        "Returns the record with age_hours (hours between the transfer and the ticket), "
        "or found=false if the reference doesn't exist on this customer's account."
    )
    args_schema: type[BaseModel] = LookupInput

    # Fixed when the tool is created, per ticket. The AI can't change these.
    account_id: str
    ticket_created_at: str
    calls: list[dict] = Field(default_factory=list)

    def _run(self, ref: str) -> str:
        """What actually runs when the AI asks to use the tool."""
        record = db.get_transaction(ref, self.account_id)
        if record is None:
            result = {
                "found": False,
                "ref": ref or None,
                "note": "No record for this reference on this customer's account (RB08.1).",
            }
        else:
            record["age_hours"] = db.age_hours(record, self.ticket_created_at)
            result = {"found": True, "record": record}
        self.calls.append({"tool": self.name, "ref": ref, "found": result["found"]})
        return json.dumps(result)