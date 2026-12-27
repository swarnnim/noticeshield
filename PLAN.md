# GenHacks — concept decision, strict-judge critique, day-by-day plan

## Concept chosen: NoticeShield

Multi-agent triage for student notices: Extractor → Verifier → RiskRadar →
Planner, with span-grounded facts and an independent verifier that rejects
any fact it cannot re-parse from the source.

### Why this can win (mapped to the 4×25% criteria)

- **Impact (25%)** — missed deadlines are a universal, costly student
  problem (late fees, lost scholarships, barred exams). The demo shows a
  real failure mode fixed end-to-end, not a toy.
- **Technical execution (25%)** — a working 4-agent pipeline with a full
  trace, CLI + web UI + calendar export, 27 passing tests, zero
  dependencies. Judges can run it in one command.
- **Creativity (25%)** — the differentiator is *verification as an agent*:
  most entries will be LLM wrappers that can hallucinate a deadline.
  NoticeShield's verifier rejects tampered facts on screen. That is a
  memorable, non-obvious twist for an "agentic systems" track.
- **Presentation (25%)** — the demo has a narrative arc (messy notice →
  verified card → tamper rejected → calendar file) that fits 3 minutes.

## Strict-judge critique (and fixes applied)

1. **"This is just regex parsing, not agents."**
   Fix: the pipeline is genuinely multi-agent — separate Extractor and
   Verifier with independent logic, RiskRadar and Planner consuming only
   verified facts, and a printed trace showing each agent's decisions and
   rejections. The submission text explains why deterministic agents beat
   an LLM here (trust + offline + free), turning the critique into the
   pitch. If time allows in the build window, add an optional LLM
   paraphrase step *behind* the verifier (never a source of facts).
2. **"Similar to your other deadline projects — is this recycled?"**
   Fix: fresh code written 4 Dec 2026 (inside the 1 Nov–26 Dec window),
   different problem framing (student notices, documents, fees, ICS),
   different architecture (verifier agent). Keep git history honest; do
   not import code from Homingo/Codegeist.
3. **"Extraction will break on real notices."**
   Fix: ship 3 synthetic samples + invite judges to paste their own; the
   grounding score degrades honestly instead of failing silently. Build
   window adds: more date formats, "last date for X is…" phrasings, and a
   fuzz test over generated notices.
4. **"Risk score looks arbitrary."**
   Fix: every component prints its reason; weights are documented in
   `risk.py` and the README. Build window: add a "why not higher/lower"
   line for the nearest threshold.
5. **"No AI = weak for an AI track."**
   Fix: track is "AI, **Agentic Systems**, Cybersecurity, and Dev Tools" —
   agentic systems qualify on architecture, not model size. The verifier
   agent + trace is the story. Optional LLM slot is designed-in, gated by
   the verifier.

## Remaining build steps (build window: after Codegeist, ~21–25 Dec)

- [x] Harden extractor: 10+ more notice phrasings; fuzz test (200 generated
      notices, grounding must stay 100% on accepted facts) — **DONE 21 Dec:
      200/200 fuzz notices pass, grounding 100%, 0 rejections; suite 45/45**
- [ ] Add "paste your own" demo polish: loading state, sample buttons,
      print-friendly card
- [ ] Optional: OCR via free on-device route only if zero-cost holds;
      otherwise skip (do not add a paid API)
- [ ] Screenshots for Devpost (web demo card, tamper rejection, ICS)
- [ ] Record ≤3:00 demo video (script in SUBMISSION.md), upload YouTube
      unlisted→public with embedding on
- [ ] Create public GitHub repo, push, verify README renders + tests pass
      from a clean clone
- [ ] Fill Devpost submission from SUBMISSION.md; select AI/Agentic track;
      list AI tools used; submit by **25 Dec 2026 evening IST** (deadline
      27 Dec 03:30 IST)

## Day-by-day plan (IST)

- **21 Dec** — extractor hardening + fuzz test; freeze feature scope
  - DONE 21 Dec ~10:00 IST: 15 new date/amount formats (of-form, dotted
    numeric, slash ISO, dash month-name, 2-digit year, year-less with
    inference, "within N working days", "in the next N days", lakh/crore
    amounts, 12 new deadline cues, 10 new document keywords), risk
    "why this level" threshold note (shown in web UI), 200/200 fuzz
    notices pass with grounding 100% and 0 rejections, full suite 45/45.
    **Feature scope frozen after this point** — remaining days are polish,
    screenshots, video, repo, Devpost only. No new extractor features.
- **22 Dec** — web demo polish + screenshots; clean-clone test
- **23 Dec** — record demo video; upload; check embedding
- **24 Dec** — GitHub repo public; Devpost draft filled completely
- **25 Dec** — final verification pass (links, video, track, team) and
  **submit**; keep 26 Dec as buffer only
