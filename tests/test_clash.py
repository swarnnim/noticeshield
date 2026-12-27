"""Tests for the ClashDetector agent (added 27 Dec 2026)."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

from noticeshield.cli import main as cli_main
from noticeshield.clash import detect_clashes
from noticeshield.pipeline import run_batch, run_notice

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
TODAY = date(2026, 12, 1)

HOSTEL_NOTICE = """NOTICE: Hostel Fee Payment — Final Reminder
All hostel students must pay the hostel fee of Rs. 8,000 on or before
18 January 2027. A late fee of Rs. 300 will be charged after the last
date. No extension will be given. Bring your hostel receipt to the
warden office after payment."""

NO_DEADLINE_NOTICE = "NOTICE: The library will remain closed on Sunday for maintenance."


def _load(name: str) -> str:
    return (SAMPLES / name).read_text(encoding="utf-8")


class TestClash(unittest.TestCase):
    def setUp(self):
        self.fee = run_notice(_load("fee_notice.txt"), TODAY)
        self.hostel = run_notice(HOSTEL_NOTICE, TODAY)
        self.scholarship = run_notice(_load("scholarship_notice.txt"), TODAY)

    def test_same_deadline_clash(self):
        clashes = detect_clashes([self.fee, self.hostel], TODAY)
        deadline = [c for c in clashes if c.kind == "deadline"]
        self.assertEqual(len(deadline), 1)
        clash = deadline[0]
        self.assertEqual(clash.when, date(2027, 1, 18))
        self.assertEqual(clash.severity, "HIGH")
        self.assertEqual(len(clash.notices), 2)
        self.assertTrue(any("Semester Fee Payment" in n for n in clash.notices))
        self.assertTrue(any("Hostel Fee Payment" in n for n in clash.notices))
        self.assertIn("first", clash.advice)

    def test_different_deadlines_no_clash(self):
        clashes = detect_clashes([self.fee, self.scholarship], TODAY)
        self.assertEqual(clashes, [])

    def test_money_clash_total(self):
        clashes = detect_clashes([self.fee, self.hostel], TODAY)
        money = [c for c in clashes if c.kind == "money"]
        self.assertEqual(len(money), 1)
        self.assertEqual(money[0].when, date(2027, 1, 16))
        self.assertEqual(money[0].severity, "HIGH")
        self.assertIn("21,300", money[0].detail)

    def test_plan_step_clash(self):
        clashes = detect_clashes([self.fee, self.hostel], TODAY)
        steps = [c for c in clashes if c.kind == "plan-step"]
        self.assertTrue(any(c.when == date(2027, 1, 17) for c in steps))
        self.assertTrue(all(c.severity == "MEDIUM" for c in steps))

    def test_single_notice_no_clash(self):
        self.assertEqual(detect_clashes([self.fee], TODAY), [])
        self.assertEqual(detect_clashes([], TODAY), [])

    def test_no_deadline_notice_safe(self):
        plain = run_notice(NO_DEADLINE_NOTICE, TODAY)
        clashes = detect_clashes([self.fee, plain], TODAY)
        self.assertEqual([c for c in clashes if c.kind == "deadline"], [])

    def test_batch_pipeline(self):
        batch = run_batch([_load("fee_notice.txt"), HOSTEL_NOTICE], TODAY)
        self.assertEqual(len(batch.results), 2)
        kinds = {c.kind for c in batch.clashes}
        self.assertEqual(kinds, {"deadline", "plan-step", "money"})
        self.assertTrue(any(t.agent == "ClashDetector" for t in batch.trace))
        d = batch.to_dict()
        self.assertEqual(len(d["clashes"]), len(batch.clashes))
        self.assertEqual(set(d["clashes"][0]),
                         {"kind", "when", "notices", "detail", "severity", "advice"})

    def test_cli_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            hostel = Path(tmp) / "hostel.txt"
            hostel.write_text(HOSTEL_NOTICE, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([str(SAMPLES / "fee_notice.txt"), str(hostel),
                               "--today", "2026-12-01"])
            self.assertEqual(rc, 0)
            out = buf.getvalue()
            self.assertIn("Deadline clashes", out)
            self.assertIn("2027-01-18", out)
            self.assertIn("21,300", out)

    def test_cli_batch_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            hostel = Path(tmp) / "hostel.txt"
            hostel.write_text(HOSTEL_NOTICE, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main([str(SAMPLES / "fee_notice.txt"), str(hostel),
                               "--today", "2026-12-01", "--json"])
            self.assertEqual(rc, 0)
            data = json.loads(buf.getvalue())
            self.assertEqual(len(data["notices"]), 2)
            self.assertTrue(any(c["kind"] == "deadline" for c in data["clashes"]))


if __name__ == "__main__":
    unittest.main()
