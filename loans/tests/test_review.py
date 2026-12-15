from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from loans.tests.helpers import SignedInTestCase

from loans.checks.rows import COLUMNS
from loans.models import Import, Issue, Loan

SAMPLE = Path(settings.BASE_DIR) / "sample_data" / "loans_messy.csv"
HEADER = ",".join(COLUMNS)


def row(ref, borrower="Alder Joinery Ltd", balance="7500"):
    return f"{ref},{borrower},10000,7.50,2024-01-01,2026-01-01,2500,{balance},active"


class ReviewTestCase(SignedInTestCase):
    def upload(self, *rows):
        content = "\n".join([HEADER, *rows]) + "\n"
        self.client.post("/", {"file": SimpleUploadedFile("loans.csv", content.encode())})
        return Import.objects.latest("pk")

    def upload_sample(self):
        with SAMPLE.open("rb") as file:
            self.client.post("/", {"file": file})
        return Import.objects.get()

    def open_issues(self, upload):
        return Issue.objects.filter(loan__upload=upload, status=Issue.Status.OPEN)

    def correct(self, issue, value):
        return self.client.post(f"/issues/{issue.pk}/correct/", {"value": value})


class ReviewPage(ReviewTestCase):
    def test_shows_the_open_problems_with_the_value_in_the_file(self):
        upload = self.upload(row("LN-1", balance="7750"))
        response = self.client.get(f"/imports/{upload.pk}/")
        self.assertContains(response, "1 problem to review")
        self.assertContains(response, "Balance should be £7,500")
        self.assertContains(response, '<span class="wrong-value">£7,750</span>', html=True)

    def test_filters_by_status(self):
        upload = self.upload(row("LN-1", borrower=""), row("LN-2", balance="1"))
        self.client.post(f"/issues/{self.open_issues(upload).first().pk}/accept/")
        response = self.client.get(f"/imports/{upload.pk}/?status=accepted")
        self.assertEqual([i.status for i in response.context["page"]], ["accepted"])
        self.assertEqual(response.context["counts"], {"open": 1, "fixed": 0, "accepted": 1})

    def test_unknown_status_shows_open(self):
        upload = self.upload(row("LN-1", borrower=""))
        self.assertEqual(self.client.get(f"/imports/{upload.pk}/?status=nonsense").context["status"], "open")

    def test_fifty_at_a_time(self):
        upload = self.upload(*[row(f"LN-{n}", borrower="") for n in range(60)])
        first = self.client.get(f"/imports/{upload.pk}/")
        second = self.client.get(f"/imports/{upload.pk}/?page=2")
        self.assertEqual(len(first.context["page"]), 50)
        self.assertEqual(len(second.context["page"]), 10)
        self.assertContains(first, "Next 50")

    def test_same_number_of_queries_for_any_number_of_problems(self):
        small = self.upload(row("LN-1", borrower=""))
        large = self.upload(*[row(f"LN-{n}", borrower="") for n in range(40)])
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as few:
            self.client.get(f"/imports/{small.pk}/")
        with self.assertNumQueries(len(few.captured_queries)):
            self.client.get(f"/imports/{large.pk}/")

    def test_clean_file_says_nothing_was_found(self):
        upload = self.upload(row("LN-1"))
        self.assertContains(self.client.get(f"/imports/{upload.pk}/"), "No problems found")


class Accept(ReviewTestCase):
    def test_accept_marks_the_issue_and_returns_to_the_same_page(self):
        upload = self.upload(row("LN-1", borrower=""))
        issue = self.open_issues(upload).get()
        response = self.client.post(f"/issues/{issue.pk}/accept/", {"page": "1"})
        self.assertRedirects(response, f"/imports/{upload.pk}/?page=1")
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.ACCEPTED)

    def test_accept_must_be_a_post(self):
        upload = self.upload(row("LN-1", borrower=""))
        issue = self.open_issues(upload).get()
        self.assertEqual(self.client.get(f"/issues/{issue.pk}/accept/").status_code, 405)
        issue.refresh_from_db()
        self.assertEqual(issue.status, Issue.Status.OPEN)

    def test_accept_needs_the_csrf_token(self):
        upload = self.upload(row("LN-1", borrower=""))
        issue = self.open_issues(upload).get()
        self.client.handler.enforce_csrf_checks = True
        self.assertEqual(self.client.post(f"/issues/{issue.pk}/accept/").status_code, 403)

    def test_an_accepted_problem_stays_accepted_after_a_correction(self):
        upload = self.upload(row("LN-1", borrower=""), row("LN-2", balance="1"))
        borrower = self.open_issues(upload).get(field="borrower")
        balance = self.open_issues(upload).get(field="balance")
        self.client.post(f"/issues/{borrower.pk}/accept/")
        self.correct(balance, "7500")
        borrower.refresh_from_db()
        self.assertEqual(borrower.status, Issue.Status.ACCEPTED)


class Correct(ReviewTestCase):
    def test_balance_page_shows_the_sum(self):
        upload = self.upload(row("LN-1", balance="7750"))
        issue = self.open_issues(upload).get()
        response = self.client.get(f"/issues/{issue.pk}/correct/")
        for text in ("£10,000", "£2,500", "Balance should be", "£7,750", "Difference", "£250"):
            self.assertContains(response, text)
        self.assertEqual(response.context["form"]["value"].value(), "7500")

    def test_correcting_fixes_the_issue_and_stores_the_value(self):
        upload = self.upload(row("LN-1", balance="7750"))
        issue = self.open_issues(upload).get()
        self.assertRedirects(self.correct(issue, "7500"), f"/imports/{upload.pk}/")
        issue.refresh_from_db()
        loan = Loan.objects.get()
        self.assertEqual(issue.status, Issue.Status.FIXED)
        self.assertEqual(str(loan.balance), "7500.00")
        self.assertEqual(loan.text_values["balance"], "7500")

    def test_a_bad_value_is_refused_and_nothing_changes(self):
        upload = self.upload(row("LN-1", balance="7750"))
        issue = self.open_issues(upload).get()
        response = self.correct(issue, "£7,500")
        self.assertContains(response, "Enter a number")
        self.assertContains(response, 'aria-invalid="true"')
        self.assertEqual(Loan.objects.get().text_values["balance"], "7750")

    def test_a_date_must_be_real(self):
        upload = self.upload(row("LN-1").replace("2024-01-01", "31/02/2025"))
        issue = self.open_issues(upload).get()
        self.assertContains(self.correct(issue, "2025-02-31"), "Enter a real date")

    def test_a_correction_that_still_breaks_a_rule_keeps_the_issue_open(self):
        upload = self.upload(row("LN-1", balance="7750"))
        issue = self.open_issues(upload).get()
        self.correct(issue, "7600")
        issue.refresh_from_db()
        self.assertEqual((issue.status, issue.value), (Issue.Status.OPEN, "7600"))

    def test_a_correction_can_create_a_new_problem(self):
        upload = self.upload(row("LN-1"), row(""))
        blank_ref = self.open_issues(upload).get()
        self.correct(blank_ref, "LN-1")  # fixes "blank", but row 3 now repeats row 2
        blank_ref.refresh_from_db()
        self.assertEqual(blank_ref.status, Issue.Status.FIXED)
        new = self.open_issues(upload).get()
        self.assertEqual((new.loan.row_number, new.message), (3, "Same loan reference as row 2"))

    def test_fixing_the_original_moves_the_duplicates_along(self):
        upload = self.upload(row("LN-1"), row("LN-1"), row("LN-1"))
        # Rows 3 and 4 repeat row 2. Change row 3's reference: row 4 still repeats row 2.
        row3 = self.open_issues(upload).get(loan__row_number=3)
        self.correct(row3, "LN-3")
        open_now = self.open_issues(upload)
        self.assertEqual([(i.loan.row_number, i.message) for i in open_now], [(4, "Same loan reference as row 2")])

    def test_only_open_issues_can_be_corrected(self):
        upload = self.upload(row("LN-1", borrower=""))
        issue = self.open_issues(upload).get()
        self.client.post(f"/issues/{issue.pk}/accept/")
        self.assertRedirects(self.client.get(f"/issues/{issue.pk}/correct/"), f"/imports/{upload.pk}/")


class SampleToNone(ReviewTestCase):
    """Done when: the sample file goes from 16 open issues to none."""

    def test_sample_goes_from_16_open_to_none(self):
        upload = self.upload_sample()
        self.assertEqual(self.open_issues(upload).count(), 16)
        corrections = {
            "missing": lambda issue: "Rowan Catering Ltd",
            "bad_date": lambda issue: "2023-06-01",
            "ends_early": lambda issue: "2031-01-01",
            "duplicate": lambda issue: f"LN-9{issue.loan.row_number:03}",
        }
        accepted = 0
        while issue := self.open_issues(upload).select_related("loan").first():
            if issue.code == "balance":
                self.client.post(f"/issues/{issue.pk}/accept/")
                accepted += 1
            else:
                self.assertEqual(self.correct(issue, corrections[issue.code](issue)).status_code, 302)
        response = self.client.get(f"/imports/{upload.pk}/")
        self.assertContains(response, "Every problem is dealt with")
        self.assertContains(response, f'href="/imports/{upload.pk}/summary/"')
        self.assertEqual(response.context["counts"], {"open": 0, "fixed": 12, "accepted": accepted})
        self.assertEqual(accepted, 4)
