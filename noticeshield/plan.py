"""Planner agent: turns verified facts into a dated action checklist."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .extract import Extraction, Fact
from .risk import _primary_deadline


@dataclass
class Step:
    when: date
    action: str
    why: str


def build_plan(extraction: Extraction, accepted: list[Fact], today: date) -> list[Step]:
    deadline = _primary_deadline(accepted, today)
    docs = [f.value for f in accepted if f.kind == "document"]
    amounts = [f for f in accepted if f.kind == "amount"]
    steps: list[Step] = []

    if deadline is None:
        steps.append(Step(today, "Re-read the notice and find the deadline",
                          "no verified deadline was extracted"))
        if docs:
            steps.append(Step(today, "Gather documents: " + ", ".join(docs),
                              "documents named in the notice"))
        return steps

    if deadline < today:
        steps.append(Step(today, "Deadline has passed — check for an extension "
                                 "or late window with the office today",
                          f"deadline was {deadline.isoformat()}"))
        return steps

    def at(days_before: int) -> date:
        return max(today, deadline - timedelta(days=days_before))

    if docs:
        steps.append(Step(at(3), "Gather documents: " + ", ".join(docs),
                          "documents take longest; start 3 days early"))
    if amounts:
        total = sum(float(f.value) for f in amounts)
        if extraction.category == "scholarship":
            steps.append(Step(at(2), f"Confirm eligibility for the ₹{total:,.0f} "
                                     "scholarship and keep every receipt",
                              "amount named in the notice (money you receive)"))
        else:
            steps.append(Step(at(2), f"Pay / arrange ₹{total:,.0f} and keep the receipt",
                              "amount named in the notice"))
    steps.append(Step(at(1), "Fill the form and double-check every field",
                      "one calm day before the deadline"))
    steps.append(Step(deadline, "Submit before the office closes; save the "
                                "acknowledgement / screenshot",
                      "final deadline day"))
    steps.sort(key=lambda s: s.when)
    return steps
