"""The rules. Each one takes every row and returns the issues it found.

A rule reports only its own problem. If a value is blank or unreadable, skip it:
another rule already reports that, and one mistake should not show up twice.
"""

from collections.abc import Callable
from datetime import date

from .rows import COLUMNS, Issue, LoanRow

Rule = Callable[[list[LoanRow]], list[Issue]]


def missing_values(rows: list[LoanRow]) -> list[Issue]:
    """Every column must have a value."""
    return [
        Issue(row.number, column, "missing", f"{column} is blank")
        for row in rows
        for column in COLUMNS
        if not row.get(column)
    ]


def parse_date(text: str) -> date | None:
    """A date written as YYYY-MM-DD, or None if it is not one."""
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def date_problems(rows: list[LoanRow]) -> list[Issue]:
    """Dates must be real, and a loan cannot end before it starts."""
    issues = []
    for row in rows:
        for column in ("start_date", "end_date"):
            text = row.get(column)
            if text and parse_date(text) is None:
                issues.append(Issue(row.number, column, "bad_date", f"'{text}' is not a valid date"))
        start, end = parse_date(row.get("start_date")), parse_date(row.get("end_date"))
        if start and end and end < start:
            issues.append(Issue(row.number, "end_date", "ends_early", "The loan ends before it starts"))
    return issues


def duplicate_refs(rows: list[LoanRow]) -> list[Issue]:
    """The same loan_ref must not appear twice. The first row is the original; the rest are reported."""
    first_seen: dict[str, int] = {}  # loan_ref -> the row it first appeared on
    issues = []
    for row in rows:
        ref = row.get("loan_ref")
        if not ref:
            continue  # blank: the missing rule reports it
        if ref in first_seen:
            issues.append(
                Issue(row.number, "loan_ref", "duplicate", f"{ref} repeats row {first_seen[ref]}")
            )
        else:
            first_seen[ref] = row.number
    return issues


def balance_mismatch(rows: list[LoanRow]) -> list[Issue]:
    """YOURS TO WRITE: principal minus amount_repaid must equal balance.

    Use Decimal, not float (try 0.1 + 0.2 in a Python shell to see why). Skip rows where
    any of the three is not a number. Use code "balance" and field "balance", and put the
    expected figure in the message.
    """
    return []


RULES: tuple[Rule, ...] = (missing_values, date_problems, duplicate_refs, balance_mismatch)


def run_checks(rows: list[LoanRow]) -> list[Issue]:
    """Every issue from every rule, in the order the rows appear in the file."""
    found = [issue for rule in RULES for issue in rule(rows)]
    return sorted(found, key=lambda issue: issue.row_number)
