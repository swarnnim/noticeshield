"""Extractor agent: pulls structured facts out of a messy student notice.

Deterministic and stdlib-only. Every fact records the exact character span
of the source text it came from so the Verifier can re-check it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

DEADLINE_CUES = (
    "last date", "deadline", "submit by", "submitted by", "on or before",
    "closes", "closing date", "due date", "due by", "apply by", "before",
    "no later than", "final date",
    # hardening (21 Dec): more real notice phrasings
    "till", "until", "up to", "last day", "closing on", "pay by",
    "register by", "enrol by", "enroll by", "submission closes",
    "applications close", "last date for",
)

DOCUMENT_KEYWORDS = (
    "aadhaar", "aadhar", "marksheet", "mark sheet", "bonafide", "id card",
    "identity card", "photograph", "photo", "caste certificate",
    "income certificate", "bank passbook", "passbook", "hall ticket",
    "admit card", "fee receipt", "migration certificate",
    "leaving certificate", "transfer certificate", "domicile",
    "birth certificate", "pan card", "ration card", "medical certificate",
    "character certificate", "gap certificate", "ews certificate",
    # hardening (21 Dec)
    "passport size photo", "passport photo", "signature", "undertaking",
    "no objection certificate", "bank statement", "income proof",
    "address proof", "fee challan", "school leaving certificate",
)

CATEGORY_KEYWORDS = {
    "exam": ("exam", "examination", "hall ticket", "admit card", "timetable", "paper"),
    "fee": ("fee", "payment", "pay ", "challan", "tuition", "fine", "late fee"),
    "scholarship": ("scholarship", "freeship", "bursary", "stipend"),
    "admission": ("admission", "enrol", "enroll", "registration", "seat allotment"),
    "placement": ("placement", "internship", "recruitment", "drive", "interview"),
    "event": ("workshop", "seminar", "hackathon", "competition", "fest", "webinar"),
    "holiday": ("holiday", "vacation", "closed", "reopen"),
}

LATE_FEE_CUES = ("late fee", "fine of", "penalty", "late fine", "additional charge")
MANDATORY_CUES = ("mandatory", "compulsory", "must", "required", "no extension", "will not be accepted")


@dataclass
class Fact:
    kind: str            # deadline | date | amount | document | eligibility
    value: str           # normalised value (ISO date, amount number, doc name)
    raw: str             # exact source text
    span: tuple[int, int]
    confidence: float
    note: str = ""


@dataclass
class Extraction:
    facts: list[Fact] = field(default_factory=list)
    category: str = "general"
    title: str = ""
    has_late_fee: bool = False
    is_mandatory: bool = False

    def deadlines(self) -> list[Fact]:
        return [f for f in self.facts if f.kind == "deadline"]

    def amounts(self) -> list[Fact]:
        return [f for f in self.facts if f.kind == "amount"]

    def documents(self) -> list[Fact]:
        return [f for f in self.facts if f.kind == "document"]


def _year(s: str) -> int:
    """2-digit years ('26) mean 2000s; 4-digit years pass through."""
    y = int(s)
    return 2000 + y if y < 100 else y


def _mk_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _infer_year(m: int, d: int, today: date) -> int:
    """Year-less date ("10 January"): this year if still ahead, else next."""
    if _mk_date(today.year, m, d) is not None and date(today.year, m, d) >= today:
        return today.year
    return today.year + 1


_DATE_PATTERNS = [
    # 5 December 2026 / 5th Dec 2026 / 5 Dec '26
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?\s+'?(\d{2,4})\b"), "dmy_name"),
    # December 5, 2026 / Dec 5 2026 / Dec 5, '26
    (re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+('?\d{2,4})\b"), "mdy_name"),
    # 05/12/2026 or 05-12-2026 (Indian DD/MM/YYYY)
    (re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b"), "dmy_num"),
    # 2026-12-05
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "iso"),
    # hardening (21 Dec)
    # 5th of December 2026 / the 5th of December, 2026
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+of\s+([A-Za-z]{3,9})\.?,?\s+'?(\d{2,4})\b"), "dmy_of_name"),
    # 05.12.2026 (dotted DD.MM.YYYY)
    (re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b"), "dmy_dot"),
    # 2026/12/05 (slash ISO)
    (re.compile(r"\b(\d{4})/(\d{1,2})/(\d{1,2})\b"), "iso_slash"),
    # 05-Dec-2026
    (re.compile(r"\b(\d{1,2})-([A-Za-z]{3,9})\.?-(\d{2,4})\b"), "dmy_dash_name"),
    # year-less: "10 January" / "January 10" (year inferred from today)
    (re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?\b"), "dmy_name_noyear"),
    (re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b"), "mdy_name_noyear"),
]

_NOYEAR_KINDS = ("dmy_name_noyear", "mdy_name_noyear")


def _parse_date_match(kind: str, m: re.Match, today: date | None = None) -> date | None:
    g = m.groups()
    if kind == "dmy_name":
        mon = MONTHS.get(g[1].lower())
        return _mk_date(_year(g[2]), mon, int(g[0])) if mon else None
    if kind == "mdy_name":
        mon = MONTHS.get(g[0].lower())
        return _mk_date(_year(g[2].lstrip("'")), mon, int(g[1])) if mon else None
    if kind == "dmy_num":
        return _mk_date(int(g[2]), int(g[1]), int(g[0]))
    if kind == "iso":
        return _mk_date(int(g[0]), int(g[1]), int(g[2]))
    if kind == "dmy_of_name":
        mon = MONTHS.get(g[1].lower())
        return _mk_date(_year(g[2]), mon, int(g[0])) if mon else None
    if kind == "dmy_dot":
        return _mk_date(int(g[2]), int(g[1]), int(g[0]))
    if kind == "iso_slash":
        return _mk_date(int(g[0]), int(g[1]), int(g[2]))
    if kind == "dmy_dash_name":
        mon = MONTHS.get(g[1].lower())
        return _mk_date(_year(g[2]), mon, int(g[0])) if mon else None
    if kind == "dmy_name_noyear":
        mon = MONTHS.get(g[1].lower())
        if not mon or today is None:
            return None
        return _mk_date(_infer_year(mon, int(g[0]), today), mon, int(g[0]))
    if kind == "mdy_name_noyear":
        mon = MONTHS.get(g[0].lower())
        if not mon or today is None:
            return None
        return _mk_date(_infer_year(mon, int(g[1]), today), mon, int(g[1]))
    return None


def _has_deadline_cue(text: str, span: tuple[int, int]) -> bool:
    window = text[max(0, span[0] - 80): span[1] + 40].lower()
    return any(cue in window for cue in DEADLINE_CUES)


def extract_dates(text: str, today: date) -> list[Fact]:
    facts: list[Fact] = []
    seen: set[tuple[int, int]] = set()
    for pattern, kind in _DATE_PATTERNS:
        for m in pattern.finditer(text):
            span = (m.start(), m.end())
            if span in seen:
                continue
            if kind in _NOYEAR_KINDS:
                # "5 December 2026" must not also match as year-less "5 December"
                if re.match(r"\s*,?\s*'?\d{2,4}\b", text[m.end():]):
                    continue
            d = _parse_date_match(kind, m, today)
            if d is None:
                continue
            seen.add(span)
            is_deadline = _has_deadline_cue(text, span)
            note = ("deadline cue nearby" if is_deadline else "plain date")
            if kind in _NOYEAR_KINDS:
                note += "; year inferred"
            facts.append(Fact(
                kind="deadline" if is_deadline else "date",
                value=d.isoformat(),
                raw=m.group(0),
                span=span,
                confidence=0.95 if is_deadline else 0.8,
                note=note,
            ))
    # relative deadlines: "within 7 days", "within 5 working days",
    # "in the next 3 days"
    for m in re.finditer(r"\bwithin\s+(\d{1,2})\s+(?:working\s+)?days?\b", text, re.I):
        d = today + timedelta(days=int(m.group(1)))
        facts.append(Fact("deadline", d.isoformat(), m.group(0),
                          (m.start(), m.end()), 0.7, "relative deadline"))
    for m in re.finditer(r"\bin\s+(?:the\s+)?next\s+(\d{1,2})\s+days?\b", text, re.I):
        d = today + timedelta(days=int(m.group(1)))
        facts.append(Fact("deadline", d.isoformat(), m.group(0),
                          (m.start(), m.end()), 0.7, "relative deadline"))
    facts.sort(key=lambda f: f.span[0])
    return facts


_AMOUNT_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d{1,2})?)\s*(?:/-)?", re.I)

_AMOUNT_LAKH_RE = re.compile(
    r"(?:₹|Rs\.?|INR)\s*([\d,]+(?:\.\d{1,2})?)\s*(lakh|lakhs|crore|crores)\b", re.I)

_LAKH_MULTIPLIER = {"lakh": 100_000, "lakhs": 100_000,
                    "crore": 10_000_000, "crores": 10_000_000}


def extract_amounts(text: str) -> list[Fact]:
    facts = []
    for m in _AMOUNT_LAKH_RE.finditer(text):
        num = m.group(1).replace(",", "")
        try:
            value = float(num) * _LAKH_MULTIPLIER[m.group(2).lower()]
        except ValueError:
            continue
        facts.append(Fact("amount", f"{value:.2f}", m.group(0),
                          (m.start(), m.end()), 0.9, "currency amount"))
    lakh_spans = [f.span for f in facts]
    for m in _AMOUNT_RE.finditer(text):
        if any(s[0] <= m.start() < s[1] for s in lakh_spans):
            continue  # already captured as a lakh/crore amount
        num = m.group(1).replace(",", "")
        try:
            value = float(num)
        except ValueError:
            continue
        facts.append(Fact("amount", f"{value:.2f}", m.group(0),
                          (m.start(), m.end()), 0.9, "currency amount"))
    facts.sort(key=lambda f: f.span[0])
    return facts


def extract_documents(text: str) -> list[Fact]:
    facts = []
    lower = text.lower()
    for kw in DOCUMENT_KEYWORDS:
        idx = lower.find(kw)
        if idx >= 0:
            facts.append(Fact("document", kw.title(), text[idx:idx + len(kw)],
                              (idx, idx + len(kw)), 0.85, "document keyword"))
    # de-duplicate overlapping keyword hits (e.g. "mark sheet" vs "marksheet")
    facts.sort(key=lambda f: f.span[0])
    deduped: list[Fact] = []
    for f in facts:
        if deduped and f.span[0] < deduped[-1].span[1]:
            continue
        deduped.append(f)
    return deduped


def extract_eligibility(text: str) -> list[Fact]:
    facts = []
    for m in re.finditer(r"[^.\n]*\b(eligible|only for|open to|students of)\b[^.\n]*\.?",
                         text, re.I):
        raw = " ".join(m.group(0).split())
        if 10 <= len(raw) <= 220:
            facts.append(Fact("eligibility", raw, raw,
                              (m.start(), m.end()), 0.75, "eligibility sentence"))
    return facts[:3]


def classify(text: str) -> str:
    lower = text.lower()
    best, best_hits = "general", 0
    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in lower)
        if hits > best_hits:
            best, best_hits = cat, hits
    return best


def extract_title(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if len(line) >= 8:
            return line[:120]
    return "Untitled notice"


def extract(text: str, today: date | None = None) -> Extraction:
    today = today or date.today()
    lower = text.lower()
    ex = Extraction(
        category=classify(text),
        title=extract_title(text),
        has_late_fee=any(c in lower for c in LATE_FEE_CUES),
        is_mandatory=any(c in lower for c in MANDATORY_CUES),
    )
    ex.facts.extend(extract_dates(text, today))
    ex.facts.extend(extract_amounts(text))
    ex.facts.extend(extract_documents(text))
    ex.facts.extend(extract_eligibility(text))
    return ex
