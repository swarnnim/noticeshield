"""RiskRadar agent: scores how dangerous it is to ignore a notice."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .extract import Extraction, Fact


@dataclass
class Risk:
    score: int            # 0..100
    level: str            # LOW | MEDIUM | HIGH | CRITICAL | EXPIRED
    days_left: int | None
    reasons: list[str]
    threshold_note: str = ""  # why this level, not the one above/below


def _threshold_note(score: int, level: str) -> str:
    """Nearest-band explanation, e.g. '15 points below CRITICAL (70)'."""
    bands = (("CRITICAL", 70), ("HIGH", 45), ("MEDIUM", 25), ("LOW", 0))
    if level == "EXPIRED":
        return "deadline already passed; no threshold applies"
    idx = next(i for i, (name, _) in enumerate(bands) if name == level)
    if idx == 0:  # CRITICAL: nothing above
        return f"top band; {score - bands[0][1]} points above HIGH (45)"
    upper_name, upper_lo = bands[idx - 1]
    own_lo = bands[idx][1]
    if idx == len(bands) - 1:  # LOW: nothing below
        return f"{upper_lo - score} points below {upper_name} ({upper_lo})"
    return (f"{upper_lo - score} points below {upper_name} ({upper_lo}); "
            f"{score - own_lo} points into {level} (from {own_lo})")


def _primary_deadline(facts: list[Fact], today: date) -> date | None:
    deadlines = [date.fromisoformat(f.value) for f in facts if f.kind == "deadline"]
    if not deadlines:
        return None
    future = [d for d in deadlines if d >= today]
    return min(future) if future else max(deadlines)


def assess(extraction: Extraction, accepted: list[Fact], today: date) -> Risk:
    reasons: list[str] = []
    score = 0
    deadline = _primary_deadline(accepted, today)
    days_left = (deadline - today).days if deadline else None

    if deadline is None:
        reasons.append("no verified deadline found")
        score += 10
    elif days_left < 0:
        return Risk(100, "EXPIRED", days_left,
                    [f"deadline {deadline.isoformat()} already passed"],
                    _threshold_note(100, "EXPIRED"))
    elif days_left <= 2:
        score += 50
        reasons.append(f"deadline in {days_left} day(s)")
    elif days_left <= 7:
        score += 35
        reasons.append(f"deadline in {days_left} days")
    elif days_left <= 14:
        score += 20
        reasons.append(f"deadline in {days_left} days")
    elif days_left <= 30:
        score += 10
        reasons.append(f"deadline in {days_left} days")
    else:
        reasons.append(f"deadline in {days_left} days")

    if extraction.has_late_fee:
        score += 20
        reasons.append("late fee / penalty mentioned")
    if extraction.is_mandatory:
        score += 15
        reasons.append("mandatory language in notice")
    docs = [f for f in accepted if f.kind == "document"]
    if docs:
        score += min(15, 5 * len(docs))
        reasons.append(f"{len(docs)} document(s) to gather")
    amounts = [f for f in accepted if f.kind == "amount"]
    if amounts:
        score += 10
        reasons.append("money involved: " +
                       ", ".join(f"₹{float(f.value):,.0f}" for f in amounts))

    score = min(100, score)
    level = ("CRITICAL" if score >= 70 else "HIGH" if score >= 45
             else "MEDIUM" if score >= 25 else "LOW")
    return Risk(score, level, days_left, reasons, _threshold_note(score, level))
