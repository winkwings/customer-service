"""Data models for customer service files."""
from datetime import timedelta
from pathlib import Path
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.db.models import Min, Q
from django.utils import timezone

from .choices import (
    CLOSED_STATUSES,
    FIRST_FILE_NUMBER,
    FOLLOW_UP_DAYS,
    STATUS_BADGE,
    WAITING_DAYS_FALLBACK,
    WAITING_DAYS_MAX,
    WAITING_DAYS_MIN,
    ActivityType,
    Cause,
    DamageType,
    ServiceType,
    Status,
    WarrantyType,
)


class ServiceFileQuerySet(models.QuerySet):
    def visible(self):
        """Files that are not deleted. Every view starts from here."""
        return self.filter(is_deleted=False)

    def open(self):
        return self.exclude(status__in=CLOSED_STATUSES)

    def needs_follow_up(self, now=None):
        """Files whose status has a follow-up limit and no activity within it."""
        now = now or timezone.now()
        match = Q(pk__in=[])  # matches nothing; each status rule is OR-ed in
        for status, days in FOLLOW_UP_DAYS.items():
            match |= Q(status=status, last_activity_at__lte=now - timedelta(days=days))
        # Waiting: each file has its own number of days. One rule per distinct value in use
        # (works the same on SQLite and MySQL, no date arithmetic in SQL).
        chosen = (
            self.model._default_manager.filter(status=Status.WAITING)
            .order_by()
            .values_list("waiting_follow_up_days", flat=True)
            .distinct()
        )
        for days in chosen:
            limit = days or WAITING_DAYS_FALLBACK
            match |= Q(
                status=Status.WAITING,
                waiting_follow_up_days=days,
                last_activity_at__lte=now - timedelta(days=limit),
            )
        return self.filter(match)

    def with_schedule(self):
        """Adds `next_scheduled`: the earliest scheduled activity not yet done."""
        return self.annotate(
            next_scheduled=Min("schedule__scheduled_for", filter=Q(schedule__done_at__isnull=True))
        )


class ServiceFile(models.Model):
    # Human-facing number, assigned on first save (1000001, 1000002, ...).
    file_number = models.PositiveIntegerField(unique=True, editable=False)

    # Customer
    customer_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=30)
    email = models.EmailField(max_length=254, blank=True)
    address = models.CharField(max_length=255, blank=True)

    # Purchase
    invoice_number = models.CharField("Levida invoice number", max_length=40, blank=True)
    invoice_date = models.DateField(null=True, blank=True)
    product = models.CharField("Product / furniture", max_length=255, blank=True)
    # Which part of the product the service is about, e.g. "sofa leg".
    product_description = models.CharField("Description", max_length=255, blank=True)

    # Issue
    service_type = models.CharField(
        max_length=30, choices=ServiceType.choices, default=ServiceType.TBD
    )
    service_description = models.TextField(blank=True)
    damage_type = models.CharField(max_length=30, choices=DamageType.choices, blank=True)
    cause = models.CharField(max_length=30, choices=Cause.choices, blank=True)
    cause_notes = models.TextField(blank=True)
    warranty_type = models.CharField(max_length=30, choices=WarrantyType.choices, blank=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    # Chosen when the file goes to Waiting: follow up after this many days without activity.
    waiting_follow_up_days = models.PositiveSmallIntegerField(
        "Waiting: follow up after (days)",
        null=True,
        blank=True,
        validators=[MinValueValidator(WAITING_DAYS_MIN), MaxValueValidator(WAITING_DAYS_MAX)],
    )

    # Any change, note or attachment refreshes this. Drives "Needs follow-up".
    last_activity_at = models.DateTimeField(default=timezone.now, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    # Optimistic lock: bumped on every edit; a stale edit is rejected.
    version = models.PositiveIntegerField(default=1)
    # One-time create token nonce: a repeated create submit finds this file instead of duplicating.
    create_nonce = models.CharField(max_length=64, unique=True, null=True, blank=True, editable=False)

    # Soft delete keeps the activity history.
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    objects = ServiceFileQuerySet.as_manager()

    class Meta:
        ordering = ["-file_number"]
        indexes = [
            models.Index(fields=["status", "last_activity_at"]),
            models.Index(fields=["customer_name"]),
            models.Index(fields=["invoice_number"]),
        ]

    def __str__(self):
        return f"{self.file_number} · {self.customer_name}"

    @property
    def is_open(self):
        return self.status not in CLOSED_STATUSES

    @property
    def follow_up_days(self):
        if self.status == Status.WAITING:
            return self.waiting_follow_up_days or WAITING_DAYS_FALLBACK
        return FOLLOW_UP_DAYS.get(self.status)

    @property
    def follow_up_due(self):
        """When this file will need follow-up, or None if its status has no limit."""
        days = self.follow_up_days
        return self.last_activity_at + timedelta(days=days) if days else None

    @property
    def status_label(self):
        """Status with the Waiting days, e.g. "Waiting (14 days)"."""
        if self.status == Status.WAITING:
            return f"{self.get_status_display()} ({self.follow_up_days} days)"
        return self.get_status_display()

    @property
    def needs_follow_up(self):
        days = self.follow_up_days
        return days is not None and self.last_activity_at <= timezone.now() - timedelta(days=days)

    @property
    def schedule_state(self):
        """'scheduled', 'overdue' (a planned time has passed) or None. Needs with_schedule()."""
        when = getattr(self, "next_scheduled", None)
        if when is None:
            return None
        return "scheduled" if when >= timezone.now() else "overdue"

    @property
    def status_badge(self):
        return STATUS_BADGE.get(self.status, "badge-neutral")

    def save(self, *args, **kwargs):
        if self.file_number:
            return super().save(*args, **kwargs)
        # Assign the next number. If two people save at once, the unique
        # constraint fails for one of them and we simply try the next number.
        for _attempt in range(5):
            last = ServiceFile.objects.aggregate(m=models.Max("file_number"))["m"]
            self.file_number = (last or FIRST_FILE_NUMBER - 1) + 1
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if self.create_nonce and ServiceFile.objects.filter(
                    create_nonce=self.create_nonce
                ).exists():
                    raise  # Duplicate create, not a number clash; the caller handles it.
                self.file_number = None
                self.pk = None
        raise IntegrityError("Could not assign a service file number.")


def attachment_path(instance, filename):
    # Random name on disk; the original name is kept in the database.
    ext = Path(filename).suffix.lower()
    return f"customer_service/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{ext}"


class Attachment(models.Model):
    service_file = models.ForeignKey(
        ServiceFile, on_delete=models.CASCADE, related_name="attachments"
    )
    # TODO-PORTAL: real storage location is decided by the company backend.
    file = models.FileField(upload_to=attachment_path)
    original_name = models.CharField(max_length=255)
    size_bytes = models.PositiveBigIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at", "pk"]

    def __str__(self):
        return self.original_name

    @property
    def is_image(self):
        return Path(self.original_name).suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif"}


class ActivityLog(models.Model):
    """Audit trail: who did what, when, and old -> new values."""

    class Action(models.TextChoices):
        CREATED = "created", "Created the file"
        UPDATED = "updated", "Changed"
        STATUS = "status", "Changed status"
        NOTE = "note", "Added a note"
        ATTACHMENT_ADDED = "attachment_added", "Added evidence"
        ATTACHMENT_REMOVED = "attachment_removed", "Removed evidence"
        SCHEDULED = "scheduled", "Scheduled an activity"
        SCHEDULE_DONE = "schedule_done", "Completed a scheduled activity"
        SCHEDULE_CANCELLED = "schedule_cancelled", "Cancelled a scheduled activity"
        DELETED = "deleted", "Deleted the file"

    service_file = models.ForeignKey(
        ServiceFile, on_delete=models.CASCADE, related_name="activity"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    # Snapshot of the name, so history still reads correctly if the account changes.
    actor_name = models.CharField(max_length=150)
    action = models.CharField(max_length=30, choices=Action.choices)
    field_label = models.CharField(max_length=80, blank=True)
    old_value = models.TextField(blank=True)
    new_value = models.TextField(blank=True)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at", "-pk"]

    def __str__(self):
        return f"{self.actor_name} {self.get_action_display()} ({self.created_at:%Y-%m-%d})"


class ScheduledActivity(models.Model):
    """Something planned for a service file at a date and time (call, visit, delivery...)."""

    service_file = models.ForeignKey(
        ServiceFile, on_delete=models.CASCADE, related_name="schedule"
    )
    activity_type = models.CharField("Activity", max_length=20, choices=ActivityType.choices)
    scheduled_for = models.DateTimeField("Date and time", db_index=True)
    # The file's status when this was scheduled, so each stage keeps its own plan.
    stage = models.CharField(max_length=20, choices=Status.choices)
    note = models.CharField(max_length=500, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    done_at = models.DateTimeField(null=True, blank=True, db_index=True)
    done_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering = ["scheduled_for", "pk"]

    def __str__(self):
        return f"{self.get_activity_type_display()} · {self.scheduled_for:%Y-%m-%d %H:%M}"

    @property
    def is_done(self):
        return self.done_at is not None

    @property
    def is_overdue(self):
        return not self.is_done and self.scheduled_for < timezone.now()

    @property
    def stage_badge(self):
        return STATUS_BADGE.get(self.stage, "badge-neutral")
