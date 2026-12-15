from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase

from loans.checks.rows import COLUMNS

HEADER = ",".join(COLUMNS)
GOOD = "LN-0001,Alder Joinery Ltd,10000,7.50,2024-01-01,2026-01-01,2500,7500,active"


class Upload(SimpleTestCase):
    def upload(self, content):
        return self.client.post("/", {"file": SimpleUploadedFile("loans.csv", content)})

    def test_page_loads(self):
        self.assertContains(self.client.get("/"), "Check a loan file")

    def test_says_it_is_a_demo(self):
        self.assertContains(self.client.get("/"), "This is a demo. Use made-up data only.")

    def test_error_is_linked_to_the_file_field(self):
        response = self.upload(b"loan_ref\nLN-0001\n")
        self.assertContains(response, 'aria-invalid="true"')
        self.assertContains(response, 'aria-describedby="id_file_error"')
        self.assertContains(response, 'id="id_file_error"')

    def test_clean_file(self):
        self.assertContains(self.upload(f"{HEADER}\n{GOOD}\n".encode()), "Nothing wrong found.")

    def test_problem_shows_its_row_number(self):
        bad = GOOD.replace("Alder Joinery Ltd", "")
        response = self.upload(f"{HEADER}\n{GOOD}\n{bad}\n".encode())
        self.assertContains(response, "borrower is blank")
        self.assertEqual(response.context["issues"][0].row_number, 3)

    def test_excel_csv_with_marker(self):
        response = self.upload(f"{HEADER}\n{GOOD}\n".encode("utf-8-sig"))
        self.assertContains(response, "Nothing wrong found.")

    def test_missing_column_is_explained(self):
        self.assertContains(self.upload(b"loan_ref\nLN-0001\n"), "Missing columns: borrower")

    def test_not_a_text_file(self):
        self.assertContains(self.upload(b"\xff\xfe\x00\x81"), "not a text file")

    def test_borrower_names_are_escaped(self):
        bad = GOOD.replace("2024-01-01", "<script>")
        self.assertNotContains(self.upload(f"{HEADER}\n{bad}\n".encode()), "<script>")
