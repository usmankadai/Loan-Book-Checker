"""Turns a CSV file into rows, without judging whether the values are right."""

import csv
from dataclasses import dataclass
from typing import IO

COLUMNS = (
    "loan_ref",
    "borrower",
    "principal",
    "annual_rate",
    "start_date",
    "end_date",
    "amount_repaid",
    "balance",
    "status",
)


# Each column's name in plain English, for messages and labels.
LABELS = {
    "loan_ref": "Loan reference",
    "borrower": "Borrower",
    "principal": "Principal",
    "annual_rate": "Annual rate",
    "start_date": "Start date",
    "end_date": "End date",
    "amount_repaid": "Amount repaid",
    "balance": "Balance",
    "status": "Status",
}


class FileError(Exception):
    """The file itself cannot be used, for example because a column is missing."""


@dataclass(frozen=True)
class LoanRow:
    """One line of the file. Values stay as text, because bad text is what we look for."""

    number: int  # the line number someone would see in Excel (the header is line 1)
    values: dict[str, str]

    def get(self, column: str) -> str:
        return self.values[column]


@dataclass(frozen=True)
class Issue:
    """One problem in one row."""

    row_number: int
    field: str
    code: str
    message: str  # what is wrong, in plain English
    value: str  # the text in the file that is wrong ("" if it is blank)


def read_rows(file: IO[str]) -> list[LoanRow]:
    reader = csv.DictReader(file)
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise FileError(f"Missing columns: {', '.join(missing)}. Add them and upload the file again.")
    return [
        LoanRow(number=n, values={c: (line.get(c) or "").strip() for c in COLUMNS})
        for n, line in enumerate(reader, start=2)
    ]
