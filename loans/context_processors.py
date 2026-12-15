def navigation(request):
    """Shared by every page: which header link is current, and the signed-in user's role."""
    return {
        "files_pages": ("check_file", "import_detail", "correct_issue"),
        "summary_pages": ("summary",),
        "history_pages": ("history",),
        "role": role_of(getattr(request, "user", None)),
    }


def role_of(user) -> str:
    """'reviewer', 'uploader' or 'administrator', as shown next to the user's name."""
    if user is None or not user.is_authenticated:
        return ""
    groups = set(user.groups.values_list("name", flat=True))
    if "Reviewers" in groups:
        return "reviewer"
    if "Uploaders" in groups:
        return "uploader"
    return "administrator" if user.is_superuser else ""
