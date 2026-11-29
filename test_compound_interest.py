import unittest
from contextlib import redirect_stdout
from io import StringIO

from compound_interest import annual_balance_overview, compound_interest, main


class CompoundInterestTests(unittest.TestCase):
    def test_annual_compounding(self):
        self.assertAlmostEqual(compound_interest(1000, 5, 2), 1102.5)

    def test_monthly_compounding(self):
        self.assertAlmostEqual(compound_interest(1000, 12, 1, 12), 1126.82503013197)

    def test_zero_duration(self):
        self.assertEqual(compound_interest(1000, 5, 0), 1000)

    def test_monthly_contributions_without_interest(self):
        self.assertEqual(compound_interest(1000, 0, 2, monthly_contribution=100), 3400)

    def test_monthly_contributions_earn_interest_after_deposit(self):
        expected = 100 * ((1.01 ** 12 - 1) / 0.01)
        self.assertAlmostEqual(compound_interest(0, 12, 1, 12, 100), expected)

    def test_overview_includes_partial_year(self):
        self.assertEqual(annual_balance_overview(100, 0, 1.5, 1, 10), [(1, 220), (1.5, 280)])

    def test_partial_month_has_no_contribution(self):
        self.assertEqual(compound_interest(100, 0, 1 / 24, 1, 10), 100)

    def test_cli_reports_interest_and_overview(self):
        output = StringIO()
        with redirect_stdout(output):
            main(["100", "0", "1", "--monthly-contribution", "10"])
        self.assertEqual(output.getvalue(), "Final balance: 220.00\nInterest earned: 0.00\nAnnual balance overview:\nYear 1: 220.00\n")

    def test_invalid_contributions(self):
        for contribution in (-1, float("nan"), float("inf")):
            with self.subTest(contribution=contribution), self.assertRaises(ValueError):
                compound_interest(100, 5, 1, monthly_contribution=contribution)

    def test_invalid_inputs(self):
        for args in [(-1, 5, 1), (1, 5, -1), (1, 5, 1, 0), (1, float("nan"), 1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                compound_interest(*args)


if __name__ == "__main__":
    unittest.main()
