import unittest
from datetime import date

from noticeshield import ics as ics_mod
from noticeshield import plan as plan_mod
from noticeshield import risk as risk_mod
from noticeshield.pipeline import run_notice, run_notice_ics

TODAY = date(2026, 12, 4)
FEE = """NOTICE: Semester Fee Payment — Final Reminder
All diploma students must pay the semester fee of Rs. 12,500 on or before 18 December 2026.
A late fee of Rs. 500 will be charged after the last date. No extension will be given.
Bring your fee receipt and ID card to the accounts office after payment."""


class TestRisk(unittest.TestCase):
    def test_fee_notice_high_risk(self):
        r = run_notice(FEE, TODAY)
        self.assertEqual(r.risk.days_left, 14)
        self.assertIn(r.risk.level, ("HIGH", "CRITICAL"))
        self.assertGreaterEqual(r.risk.score, 45)

    def test_expired_deadline(self):
        r = run_notice("Submit by 1 December 2026.", TODAY)
        self.assertEqual(r.risk.level, "EXPIRED")
        self.assertEqual(r.risk.score, 100)

    def test_no_deadline_lowish(self):
        r = run_notice("The library will remain open on Sundays.", TODAY)
        self.assertIsNone(r.risk.days_left)
        self.assertEqual(r.risk.level, "LOW")

    def test_threshold_note_explains_level(self):
        r = run_notice(FEE, TODAY)
        self.assertTrue(r.risk.threshold_note)
        # FEE scores 75 -> CRITICAL, the top band
        self.assertEqual(r.risk.level, "CRITICAL")
        self.assertEqual(r.risk.threshold_note, "top band; 5 points above HIGH (45)")

    def test_threshold_note_low_band(self):
        r = run_notice("The library will remain open on Sundays.", TODAY)
        self.assertEqual(r.risk.threshold_note, "15 points below MEDIUM (25)")

    def test_threshold_note_expired(self):
        r = run_notice("Submit by 1 December 2026.", TODAY)
        self.assertIn("already passed", r.risk.threshold_note)


class TestPlan(unittest.TestCase):
    def test_plan_steps_dated_before_deadline(self):
        r = run_notice(FEE, TODAY)
        whens = [s.when for s in r.plan]
        self.assertEqual(whens, sorted(whens))
        self.assertEqual(whens[-1], date(2026, 12, 18))
        actions = " ".join(s.action for s in r.plan)
        self.assertIn("Gather documents", actions)
        self.assertIn("₹13,000", actions)

    def test_expired_plan_asks_for_extension(self):
        r = run_notice("Submit by 1 December 2026.", TODAY)
        self.assertIn("extension", r.plan[0].action)


class TestIcs(unittest.TestCase):
    def test_ics_structure(self):
        _, text = run_notice_ics(FEE, TODAY)
        self.assertTrue(text.startswith("BEGIN:VCALENDAR"))
        self.assertIn("DTSTART;VALUE=DATE:20261218", text)
        self.assertIn("BEGIN:VALARM", text)
        self.assertTrue(text.rstrip().endswith("END:VCALENDAR"))
        for line in text.split("\r\n"):
            self.assertLessEqual(len(line.encode("utf-8")), 75)

    def test_ics_escapes_commas(self):
        steps = [plan_mod.Step(TODAY, "Pay, then submit; keep receipt", "test")]
        text = ics_mod.make_ics("T", steps, None)
        self.assertIn("Pay\\, then submit\\; keep receipt", text)


class TestPipeline(unittest.TestCase):
    def test_trace_has_four_agents(self):
        r = run_notice(FEE, TODAY)
        agents = {t.agent for t in r.trace}
        self.assertEqual(agents, {"Extractor", "Verifier", "RiskRadar", "Planner"})

    def test_to_dict_shape(self):
        d = run_notice(FEE, TODAY).to_dict()
        self.assertEqual(d["category"], "fee")
        self.assertTrue(d["facts"])
        self.assertTrue(d["plan"])
        self.assertEqual(d["grounding_score"], 1.0)


if __name__ == "__main__":
    unittest.main()
