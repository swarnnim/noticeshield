# Devpost submission draft — NoticeShield (GenHacks)

Track: **AI, Agentic Systems, Cybersecurity, and Dev Tools**
Team: Swarnnim Agnihotri (solo)

## Tagline

Four agents read your college notice, verify every fact against the source
text, score the risk of ignoring it, and hand you a dated plan — so a
buried deadline never costs you a semester again.

## Inspiration

Every student has a story: a fee notice pinned on a board, a scholarship
deadline buried in a PDF, a hall-ticket date mentioned once in a corridor.
The information exists — it is just locked inside messy, unstructured
notice text. Existing "AI summarizers" make it worse: they happily invent
dates. A wrong deadline is worse than no deadline. NoticeShield was built
around one rule: **never show a fact you cannot point to in the source.**

## What it does

Paste any student notice (fee, scholarship, exam, admission…). Four agents
cooperate:

1. **Extractor** pulls deadlines, amounts, required documents and
   eligibility lines — each fact carrying the exact character span it came
   from.
2. **Verifier** re-checks every fact: the span must match, and dates and
   amounts must re-parse to the claimed value. Anything that fails is
   rejected on screen, with the reason. The UI shows a grounding score.
3. **RiskRadar** scores 0–100 how dangerous it is to ignore the notice —
   days left, late-fee language, mandatory wording, documents, money — and
   prints the reason for every point.
4. **Planner** builds a dated checklist (documents 3 days early, money
   2 days early, form 1 day early, submit on the day) and exports a
   calendar `.ics` with reminders.

## How we built it

Python 3 standard library only — no installs, no API keys, no network, so
it runs offline on any student laptop. The extractor is a deterministic
parser tuned for real notice formats (Indian `10/01/2027`, `18 December
2026`, `within 5 days`, ₹/Rs./INR amounts, document keywords like
bonafide/marksheet/passbook). The verifier is a separate agent with its
own re-parse logic, so extraction and checking cannot share a bug. A
stdlib `http.server` web demo and a CLI share one pipeline; 27 unit tests
cover extraction, tamper-rejection, risk scoring, planning and RFC 5545
calendar output.

## Challenges we ran into

- A date is not always a deadline: "timetable published on December 20"
  must not become a deadline. We promote dates only when a deadline cue
  ("last date", "on or before"…) is nearby.
- Scholarship money is received, not paid — the planner's wording had to
  become category-aware.
- Calendar files are picky: RFC 5545 needs 75-octet line folding and
  proper escaping, which the tests enforce.

## Accomplishments that we're proud of

- The verifier actually catches lies: tamper with an extracted date and it
  is rejected with "date does not re-parse to claimed value" — proven by
  tests, shown live in the demo.
- The whole system is ~700 lines of dependency-free Python that a student
  can run with zero setup.
- Every number on screen is explainable: risk reasons, confidence scores
  and the full agent trace are printed, not hidden.

## What we learned

Grounding beats generation for deadline work. A small deterministic
extractor plus an independent verifier is more trustworthy than a large
model asked to "summarize" — and it is free, offline and testable.

## What's next for NoticeShield

- OCR input for photographed notice boards (still on-device).
- Hindi/Gujarati notice support.
- A shared "notice inbox" for a whole class, with per-student plans.
- Optional LLM paraphrasing *behind* the verifier, so generated text can
  never introduce an unverified fact.

## Built with

Python 3 (standard library only: `re`, `datetime`, `http.server`,
`unittest`), HTML/CSS. AI assistance (Muse) was used for research,
code drafting and review during the hackathon; all code was tested and
verified by the entrant. Sample notices are synthetic.

## Demo video script (≤ 3:00)

- 0:00–0:20 — Hook: "This fee notice cost a student ₹500 and a semester
  of stress. The deadline was in the text all along." Show the raw notice.
- 0:20–1:00 — Paste the fee notice into the web demo. Point at the
  verified facts with their source snippets, risk HIGH, the dated plan.
- 1:00–1:40 — The trust moment: open the Verifier. Show a tampered fact
  being rejected (run the tamper test / edit a date in the JSON and
  re-verify). "NoticeShield would rather show nothing than show a wrong
  date."
- 1:40–2:20 — Scholarship notice: different category, documents checklist,
  download the `.ics`, open it in a calendar.
- 2:20–2:50 — CLI run + test suite (27 tests) for the technical judges.
- 2:50–3:00 — Close: name, track, "built by Swarnnim Agnihotri, stdlib
  only, runs offline."
