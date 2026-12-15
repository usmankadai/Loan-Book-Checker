from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.db import connection
from loans.tests.helpers import SignedInTestCase

from loans.models import Import, Loan
from loans.summary import summarise

SAMPLE = Path(settings.BASE_DIR) / "sample_data" / "loans_messy.csv"
SQL = Path(settings.BASE_DIR) / "docs" / "summary.sql"
PENNY = Decimal("0.01")


def pennies(value) -> Decimal:
    """SQLite has no real decimal type and may return a float or an int: compare to the penny."""
    return Decimal(str(value)).quantize(PENNY)


def run_sql(name: str, import_id: int) -> list[tuple]:
    """Run one named query from docs/summary.sql."""
    text = SQL.read_text()
    query = text.split(f"-- name: {name}\n", 1)[1].split("-- name:", 1)[0]
    with connection.cursor() as cursor:
        cursor.execute(query.replace(":import_id", "%s").strip().rstrip(";"), [import_id])
        return cursor.fetchall()


class HandWorked(SignedInTestCase):
    """Five loans, with the answers worked out by hand.

    row  borrower   principal  balance   status
    2    Alder Ltd  10000      7500      active
    3    Birch Ltd  20000      15000     late
    4    Alder Ltd  5000       1000      late
    5    (blank)    3000       3000.10   active
    6    Cedar Ltd  (unread)   (unread)  late

    Total lent:  10000 + 20000 + 5000 + 3000      = 38000      (row 6 cannot be read: skipped)
    Still owed:  7500 + 15000 + 1000 + 3000.10    = 26500.10
    Late:        rows 3, 4, 6 = 3 loans; owed 15000 + 1000 = 16000
    Most owed:   Birch Ltd 15000, then Alder Ltd 7500 + 1000 = 8500.
                 The blank borrower is not a borrower; Cedar Ltd owes nothing that can be read.
    """

    def setUp(self):
        super().setUp()
        self.upload = Import.objects.create(file_name="five.csv", row_count=5)
        rows = [
            ("Alder Ltd", "10000", "7500", "active"),
            ("Birch Ltd", "20000", "15000", "late"),
            ("Alder Ltd", "5000", "1000", "late"),
            ("", "3000", "3000.10", "active"),
            ("Cedar Ltd", None, None, "late"),
        ]
        Loan.objects.bulk_create(
            Loan(
                upload=self.upload,
                row_number=n,
                borrower=borrower,
                principal=principal and Decimal(principal),
                balance=balance and Decimal(balance),
                status=status,
            )
            for n, (borrower, principal, balance, status) in enumerate(rows, start=2)
        )

    def test_orm_matches_the_hand_worked_figures(self):
        summary = summarise(self.upload)
        self.assertEqual(summary.total_lent, Decimal("38000"))
        self.assertEqual(summary.total_owed, Decimal("26500.10"))
        self.assertEqual((summary.loan_count, summary.late_count), (5, 3))
        self.assertEqual(summary.late_owed, Decimal("16000"))
        self.assertEqual(
            [(row["borrower"], row["owed"]) for row in summary.top_borrowers],
            [("Birch Ltd", Decimal("15000")), ("Alder Ltd", Decimal("8500"))],
        )

    def test_sql_matches_the_hand_worked_figures(self):
        lent, owed, count = run_sql("totals", self.upload.pk)[0]
        self.assertEqual((pennies(lent), pennies(owed), count), (pennies(38000), pennies("26500.10"), 5))
        late_count, late_owed = run_sql("late", self.upload.pk)[0]
        self.assertEqual((late_count, pennies(late_owed)), (3, pennies(16000)))
        top = [(name, pennies(owed)) for name, owed in run_sql("top_borrowers", self.upload.pk)]
        self.assertEqual(top, [("Birch Ltd", pennies(15000)), ("Alder Ltd", pennies(8500))])

    def test_two_queries_however_many_loans(self):
        with self.assertNumQueries(2):
            summarise(self.upload)

    def test_an_empty_file_sums_to_zero(self):
        empty = Import.objects.create(file_name="empty.csv", row_count=0)
        summary = summarise(empty)
        self.assertEqual((summary.total_lent, summary.late_owed, summary.top_borrowers), (0, 0, []))


class SqlAgreesWithThePage(SignedInTestCase):
    """Done when: the summary page and docs/summary.sql agree, on the whole sample file."""

    def setUp(self):
        super().setUp()
        with SAMPLE.open("rb") as file:
            self.client.post("/", {"file": file})
        self.upload = Import.objects.get()

    def test_every_figure_agrees(self):
        page = self.client.get(f"/imports/{self.upload.pk}/summary/").context["summary"]
        lent, owed, count = run_sql("totals", self.upload.pk)[0]
        late_count, late_owed = run_sql("late", self.upload.pk)[0]
        top = [(name, pennies(amount)) for name, amount in run_sql("top_borrowers", self.upload.pk)]

        self.assertEqual(pennies(page.total_lent), pennies(lent))
        self.assertEqual(pennies(page.total_owed), pennies(owed))
        self.assertEqual(page.loan_count, count)
        self.assertEqual(page.late_count, late_count)
        self.assertEqual(pennies(page.late_owed), pennies(late_owed))
        self.assertEqual([(r["borrower"], pennies(r["owed"])) for r in page.top_borrowers], top)
        self.assertEqual(len(top), 5)


class SummaryPage(SignedInTestCase):
    def setUp(self):
        super().setUp()
        with SAMPLE.open("rb") as file:
            self.client.post("/", {"file": file})
        self.upload = Import.objects.get()

    def test_shows_the_figures_and_the_open_problems(self):
        response = self.client.get(f"/imports/{self.upload.pk}/summary/")
        self.assertContains(response, "Summary of loans_messy.csv")
        self.assertContains(response, "16 problems are still open,")
        self.assertContains(response, "Owed on late loans (")

    def test_header_link_goes_to_the_latest_file(self):
        self.assertRedirects(self.client.get("/summary/"), f"/imports/{self.upload.pk}/summary/")

    def test_header_link_with_no_files_goes_to_upload(self):
        Import.objects.all().delete()
        self.assertRedirects(self.client.get("/summary/"), "/")

    def test_unknown_import_is_404(self):
        self.assertEqual(self.client.get("/imports/999/summary/").status_code, 404)
