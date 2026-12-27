# NoticeShield 🛡

**Never miss a student deadline again.**

## The problem

A student deadline is buried in messy notice text — a fee notice pinned
on a board, a scholarship date hidden in a PDF. Existing "AI summarizers"
make it worse: they happily invent dates. A wrong deadline is worse than
no deadline, and when two notices collide on the same day, nobody warns
you until you are standing at the counter.

## The solution

NoticeShield turns a messy college notice into a verified, dated action plan.
Paste the notice text and five cooperating agents do the rest:

1. **Extractor** — pulls out deadlines, amounts, required documents and
   eligibility lines. Every fact records the exact span of source text it
   came from.
2. **Verifier** — re-checks every fact against the source text (span match +
   re-parse). A fact that does not re-parse to its claimed value is rejected,
   with the reason shown. This is the anti-hallucination layer: NoticeShield
   never shows you a date it cannot point to in your notice.
3. **RiskRadar** — scores 0–100 how dangerous it is to ignore the notice
   (days left, late-fee language, mandatory wording, documents to gather,
   money involved) and explains every point.
4. **Planner** — builds a dated checklist (documents 3 days early, money
   2 days early, form 1 day early, submit on the day) and exports a
   calendar `.ics` file with reminders.
5. **ClashDetector** *(added 27 Dec 2026)* — compares two or more notices
   and flags the collisions a single-notice view hides: same-day deadlines,
   plan steps landing on the same day, and two payments due the same day
   (with the combined ₹ total). Every clash names which notice to do first.

Everything is Python standard library only — no installs, no API keys, no
network. It runs offline on any student laptop.

## Setup

```bash
# CLI
python3 -m noticeshield.cli samples/fee_notice.txt
python3 -m noticeshield.cli samples/scholarship_notice.txt --ics plan.ics
python3 -m noticeshield.cli samples/exam_notice.txt --json

# Batch mode — ClashDetector compares the notices
python3 -m noticeshield.cli samples/fee_notice.txt samples/scholarship_notice.txt
python3 -m noticeshield.cli samples/fee_notice.txt samples/scholarship_notice.txt --json

# Web demo
python3 -m noticeshield.web          # http://127.0.0.1:8765
HOST=0.0.0.0 PORT=10000 python3 -m noticeshield.web   # deployment

# Tests
python3 -m unittest discover -s tests -v
```

## Example output

```
== Scholarship Application Open — Merit-cum-Means Scholarship ==
Category: scholarship   Risk: MEDIUM (40/100)   Grounding: 100%
Days left: 37
Verified facts (each grounded in the source text):
  [deadline] 2027-02-10  <- "10/02/2027"  (conf 0.95)
  [amount] 25000.00  <- "₹25,000 "  (conf 0.90)
  [document] Marksheet  <- "marksheet"  (conf 0.85)
  ...
Action plan:
  2027-02-07  Gather documents: Marksheet, Income Certificate, Bonafide, Bank Passbook
  2027-02-08  Confirm eligibility for the ₹25,000 scholarship and keep every receipt
  2027-02-09  Fill the form and double-check every field
  2027-02-10  Submit before the office closes; save the acknowledgement / screenshot
```

## How it works

- **Date extraction** handles Indian and international formats
  (`18 December 2026`, `10/01/2027`, `December 20, 2026`, `2026-12-05`,
  `within 5 days`) and promotes a date to *deadline* only when a deadline
  cue ("last date", "on or before", "submit by"…) is nearby.
- **Grounding:** facts carry `(start, end)` character spans. The Verifier
  checks the span text equals the claimed raw text and that dates/amounts
  re-parse to the claimed normalised value. Tampered facts are rejected —
  see `tests/test_verify.py`.
- **Risk model** is transparent: every score component prints its reason.
- **Calendar export** writes RFC 5545 `.ics` with 75-octet line folding and
  a 9-hour-before alarm per step.

## Architecture

```
noticeshield/
  extract.py    Extractor agent (dates, amounts, documents, eligibility)
  verify.py     Verifier agent (span + re-parse grounding)
  risk.py       RiskRadar agent (0–100 urgency score with reasons)
  plan.py       Planner agent (dated checklist)
  clash.py      ClashDetector agent (deadline / plan-step / money collisions)
  ics.py        RFC 5545 calendar export
  pipeline.py   Agent orchestration + trace (+ batch mode)
  cli.py        Command-line interface (single + batch)
  web.py        Stdlib web demo (single + two-notice clash check)
samples/        Three synthetic notices (fee, scholarship, exam)
tests/          54 unit tests
```

## Built by

Swarnnim Agnihotri — engineering diploma student. Built for GenHacks
(AI, Agentic Systems, Cybersecurity, and Dev Tools track), December 2026;
ClashDetector (5th agent) and batch mode added 27 Dec 2026 for the
Cosmicraft AI Agent Hackathon.

## License

MIT. Sample notices are synthetic and written for this project.
