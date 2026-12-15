from django.contrib import admin

from .models import Change, Import, Issue, Loan


@admin.register(Import)
class ImportAdmin(admin.ModelAdmin):
    list_display = ["file_name", "uploaded_at", "uploaded_by", "row_count"]
    list_select_related = ["uploaded_by"]
    search_fields = ["file_name"]


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ["loan_ref", "borrower", "principal", "balance", "status", "row_number", "upload"]
    list_filter = ["status", "upload"]
    search_fields = ["loan_ref", "borrower"]
    list_select_related = ["upload"]  # one query for the list, not one per row
    readonly_fields = ["text_values"]

    def save_model(self, request, obj, form, change):
        """Keep the text the checks run on in step with the columns changed here."""
        for column in form.changed_data:
            value = getattr(obj, column)
            obj.text_values[column] = "" if value is None else str(value)
        super().save_model(request, obj, form, change)


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ["loan", "field", "code", "status", "message"]
    list_filter = ["status", "code"]
    search_fields = ["loan__loan_ref", "message"]
    list_select_related = ["loan"]
    raw_id_fields = ["loan"]  # a plain id box: a dropdown of every loan would be huge


@admin.register(Change)
class ChangeAdmin(admin.ModelAdmin):
    """The history can be read here, but not added to, edited or deleted."""

    list_display = ["made_at", "user", "loan", "field", "old_value", "new_value", "kind"]
    list_filter = ["kind", "made_at"]
    search_fields = ["loan__loan_ref", "user__username"]
    list_select_related = ["user", "loan"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

