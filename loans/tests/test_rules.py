from django.test import SimpleTestCase

from loans.checks.rows import LoanRow
from loans.checks.rules import (
    balance_mismatch,
    date_problems,
    duplicate_refs,
    missing_values,
    number_problems,
)

GOOD = {
    "loan_ref": "LN-0001",
    "borrower": "Alder Joinery Ltd",
    "principal": "10000",
    "annual_rate": "7.50",
    "start_date": "2024-01-01",
    "end_date": "2026-01-01",
    "amount_repaid": "2500",
    "balance": "7500",
    "status": "active",
}


def row(number=2, **changes):
    return LoanRow(number, GOOD | changes)


def found(issues):
    return [(i.row_number, i.field, i.code) for i in issues]


class MissingValues(SimpleTestCase):
    def test_complete_row_is_fine(self):
        self.assertEqual(missing_values([row()]), [])

    def test_blank_is_reported(self):
        self.assertEqual(found(missing_values([row(borrower="")])), [(2, "borrower", "missing")])


class DateProblems(SimpleTestCase):
    def test_good_dates_are_fine(self):
        self.assertEqual(date_problems([row()]), [])

    def test_impossible_date(self):
        self.assertEqual(
            found(date_problems([row(start_date="31/02/2025")])), [(2, "start_date", "bad_date")]
        )

    def test_ends_before_it_starts(self):
        self.assertEqual(
            found(date_problems([row(end_date="2023-12-31")])), [(2, "end_date", "ends_early")]
        )

    def test_blank_date_is_left_to_the_missing_rule(self):
        self.assertEqual(date_problems([row(start_date="")]), [])


class DuplicateRefs(SimpleTestCase):
    def test_different_refs_are_fine(self):
        self.assertEqual(duplicate_refs([row(2), row(3, loan_ref="LN-0002")]), [])

    def test_only_the_repeats_are_reported(self):
        issues = duplicate_refs([row(2), row(3), row(4)])
        self.assertEqual(found(issues), [(3, "loan_ref", "duplicate"), (4, "loan_ref", "duplicate")])
        self.assertIn("2", issues[0].message)

    def test_blank_refs_are_not_duplicates(self):
        self.assertEqual(duplicate_refs([row(2, loan_ref=""), row(3, loan_ref="")]), [])


class NumberProblems(SimpleTestCase):
    def test_good_numbers_are_fine(self):
        self.assertEqual(number_problems([row()]), [])

    def test_text_is_reported_with_what_was_written(self):
        issues = number_problems([row(principal="ten thousand")])
        self.assertEqual(found(issues), [(2, "principal", "bad_number")])
        self.assertEqual(issues[0].value, "ten thousand")

    def test_too_many_pennies(self):
        self.assertEqual(found(number_problems([row(balance="7500.001")])), [(2, "balance", "bad_number")])

    def test_too_big_for_the_column(self):
        self.assertEqual(found(number_problems([row(principal="1" * 11)])), [(2, "principal", "bad_number")])

    def test_not_a_number_words_are_refused(self):
        self.assertEqual(len(number_problems([row(principal="NaN", balance="Infinity")])), 2)

    def test_blank_is_left_to_the_missing_rule(self):
        self.assertEqual(number_problems([row(principal="")]), [])


class BalanceMismatch(SimpleTestCase):
    def test_correct_balance_is_fine(self):
        self.assertEqual(balance_mismatch([row()]), [])

    def test_wrong_balance_says_what_was_expected(self):
        issues = balance_mismatch([row(balance="7750")])
        self.assertEqual(found(issues), [(2, "balance", "balance")])
        self.assertIn("£7,500", issues[0].message)
        self.assertEqual(issues[0].value, "7750")

    def test_pennies_are_exact(self):
        self.assertEqual(
            balance_mismatch([row(principal="0.30", amount_repaid="0.10", balance="0.20")]), []
        )

    def test_unreadable_numbers_are_skipped(self):
        self.assertEqual(balance_mismatch([row(balance="n/a")]), [])
