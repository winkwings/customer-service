"""
Fixed choice lists for service files.

Status, service type and warranty type come from the company. Damage type and
cause are PROPOSED values - see OPEN_QUESTIONS.md. Stored keys never change once
used, so labels can be renamed later without a data migration.
"""
from django.db import models


class Status(models.TextChoices):
    # Order = the order shown in forms (company list, 2026-11-18).
    NEW = "new", "New"
    # Shown as "Under Review" (renamed 2026-11-18); the stored key stays "processing".
    PROCESSING = "processing", "Under Review"
    WAITING = "waiting", "Waiting"
    READY = "ready", "Ready"
    RESOLVED = "resolved", "Resolved"
    CLOSED = "closed", "Closed"


# A file is "open" until it is resolved or closed.
CLOSED_STATUSES = (Status.RESOLVED, Status.CLOSED)
OPEN_STATUSES = (Status.NEW, Status.PROCESSING, Status.WAITING, Status.READY)

# daisyUI badge colour per status (soft badges, theme-aware).
STATUS_BADGE = {
    Status.NEW: "badge-info",
    Status.PROCESSING: "badge-primary",
    Status.WAITING: "badge-warning",
    Status.READY: "badge-accent",
    Status.RESOLVED: "badge-success",
    Status.CLOSED: "badge-neutral",
}


class ServiceType(models.TextChoices):
    TBD = "tbd", "To be determined"
    CLEANING = "cleaning", "Cleaning"
    REPAIR = "repair", "Repair"
    REPLACEMENT_PART = "replacement_part", "Replacement part"
    EXCHANGE = "exchange", "Exchange"
    RETURN = "return", "Return / refund"
    INSPECTION = "inspection", "Inspection"
    OTHER = "other", "Other"


class DamageType(models.TextChoices):
    SCRATCH = "scratch", "Scratch or scuff"
    DENT_CHIP = "dent_chip", "Dent or chip"
    CRACK = "crack", "Crack or split"
    FINISH = "finish", "Peeling or finish damage"
    STAIN = "stain", "Stain or discolouration"
    TEAR = "tear", "Tear or puncture (fabric / leather)"
    BROKEN = "broken", "Broken part or frame"
    ALIGNMENT = "alignment", "Loose, wobbly or misaligned"
    MECHANISM = "mechanism", "Power or mechanism fault"
    MISSING = "missing", "Missing part"
    OTHER = "other", "Other"


class Cause(models.TextChoices):
    INVESTIGATING = "investigating", "Under investigation"
    MANUFACTURING = "manufacturing", "Manufacturing defect"
    SHIPPING = "shipping", "Shipping or transit damage"
    DELIVERY = "delivery", "Delivery or installation damage"
    CUSTOMER_USE = "customer_use", "Customer use or accident"
    WEAR = "wear", "Normal wear and tear"
    ENVIRONMENT = "environment", "Environment (sun, heat, humidity)"
    OTHER = "other", "Other"


class WarrantyType(models.TextChoices):
    # Company list, 2026-11-18.
    MANUFACTURER_2Y = "manufacturer_2y", "Manufacturer 2-Year Warranty"
    PROTECTION_5Y = "protection_5y", "5-Year Protection Plan"
    GOODWILL = "goodwill", "Goodwill (no charge)"
    OUT_OF_WARRANTY = "out_of_warranty", "Out of warranty"


# Days without activity before a file needs follow-up, per status (company rule, 2026-11-18).
# Statuses not listed here (Ready, Resolved, Closed) never appear in Needs follow-up.
# Waiting has no fixed limit: staff choose the days each time a file goes to Waiting.
FOLLOW_UP_DAYS = {
    Status.NEW: 2,
    Status.PROCESSING: 3,
}

# Allowed range for the Waiting follow-up days, and the fallback for older files without one.
WAITING_DAYS_MIN = 1
WAITING_DAYS_MAX = 365
WAITING_DAYS_FALLBACK = 30

# One-line summary for page hints, e.g. "New 2 days · Under Review 3 days · Waiting: days chosen per file".
FOLLOW_UP_RULE = " · ".join(
    [f"{s.label} {d} days" for s, d in FOLLOW_UP_DAYS.items()] + ["Waiting: days chosen per file"]
)


class ActivityType(models.TextChoices):
    """Kinds of scheduled activity. PROPOSED list - see OPEN_QUESTIONS.md."""
    CALL = "call", "Call the customer"
    INSPECTION = "inspection", "Inspection visit"
    TECHNICIAN = "technician", "Technician repair visit"
    FACTORY = "factory", "Factory / supplier follow-up"
    PARTS = "parts", "Check parts arrival"
    DELIVERY = "delivery", "Delivery to customer"
    PICKUP = "pickup", "Pickup from customer"
    OTHER = "other", "Other"


# Activities suggested first for each stage. All types can still be picked.
SUGGESTED_ACTIVITIES = {
    Status.NEW: [ActivityType.CALL, ActivityType.INSPECTION],
    Status.PROCESSING: [ActivityType.TECHNICIAN, ActivityType.PARTS, ActivityType.CALL],
    Status.WAITING: [ActivityType.FACTORY, ActivityType.PARTS, ActivityType.CALL],
    Status.READY: [ActivityType.DELIVERY, ActivityType.PICKUP, ActivityType.CALL],
    Status.RESOLVED: [ActivityType.CALL],
    Status.CLOSED: [ActivityType.CALL],
}

# First service file number (matches the old Softr numbering style).
FIRST_FILE_NUMBER = 1000001
