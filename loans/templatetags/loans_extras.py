"""Small display helpers for the templates."""

from decimal import Decimal

from django import template
from django.utils import timezone

from loans.checks.rules import MONEY_COLUMNS, format_money, parse_number

register = template.Library()


@register.filter
def money(value: Decimal) -> str:
    """247000 as £247,000."""
    return format_money(value)


@register.filter
def in_file(issue) -> str:
    """The issue's value as the review page shows it: Blank, an amount in pounds, or the text."""
    if not issue.value:
        return "Blank"
    if issue.field in MONEY_COLUMNS and (amount := parse_number(issue.value, issue.field)) is not None:
        return format_money(amount)
    return issue.value


@register.filter
def when(moment) -> str:
    """'today at 14:05', or 'on 15 Dec 2026 at 14:05'."""
    moment = timezone.localtime(moment)
    if moment.date() == timezone.localdate():
        return f"today at {moment:%H:%M}"
    return f"on {moment.day} {moment:%b %Y} at {moment:%H:%M}"
