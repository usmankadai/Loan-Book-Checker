from unittest import mock

from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from loans.checks.rows import COLUMNS
from loans.models import Change, Import, Issue, Loan, ReadOnlyError
from loans.tests.helpers import make_user

HEADER = ",".join(COLUMNS)
BAD_BALANCE = "LN-1,Alder Joinery Ltd,10000,7.50,2024-01-01,2026-01-01,2500,7750,active"


class AccessTestCase(TestCase):
    def setUp(self):
        self.reviewer = make_user("rosa", "Reviewers", "Rosa Osei")
        self.uploader = make_user("sam", "Uploaders", "Sam Field")
        self.viewer = make_user("val")  # signed in, but in neither group

    def upload_as(self, user, content=f"{HEADER}\n{BAD_BALANCE}\n"):
        self.client.force_login(user)
        self.client.post("/", {"file": SimpleUploadedFile("loans.csv", content.encode())})
        return Import.objects.latest("pk")

    def open_issue(self):
        return Issue.objects.get(status=Issue.Status.OPEN)


class SignIn(AccessTestCase):
    def test_signed_out_visitor_is_sent_to_sign_in(self):
        upload = self.upload_as(self.uploader)
        self.client.logout()
        for url in ("/", f"/imports/{upload.pk}/", f"/imports/{upload.pk}/summary/", "/history/"):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, f"/sign-in/?next={url}", fetch_redirect_response=False)

    def test_signed_out_post_changes_nothing(self):
        self.upload_as(self.reviewer)
        issue = self.open_issue()
        self.client.logout()
        self.client.post(f"/issues/{issue.pk}/accept/")
        self.assertEqual(self.open_issue(), issue)
        self.assertFalse(Change.objects.exists())

    def test_sign_in_page_is_open_to_everyone(self):
        response = self.client.get("/sign-in/")
        self.assertContains(response, "Need an account? Ask an administrator to create one.")
        self.assertNotContains(response, "Sign out")

    def test_sign_in_and_out(self):
        self.reviewer.set_password("a long test password")
        self.reviewer.save()
        response = self.client.post("/sign-in/", {"username": "rosa", "password": "a long test password"})
        self.assertRedirects(response, "/")
        self.assertContains(self.client.get("/"), "Rosa Osei, reviewer")
        self.assertRedirects(self.client.post("/sign-out/"), "/sign-in/")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_wrong_password_is_explained(self):
        response = self.client.post("/sign-in/", {"username": "rosa", "password": "wrong"})
        self.assertContains(response, "Please enter a correct username and password")
        self.assertContains(response, 'aria-invalid="true"')

    def test_there_is_no_sign_up(self):
        self.assertEqual(self.client.get("/sign-up/").status_code, 404)


class Permissions(AccessTestCase):
    def test_uploader_posting_straight_to_accept_gets_403(self):
        self.upload_as(self.uploader)
        issue = self.open_issue()
        response = self.client.post(f"/issues/{issue.pk}/accept/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.open_issue(), issue)
        self.assertFalse(Change.objects.exists())

    def test_uploader_does_not_see_accept(self):
        upload = self.upload_as(self.uploader)
        page = self.client.get(f"/imports/{upload.pk}/")
        self.assertContains(page, "Correct")
        self.assertNotContains(page, "/accept/")
        correct = self.client.get(f"/issues/{self.open_issue().pk}/correct/")
        self.assertNotContains(correct, "as it is")

    def test_reviewer_sees_and_can_use_accept(self):
        upload = self.upload_as(self.reviewer)
        self.assertContains(self.client.get(f"/imports/{upload.pk}/"), "/accept/")
        self.client.post(f"/issues/{self.open_issue().pk}/accept/")
        self.assertFalse(Issue.objects.filter(status=Issue.Status.OPEN).exists())

    def test_uploader_can_correct(self):
        self.upload_as(self.uploader)
        self.client.post(f"/issues/{self.open_issue().pk}/correct/", {"value": "7500"})
        self.assertFalse(Issue.objects.filter(status=Issue.Status.OPEN).exists())

    def test_user_in_no_group_can_look_but_not_change(self):
        upload = self.upload_as(self.uploader)
        issue = self.open_issue()
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(f"/imports/{upload.pk}/").status_code, 200)
        self.assertNotContains(self.client.get("/"), "Check file")
        upload_post = self.client.post("/", {"file": SimpleUploadedFile("x.csv", b"loan_ref\n")})
        self.assertEqual(upload_post.status_code, 403)
        self.assertEqual(self.client.get(f"/issues/{issue.pk}/correct/").status_code, 403)
        self.assertEqual(self.client.post(f"/issues/{issue.pk}/correct/", {"value": "1"}).status_code, 403)
        self.assertEqual(Import.objects.count(), 1)

    def test_groups_are_created_by_the_migration(self):
        perms = {
            group.name: set(group.permissions.values_list("codename", flat=True))
            for group in Group.objects.all()
        }
        self.assertEqual(perms["Uploaders"], {"add_import", "change_loan"})
        self.assertEqual(perms["Reviewers"], {"add_import", "change_loan", "accept_issue"})


class History(AccessTestCase):
    def test_a_correction_is_recorded(self):
        self.upload_as(self.uploader)
        self.client.post(f"/issues/{self.open_issue().pk}/correct/", {"value": "7500"})
        change = Change.objects.get()
        self.assertEqual(
            (change.user, change.field, change.old_value, change.new_value, change.kind),
            (self.uploader, "balance", "7750", "7500", Change.Kind.CORRECTION),
        )

    def test_an_acceptance_is_recorded(self):
        self.upload_as(self.reviewer)
        self.client.post(f"/issues/{self.open_issue().pk}/accept/")
        change = Change.objects.get()
        self.assertEqual((change.user, change.kind, change.new_value), (self.reviewer, "acceptance", "7750"))

    def test_a_failed_edit_leaves_no_history_behind(self):
        self.upload_as(self.uploader)
        issue = self.open_issue()
        with mock.patch("loans.review.recheck", side_effect=RuntimeError("database went away")):
            with self.assertRaises(RuntimeError):
                self.client.post(f"/issues/{issue.pk}/correct/", {"value": "7500"})
        self.assertFalse(Change.objects.exists())
        self.assertEqual(Loan.objects.get().text_values["balance"], "7750")
        self.assertEqual(self.open_issue(), issue)

    def test_history_is_newest_first_on_the_import_page_and_its_own_page(self):
        upload = self.upload_as(self.reviewer, f"{HEADER}\n{BAD_BALANCE}\n{BAD_BALANCE.replace('LN-1', 'LN-2')}\n")
        first, second = Issue.objects.order_by("loan__row_number")
        self.client.post(f"/issues/{first.pk}/correct/", {"value": "7500"})
        self.client.post(f"/issues/{second.pk}/accept/")
        for url in (f"/imports/{upload.pk}/", f"/imports/{upload.pk}/history/"):
            with self.subTest(url=url):
                changes = list(self.client.get(url).context["changes"])
                self.assertEqual([c.kind for c in changes], ["acceptance", "correction"])

    def test_uploader_is_named_on_the_import_page(self):
        upload = self.upload_as(self.uploader)
        self.assertContains(self.client.get(f"/imports/{upload.pk}/"), "by Sam Field")


class ReadOnlyHistory(AccessTestCase):
    def setUp(self):
        super().setUp()
        self.upload_as(self.reviewer)
        self.client.post(f"/issues/{self.open_issue().pk}/accept/")
        self.change = Change.objects.get()

    def test_cannot_be_edited(self):
        self.change.new_value = "1"
        with self.assertRaises(ReadOnlyError):
            self.change.save()
        with self.assertRaises(ReadOnlyError):
            Change.objects.update(new_value="1")

    def test_cannot_be_deleted(self):
        with self.assertRaises(ReadOnlyError):
            self.change.delete()
        with self.assertRaises(ReadOnlyError):
            Change.objects.all().delete()

    def test_read_only_in_the_admin(self):
        admin = make_user("admin")
        admin.is_staff = admin.is_superuser = True
        admin.save()
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/admin/loans/change/").status_code, 200)
        self.assertEqual(self.client.get("/admin/loans/change/add/").status_code, 403)
        self.assertEqual(self.client.post(f"/admin/loans/change/{self.change.pk}/delete/").status_code, 403)
        self.assertEqual(Change.objects.count(), 1)
