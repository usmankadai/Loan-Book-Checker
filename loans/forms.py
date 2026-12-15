from django import forms

from .checks.rows import LABELS
from .checks.rules import MONEY_COLUMNS, NUMBER_COLUMNS, parse_date, parse_number
from .models import Loan

MAX_BYTES = 5 * 1024 * 1024


class UploadForm(forms.Form):
    file = forms.FileField(
        label="Loan file (CSV, up to 5MB)",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv"}),
    )

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")  # the design has no colon after labels
        super().__init__(*args, **kwargs)

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > MAX_BYTES:
            raise forms.ValidationError("The file is larger than 5MB.")
        return file


class CorrectionForm(forms.Form):
    """One new value for the column an issue is about."""

    value = forms.CharField(error_messages={"required": "Enter the correct value."})

    def __init__(self, *args, column: str, **kwargs):
        kwargs.setdefault("label_suffix", "")
        super().__init__(*args, **kwargs)
        self.column = column
        field = self.fields["value"]
        label = f"Correct {LABELS[column].lower()}"
        hint = "The whole file is checked again when you save."
        if column in MONEY_COLUMNS:
            label += " (£)"
            field.widget.attrs["inputmode"] = "decimal"
        elif column in NUMBER_COLUMNS:
            label += " (%)"
            field.widget.attrs["inputmode"] = "decimal"
        elif column in ("start_date", "end_date"):
            hint = "Write it as YYYY-MM-DD, for example 2025-02-28. " + hint
        else:
            field.max_length = Loan._meta.get_field(column).max_length
            field.widget.attrs["maxlength"] = field.max_length
        field.label = label
        field.help_text = hint

    def clean_value(self):
        text = self.cleaned_data["value"]
        if self.column in NUMBER_COLUMNS and parse_number(text, self.column) is None:
            places = NUMBER_COLUMNS[self.column][1]
            raise forms.ValidationError(
                f"Enter a number with at most {places} decimal places, such as 247000 or 7.50, "
                "with no £ sign or commas."
            )
        if self.column in ("start_date", "end_date") and parse_date(text) is None:
            raise forms.ValidationError("Enter a real date as YYYY-MM-DD, for example 2025-02-28.")
        return text
