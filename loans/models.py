"""The data an upload leaves behind: the file, its rows, and the problems found in them.

Money is DecimalField, never FloatField: a float stores 0.1 as a binary fraction that is
slightly off, so sums drift by fractions of a penny. A Decimal stores exactly what was typed.

A messy row can hold text that is not a number or a date. Those fields allow null, so
"could not be read" is stored as NULL, not as a made-up 0 or a made-up date. Text fields
stay non-null and use "" for blank, as Django recommends: one way to say "empty", not two.
"""

from django.conf import settings
from django.db import models

MONEY = {"max_digits": 12, "decimal_places": 2}  # up to 9,999,999,999.99


class Import(models.Model):
    """One uploaded file."""

    file_name = models.CharField(max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    # Null for files uploaded before sign-in existed, or by a user who has since been deleted.
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="imports"
    )
    row_count = models.PositiveIntegerField()

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.file_name} ({self.uploaded_at:%d %b %Y %H:%M})"


class Loan(models.Model):
    """One row of an uploaded file, with the nine columns in loans/checks/rows.py."""

    # "import" is a Python keyword, so the link back to the file is called "upload".
    # CASCADE: the loans only exist as part of their file, so deleting the file deletes them.
    upload = models.ForeignKey(Import, on_delete=models.CASCADE, related_name="loans")
    row_number = models.PositiveIntegerField()  # as seen in Excel: the header is row 1

    loan_ref = models.CharField(max_length=50, blank=True)
    borrower = models.CharField(max_length=200, blank=True)
    principal = models.DecimalField(**MONEY, null=True, blank=True)
    annual_rate = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    amount_repaid = models.DecimalField(**MONEY, null=True, blank=True)
    balance = models.DecimalField(**MONEY, null=True, blank=True)
    status = models.CharField(max_length=20, blank=True)  # free text: the file may hold anything

    # The nine values as text: as in the file, or as corrected since. The checks run on text,
    # because a value that could not be read is null above, and "31/02/2025" must not be lost.
    text_values = models.JSONField(default=dict)

    class Meta:
        ordering = ["upload", "row_number"]
        constraints = [
            models.UniqueConstraint(fields=["upload", "row_number"], name="one_loan_per_row"),
        ]
        # The duplicate check and searches look loans up by reference.
        indexes = [models.Index(fields=["loan_ref"])]

    def __str__(self):
        return f"Row {self.row_number}: {self.loan_ref or '(no reference)'}"


class Issue(models.Model):
    """One problem found in one loan."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        FIXED = "fixed", "Fixed"
        ACCEPTED = "accepted", "Accepted"

    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="issues")
    field = models.CharField(max_length=30)  # a column name from loans/checks/rows.py
    code = models.CharField(max_length=30)  # missing, bad_date, ends_early, duplicate, balance
    message = models.TextField()  # what is wrong, in plain English
    value = models.CharField(max_length=255, blank=True)  # the text in the file that is wrong
    status = models.CharField(max_length=10, choices=Status, default=Status.OPEN)

    class Meta:
        ordering = ["loan__row_number", "field"]
        # The review page lists a loan's issues by status: open, fixed or accepted.
        indexes = [models.Index(fields=["loan", "status"])]
        # Uploaders can correct values; only reviewers can accept a value as it is.
        permissions = [("accept_issue", "Can accept a problem as it is")]

    def __str__(self):
        return f"{self.loan}: {self.message}"


class ReadOnlyError(Exception):
    """A change in the history was about to be edited or deleted."""


class ChangeQuerySet(models.QuerySet):
    """Blocks the bulk ways to edit or delete history: Change.objects.filter(...).update/delete."""

    def update(self, **kwargs):
        raise ReadOnlyError("The history cannot be edited.")

    def delete(self):
        raise ReadOnlyError("The history cannot be deleted.")


class Change(models.Model):
    """One correction or acceptance: who made it, when, and what the value was and is now.

    Saved in the same transaction as the edit itself, so one is never saved without the other.
    Read-only: once saved, it cannot be edited or deleted, here or in the admin.
    """

    class Kind(models.TextChoices):
        CORRECTION = "correction", "Corrected"
        ACCEPTANCE = "acceptance", "Accepted"

    # PROTECT: a user or loan with history cannot be deleted, or the history would go with it.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="changes")
    made_at = models.DateTimeField(auto_now_add=True)
    loan = models.ForeignKey(Loan, on_delete=models.PROTECT, related_name="changes")
    field = models.CharField(max_length=30)
    old_value = models.CharField(max_length=255, blank=True)
    new_value = models.CharField(max_length=255, blank=True)
    kind = models.CharField(max_length=10, choices=Kind)

    objects = ChangeQuerySet.as_manager()

    class Meta:
        ordering = ["-made_at", "-pk"]  # newest first
        indexes = [models.Index(fields=["loan", "made_at"])]

    def __str__(self):
        return f"{self.get_kind_display()} {self.field} on {self.loan} by {self.user}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ReadOnlyError("The history cannot be edited.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ReadOnlyError("The history cannot be deleted.")

