"""Agent pipeline: Extractor -> Verifier -> RiskRadar -> Planner.

Each agent appends to a shared trace so the demo can show exactly which
agent produced (or rejected) every fact — no black box.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date

from . import extract as extract_mod
from . import ics as ics_mod
from . import plan as plan_mod
from . import risk as risk_mod
from . import verify as verify_mod


@dataclass
class TraceEntry:
    agent: str
    action: str
    detail: str


@dataclass
class Result:
    title: str
    category: str
    risk: risk_mod.Risk
    accepted: list
    rejected: list
    grounding_score: float
    plan: list
    trace: list[TraceEntry] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "category": self.category,
            "risk": asdict(self.risk),
            "grounding_score": round(self.grounding_score, 3),
            "facts": [
                {"kind": f.kind, "value": f.value, "raw": f.raw,
                 "confidence": f.confidence, "note": f.note}
                for f in self.accepted
            ],
            "rejected": [
                {"kind": v.fact.kind, "value": v.fact.value, "reason": v.reason}
                for v in self.rejected
            ],
            "plan": [
                {"when": s.when.isoformat(), "action": s.action, "why": s.why}
                for s in self.plan
            ],
            "trace": [asdict(t) for t in self.trace],
        }


def run_notice(text: str, today: date | None = None) -> Result:
    today = today or date.today()
    trace: list[TraceEntry] = []

    extraction = extract_mod.extract(text, today)
    trace.append(TraceEntry(
        "Extractor", "extract",
        f"{len(extraction.facts)} candidate facts; category={extraction.category}"))

    verification = verify_mod.verify(text, extraction, today)
    trace.append(TraceEntry(
        "Verifier", "verify",
        f"{len(verification.accepted)} accepted, "
        f"{len(verification.rejected)} rejected; "
        f"grounding={verification.grounding_score:.2f}"))
    for v in verification.rejected:
        trace.append(TraceEntry("Verifier", "reject",
                                f"{v.fact.kind}={v.fact.value}: {v.reason}"))

    risk = risk_mod.assess(extraction, verification.accepted, today)
    trace.append(TraceEntry("RiskRadar", "assess",
                            f"score={risk.score} level={risk.level}"))

    steps = plan_mod.build_plan(extraction, verification.accepted, today)
    trace.append(TraceEntry("Planner", "plan", f"{len(steps)} dated steps"))

    return Result(
        title=extraction.title,
        category=extraction.category,
        risk=risk,
        accepted=verification.accepted,
        rejected=verification.rejected,
        grounding_score=verification.grounding_score,
        plan=steps,
        trace=trace,
    )


def run_notice_ics(text: str, today: date | None = None) -> tuple[Result, str]:
    result = run_notice(text, today)
    deadline = risk_mod._primary_deadline(result.accepted, today or date.today())
    return result, ics_mod.make_ics(result.title, result.plan, deadline)


@dataclass
class BatchResult:
    results: list[Result]
    clashes: list = field(default_factory=list)
    trace: list[TraceEntry] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "notices": [r.to_dict() for r in self.results],
            "clashes": [c.to_dict() for c in self.clashes],
            "trace": [asdict(t) for t in self.trace],
        }


def run_batch(texts: list[str], today: date | None = None) -> BatchResult:
    """Analyse several notices and flag the collisions between them.

    The ClashDetector runs after the four per-notice agents, as a fifth
    agent over the batch — see clash.py.
    """
    from . import clash as clash_mod

    today = today or date.today()
    results = [run_notice(t, today) for t in texts]
    clashes = clash_mod.detect_clashes(results, today)
    trace = [TraceEntry(
        "ClashDetector", "detect",
        f"{len(clashes)} clash(es) across {len(results)} notices")]
    for c in clashes:
        trace.append(TraceEntry(
            "ClashDetector", c.kind,
            f"{c.when.isoformat()}: {c.detail}"))
    return BatchResult(results=results, clashes=clashes, trace=trace)


def run_batch_ics(texts: list[str], today: date | None = None) -> tuple[BatchResult, str]:
    batch = run_batch(texts, today)
    today = today or date.today()
    events: list[str] = []
    for result in batch.results:
        deadline = risk_mod._primary_deadline(result.accepted, today)
        events.append(ics_mod.make_ics(result.title, result.plan, deadline))
    # Merge the per-notice calendars into one VCALENDAR (strip the outer
    # BEGIN/END lines of each part, keep one header and one footer).
    body: list[str] = ["BEGIN:VCALENDAR", "VERSION:2.0",
                       "PRODID:-//NoticeShield//GenHacks//EN", "CALSCALE:GREGORIAN"]
    for part in events:
        lines = part.split("\r\n")
        body += lines[4:-2]  # drop BEGIN:VCALENDAR..CALSCALE + END:VCALENDAR
    body.append("END:VCALENDAR")
    return batch, "\r\n".join(body) + "\r\n"
