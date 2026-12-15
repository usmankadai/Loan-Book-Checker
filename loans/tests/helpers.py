from django.contrib.auth.models import Group, User
from django.test import TestCase


def make_user(username: str, group: str | None = None, full_name: str = "") -> User:
    """A user in one of the groups the migration creates: "Uploaders" or "Reviewers"."""
    first, _, last = full_name.partition(" ")
    user = User.objects.create_user(username, password=None, first_name=first, last_name=last)
    if group:
        user.groups.add(Group.objects.get(name=group))
    return user


class SignedInTestCase(TestCase):
    """Every page needs a signed-in user. These tests sign in as a reviewer, who can do everything."""

    group = "Reviewers"

    def setUp(self):
        super().setUp()
        self.user = make_user("rosa", self.group, "Rosa Osei")
        self.client.force_login(self.user)
