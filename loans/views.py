from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from .checks.rows import FileError
from .forms import UploadForm
from .imports import import_file
from .models import Import, Issue


def check_file(request):
    """Upload a file. If it can be read, save it and go to its page."""
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        upload = form.cleaned_data["file"]
        try:
            saved = import_file(upload, upload.name)
        except FileError as error:
            form.add_error("file", str(error))
        else:
            return redirect("import_detail", pk=saved.pk)
    # One query for the list, with the open issues counted by the database.
    imports = Import.objects.annotate(
        still_open=Count("loans__issues", filter=Q(loans__issues__status=Issue.Status.OPEN))
    )[:10]
    return render(request, "loans/check_file.html", {"form": form, "imports": imports})


def import_detail(request, pk):
    """One uploaded file and the problems found in it."""
    upload = get_object_or_404(Import, pk=pk)
    issues = Issue.objects.filter(loan__upload=upload).select_related("loan")
    return render(request, "loans/import_detail.html", {"upload": upload, "issues": issues})
