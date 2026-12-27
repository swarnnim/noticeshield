"""Verifier agent: re-checks every extracted fact against the source text.

This is NoticeShield's anti-hallucination layer. A fact only survives if the
exact source span still contains the raw text it claims to come from, and
dates/amounts re-parse to the same normalised value.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .extract import (
    Extraction, Fact, _AMOUNT_LAKH_RE, _AMOUNT_RE, _LAKH_MULTIPLIER,
    _parse_date_match, _DATE_PATTERNS,
)


@dataclass
class Verdict:
    fact: Fact
    ok: bool
    reason: str


@dataclass
class Verification:
    verdicts: list[Verdict] = field(default_factory=list)

    @property
    def accepted(self) -> list[Fact]:
        return [v.fact for v in self.verdicts if v.ok]

    @property
    def rejected(self) -> list[Verdict]:
        return [v for v in self.verdicts if not v.ok]

    @property
    def grounding_score(self) -> float:
        if not self.verdicts:
            return 1.0
        return sum(1 for v in self.verdicts if v.ok) / len(self.verdicts)


def _reparse_date(raw: str, today: date | None = None) -> date | None:
    for pattern, kind in _DATE_PATTERNS:
        m = pattern.search(raw)
        if m:
            return _parse_date_match(kind, m, today or date.today())
    return None


def verify_fact(text: str, fact: Fact, today: date | None = None) -> Verdict:
    start, end = fact.span
    if start < 0 or end > len(text) or start >= end:
        return Verdict(fact, False, "span out of range")
    span_text = text[start:end]
    if fact.kind == "eligibility":
        if " ".join(span_text.split()) != fact.raw:
            return Verdict(fact, False, "eligibility sentence does not match its span")
        return Verdict(fact, True, "sentence matches source span")
    if span_text != fact.raw:
        return Verdict(fact, False,
                       f"span text {span_text!r} != claimed raw {fact.raw!r}")
    if fact.kind in ("deadline", "date"):
        if fact.note == "relative deadline":
            return Verdict(fact, True, "relative deadline grounded in span")
        reparsed = _reparse_date(span_text, today)
        if reparsed is None or reparsed.isoformat() != fact.value:
            return Verdict(fact, False, "date does not re-parse to claimed value")
        return Verdict(fact, True, "date re-parses to claimed value")
    if fact.kind == "amount":
        m = _AMOUNT_LAKH_RE.search(span_text)
        if m:
            value = (float(m.group(1).replace(",", "")) *
                     _LAKH_MULTIPLIER[m.group(2).lower()])
            if f"{value:.2f}" != fact.value:
                return Verdict(fact, False, "amount does not re-parse to claimed value")
            return Verdict(fact, True, "amount re-parses to claimed value")
        m = _AMOUNT_RE.search(span_text)
        if not m:
            return Verdict(fact, False, "amount pattern missing in span")
        value = float(m.group(1).replace(",", ""))
        if f"{value:.2f}" != fact.value:
            return Verdict(fact, False, "amount does not re-parse to claimed value")
        return Verdict(fact, True, "amount re-parses to claimed value")
    if fact.kind == "document":
        if fact.value.lower() not in span_text.lower():
            return Verdict(fact, False, "document keyword missing in span")
        return Verdict(fact, True, "keyword present in span")
    return Verdict(fact, False, f"unknown fact kind {fact.kind!r}")


def verify(text: str, extraction: Extraction, today: date | None = None) -> Verification:
    return Verification([verify_fact(text, f, today) for f in extraction.facts])
