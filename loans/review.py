"""Reviewing an import: accept a problem as it is, or correct the value and check the file again."""

from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q

from .checks import LoanRow, run_checks
from .checks.rows import COLUMNS
from .checks.rules import expected_balance, parse_number
from .imports import new_issue, typed_value
from .models import Change, Import, Issue


def status_counts(upload: Import) -> dict[str, int]:
    """How many of the import's issues are open, fixed and accepted, in one query."""
    return Issue.objects.filter(loan__upload=upload).aggregate(
        **{status: Count("id", filter=Q(status=status)) for status in Issue.Status.values}
    )


@transaction.atomic
def accept(issue: Issue, user) -> bool:
    """The value is right as it is. Only an open issue can be accepted.

    One transaction: the acceptance and its line in the history are saved together.
    Returns False if the issue was no longer open, for example after a double click.
    """
    accepted = Issue.objects.filter(pk=issue.pk, status=Issue.Status.OPEN).update(
        status=Issue.Status.ACCEPTED
    )
    if not accepted:
        return False
    Change.objects.create(
        user=user,
        loan=issue.loan,
        field=issue.field,
        old_value=issue.value,
        new_value=issue.value,
        kind=Change.Kind.ACCEPTANCE,
    )
    return True


@transaction.atomic
def correct(issue: Issue, text: str, user) -> None:
    """Change the value the issue is about, then check the whole import again.

    One transaction: the new value, its line in the history, and the issues it creates or
    clears are saved together. If any part fails, none of it is saved.
    """
    loan = issue.loan
    old = loan.text_values.get(issue.field, "")
    loan.text_values[issue.field] = text
    setattr(loan, issue.field, typed_value(issue.field, text))
    loan.save(update_fields=[issue.field, "text_values"])
    Change.objects.create(
        user=user,
        loan=loan,
        field=issue.field,
        old_value=old[:255],
        new_value=text[:255],
        kind=Change.Kind.CORRECTION,
    )
    recheck(loan.upload)


def recheck(upload: Import) -> None:
    """Run the checks on the import again, and bring its issues up to date.

    A correction can clear problems and create new ones. Changing one loan reference can
    end a duplicate, or start one. So every rule runs on every row, and then:
    - an open issue the checks no longer find is fixed;
    - an open issue they still find keeps its status, with the message brought up to date;
    - an accepted issue stays accepted: someone decided the value is right;
    - a problem with no open or accepted issue becomes a new open issue.
    """
    loans = list(upload.loans.all())
    rows = [LoanRow(loan.row_number, {c: loan.text_values.get(c, "") for c in COLUMNS}) for loan in loans]
    loan_by_row = {loan.row_number: loan for loan in loans}
    found = {}
    for problem in run_checks(rows):
        loan = loan_by_row[problem.row_number]
        found[(loan.pk, problem.field, problem.code)] = (loan, problem)

    changed = []
    for issue in Issue.objects.filter(loan__upload=upload).exclude(status=Issue.Status.FIXED):
        match = found.pop((issue.loan_id, issue.field, issue.code), None)
        if issue.status != Issue.Status.OPEN:
            continue
        if match is None:
            issue.status = Issue.Status.FIXED
            changed.append(issue)
        else:
            _, problem = match
            if (issue.message, issue.value) != (problem.message, problem.value[:255]):
                issue.message, issue.value = problem.message, problem.value[:255]
                changed.append(issue)
    Issue.objects.bulk_update(changed, ["status", "message", "value"])
    Issue.objects.bulk_create(new_issue(loan, problem) for loan, problem in found.values())


@dataclass(frozen=True)
class BalanceSum:
    """The sum behind a balance problem, as shown on the correct page."""

    principal: Decimal
    repaid: Decimal
    expected: Decimal
    in_file: Decimal

    @property
    def difference(self) -> Decimal:
        return abs(self.in_file - self.expected)


def balance_sum(issue: Issue) -> BalanceSum | None:
    """The sum for a balance issue, or None for any other issue."""
    if issue.code != "balance":
        return None
    values = issue.loan.text_values
    row = LoanRow(issue.loan.row_number, {c: values.get(c, "") for c in COLUMNS})
    expected = expected_balance(row)
    in_file = parse_number(row.get("balance"), "balance")
    if expected is None or in_file is None:
        return None
    return BalanceSum(
        principal=parse_number(row.get("principal"), "principal"),
        repaid=parse_number(row.get("amount_repaid"), "amount_repaid"),
        expected=expected,
        in_file=in_file,
    )
