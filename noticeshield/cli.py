"""Command-line interface: python -m noticeshield.cli <notice.txt> [--ics out.ics] [--json]
Batch mode: python -m noticeshield.cli <a.txt> <b.txt> [more...] — the
ClashDetector (5th agent) flags deadline / plan-step / money collisions."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date

from .pipeline import run_batch, run_batch_ics, run_notice, run_notice_ics


def _render_clashes(batch) -> str:
    if not batch.clashes:
        return ("No clashes: the deadlines and plan steps do not collide.")
    lines = [f"== Deadline clashes ({len(batch.clashes)}) =="]
    for c in batch.clashes:
        lines.append(f"[{c.severity}] {c.kind} — {c.when.isoformat()}")
        lines.append(f"  {c.detail}")
        lines.append(f"  Advice: {c.advice}")
    return "\n".join(lines)


def _render(result) -> str:
    lines = [f"== {result.title} ==",
             f"Category: {result.category}   "
             f"Risk: {result.risk.level} ({result.risk.score}/100)   "
             f"Grounding: {result.grounding_score:.0%}"]
    if result.risk.days_left is not None:
        lines.append(f"Days left: {result.risk.days_left}")
    lines.append("Why this risk level:")
    lines += [f"  - {r}" for r in result.risk.reasons]
    lines.append("Verified facts (each grounded in the source text):")
    for f in result.accepted:
        lines.append(f"  [{f.kind}] {f.value}  <- \"{f.raw}\"  (conf {f.confidence:.2f})")
    if result.rejected:
        lines.append("Rejected by Verifier:")
        for v in result.rejected:
            lines.append(f"  [{v.fact.kind}] {v.fact.value}: {v.reason}")
    lines.append("Action plan:")
    for s in result.plan:
        lines.append(f"  {s.when.isoformat()}  {s.action}")
    lines.append("Agent trace:")
    for t in result.trace:
        lines.append(f"  {t.agent}: {t.action} — {t.detail}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="noticeshield",
                                 description="Triage a student notice into a verified action plan.")
    ap.add_argument("files", nargs="*", help="notice text files ('-' for stdin)")
    ap.add_argument("--ics", metavar="PATH", help="also write a calendar .ics file")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--today", metavar="YYYY-MM-DD",
                    help="pretend today is this date (for demos/tests)")
    args = ap.parse_args(argv)

    texts: list[str] = []
    if not args.files or args.files == ["-"]:
        texts = [sys.stdin.read()]
    else:
        for path in args.files:
            with open(path, encoding="utf-8") as fh:
                texts.append(fh.read())
    if not any(t.strip() for t in texts):
        print("error: empty notice text", file=sys.stderr)
        return 2

    today = date.fromisoformat(args.today) if args.today else None

    if len(texts) > 1:
        if args.ics:
            batch, ics_text = run_batch_ics(texts, today)
            with open(args.ics, "w", encoding="utf-8", newline="") as fh:
                fh.write(ics_text)
        else:
            batch = run_batch(texts, today)
        if args.json:
            print(json.dumps(batch.to_dict(), indent=2, ensure_ascii=False))
        else:
            for result in batch.results:
                print(_render(result))
                print()
            print(_render_clashes(batch))
            for t in batch.trace:
                print(f"  {t.agent}: {t.action} — {t.detail}")
            if args.ics:
                print(f"\nCombined calendar written to {args.ics}")
        return 0

    text = texts[0]
    if args.ics:
        result, ics_text = run_notice_ics(text, today)
        with open(args.ics, "w", encoding="utf-8", newline="") as fh:
            fh.write(ics_text)
    else:
        result = run_notice(text, today)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(_render(result))
        if args.ics:
            print(f"\nCalendar written to {args.ics}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
