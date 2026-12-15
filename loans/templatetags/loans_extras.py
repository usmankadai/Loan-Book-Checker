"""Small display helpers for the templates."""

from decimal import Decimal

from django import template
from django.utils import timezone

from loans.checks.rows import LABELS
from loans.checks.rules import MONEY_COLUMNS, format_money, parse_number

register = template.Library()


@register.filter
def money(value: Decimal) -> str:
    """247000 as £247,000."""
    return format_money(value)


def shown(field: str, text: str) -> str:
    """A value as the pages show it: Blank, an amount in pounds, or the text as it is."""
    if not text:
        return "Blank"
    if field in MONEY_COLUMNS and (amount := parse_number(text, field)) is not None:
        return format_money(amount)
    return text


@register.filter
def in_file(issue) -> str:
    """The value an issue is about, as the review page shows it."""
    return shown(issue.field, issue.value)


@register.filter
def was(change) -> str:
    return shown(change.field, change.old_value)


@register.filter
def now(change) -> str:
    return shown(change.field, change.new_value)


@register.filter
def label(field: str) -> str:
    """balance as Balance, loan_ref as Loan reference."""
    return LABELS.get(field, field)


@register.filter
def when(moment) -> str:
    """'today at 14:05', or 'on 15 Dec 2026 at 14:05'."""
    moment = timezone.localtime(moment)
    if moment.date() == timezone.localdate():
        return f"today at {moment:%H:%M}"
    return f"on {moment.day} {moment:%b %Y} at {moment:%H:%M}"


@register.filter
def short_when(moment) -> str:
    """'14:32' today, or '15 Dec, 14:32' on another day."""
    moment = timezone.localtime(moment)
    if moment.date() == timezone.localdate():
        return f"{moment:%H:%M}"
    return f"{moment.day} {moment:%b}, {moment:%H:%M}"

