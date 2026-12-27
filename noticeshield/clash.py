"""ClashDetector agent (added 27 Dec 2026 for Cosmicraft): compares two or
more analysed notices and flags the collisions a single-notice view hides.

Three clash kinds:
- "deadline": two or more notices share the same primary deadline day.
- "plan-step": dated plan steps from different notices land on the same day
  (submit-day steps are excluded here — they are the deadline clash).
- "money": two or more "Pay / arrange" steps land on the same day, so one
  day carries the combined cash burden.

Every clash names the notices involved and says which one to do first
(highest risk score first). A single notice never produces a clash.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .pipeline import Result
from .risk import _primary_deadline

_MONEY_RE = re.compile(r"₹([\d,]+)")


@dataclass
class Clash:
    kind: str            # "deadline" | "plan-step" | "money"
    when: date
    notices: list[str]   # titles involved, highest-risk first
    detail: str
    severity: str        # HIGH | MEDIUM
    advice: str

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "when": self.when.isoformat(),
            "notices": self.notices,
            "detail": self.detail,
            "severity": self.severity,
            "advice": self.advice,
        }


def _ordered(results: list[Result], today: date) -> list[Result]:
    """Results sorted highest-risk first (ties: earliest deadline first)."""
    def key(r: Result):
        dl = _primary_deadline(r.accepted, today)
        return (-r.risk.score, dl or date.max)
    return sorted(results, key=key)


def detect_clashes(results: list[Result], today: date | None = None) -> list[Clash]:
    today = today or date.today()
    if len(results) < 2:
        return []
    ordered = _ordered(results, today)
    clashes: list[Clash] = []

    # 1. Same-day deadlines.
    by_deadline: dict[date, list[Result]] = {}
    for r in ordered:
        dl = _primary_deadline(r.accepted, today)
        if dl is not None and dl >= today:
            by_deadline.setdefault(dl, []).append(r)
    for dl, group in sorted(by_deadline.items()):
        if len(group) < 2:
            continue
        first, second = group[0], group[1]
        clashes.append(Clash(
            kind="deadline", when=dl,
            notices=[r.title for r in group],
            detail=(f"{len(group)} deadlines on {dl.isoformat()}: " +
                    "; ".join(f"{r.title} (risk {r.risk.score}/100)"
                              for r in group)),
            severity="HIGH",
            advice=(f"Do {first.title} first (risk {first.risk.score}/100 vs "
                    f"{second.risk.score}/100), and ask the office about "
                    f"{second.title} today — do not leave both to the last day."),
        ))

    # 2. Same-day plan steps from different notices (excluding submit day,
    # which is the deadline clash above, and "Pay / arrange" steps, which
    # are the money clash below).
    by_day: dict[date, list[tuple[Result, str]]] = {}
    for r in results:
        for step in r.plan:
            if step.action.startswith(("Submit before", "Pay / arrange")):
                continue
            by_day.setdefault(step.when, []).append((r, step.action))
    for day, items in sorted(by_day.items()):
        titles = {r.title for r, _ in items}
        if len(titles) < 2:
            continue
        first = next(r for r in ordered if r.title in titles)
        clashes.append(Clash(
            kind="plan-step", when=day,
            notices=[r.title for r in ordered if r.title in titles],
            detail=(f"{len(items)} plan steps on {day.isoformat()}: " +
                    "; ".join(f"{r.title}: {a}" for r, a in items)),
            severity="MEDIUM",
            advice=(f"Start with {first.title} — it has the highest risk — "
                    f"and move the other step a day earlier if you can."),
        ))

    # 3. Same-day money: two or more "Pay / arrange" steps on one day.
    by_money_day: dict[date, list[tuple[Result, str]]] = {}
    for r in results:
        for step in r.plan:
            if step.action.startswith("Pay / arrange"):
                by_money_day.setdefault(step.when, []).append((r, step.action))
    for day, items in sorted(by_money_day.items()):
        titles = {r.title for r, _ in items}
        if len(titles) < 2:
            continue
        total = 0.0
        for _, action in items:
            m = _MONEY_RE.search(action)
            if m:
                total += float(m.group(1).replace(",", ""))
        clashes.append(Clash(
            kind="money", when=day,
            notices=[r.title for r in ordered if r.title in titles],
            detail=(f"₹{total:,.0f} due on {day.isoformat()} across "
                    f"{len(items)} notices: " +
                    "; ".join(f"{r.title}: {a}" for r, a in items)),
            severity="HIGH",
            advice=(f"Arrange ₹{total:,.0f} before {day.isoformat()} — "
                    f"the two payments fall on the same day, so neither "
                    f"can wait for the other."),
        ))

    clashes.sort(key=lambda c: (c.when, c.kind))
    return clashes
