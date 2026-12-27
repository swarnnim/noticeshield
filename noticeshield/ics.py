"""Calendar export: RFC 5545 .ics generation (stdlib only)."""
from __future__ import annotations

from datetime import date, datetime, timezone

from .plan import Step


def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def _fold(line: str) -> str:
    # RFC 5545: fold lines longer than 75 octets
    out, cur = [], line
    while len(cur.encode("utf-8")) > 73:
        cut = 73
        while len(cur[:cut].encode("utf-8")) > 73:
            cut -= 1
        out.append(cur[:cut])
        cur = " " + cur[cut:]
    out.append(cur)
    return "\r\n".join(out)


def make_ics(title: str, steps: list[Step], deadline: date | None,
             uid_seed: str = "noticeshield") -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//NoticeShield//GenHacks//EN", "CALSCALE:GREGORIAN"]
    events = list(steps)
    if deadline is not None:
        events.append(Step(deadline, f"DEADLINE: {title}", "final deadline"))
    for i, step in enumerate(events):
        uid = f"{uid_seed}-{i}-{step.when.isoformat()}@noticeshield.local"
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{step.when.strftime('%Y%m%d')}",
            _fold(f"SUMMARY:{_escape(step.action)}"),
            _fold(f"DESCRIPTION:{_escape(step.why)} (NoticeShield: {_escape(title)})"),
            "BEGIN:VALARM",
            "TRIGGER:-PT9H",
            "ACTION:DISPLAY",
            _fold(f"DESCRIPTION:{_escape(step.action)}"),
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
