"""The summary of one import: the same figures as docs/summary.sql, with the Django ORM.

Each figure is worked out by the database (SUM, COUNT, GROUP BY), not by looping over loans
in Python, so the page makes the same few queries however many loans the file has.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.db.models import Count, Q, Sum

from .models import Import

LATE = Q(status="late")


@dataclass(frozen=True)
class Summary:
    total_lent: Decimal
    total_owed: Decimal
    loan_count: int
    late_count: int
    late_owed: Decimal
    top_borrowers: list[dict]  # [{"borrower": "Hazel Solar Ltd", "owed": Decimal("754000")}, ...]


def summarise(upload: Import) -> Summary:
    """Two queries: one for the totals, one for the five borrowers who owe the most."""
    totals = upload.loans.aggregate(
        total_lent=Sum("principal"),
        total_owed=Sum("balance"),
        loan_count=Count("id"),
        late_count=Count("id", filter=LATE),
        late_owed=Sum("balance", filter=LATE),
    )
    # values() then annotate() is GROUP BY borrower; order_by and [:5] are ORDER BY and LIMIT.
    top = (
        upload.loans.exclude(borrower="")
        .values("borrower")
        .annotate(owed=Sum("balance"))
        .filter(owed__isnull=False)  # HAVING SUM(balance) IS NOT NULL
        .order_by("-owed", "borrower")[:5]
    )
    zero = Decimal("0")
    return Summary(
        total_lent=totals["total_lent"] or zero,  # SUM of no rows is NULL, as COALESCE in the SQL
        total_owed=totals["total_owed"] or zero,
        loan_count=totals["loan_count"],
        late_count=totals["late_count"],
        late_owed=totals["late_owed"] or zero,
        top_borrowers=list(top),
    )
