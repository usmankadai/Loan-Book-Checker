import csv
import io

from django.shortcuts import render

from .checks import read_rows, run_checks
from .checks.rows import FileError
from .forms import UploadForm


def check_file(request):
    """Upload a file and see what is wrong with it. Nothing is saved yet (milestone 2)."""
    form = UploadForm(request.POST or None, request.FILES or None)
    context = {"form": form}
    if request.method == "POST" and form.is_valid():
        try:
            # utf-8-sig: Excel adds an invisible marker to the start of the CSV files it saves.
            text = form.cleaned_data["file"].read().decode("utf-8-sig")
            rows = read_rows(io.StringIO(text, newline=""))
        except UnicodeDecodeError:
            form.add_error("file", "This is not a text file. Save it as CSV (UTF-8) and try again.")
        except (FileError, csv.Error) as error:
            form.add_error("file", str(error))
        else:
            context |= {"checked": True, "row_count": len(rows), "issues": run_checks(rows)}
    return render(request, "loans/check_file.html", context)
