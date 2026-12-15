from urllib.parse import urlencode

from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import review
from .summary import summarise
from .checks.rows import FileError
from .forms import CorrectionForm, UploadForm
from .imports import import_file
from .models import Import, Issue

PER_PAGE = 50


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
    """The review page: one import's problems, open, fixed or accepted, 50 at a time."""
    upload = get_object_or_404(Import, pk=pk)
    status = request.GET.get("status")
    if status not in Issue.Status.values:
        status = Issue.Status.OPEN
    issues = Issue.objects.filter(loan__upload=upload, status=status).select_related("loan")
    counts = review.status_counts(upload)
    page = Paginator(issues, PER_PAGE).get_page(request.GET.get("page"))
    return render(
        request,
        "loans/import_detail.html",
        {
            "upload": upload,
            "status": status,
            "counts": counts,
            "total": sum(counts.values()),
            "page": page,
            "tabs": [(value, label, counts[value]) for value, label in Issue.Status.choices],
        },
    )


@require_POST
def accept_issue(request, pk):
    """Accept the value as it is, then go back to the same page of the list."""
    issue = get_object_or_404(Issue.objects.select_related("loan"), pk=pk)
    review.accept(issue)
    return redirect(review_url(issue.loan.upload_id, request.POST.get("page")))


def correct_issue(request, pk):
    """Show the problem, with the sum behind it, and a form to correct the value."""
    issue = get_object_or_404(Issue.objects.select_related("loan__upload"), pk=pk)
    if issue.status != Issue.Status.OPEN:
        return redirect("import_detail", pk=issue.loan.upload_id)
    sums = review.balance_sum(issue)
    initial = issue.loan.text_values.get(issue.field, "")
    if sums is not None:
        initial = str(sums.expected)
    form = CorrectionForm(request.POST or None, column=issue.field, initial={"value": initial})
    if request.method == "POST" and form.is_valid():
        review.correct(issue, form.cleaned_data["value"])
        return redirect("import_detail", pk=issue.loan.upload_id)
    return render(
        request,
        "loans/correct.html",
        {
            "issue": issue,
            "loan": issue.loan,
            "form": form,
            "sums": sums,
            "open_count": review.status_counts(issue.loan.upload)[Issue.Status.OPEN],
        },
    )


def review_url(upload_id: int, page: str | None) -> str:
    """The open problems of an import, on the given page if it is a page number."""
    url = reverse("import_detail", kwargs={"pk": upload_id})
    if page and page.isdigit():
        url += "?" + urlencode({"page": page})
    return url


def summary(request, pk):
    """The totals for one import, worked out by the database."""
    upload = get_object_or_404(Import, pk=pk)
    return render(
        request,
        "loans/summary.html",
        {
            "upload": upload,
            "summary": summarise(upload),
            "open_count": review.status_counts(upload)[Issue.Status.OPEN],
        },
    )


def latest_summary(request):
    """The Summary link in the header: the summary of the most recent file."""
    latest = Import.objects.order_by("-uploaded_at", "-pk").first()
    if latest is None:
        return redirect("check_file")
    return redirect("summary", pk=latest.pk)

