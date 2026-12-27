"""Demo web UI: python -m noticeshield.web  ->  http://127.0.0.1:8765

Stdlib http.server only. Paste a notice, get the verified card, the risk
level, the dated plan, the agent trace, and a downloadable .ics.
Paste a second notice and the ClashDetector (5th agent) flags the
deadline / plan-step / money collisions between the two.

Deployment: HOST and PORT env vars (defaults 127.0.0.1:8765) so the same
file runs on a host like Render with $PORT.
"""
from __future__ import annotations

import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

from .pipeline import run_batch, run_notice, run_notice_ics

SAMPLE = """NOTICE: Semester Fee Payment — Final Reminder
All diploma students must pay the semester fee of Rs. 12,500 on or before 18 January 2027.
A late fee of Rs. 500 will be charged after the last date. No extension will be given.
Bring your fee receipt and ID card to the accounts office after payment.
This notice is only for students of the 2025-26 batch."""

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>NoticeShield — never miss a student deadline again</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;background:#0b1220;color:#e8eef7}}
textarea{{width:100%;height:180px;background:#111c30;color:#e8eef7;border:1px solid #2b3d5c;border-radius:8px;padding:.6rem}}
button{{background:#16a6a6;color:#04121a;border:0;padding:.6rem 1.2rem;border-radius:8px;font-weight:700;cursor:pointer}}
.card{{background:#111c30;border:1px solid #2b3d5c;border-radius:12px;padding:1rem 1.2rem;margin:1rem 0}}
.risk-CRITICAL{{color:#ff6b6b}} .risk-HIGH{{color:#ffa94d}} .risk-MEDIUM{{color:#ffd43b}} .risk-LOW{{color:#69db7c}} .risk-EXPIRED{{color:#ff6b6b}}
code{{background:#0b1220;padding:.1rem .3rem;border-radius:4px}}
small{{color:#9db4d0}}
</style></head><body>
<h1>🛡 NoticeShield</h1>
<p>Paste any college notice. Five agents extract the facts, <b>verify every
fact against the source text</b>, score the risk of ignoring it, and build a
dated action plan with a calendar file. Paste a second notice and the
ClashDetector flags deadlines, plan steps and payments that collide.</p>
<form method="post" action="/analyze">
<textarea name="notice">{sample}</textarea><br><br>
<label for="notice2"><b>Second notice (optional)</b> — ClashDetector compares the two</label><br>
<textarea name="notice2" id="notice2" style="height:110px">{sample2}</textarea><br><br>
<button type="submit">Run the agents</button>
</form>
{result}
</body></html>"""


def render_result(text: str) -> str:
    result, ics_text = run_notice_ics(text)
    facts = "".join(
        f"<li>[{html.escape(f.kind)}] <b>{html.escape(f.value)}</b> "
        f"&larr; <code>{html.escape(f.raw)}</code> (conf {f.confidence:.2f})</li>"
        for f in result.accepted)
    rejected = "".join(
        f"<li>[{html.escape(v.fact.kind)}] {html.escape(v.fact.value)}: "
        f"{html.escape(v.reason)}</li>" for v in result.rejected)
    plan = "".join(
        f"<li><b>{s.when.isoformat()}</b> — {html.escape(s.action)} "
        f"<small>({html.escape(s.why)})</small></li>" for s in result.plan)
    trace = "".join(
        f"<li><b>{html.escape(t.agent)}</b>: {html.escape(t.action)} — "
        f"{html.escape(t.detail)}</li>" for t in result.trace)
    ics_link = ("data:text/calendar;charset=utf-8," +
                html.escape(ics_text.replace("\r\n", "%0D%0A"), quote=True))
    return f"""
<div class="card">
<h2>{html.escape(result.title)}</h2>
<p>Category: {html.escape(result.category)} ·
Risk: <b class="risk-{result.risk.level}">{result.risk.level} ({result.risk.score}/100)</b> ·
Grounding: {result.grounding_score:.0%}</p>
<p>{'; '.join(html.escape(r) for r in result.risk.reasons)}</p>
<p><small>Why {html.escape(result.risk.level)}: {html.escape(result.risk.threshold_note)}</small></p>
<h3>Verified facts</h3><ul>{facts or '<li>none</li>'}</ul>
{f'<h3>Rejected by Verifier</h3><ul>{rejected}</ul>' if rejected else ''}
<h3>Action plan</h3><ul>{plan}</ul>
<p><a href="{ics_link}" download="noticeshield.ics">⬇ Download calendar (.ics)</a></p>
<h3>Agent trace</h3><ul>{trace}</ul>
</div>"""


def render_clashes(batch) -> str:
    if not batch.clashes:
        return """
<div class="card">
<h2>⚖️ ClashDetector — no clashes</h2>
<p>These two notices do not collide: no shared deadline day, no plan step
on the same day, no same-day payments.</p>
</div>"""
    items = "".join(
        f"<li><b>[{c.severity}] {c.kind}</b> — {c.when.isoformat()}<br>"
        f"{html.escape(c.detail)}<br>"
        f"<small>Advice: {html.escape(c.advice)}</small></li>"
        for c in batch.clashes)
    return f"""
<div class="card">
<h2>⚠️ ClashDetector — {len(batch.clashes)} clash(es)</h2>
<p>Two notices, one student. These collide:</p>
<ul>{items}</ul>
</div>"""


def render_batch(text1: str, text2: str) -> str:
    batch = run_batch([text1, text2])
    cards = "".join(
        f"<div class='card'><h2>{html.escape(r.title)}</h2>"
        f"<p>Category: {html.escape(r.category)} · Risk: "
        f"<b class='risk-{r.risk.level}'>{r.risk.level} ({r.risk.score}/100)</b> · "
        f"Grounding: {r.grounding_score:.0%}</p></div>"
        for r in batch.results)
    return cards + render_clashes(batch)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE.format(sample=html.escape(SAMPLE), sample2="",
                           result="")
        self._send(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        data = parse_qs(self.rfile.read(length).decode("utf-8"))
        text = data.get("notice", [""])[0]
        text2 = data.get("notice2", [""])[0]
        if text.strip() and text2.strip():
            result_html = render_batch(text, text2)
        elif text.strip():
            result_html = render_result(text)
        else:
            result_html = ""
        self._send(PAGE.format(sample=html.escape(text),
                               sample2=html.escape(text2),
                               result=result_html))

    def _send(self, body: str):
        payload = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # keep the demo console clean
        pass


def main(port: int | None = None, host: str | None = None) -> None:
    port = port if port is not None else int(os.environ.get("PORT", "8765"))
    host = host if host is not None else os.environ.get("HOST", "127.0.0.1")
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"NoticeShield demo at http://{host}:{port}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
