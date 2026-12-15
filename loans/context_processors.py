def navigation(request):
    """Which pages sit under each link in the header, so the link shows as the current one."""
    return {
        "files_pages": ("check_file", "import_detail", "correct_issue"),
        "summary_pages": ("summary",),
    }
