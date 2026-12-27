import unittest
from datetime import date

from noticeshield import extract as ex

TODAY = date(2026, 12, 4)

FEE = """NOTICE: Semester Fee Payment — Final Reminder
All diploma students must pay the semester fee of Rs. 12,500 on or before 18 December 2026.
A late fee of Rs. 500 will be charged after the last date. No extension will be given.
Bring your fee receipt and ID card to the accounts office after payment.
This notice is only for students of the 2025-26 batch."""


class TestDates(unittest.TestCase):
    def test_long_form_deadline(self):
        facts = ex.extract_dates(FEE, TODAY)
        deadlines = [f for f in facts if f.kind == "deadline"]
        self.assertEqual([f.value for f in deadlines], ["2026-12-18"])

    def test_numeric_indian_date(self):
        facts = ex.extract_dates("Submit by 10/01/2027 at the office.", TODAY)
        self.assertEqual(facts[0].value, "2027-01-10")
        self.assertEqual(facts[0].kind, "deadline")

    def test_us_style_date(self):
        facts = ex.extract_dates("Published on December 20, 2026.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-20")
        self.assertEqual(facts[0].kind, "date")

    def test_relative_deadline(self):
        facts = ex.extract_dates("Fill the form within 5 days.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-09")
        self.assertEqual(facts[0].kind, "deadline")

    def test_invalid_date_ignored(self):
        facts = ex.extract_dates("Meeting on 31/02/2027 maybe.", TODAY)
        self.assertEqual(facts, [])

    def test_span_matches_raw(self):
        for f in ex.extract_dates(FEE, TODAY):
            self.assertEqual(FEE[f.span[0]:f.span[1]], f.raw)


class TestHardenedDates(unittest.TestCase):
    """New formats added in the 21 Dec build-window hardening."""

    def test_of_form(self):
        facts = ex.extract_dates("Last date is the 5th of December, 2026.", TODAY)
        self.assertEqual([(f.value, f.kind) for f in facts],
                         [("2026-12-05", "deadline")])

    def test_dotted_numeric(self):
        facts = ex.extract_dates("Submit by 05.12.2026.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-05")

    def test_slash_iso(self):
        facts = ex.extract_dates("Deadline: 2026/12/05.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-05")

    def test_dash_month_name(self):
        facts = ex.extract_dates("Last date 05-Dec-2026.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-05")

    def test_two_digit_year(self):
        facts = ex.extract_dates("Submit by 5 Dec '26.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-05")
        facts = ex.extract_dates("Deadline Dec 5, '26.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-05")

    def test_yearless_future(self):
        # 10 January is after TODAY (4 Dec 2026) -> this year
        facts = ex.extract_dates("Last date is 10 January.", TODAY)
        self.assertEqual(facts[0].value, "2027-01-10")
        self.assertEqual(facts[0].kind, "deadline")

    def test_yearless_past_rolls_to_next_year(self):
        # 1 December is before TODAY (4 Dec 2026) -> next year
        facts = ex.extract_dates("Last date is 1 December.", TODAY)
        self.assertEqual(facts[0].value, "2027-12-01")

    def test_yearless_not_double_counted_with_year(self):
        facts = ex.extract_dates("Last date is 5 December 2026.", TODAY)
        self.assertEqual(len([f for f in facts if f.value == "2026-12-05"]), 1)

    def test_within_working_days(self):
        facts = ex.extract_dates("Submit within 5 working days.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-09")

    def test_in_the_next_days(self):
        facts = ex.extract_dates("Apply in the next 3 days.", TODAY)
        self.assertEqual(facts[0].value, "2026-12-07")

    def test_new_deadline_cues(self):
        for text in ("Pay the fee till 20 December 2026.",
                     "Forms accepted up to 20 December 2026.",
                     "Last day for submission is 20 December 2026.",
                     "Pay by 20 December 2026.",
                     "Register by 20 December 2026."):
            facts = ex.extract_dates(text, TODAY)
            self.assertEqual(facts[0].kind, "deadline", text)

    def test_plain_date_still_not_deadline(self):
        facts = ex.extract_dates("Timetable published on 20 December 2026.", TODAY)
        self.assertEqual(facts[0].kind, "date")


class TestAmounts(unittest.TestCase):
    def test_rupee_amounts(self):
        facts = ex.extract_amounts(FEE)
        self.assertEqual([f.value for f in facts], ["12500.00", "500.00"])

    def test_rupee_symbol_and_inr(self):
        facts = ex.extract_amounts("Grant of ₹25,000 and fee INR 850.")
        self.assertEqual([f.value for f in facts], ["25000.00", "850.00"])

    def test_lakh_and_crore(self):
        facts = ex.extract_amounts("Scholarship of Rs 1.5 lakh and a grant of ₹2 crore.")
        self.assertEqual([f.value for f in facts], ["150000.00", "20000000.00"])

    def test_lakh_not_double_counted(self):
        facts = ex.extract_amounts("Fee of Rs 1.5 lakh only.")
        self.assertEqual(len(facts), 1)
        self.assertEqual(facts[0].value, "150000.00")


class TestDocumentsAndClass(unittest.TestCase):
    def test_documents_found(self):
        docs = [f.value for f in ex.extract_documents(FEE)]
        self.assertIn("Fee Receipt", docs)
        self.assertIn("Id Card", docs)

    def test_category_fee(self):
        self.assertEqual(ex.classify(FEE), "fee")

    def test_category_scholarship(self):
        self.assertEqual(ex.classify("Apply for the scholarship now"), "scholarship")

    def test_flags(self):
        e = ex.extract(FEE, TODAY)
        self.assertTrue(e.has_late_fee)
        self.assertTrue(e.is_mandatory)

    def test_eligibility_sentence(self):
        e = ex.extract(FEE, TODAY)
        elig = [f for f in e.facts if f.kind == "eligibility"]
        self.assertTrue(any("only for students" in f.value for f in elig))


if __name__ == "__main__":
    unittest.main()
