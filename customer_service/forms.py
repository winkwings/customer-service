"""Forms. All validation happens here, on the server."""
from datetime import timedelta
from pathlib import Path

from django import forms
from django.utils import timezone

from .choices import WAITING_DAYS_MAX, WAITING_DAYS_MIN, Status

WAITING_DAYS_HELP = f"Required for Waiting: follow up after this many days without activity ({WAITING_DAYS_MIN}–{WAITING_DAYS_MAX})."
WAITING_DAYS_MISSING = "Choose how many days to wait before follow-up."


def _waiting_days_widget():
    # list= links to a datalist of common choices (7, 14, 30, 60, 90) rendered in the page.
    return forms.NumberInput(attrs={
        "class": "input w-full", "min": WAITING_DAYS_MIN, "max": WAITING_DAYS_MAX,
        "inputmode": "numeric", "list": "waiting-days-options", "placeholder": "e.g. 14",
    })
from .models import ServiceFile
from .validators import no_html, phone_number

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB per file
MAX_FILES_PER_UPLOAD = 10
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic", ".mp4", ".mov", ".pdf"}

TEXT_FIELDS = (
    "customer_name",
    "phone",
    "address",
    "invoice_number",
    "product",
    "product_description",
    "service_description",
    "cause_notes",
)


class ServiceFileForm(forms.ModelForm):
    """Create / edit form. Field order = step order on the page."""

    class Meta:
        model = ServiceFile
        fields = [
            # 01 Customer
            "customer_name",
            "phone",
            "email",
            "address",
            # 02 Purchase
            "invoice_number",
            "invoice_date",
            "product",
            "product_description",
            # 03 Issue
            "service_type",
            "service_description",
            "damage_type",
            "cause",
            "cause_notes",
            "warranty_type",
            # 04 Status
            "status",
            "waiting_follow_up_days",
        ]
        widgets = {
            "invoice_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "service_description": forms.Textarea(attrs={"rows": 4, "maxlength": 2000}),
            "cause_notes": forms.Textarea(attrs={"rows": 3, "maxlength": 1000}),
            "status": forms.RadioSelect,
            "waiting_follow_up_days": _waiting_days_widget(),
        }
        help_texts = {
            "phone": "Include the area code.",
            "invoice_number": "As printed on the invoice, e.g. LEOM1497 - A.",
            "product_description": "The part this is about, e.g. sofa leg.",
            "waiting_follow_up_days": WAITING_DAYS_HELP,
            "service_description": "What the customer reported, in their words if possible.",
            "cause_notes": "Anything that supports the cause, e.g. what the technician saw.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        f = self.fields
        f["customer_name"].widget.attrs.update(maxlength=120, autocomplete="off")
        f["phone"].widget.attrs.update(type="tel", inputmode="tel", autocomplete="off")
        f["email"].widget.attrs.update(autocomplete="off")
        f["product_description"].widget.attrs.update(placeholder="e.g. sofa leg")
        # Blank choices read "Not recorded" so staff can save before inspection.
        for name in ("damage_type", "cause", "warranty_type"):
            f[name].choices = [("", "Not recorded")] + list(f[name].choices)[1:]
        f["status"].choices = Status.choices
        for name in TEXT_FIELDS:
            f[name].validators.append(no_html)
        f["phone"].validators.append(phone_number)
        # Shared Levida control classes.
        for name, field in f.items():
            w = field.widget
            if isinstance(w, forms.RadioSelect):
                continue
            if isinstance(w, forms.Select):
                w.attrs["class"] = "select w-full"
                w.attrs["data-lv-combobox"] = ""
            elif isinstance(w, forms.Textarea):
                w.attrs["class"] = "textarea w-full"
            else:
                w.attrs["class"] = "input w-full"

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") == Status.WAITING:
            if not cleaned.get("waiting_follow_up_days") and "waiting_follow_up_days" not in self.errors:
                self.add_error("waiting_follow_up_days", WAITING_DAYS_MISSING)
        else:
            # The days only mean something while the file is Waiting.
            cleaned["waiting_follow_up_days"] = None
            self.errors.pop("waiting_follow_up_days", None)
        return cleaned

    def clean_customer_name(self):
        return self.cleaned_data["customer_name"].strip()

    def clean_invoice_number(self):
        return self.cleaned_data["invoice_number"].strip().upper()

    def clean_invoice_date(self):
        value = self.cleaned_data.get("invoice_date")
        if value and value > timezone.localdate():
            raise forms.ValidationError("The invoice date can't be in the future.")
        return value



class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=Status.choices, widget=forms.RadioSelect)
    waiting_days = forms.IntegerField(
        label="Follow up after (days)",
        required=False,
        min_value=WAITING_DAYS_MIN,
        max_value=WAITING_DAYS_MAX,
        widget=_waiting_days_widget(),
    )
    note = forms.CharField(
        required=False,
        max_length=1000,
        validators=[no_html],
        widget=forms.Textarea(attrs={"rows": 2, "maxlength": 1000, "class": "textarea w-full"}),
    )

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") == Status.WAITING:
            if not cleaned.get("waiting_days") and "waiting_days" not in self.errors:
                self.add_error("waiting_days", WAITING_DAYS_MISSING)
        else:
            cleaned["waiting_days"] = None
            self.errors.pop("waiting_days", None)
        return cleaned


class NoteForm(forms.Form):
    note = forms.CharField(
        max_length=1000,
        validators=[no_html],
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "maxlength": 1000,
                "class": "textarea w-full",
                "placeholder": "e.g. Called the customer, waiting for the factory reply.",
            }
        ),
    )


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"class": "file-input w-full"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data]
        return [single(data, initial)] if data else []


class AttachmentForm(forms.Form):
    files = MultipleFileField(label="Photos or videos")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["files"].widget.attrs["accept"] = ",".join(sorted(ALLOWED_EXTENSIONS))

    def clean_files(self):
        files = self.cleaned_data["files"]
        if not files:
            raise forms.ValidationError("Choose at least one file.")
        if len(files) > MAX_FILES_PER_UPLOAD:
            raise forms.ValidationError(f"Upload {MAX_FILES_PER_UPLOAD} files or fewer at a time.")
        for upload in files:
            ext = Path(upload.name).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise forms.ValidationError(
                    f"“{upload.name}” isn't allowed. Use photos (JPG, PNG, HEIC, WEBP), "
                    "videos (MP4, MOV) or PDF."
                )
            if upload.size > MAX_UPLOAD_BYTES:
                raise forms.ValidationError(f"“{upload.name}” is over 20 MB.")
        return files


class ScheduleForm(forms.Form):
    """Schedule an activity for a file. Types suggested for the file's stage come first."""

    activity_type = forms.ChoiceField(label="Activity")
    scheduled_for = forms.DateTimeField(
        label="Date and time",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "input w-full"}, format="%Y-%m-%dT%H:%M"),
        help_text="Toronto time.",
    )
    note = forms.CharField(
        required=False,
        max_length=500,
        validators=[no_html],
        widget=forms.TextInput(attrs={"class": "input w-full", "maxlength": 500, "placeholder": "e.g. Technician Mike, morning slot"}),
    )

    def __init__(self, *args, stage=None, **kwargs):
        super().__init__(*args, **kwargs)
        from .choices import SUGGESTED_ACTIVITIES, ActivityType, Status

        suggested = SUGGESTED_ACTIVITIES.get(stage, [])
        others = [t for t in ActivityType if t not in suggested]
        if suggested:
            stage_label = Status(stage).label
            self.fields["activity_type"].choices = [
                (f"Suggested for {stage_label}", [(t.value, t.label) for t in suggested]),
                ("Other activities", [(t.value, t.label) for t in others]),
            ]
        else:
            self.fields["activity_type"].choices = ActivityType.choices
        self.fields["activity_type"].widget.attrs["class"] = "select w-full"

    def clean_scheduled_for(self):
        value = self.cleaned_data["scheduled_for"]
        # A few minutes' grace so "now" still works; anything older is a typo.
        if value < timezone.now() - timedelta(minutes=10):
            raise forms.ValidationError("Pick a date and time that hasn't passed yet.")
        if value > timezone.now() + timedelta(days=366):
            raise forms.ValidationError("Pick a date within the next year.")
        return value
