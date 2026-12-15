"""Writes a made-up loan file with a known number of mistakes in it."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from django.core.management.base import BaseCommand

from loans.checks.rows import COLUMNS

NAMES = ("Alder", "Birch", "Cedar", "Elm", "Hazel", "Juniper", "Larch", "Maple", "Rowan", "Willow")
KINDS = ("Catering", "Dental", "Fabrication", "Freight", "Joinery", "Printing", "Solar", "Vets")


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument("--rows", type=int, default=200)
        parser.add_argument("--out", type=Path, default=Path("sample_data/loans_messy.csv"))

    def handle(self, *args, rows, out, **options):
        if rows < 20:
            self.stderr.write("Use at least 20 rows.")
            return
        rng = random.Random(7)  # fixed seed: the same file every time
        loans = [self.loan(rng, n) for n in range(1, rows + 1)]

        # Each mistake goes in its own row, so the totals below can be checked by hand.
        picked = rng.sample(range(1, rows), 16)
        for i in picked[:4]:
            loans[i]["borrower"] = ""
        for i in picked[4:7]:
            loans[i]["start_date"] = "31/02/2025"
        for i in picked[7:9]:
            loans[i]["end_date"] = "2019-01-01"
        for i in picked[9:12]:
            loans[i]["loan_ref"] = loans[0]["loan_ref"]
        for i in picked[12:]:
            loans[i]["balance"] = str(int(loans[i]["balance"]) + 250)

        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, COLUMNS)
            writer.writeheader()
            writer.writerows(loans)
        self.stdout.write(
            f"Wrote {rows} loans to {out}. Mistakes: 4 blank borrowers, 3 bad dates, "
            "2 loans ending early, 3 duplicate references, 4 wrong balances (16 in total)."
        )

    def loan(self, rng, n):
        principal = rng.randrange(10_000, 500_000, 500)
        repaid = rng.randrange(0, principal + 1, 500)
        start = date(2023, 1, 1) + timedelta(days=rng.randrange(900))
        status = "repaid" if repaid == principal else rng.choices(("active", "late"), (85, 15))[0]
        return {
            "loan_ref": f"LN-{n:04}",
            "borrower": f"{rng.choice(NAMES)} {rng.choice(KINDS)} Ltd",
            "principal": str(principal),
            "annual_rate": f"{rng.uniform(5, 12):.2f}",
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=365 * rng.randint(2, 6))).isoformat(),
            "amount_repaid": str(repaid),
            "balance": str(principal - repaid),
            "status": status,
        }
