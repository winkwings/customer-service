"""
Create FAKE test accounts and service files for local testing.
Every name, phone, email and address here is invented. Never load real data.

    python manage.py seed_customer_service          # add data (skips if files exist)
    python manage.py seed_customer_service --reset  # wipe module data first
"""
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from customer_service.choices import ActivityType, Cause, DamageType, ServiceType, Status, WarrantyType
from customer_service.models import ActivityLog, ScheduledActivity, ServiceFile

DEMO_PASSWORD = "levida-demo"

ACCOUNTS = [
    ("owner", "Olivia", "Owner", "Owner"),
    ("admin", "Adam", "Admin", "Admin"),
    ("sales", "Sam", "Sales", "Sales"),
    ("employee", "Eve", "Employee", "Employee"),
]

# (customer, service type, status, days since last activity, damage, cause, warranty, product, description)
FILES = [
    ("Test Customer Alpha", ServiceType.TBD, Status.NEW, 4, "", "", "", "Demo Sectional Sofa", "Customer called about the sofa; details to follow."),
    ("Test Customer Bravo", ServiceType.REPLACEMENT_PART, Status.WAITING, 1, DamageType.OTHER, Cause.INVESTIGATING, WarrantyType.MANUFACTURER_2Y, "Demo Sofa (3-seat)", "Wants smoked-metal legs instead of the black ones."),
    ("Test Customer Charlie", ServiceType.REPAIR, Status.PROCESSING, 3, DamageType.FINISH, Cause.MANUFACTURING, WarrantyType.MANUFACTURER_2Y, "Demo Dining Table", "Table top finish is peeling near the edge."),
    ("Test Customer Delta", ServiceType.INSPECTION, Status.PROCESSING, 0, "", Cause.INVESTIGATING, "", "Demo Coffee Table", ""),
    ("Test Customer Echo", ServiceType.REPAIR, Status.NEW, 0, DamageType.ALIGNMENT, "", WarrantyType.MANUFACTURER_2Y, "Demo Extension Table", "Gap between the two table leaves; alignment issue."),
    ("Test Customer Foxtrot", ServiceType.REPAIR, Status.NEW, 2, DamageType.MECHANISM, "", WarrantyType.PROTECTION_5Y, "Demo Power Recliner Sofa", "Middle power seat does not recline."),
    ("Test Customer Golf", ServiceType.REPAIR, Status.PROCESSING, 1, DamageType.SCRATCH, Cause.DELIVERY, WarrantyType.MANUFACTURER_2Y, "Demo Sleeper Sofa & Demo Dining Table", "Sofa bottom damaged and a mark on the table top."),
    ("Test Customer Hotel", ServiceType.CLEANING, Status.RESOLVED, 6, DamageType.STAIN, Cause.CUSTOMER_USE, WarrantyType.OUT_OF_WARRANTY, "Demo Fabric Armchair", "Coffee stain on the seat cushion."),
    ("Test Customer India", ServiceType.EXCHANGE, Status.RESOLVED, 12, DamageType.BROKEN, Cause.SHIPPING, WarrantyType.MANUFACTURER_2Y, "Demo Nightstand", "Drawer front cracked on arrival."),
    ("Test Customer Kilo", ServiceType.REPLACEMENT_PART, Status.WAITING, 35, DamageType.BROKEN, Cause.MANUFACTURING, WarrantyType.MANUFACTURER_2Y, "Demo Recliner", "Waiting for a replacement frame from the factory."),
    ("Test Customer Lima", ServiceType.REPAIR, Status.PROCESSING, 5, DamageType.TEAR, Cause.WEAR, WarrantyType.PROTECTION_5Y, "Demo Leather Sofa", "Small tear on the left armrest."),
    ("Test Customer Mike", ServiceType.EXCHANGE, Status.READY, 4, DamageType.CRACK, Cause.SHIPPING, WarrantyType.MANUFACTURER_2Y, "Demo Side Table", "Replacement table is in the warehouse."),
    ("Test Customer November", ServiceType.REPAIR, Status.WAITING, 10, DamageType.MECHANISM, Cause.INVESTIGATING, WarrantyType.PROTECTION_5Y, "Demo Power Sofa", "Waiting for the customer to send a video of the noise."),
    ("Test Customer Juliet", ServiceType.RETURN, Status.CLOSED, 20, "", "", "", "Demo Bench", "Customer changed their mind before pickup."),
]


# Part each fake file is about (shown as "Description" under Purchase).
PARTS = {
    "Test Customer Alpha": "",
    "Test Customer Bravo": "sofa legs",
    "Test Customer Charlie": "table top",
    "Test Customer Delta": "table base",
    "Test Customer Echo": "table leaves",
    "Test Customer Foxtrot": "middle power seat",
    "Test Customer Golf": "sofa bottom & table top",
    "Test Customer Hotel": "seat cushion",
    "Test Customer India": "drawer front",
    "Test Customer Juliet": "",
    "Test Customer Kilo": "recliner frame",
    "Test Customer Lima": "left armrest",
    "Test Customer Mike": "whole table",
    "Test Customer November": "power motor",
}

# Follow-up days chosen when these fake files went to Waiting (others cycle 7 / 14 / 30).
WAITING_DAYS = {
    "Test Customer Bravo": 7,       # 1 day ago -> not due yet
    "Test Customer Kilo": 30,       # 35 days ago -> due
    "Test Customer November": 7,    # 10 days ago -> due
}

# (customer, activity, days from now, hour, done?, note) - fake plan to show the schedule.
SCHEDULE = [
    ("Test Customer Alpha", ActivityType.CALL, 1, 10, False, "Ask for photos of the damage."),
    ("Test Customer Charlie", ActivityType.TECHNICIAN, 2, 13, False, "Bring touch-up kit."),
    ("Test Customer Kilo", ActivityType.FACTORY, -1, 11, False, "Ask for the shipping date."),
    ("Test Customer Mike", ActivityType.DELIVERY, 3, 9, False, "Morning delivery window."),
    ("Test Customer Echo", ActivityType.INSPECTION, 5, 15, False, ""),
    ("Test Customer Golf", ActivityType.TECHNICIAN, -2, 14, True, ""),
]


class Command(BaseCommand):
    help = "Load FAKE accounts and service files for local testing."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete all service files first.")
        parser.add_argument("--extra", type=int, default=30, help="Extra generated files (to test paging).")

    @transaction.atomic
    def handle(self, *args, reset=False, extra=30, **options):
        User = get_user_model()
        users = {}
        for username, first, last, role in ACCOUNTS:
            group, _ = Group.objects.get_or_create(name=role)
            user, created = User.objects.get_or_create(
                username=username, defaults={"first_name": first, "last_name": last}
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save()
            user.groups.add(group)
            users[username] = user

        if reset:
            ServiceFile.objects.all().delete()
        elif ServiceFile.objects.exists():
            self.stdout.write("Service files already exist; use --reset to start over.")
            return

        now = timezone.now()
        staff = [users["owner"], users["admin"], users["sales"]]
        rows = list(FILES)
        for i in range(extra):
            rows.append((
                f"Sample Customer {i + 1:02d}",
                [ServiceType.REPAIR, ServiceType.CLEANING, ServiceType.EXCHANGE, ServiceType.INSPECTION][i % 4],
                [Status.NEW, Status.PROCESSING, Status.WAITING, Status.READY, Status.RESOLVED][i % 5],
                i % 6,
                [DamageType.SCRATCH, DamageType.DENT_CHIP, "", DamageType.TEAR][i % 4],
                [Cause.INVESTIGATING, "", Cause.WEAR, Cause.MANUFACTURING][i % 4],
                WarrantyType.MANUFACTURER_2Y if i % 3 else "",
                "Demo Furniture Item",
                "Generated sample file for testing lists and paging.",
            ))

        for i, (name, stype, status, days, damage, cause, warranty, product, desc) in enumerate(rows):
            who = staff[i % len(staff)]
            when = now - timedelta(days=days, hours=i % 5)
            f = ServiceFile.objects.create(
                customer_name=name,
                phone=f"+1 555 010 {1000 + i}",
                email=f"customer{i + 1}@example.com",
                address=f"{10 + i} Example Street, Markham, ON",
                invoice_number=f"TEST{1000 + i}",
                invoice_date=(now - timedelta(days=60 + i)).date(),
                product=product,
                product_description=PARTS.get(name, ["sofa leg", "seat cushion", "table top", "armrest"][i % 4]),
                waiting_follow_up_days=(
                    WAITING_DAYS.get(name, [7, 14, 30][i % 3]) if status == Status.WAITING else None
                ),
                service_type=stype,
                service_description=desc,
                damage_type=damage,
                cause=cause,
                warranty_type=warranty,
                status=status,
                created_by=who,
                last_activity_at=when,
            )
            # Backdate the history so the activity log looks realistic.
            ActivityLog.objects.create(
                service_file=f, actor=who, actor_name=who.get_full_name(),
                action=ActivityLog.Action.CREATED, created_at=when - timedelta(days=1),
            )
            if status != Status.NEW:
                ActivityLog.objects.create(
                    service_file=f, actor=who, actor_name=who.get_full_name(),
                    action=ActivityLog.Action.STATUS, field_label="Status",
                    old_value="New", new_value=f.get_status_display(), created_at=when,
                )
        ServiceFile.objects.update(created_at=now - timedelta(days=40))

        # Fake schedule. Planning does not change last_activity_at (same as the app).
        today = timezone.localtime(now).replace(minute=0, second=0, microsecond=0)
        for name, kind, days, hour, done, note in SCHEDULE:
            f = ServiceFile.objects.get(customer_name=name)
            when = today.replace(hour=hour) + timedelta(days=days)
            ScheduledActivity.objects.create(
                service_file=f, activity_type=kind, scheduled_for=when, stage=f.status, note=note,
                created_by=staff[0], done_at=when if done else None, done_by=staff[0] if done else None,
            )

        self.stdout.write(self.style.SUCCESS(
            f"Loaded {len(rows)} fake service files. Sign in as owner / admin / sales "
            f"(password: {DEMO_PASSWORD}). 'employee' has no access, for testing."
        ))
