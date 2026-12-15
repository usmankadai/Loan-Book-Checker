from urllib.parse import urlencode

from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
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
from .models import Change, Import, Issue

PER_PAGE = 50
RECENT_CHANGES = 10

# Who may do what. The page hides buttons a user cannot use, but hiding is not security:
# anyone can send a POST to the URL. So each view checks the permission itself (403 if not).
CAN_UPLOAD = "loans.add_import"
CAN_CORRECT = "loans.change_loan"
CAN_ACCEPT = "loans.accept_issue"


def check_file(request):
    """Upload a file. If it can be read, save it and go to its page."""
    if request.method == "POST" and not request.user.has_perm(CAN_UPLOAD):
        raise PermissionDenied
    form = UploadForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        upload = form.cleaned_data["file"]
        try:
            saved = import_file(upload, upload.name, request.user)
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
    upload = get_object_or_404(Import.objects.select_related("uploaded_by"), pk=pk)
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
            "changes": history_of(upload)[:RECENT_CHANGES],
        },
    )


@require_POST
@permission_required(CAN_ACCEPT, raise_exception=True)
def accept_issue(request, pk):
    """Accept the value as it is, then go back to the same page of the list. Reviewers only."""
    issue = get_object_or_404(Issue.objects.select_related("loan"), pk=pk)
    review.accept(issue, request.user)
    return redirect(review_url(issue.loan.upload_id, request.POST.get("page")))


@permission_required(CAN_CORRECT, raise_exception=True)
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
        review.correct(issue, form.cleaned_data["value"], request.user)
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


def history_of(upload: Import):
    """The import's changes, newest first, with who made them and on which loan."""
    return Change.objects.filter(loan__upload=upload).select_related("user", "loan")


def history(request, pk):
    """Every change to one import, newest first. Read-only."""
    upload = get_object_or_404(Import, pk=pk)
    return render(request, "loans/history.html", {"upload": upload, "changes": history_of(upload)})


def latest_history(request):
    """The History link in the header: the history of the most recent file."""
    latest = Import.objects.order_by("-uploaded_at", "-pk").first()
    if latest is None:
        return redirect("check_file")
    return redirect("history", pk=latest.pk)

