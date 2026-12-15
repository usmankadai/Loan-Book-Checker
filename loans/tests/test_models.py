from decimal import Decimal

from django.db import IntegrityError
from django.test import TestCase

from loans.models import Import, Issue, Loan


class Models(TestCase):
    def setUp(self):
        self.upload = Import.objects.create(file_name="loans.csv", row_count=1)

    def loan(self, **fields):
        return Loan.objects.create(upload=self.upload, row_number=2, **fields)

    def test_money_is_exact(self):
        self.loan(principal=Decimal("0.30"), amount_repaid=Decimal("0.10"), balance=Decimal("0.20"))
        loan = Loan.objects.get()
        self.assertEqual(loan.principal - loan.amount_repaid, loan.balance)

    def test_unreadable_values_are_stored_as_null(self):
        loan = self.loan(loan_ref="LN-0001")
        loan.refresh_from_db()
        self.assertIsNone(loan.start_date)
        self.assertIsNone(loan.principal)

    def test_deleting_an_import_deletes_its_loans_and_issues(self):
        Issue.objects.create(loan=self.loan(), field="borrower", code="missing", message="borrower is blank")
        self.upload.delete()
        self.assertFalse(Loan.objects.exists())
        self.assertFalse(Issue.objects.exists())

    def test_a_row_is_saved_once_per_import(self):
        self.loan()
        with self.assertRaises(IntegrityError):
            self.loan()

    def test_new_issues_are_open(self):
        issue = Issue.objects.create(loan=self.loan(), field="balance", code="balance", message="x")
        self.assertEqual(issue.status, Issue.Status.OPEN)
