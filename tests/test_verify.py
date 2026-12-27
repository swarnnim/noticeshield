import unittest
from datetime import date

from noticeshield import extract as ex
from noticeshield import verify as vf

TODAY = date(2026, 12, 4)
TEXT = "Pay Rs. 12,500 on or before 18 December 2026. Bring your ID card."


class TestVerify(unittest.TestCase):
    def test_honest_facts_accepted(self):
        e = ex.extract(TEXT, TODAY)
        v = vf.verify(TEXT, e)
        self.assertEqual(v.grounding_score, 1.0)
        self.assertEqual(len(v.accepted), len(e.facts))

    def test_tampered_value_rejected(self):
        e = ex.extract(TEXT, TODAY)
        deadline = [f for f in e.facts if f.kind == "deadline"][0]
        deadline.value = "2026-12-25"  # lie about the date
        v = vf.verify(TEXT, e)
        rejected = v.rejected
        self.assertEqual(len(rejected), 1)
        self.assertIn("re-parse", rejected[0].reason)

    def test_shifted_span_rejected(self):
        e = ex.extract(TEXT, TODAY)
        amount = [f for f in e.facts if f.kind == "amount"][0]
        amount.span = (amount.span[0] + 1, amount.span[1] + 1)
        v = vf.verify(TEXT, e)
        self.assertEqual(len(v.rejected), 1)

    def test_out_of_range_span_rejected(self):
        fact = ex.Fact("amount", "100.00", "Rs. 100", (10_000, 10_007), 0.9)
        verdict = vf.verify_fact(TEXT, fact)
        self.assertFalse(verdict.ok)

    def test_empty_extraction_scores_full(self):
        v = vf.verify("nothing here", ex.Extraction())
        self.assertEqual(v.grounding_score, 1.0)


if __name__ == "__main__":
    unittest.main()
