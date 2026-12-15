"""The rules. Each one takes every row and returns the issues it found.

A rule reports only its own problem. If a value is blank or unreadable, skip it:
another rule already reports that, and one mistake should not show up twice.

Each issue says what is wrong in plain English, and keeps the text from the file as its value.
"""

from collections.abc import Callable
from datetime import date
from decimal import Decimal, InvalidOperation

from .rows import COLUMNS, LABELS, Issue, LoanRow

Rule = Callable[[list[LoanRow]], list[Issue]]


def missing_values(rows: list[LoanRow]) -> list[Issue]:
    """Every column must have a value."""
    return [
        Issue(row.number, column, "missing", f"{LABELS[column]} is blank", "")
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
                issues.append(
                    Issue(row.number, column, "bad_date", f"{LABELS[column]} is not a real date", text)
                )
        start, end = parse_date(row.get("start_date")), parse_date(row.get("end_date"))
        if start and end and end < start:
            issues.append(
                Issue(row.number, "end_date", "ends_early", "Ends before it starts", row.get("end_date"))
            )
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
                Issue(
                    row.number,
                    "loan_ref",
                    "duplicate",
                    f"Same loan reference as row {first_seen[ref]}",
                    ref,
                )
            )
        else:
            first_seen[ref] = row.number
    return issues


# The number columns, with (most digits, digits after the point) to match loans/models.py.
NUMBER_COLUMNS = {
    "principal": (12, 2),
    "annual_rate": (6, 3),
    "amount_repaid": (12, 2),
    "balance": (12, 2),
}
MONEY_COLUMNS = ("principal", "amount_repaid", "balance")


def parse_number(text: str, column: str) -> Decimal | None:
    """The value as a Decimal, or None if it is not a number that fits the column."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    if not value.is_finite():  # Decimal also accepts "NaN" and "Infinity"
        return None
    max_digits, places = NUMBER_COLUMNS[column]
    _, digits, exponent = value.as_tuple()
    decimals = max(0, -exponent)
    whole = max(0, len(digits) + exponent)
    if decimals > places or whole > max_digits - places:
        return None
    return value


def format_money(value: Decimal) -> str:
    """£247,000, or £0.20 when there are pennies. Negative amounts are -£250."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value == value.to_integral_value():
        return f"{sign}£{value:,.0f}"
    return f"{sign}£{value:,.2f}"


def number_problems(rows: list[LoanRow]) -> list[Issue]:
    """Amounts and rates must be plain numbers, such as 10000 or 7.50."""
    return [
        Issue(row.number, column, "bad_number", f"{LABELS[column]} is not a valid number", text)
        for row in rows
        for column in NUMBER_COLUMNS
        if (text := row.get(column)) and parse_number(text, column) is None
    ]


def expected_balance(row: LoanRow) -> Decimal | None:
    """Principal minus amount repaid, or None if either cannot be read."""
    principal = parse_number(row.get("principal"), "principal")
    repaid = parse_number(row.get("amount_repaid"), "amount_repaid")
    if principal is None or repaid is None:
        return None
    return principal - repaid


def balance_mismatch(rows: list[LoanRow]) -> list[Issue]:
    """Principal minus amount_repaid must equal balance, to the penny.

    Decimal, never float: in floats 0.30 - 0.10 is 0.19999999999999998, not 0.20.
    """
    issues = []
    for row in rows:
        expected = expected_balance(row)
        balance = parse_number(row.get("balance"), "balance")
        if expected is None or balance is None:
            continue  # blank or unreadable: another rule reports it
        if balance != expected:
            issues.append(
                Issue(
                    row.number,
                    "balance",
                    "balance",
                    f"Balance should be {format_money(expected)}",
                    row.get("balance"),
                )
            )
    return issues


RULES: tuple[Rule, ...] = (
    missing_values,
    date_problems,
    number_problems,
    duplicate_refs,
    balance_mismatch,
)


def run_checks(rows: list[LoanRow]) -> list[Issue]:
    """Every issue from every rule, in the order the rows appear in the file."""
    found = [issue for rule in RULES for issue in rule(rows)]
    return sorted(found, key=lambda issue: issue.row_number)
