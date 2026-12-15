import importlib
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import clear_url_caches

BASE_DIR = Path(settings.BASE_DIR)


def reload_urls():
    """urls.py reads ADMIN_URL once, when it is imported, so load it again after changing it."""
    clear_url_caches()
    importlib.reload(importlib.import_module(settings.ROOT_URLCONF))


class AdminUrl(TestCase):
    def setUp(self):
        self.addCleanup(reload_urls)  # put the normal URLs back after each test

    @override_settings(ADMIN_URL="manage-7f3k9q/")
    def test_the_admin_moves_to_admin_url(self):
        reload_urls()
        self.assertRedirects(
            self.client.get("/manage-7f3k9q/"),
            "/manage-7f3k9q/login/?next=/manage-7f3k9q/",
        )
        self.client.force_login(User.objects.create_superuser("boss", password=None))
        self.assertEqual(self.client.get("/manage-7f3k9q/loans/import/").status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 404)

    def test_admin_is_the_default(self):
        reload_urls()
        self.assertRedirects(self.client.get("/admin/"), "/admin/login/?next=/admin/")


class AdminUrlMustBeAPath(SimpleTestCase):
    def check_with(self, admin_url):
        env = {**os.environ, "ADMIN_URL": admin_url}
        return subprocess.run(
            [sys.executable, "manage.py", "check"], cwd=BASE_DIR, env=env, capture_output=True, text=True
        )

    def test_a_leading_slash_or_a_missing_end_slash_is_refused(self):
        for bad in ("/manage/", "manage", "/", ""):
            with self.subTest(admin_url=bad):
                result = self.check_with(bad)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("ADMIN_URL must look like", result.stderr)

    def test_a_good_path_is_accepted(self):
        self.assertEqual(self.check_with("manage-7f3k9q/").returncode, 0)
