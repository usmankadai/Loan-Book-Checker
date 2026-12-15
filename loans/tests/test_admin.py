from django.contrib.auth.models import User
from django.test import TestCase

from loans.models import Import, Loan


class Admin(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("admin", password=None))
        self.upload = Import.objects.create(file_name="loans.csv", row_count=1)

    def test_add_a_loan(self):
        response = self.client.post(
            "/admin/loans/loan/add/",
            {"upload": self.upload.pk, "row_number": 2, "loan_ref": "LN-0001", "principal": "10000.00"},
        )
        self.assertEqual(response.status_code, 302)  # saved, and sent back to the list
        self.assertEqual(Loan.objects.get().loan_ref, "LN-0001")

    def test_lists_load(self):
        for model in ("import", "loan", "issue"):
            self.assertEqual(self.client.get(f"/admin/loans/{model}/").status_code, 200)
