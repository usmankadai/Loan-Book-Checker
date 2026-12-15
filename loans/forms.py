from django import forms

MAX_BYTES = 5 * 1024 * 1024


class UploadForm(forms.Form):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("label_suffix", "")  # the design has no colon after labels
        super().__init__(*args, **kwargs)

    file = forms.FileField(
        label="Loan file (CSV, up to 5MB)",
        widget=forms.ClearableFileInput(attrs={"accept": ".csv"}),
    )

    def clean_file(self):
        file = self.cleaned_data["file"]
        if file.size > MAX_BYTES:
            raise forms.ValidationError("The file is larger than 5MB.")
        return file
