"""Saves an uploaded file: the import, its loans and the issues found in them, all or nothing."""

import csv
import io
from typing import IO

from django.db import transaction

from .checks import LoanRow, read_rows, run_checks
from .checks.rows import FileError
from .checks.rules import NUMBER_COLUMNS, parse_date, parse_number
from .models import Import, Issue, Loan

TEXT_COLUMNS = ("loan_ref", "borrower", "status")
DATE_COLUMNS = ("start_date", "end_date")


def import_file(file: IO[bytes], file_name: str) -> Import:
    """Read, check and save an uploaded CSV. Raises FileError if the file cannot be used."""
    try:
        # utf-8-sig: Excel adds an invisible marker to the start of the CSV files it saves.
        text = file.read().decode("utf-8-sig")
        rows = read_rows(io.StringIO(text, newline=""))
    except UnicodeDecodeError:
        raise FileError("This is not a text file. Save it as CSV (UTF-8) and try again.") from None
    except csv.Error as error:
        raise FileError(str(error)) from None
    check_text_lengths(rows)
    return save_import(file_name, rows)


def check_text_lengths(rows: list[LoanRow]) -> None:
    """Text longer than its column would fail in the database, so say so before saving."""
    for row in rows:
        for column in TEXT_COLUMNS:
            limit = Loan._meta.get_field(column).max_length
            if len(row.get(column)) > limit:
                raise FileError(
                    f"Row {row.number}: {column} is longer than {limit} characters. "
                    "Shorten it and upload the file again."
                )


@transaction.atomic
def save_import(file_name: str, rows: list[LoanRow]) -> Import:
    """Save the import, its loans and its issues in one transaction, and return the import.

    If anything fails, the transaction is rolled back and nothing is saved.
    """
    upload = Import.objects.create(file_name=file_name[:255], row_count=len(rows))
    # bulk_create: one INSERT for all the rows, not one per row.
    loans = Loan.objects.bulk_create(loan_from_row(upload, row) for row in rows)
    loan_by_row = {loan.row_number: loan for loan in loans}
    Issue.objects.bulk_create(
        Issue(loan=loan_by_row[found.row_number], field=found.field, code=found.code, message=found.message)
        for found in run_checks(rows)
    )
    return upload


def loan_from_row(upload: Import, row: LoanRow) -> Loan:
    """A Loan with the row's values. Numbers and dates that cannot be read become None (null)."""
    return Loan(
        upload=upload,
        row_number=row.number,
        **{column: row.get(column) for column in TEXT_COLUMNS},
        **{column: parse_number(row.get(column), column) for column in NUMBER_COLUMNS},
        **{column: parse_date(row.get(column)) for column in DATE_COLUMNS},
    )
