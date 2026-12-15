from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from loans.tests.helpers import SignedInTestCase

from loans.checks.rows import COLUMNS
from loans.models import Import, Issue, Loan

HEADER = ",".join(COLUMNS)
GOOD = "LN-0001,Alder Joinery Ltd,10000,7.50,2024-01-01,2026-01-01,2500,7500,active"
SAMPLE = Path(settings.BASE_DIR) / "sample_data" / "loans_messy.csv"


class Upload(SignedInTestCase):
    def upload(self, content, name="loans.csv", follow=False):
        return self.client.post("/", {"file": SimpleUploadedFile(name, content)}, follow=follow)

    def test_page_loads(self):
        self.assertContains(self.client.get("/"), "Check a loan file")

    def test_says_it_is_a_demo(self):
        self.assertContains(self.client.get("/"), "This is a demo. Use made-up data only.")

    def test_upload_goes_to_the_import_page(self):
        response = self.upload(f"{HEADER}\n{GOOD}\n".encode())
        self.assertRedirects(response, f"/imports/{Import.objects.get().pk}/")

    def test_clean_file(self):
        self.assertContains(self.upload(f"{HEADER}\n{GOOD}\n".encode(), follow=True), "No problems found")

    def test_problem_shows_its_row_number(self):
        bad = GOOD.replace("Alder Joinery Ltd", "").replace("LN-0001", "LN-0002")
        self.upload(f"{HEADER}\n{GOOD}\n{bad}\n".encode())
        issue = Issue.objects.get()
        self.assertEqual((issue.loan.row_number, issue.field, issue.code), (3, "borrower", "missing"))

    def test_excel_csv_with_marker(self):
        self.upload(f"{HEADER}\n{GOOD}\n".encode("utf-8-sig"))
        self.assertEqual(Loan.objects.get().loan_ref, "LN-0001")

    def test_missing_column_is_explained_and_nothing_saved(self):
        self.assertContains(self.upload(b"loan_ref\nLN-0001\n"), "Missing columns: borrower")
        self.assertFalse(Import.objects.exists())

    def test_error_is_linked_to_the_file_field(self):
        response = self.upload(b"loan_ref\nLN-0001\n")
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'aria-describedby="id_file_error"')
        self.assertContains(response, 'id="id_file_error"')

    def test_not_a_text_file(self):
        self.assertContains(self.upload(b"\xff\xfe\x00\x81"), "not a text file")

    def test_text_too_long_for_its_column(self):
        long_name = GOOD.replace("Alder Joinery Ltd", "x" * 201)
        self.assertContains(self.upload(f"{HEADER}\n{long_name}\n".encode()), "Row 2: borrower is longer")
        self.assertFalse(Import.objects.exists())

    def test_borrower_names_are_escaped(self):
        bad = GOOD.replace("Alder Joinery Ltd", "<script>")
        self.assertNotContains(self.upload(f"{HEADER}\n{bad}\n".encode(), follow=True), "<script>")

    def test_files_checked_before_counts_open_issues(self):
        bad = GOOD.replace("Alder Joinery Ltd", "")
        self.upload(f"{HEADER}\n{bad}\n".encode(), name="older.csv")
        response = self.client.get("/")
        self.assertContains(response, "older.csv")
        self.assertEqual(response.context["imports"][0].still_open, 1)


class SavedValues(SignedInTestCase):
    def test_values_are_typed(self):
        self.client.post("/", {"file": SimpleUploadedFile("l.csv", f"{HEADER}\n{GOOD}\n".encode())})
        loan = Loan.objects.get()
        self.assertEqual(loan.principal, Decimal("10000"))
        self.assertEqual(loan.start_date, date(2024, 1, 1))

    def test_unreadable_values_are_null_and_the_issue_keeps_the_text(self):
        bad = GOOD.replace("2024-01-01", "31/02/2025").replace("10000", "ten thousand")
        self.client.post("/", {"file": SimpleUploadedFile("l.csv", f"{HEADER}\n{bad}\n".encode())})
        loan = Loan.objects.get()
        self.assertIsNone(loan.start_date)
        self.assertIsNone(loan.principal)
        values = set(Issue.objects.values_list("value", flat=True))
        self.assertLessEqual({"31/02/2025", "ten thousand"}, values)
        self.assertEqual(loan.text_values["start_date"], "31/02/2025")


class AllOrNothing(SignedInTestCase):
    def test_a_failure_saves_nothing(self):
        content = f"{HEADER}\n{GOOD.replace('7500', '7750')}\n".encode()
        with mock.patch.object(Issue.objects, "bulk_create", side_effect=RuntimeError("disk full")):
            with self.assertRaises(RuntimeError):
                self.client.post("/", {"file": SimpleUploadedFile("l.csv", content)})
        self.assertFalse(Import.objects.exists())
        self.assertFalse(Loan.objects.exists())


class SampleFile(SignedInTestCase):
    def test_sample_gives_exactly_16_issues(self):
        with SAMPLE.open("rb") as file:
            self.client.post("/", {"file": file})
        codes = Counter(Issue.objects.values_list("code", flat=True))
        self.assertEqual(
            codes,
            {"missing": 4, "bad_date": 3, "ends_early": 2, "duplicate": 3, "balance": 4},
        )
        self.assertEqual(Issue.objects.count(), 16)
        self.assertFalse(Issue.objects.exclude(status=Issue.Status.OPEN).exists())


class ImportPage(SignedInTestCase):
    def test_unknown_import_is_404(self):
        self.assertEqual(self.client.get("/imports/999/").status_code, 404)

    def test_lists_its_issues_without_a_query_per_row(self):
        with SAMPLE.open("rb") as file:
            self.client.post("/", {"file": file})
        upload = Import.objects.get()
        # Signing in, the import, the counts, the page count, the issues and the history:
        # the same ten queries for 16 problems or 16,000.
        with self.assertNumQueries(10):
            response = self.client.get(f"/imports/{upload.pk}/")
        self.assertContains(response, "16 problems to review")
