"""Fuzz test (21 Dec build window): 200 generated notices.

Every generated notice plants one deadline in a random real-world format,
optionally an amount and documents, plus one plain (non-deadline) date that
must NOT be promoted. The pipeline must:
  * never crash,
  * verify every extracted fact (grounding 100% — zero rejections),
  * recover the planted deadline, amount and documents,
  * keep the plain date as a plain date.

Seeded, so the run is reproducible.
"""
import random
import unittest
from datetime import date, timedelta

from noticeshield.pipeline import run_notice

TODAY = date(2026, 12, 21)
SEED = 20261221
COUNT = 200

MONTH_FULL = ["January", "February", "March", "April", "May", "June", "July",
              "August", "September", "October", "November", "December"]
MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul",
               "Aug", "Sep", "Sept", "Oct", "Nov", "Dec"]


def _ord(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def render_date(d: date, style: str) -> str:
    if style == "dmy_long":
        return f"{d.day} {MONTH_FULL[d.month - 1]} {d.year}"
    if style == "dmy_ord":
        return f"{_ord(d.day)} {MONTH_SHORT[d.month - 1]} {d.year}"
    if style == "mdy_long":
        return f"{MONTH_FULL[d.month - 1]} {d.day}, {d.year}"
    if style == "mdy_short":
        return f"{MONTH_SHORT[d.month - 1]} {d.day}, {d.year}"
    if style == "dmy_num":
        return f"{d.day:02d}/{d.month:02d}/{d.year}"
    if style == "dmy_dash_num":
        return f"{d.day:02d}-{d.month:02d}-{d.year}"
    if style == "iso":
        return d.isoformat()
    if style == "iso_slash":
        return f"{d.year}/{d.month:02d}/{d.day:02d}"
    if style == "dmy_dot":
        return f"{d.day:02d}.{d.month:02d}.{d.year}"
    if style == "of_form":
        return f"the {_ord(d.day)} of {MONTH_FULL[d.month - 1]}, {d.year}"
    if style == "dash_name":
        return f"{d.day:02d}-{MONTH_SHORT[d.month - 1]}-{d.year}"
    if style == "two_digit":
        return f"{d.day} {MONTH_SHORT[d.month - 1]} '{str(d.year)[2:]}"
    if style == "mdy_two_digit":
        return f"{MONTH_SHORT[d.month - 1]} {d.day}, '{str(d.year)[2:]}"
    if style == "yearless_dmy":
        return f"{d.day} {MONTH_FULL[d.month - 1]}"
    if style == "yearless_mdy":
        return f"{MONTH_FULL[d.month - 1]} {d.day}"
    raise ValueError(style)


DATE_STYLES = ["dmy_long", "dmy_ord", "mdy_long", "mdy_short", "dmy_num",
               "dmy_dash_num", "iso", "iso_slash", "dmy_dot", "of_form",
               "dash_name", "two_digit", "mdy_two_digit",
               "yearless_dmy", "yearless_mdy"]

CUE_TEMPLATES = [
    "Last date is {d}.",
    "Last date for submission is {d}.",
    "Submit by {d}.",
    "Submit the form on or before {d}.",
    "The deadline is {d}.",
    "Applications close on {d}.",
    "Forms will be accepted up to {d}.",
    "Pay the fee till {d}.",
    "Last day for submission is {d}.",
    "Register by {d}.",
    "The last date for payment is {d}.",
    "No applications will be accepted after the last date, {d}.",
]

AMOUNTS = [
    ("Rs. 12,500", "12500.00"),
    ("₹25,000", "25000.00"),
    ("INR 850", "850.00"),
    ("Rs 1.5 lakh", "150000.00"),
    ("₹2.25 lakh", "225000.00"),
    ("Rs. 500", "500.00"),
]

DOCS = [("aadhaar card", "Aadhaar"),
        ("marksheet", "Marksheet"),
        ("bonafide certificate", "Bonafide"),
        ("fee receipt", "Fee Receipt"),
        ("bank passbook", "Bank Passbook"),
        ("income certificate", "Income Certificate"),
        ("passport size photo", "Passport Size Photo"),
        ("hall ticket", "Hall Ticket"),
        ("migration certificate", "Migration Certificate"),
        ("caste certificate", "Caste Certificate")]

CATEGORY_OPENERS = {
    "fee": "NOTICE: Semester Fee Payment",
    "scholarship": "NOTICE: Merit Scholarship Applications",
    "exam": "NOTICE: Semester Examination Forms",
    "admission": "NOTICE: Admission Document Verification",
    "placement": "NOTICE: Campus Placement Drive Registration",
    "event": "NOTICE: Annual Tech Fest Registration",
}


def build_notice(rng: random.Random) -> dict:
    category = rng.choice(list(CATEGORY_OPENERS))
    deadline = TODAY + timedelta(days=rng.randint(10, 90))
    style = rng.choice(DATE_STYLES)
    rendered = render_date(deadline, style)
    if rng.random() < 0.18:
        # relative deadline instead of an absolute date
        n = rng.randint(2, 20)
        if rng.random() < 0.5:
            cue = f"Submit within {n} days."
        else:
            cue = f"Apply in the next {n} days."
        expected_deadline = (TODAY + timedelta(days=n)).isoformat()
    else:
        cue = rng.choice(CUE_TEMPLATES).format(d=rendered)
        expected_deadline = deadline.isoformat()

    # plain date: published long ago, must stay a plain date. A filler
    # sentence keeps the cue phrase >40 chars away so the cue window
    # cannot promote it.
    plain = TODAY - timedelta(days=rng.randint(20, 60))
    plain_text = render_date(plain, rng.choice(["dmy_long", "mdy_long"]))
    filler = ("Students are advised to check the department notice board "
              "regularly for updates and to keep their documents ready.")

    amount_text, amount_value = ("", None)
    if rng.random() < 0.6:
        amount_text, amount_value = rng.choice(AMOUNTS)
    docs = rng.sample(DOCS, rng.randint(0, 3))
    lines = [CATEGORY_OPENERS[category],
             f"Timetable published on {plain_text}.",
             filler,
             cue]
    if amount_text:
        lines.append(f"The amount payable is {amount_text}.")
    if docs:
        lines.append("Bring your " + ", ".join(p for p, _ in docs) + " to the office.")
    if rng.random() < 0.5:
        lines.append("This notice is only for students of the current batch.")
    if rng.random() < 0.4:
        lines.append("Submission is mandatory. No extension will be given.")
    return {
        "text": "\n".join(lines),
        "deadline": expected_deadline,
        "plain": plain.isoformat(),
        "amount": amount_value,
        "docs": [expected for _, expected in docs],
    }


class TestFuzz200(unittest.TestCase):
    def test_200_generated_notices(self):
        rng = random.Random(SEED)
        failures = []
        for i in range(COUNT):
            notice = build_notice(rng)
            try:
                result = run_notice(notice["text"], TODAY)
            except Exception as exc:  # noqa: BLE001 - fuzz must surface crashes
                failures.append(f"#{i}: CRASH {exc!r} :: {notice['text']!r}")
                continue
            problems = []
            if result.grounding_score != 1.0:
                problems.append(
                    f"grounding {result.grounding_score} "
                    f"(rejected: {[(v.fact.kind, v.fact.value, v.reason) for v in result.rejected]})")
            deadlines = [f.value for f in result.accepted if f.kind == "deadline"]
            if notice["deadline"] not in deadlines:
                problems.append(f"deadline {notice['deadline']} missing; got {deadlines}")
            plain = [f for f in result.accepted
                     if f.value == notice["plain"] and f.kind == "date"]
            if not plain:
                got = [(f.kind, f.value) for f in result.accepted]
                problems.append(f"plain date {notice['plain']} not a plain date; got {got}")
            if notice["amount"]:
                amounts = [f.value for f in result.accepted if f.kind == "amount"]
                if notice["amount"] not in amounts:
                    problems.append(f"amount {notice['amount']} missing; got {amounts}")
            for doc in notice["docs"]:
                found = [f.value for f in result.accepted if f.kind == "document"]
                if doc not in found:
                    problems.append(f"document {doc!r} missing; got {found}")
            for f in result.accepted:
                if notice["text"][f.span[0]:f.span[1]] != f.raw:
                    problems.append(f"span/raw mismatch for {f!r}")
            if problems:
                failures.append(f"#{i}: " + "; ".join(problems) +
                                f" :: {notice['text']!r}")
        self.assertEqual(failures, [], f"{len(failures)}/{COUNT} fuzz notices failed")


if __name__ == "__main__":
    unittest.main()
