"""Tests for the customer service module. Fake data only."""
from datetime import date, timedelta
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from customer_service.choices import FIRST_FILE_NUMBER, ServiceType, Status
from customer_service.models import ActivityLog, Attachment, ScheduledActivity, ServiceFile
from customer_service.portal_placeholders import portal_session_state

TMP_MEDIA = tempfile.mkdtemp()

VALID = {
    "customer_name": "Test Person",
    "phone": "+1 555 010 0000",
    "email": "test@example.com",
    "address": "1 Example Street, Markham",
    "invoice_number": "test100 - a",
    "invoice_date": "2026-08-24",
    "product": "Demo Sofa",
    "product_description": "sofa leg",
    "service_type": ServiceType.REPAIR,
    "service_description": "Sofa bottom damaged.",
    "damage_type": "",
    "cause": "",
    "cause_notes": "",
    "warranty_type": "manufacturer_2y",
    "status": Status.NEW,
}
# Values a stored file can be created with directly (no date/amount strings).
STORED = {k: v for k, v in VALID.items() if k != "invoice_date"}


def tearDownModule():
    shutil.rmtree(TMP_MEDIA, ignore_errors=True)


def make_user(username, role=None, **extra):
    user = get_user_model().objects.create_user(username, password="pw-test-123", **extra)
    if role:
        user.groups.add(Group.objects.get_or_create(name=role)[0])
    return user


def make_file(**kw):
    data = {"customer_name": "Seed Person", "phone": "555 010 1111"}
    data.update(kw)
    return ServiceFile.objects.create(**data)


@override_settings(MEDIA_ROOT=TMP_MEDIA)
class BaseCase(TestCase):
    def setUp(self):
        self.sales = make_user("sales", "Sales", first_name="Sam", last_name="Sales")
        self.client.force_login(self.sales)

    def session_state(self, client=None):
        client = client or self.client
        # Build a fake request carrying this client's session to compute the token.
        request = type("R", (), {})()
        request.user = self.sales
        request.session = client.session
        return portal_session_state(request)

    def post(self, url, data=None, **kw):
        data = dict(data or {})
        data.setdefault("portal_session_state", self.session_state())
        return self.client.post(url, data, **kw)


class AccessTests(BaseCase):
    def test_anonymous_redirected_to_login_on_every_page(self):
        f = make_file()
        anon = Client()
        for url in [
            reverse("customer_service:home"),
            reverse("customer_service:file_list"),
            reverse("customer_service:file_create"),
            reverse("customer_service:file_detail", args=[f.file_number]),
            reverse("customer_service:file_edit", args=[f.file_number]),
            reverse("customer_service:file_delete", args=[f.file_number]),
        ]:
            response = anon.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn(reverse("login"), response["Location"])

    def test_anonymous_post_changes_nothing(self):
        f = make_file()
        Client().post(reverse("customer_service:file_status", args=[f.file_number]), {"status": "resolved", "version": 1})
        f.refresh_from_db()
        self.assertEqual(f.status, Status.NEW)

    def test_owner_admin_sales_allowed(self):
        for role in ("Owner", "Admin", "Sales"):
            c = Client()
            c.force_login(make_user(f"u-{role}", role))
            self.assertEqual(c.get(reverse("customer_service:home")).status_code, 200, role)

    def test_employee_and_no_role_denied(self):
        for user in (make_user("emp", "Employee"), make_user("norole")):
            c = Client()
            c.force_login(user)
            self.assertEqual(c.get(reverse("customer_service:home")).status_code, 403)
            self.assertEqual(c.get(reverse("customer_service:file_create")).status_code, 403)

    def test_employee_cannot_post_directly(self):
        f = make_file()
        c = Client()
        c.force_login(make_user("emp", "Employee"))
        r = c.post(reverse("customer_service:file_delete", args=[f.file_number]), {"version": 1})
        self.assertEqual(r.status_code, 403)
        f.refresh_from_db()
        self.assertFalse(f.is_deleted)

    def test_inactive_user_denied(self):
        user = make_user("gone", "Admin")
        c = Client()
        c.force_login(user)
        user.is_active = False
        user.save()
        self.assertNotEqual(c.get(reverse("customer_service:home")).status_code, 200)

    def test_deleted_or_missing_file_is_404(self):
        f = make_file(is_deleted=True)
        self.assertEqual(self.client.get(reverse("customer_service:file_detail", args=[f.file_number])).status_code, 404)
        self.assertEqual(self.client.get(reverse("customer_service:file_detail", args=[9999999])).status_code, 404)

    def test_attachment_of_other_file_is_404(self):
        a = make_file()
        b = make_file()
        att = Attachment.objects.create(
            service_file=b, file=SimpleUploadedFile("x.jpg", b"x"), original_name="x.jpg", size_bytes=1
        )
        url = reverse("customer_service:attachment_download", args=[a.file_number, att.pk])
        self.assertEqual(self.client.get(url).status_code, 404)


class CsrfAndSessionTests(BaseCase):
    def test_post_requires_csrf(self):
        f = make_file()
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.sales)
        r = c.post(reverse("customer_service:file_status", args=[f.file_number]), {"status": "resolved", "version": 1})
        self.assertEqual(r.status_code, 403)

    def test_get_not_allowed_for_changes(self):
        f = make_file()
        self.assertEqual(self.client.get(reverse("customer_service:file_status", args=[f.file_number])).status_code, 405)

    def test_stale_session_gets_409(self):
        f = make_file()
        r = self.client.post(
            reverse("customer_service:file_status", args=[f.file_number]),
            {"status": "resolved", "version": 1, "portal_session_state": "wrong"},
        )
        self.assertEqual(r.status_code, 409)
        f.refresh_from_db()
        self.assertEqual(f.status, Status.NEW)

    def test_header_session_accepted(self):
        f = make_file()
        r = self.client.post(
            reverse("customer_service:file_note", args=[f.file_number]),
            {"note": "Called."},
            HTTP_X_LEVIDA_SESSION=self.session_state(),
        )
        self.assertEqual(r.status_code, 302)


class CreateTests(BaseCase):
    def create_token(self):
        return self.client.get(reverse("customer_service:file_create")).context["create_token"]

    def test_create_assigns_number_and_logs(self):
        r = self.post(reverse("customer_service:file_create"), {**VALID, "create_token": self.create_token()})
        f = ServiceFile.objects.get()
        self.assertRedirects(r, reverse("customer_service:file_detail", args=[f.file_number]))
        self.assertEqual(f.file_number, FIRST_FILE_NUMBER)
        self.assertEqual(f.invoice_number, "TEST100 - A")
        self.assertEqual(f.created_by, self.sales)
        self.assertEqual(f.activity.get().action, ActivityLog.Action.CREATED)

    def test_numbers_increment(self):
        make_file()
        make_file()
        self.assertEqual(
            list(ServiceFile.objects.order_by("file_number").values_list("file_number", flat=True)),
            [FIRST_FILE_NUMBER, FIRST_FILE_NUMBER + 1],
        )

    def test_double_submit_does_not_duplicate(self):
        data = {**VALID, "create_token": self.create_token()}
        self.post(reverse("customer_service:file_create"), data)
        r = self.post(reverse("customer_service:file_create"), data)
        self.assertEqual(ServiceFile.objects.count(), 1)
        self.assertEqual(r.status_code, 302)

    def test_token_from_other_user_rejected(self):
        token = self.create_token()
        other = make_user("other", "Admin")
        self.client.force_login(other)
        self.sales = other
        r = self.post(reverse("customer_service:file_create"), {**VALID, "create_token": token})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(ServiceFile.objects.count(), 0)

    def test_missing_token_rejected(self):
        r = self.post(reverse("customer_service:file_create"), VALID)
        self.assertEqual(r.status_code, 409)
        self.assertEqual(ServiceFile.objects.count(), 0)

    def test_required_fields(self):
        r = self.post(reverse("customer_service:file_create"),
                      {**VALID, "customer_name": "", "phone": "", "create_token": self.create_token()})
        self.assertEqual(r.status_code, 400)
        self.assertIn("customer_name", r.context["form"].errors)
        self.assertIn("phone", r.context["form"].errors)
        self.assertContains(r, "data-lv-error-summary", status_code=400)

    def test_html_rejected(self):
        for field in ("customer_name", "service_description", "product", "product_description", "cause_notes"):
            r = self.post(reverse("customer_service:file_create"),
                          {**VALID, field: "<script>alert(1)</script>", "create_token": self.create_token()})
            self.assertEqual(r.status_code, 400, field)
            self.assertIn(field, r.context["form"].errors)
        self.assertEqual(ServiceFile.objects.count(), 0)

    def test_invalid_values_rejected(self):
        cases = [
            {"phone": "call me"},
            {"email": "not-an-email"},
            {"warranty_type": "store_2y"},
            {"status": "cancelled"},
            {"invoice_date": (timezone.localdate() + timedelta(days=3)).isoformat()},
            {"service_type": "teleport"},
            {"status": "archived"},
            {"damage_type": "lava"},
        ]
        for bad in cases:
            r = self.post(reverse("customer_service:file_create"), {**VALID, **bad, "create_token": self.create_token()})
            self.assertEqual(r.status_code, 400, bad)
        self.assertEqual(ServiceFile.objects.count(), 0)

    def test_purchase_fields_saved_and_no_amount(self):
        self.post(reverse("customer_service:file_create"),
                  {**VALID, "purchase_amount": "1234.50", "create_token": self.create_token()})
        f = ServiceFile.objects.get()
        self.assertEqual(f.product_description, "sofa leg")
        self.assertFalse(hasattr(f, "purchase_amount"))
        html = self.client.get(reverse("customer_service:file_detail", args=[f.file_number])).content.decode()
        self.assertIn("sofa leg", html)
        self.assertNotIn("Purchase amount", html)

    def test_company_lists_offered_in_order(self):
        form = self.client.get(reverse("customer_service:file_create")).context["form"]
        self.assertEqual(
            [label for _, label in form.fields["status"].choices],
            ["New", "Under Review", "Waiting", "Ready", "Resolved", "Closed"],
        )
        self.assertEqual(
            [label for key, label in form.fields["warranty_type"].choices if key],
            ["Manufacturer 2-Year Warranty", "5-Year Protection Plan", "Goodwill (no charge)", "Out of warranty"],
        )


class EditTests(BaseCase):
    def test_edit_saves_bumps_version_and_logs_changes(self):
        f = make_file(**STORED)
        data = {**VALID, "invoice_number": "TEST100 - A", "service_type": ServiceType.CLEANING,
                "status": Status.PROCESSING, "version": f.version}
        r = self.post(reverse("customer_service:file_edit", args=[f.file_number]), data)
        self.assertEqual(r.status_code, 302)
        f.refresh_from_db()
        self.assertEqual(f.version, 2)
        self.assertEqual(f.status, Status.PROCESSING)
        logs = {(e.field_label, e.old_value, e.new_value) for e in f.activity.all()}
        self.assertIn(("Service type", "Repair", "Cleaning"), logs)
        self.assertIn(("Status", "New", "Under Review"), logs)
        self.assertTrue(all(e.actor_name == "Sam Sales" for e in f.activity.all()))

    def test_stale_version_rejected(self):
        f = make_file(**STORED)
        ServiceFile.objects.filter(pk=f.pk).update(version=2)  # someone else saved
        r = self.post(reverse("customer_service:file_edit", args=[f.file_number]),
                      {**VALID, "customer_name": "Changed", "version": 1})
        self.assertEqual(r.status_code, 409)
        self.assertContains(r, "Someone else changed this file", status_code=409)
        f.refresh_from_db()
        self.assertEqual(f.customer_name, "Test Person")

    def test_no_change_no_log(self):
        f = make_file(**{**STORED, "invoice_number": "TEST100 - A"})
        ServiceFile.objects.filter(pk=f.pk).update(invoice_date=date(2026, 8, 24))
        self.post(reverse("customer_service:file_edit", args=[f.file_number]), {**VALID, "version": 1})
        f.refresh_from_db()
        self.assertEqual(f.version, 1)
        self.assertEqual(f.activity.count(), 0)


class StatusNoteTests(BaseCase):
    def test_status_change(self):
        f = make_file(last_activity_at=timezone.now() - timedelta(days=5))
        self.post(reverse("customer_service:file_status", args=[f.file_number]),
                  {"status": "resolved", "version": 1, "note": "Fixed on site."})
        f.refresh_from_db()
        self.assertEqual(f.status, Status.RESOLVED)
        self.assertEqual(f.version, 2)
        self.assertGreater(f.last_activity_at, timezone.now() - timedelta(minutes=1))
        e = f.activity.get()
        self.assertEqual((e.old_value, e.new_value, e.note), ("New", "Resolved", "Fixed on site."))

    def test_status_stale_version(self):
        f = make_file(version=3)
        self.post(reverse("customer_service:file_status", args=[f.file_number]), {"status": "resolved", "version": 2})
        f.refresh_from_db()
        self.assertEqual(f.status, Status.NEW)

    def test_closed_ends_file_and_ready_stays_open(self):
        f = make_file()
        self.post(reverse("customer_service:file_status", args=[f.file_number]), {"status": "ready", "version": 1})
        f.refresh_from_db()
        self.assertEqual(f.status, Status.READY)
        self.assertTrue(f.is_open)
        self.post(reverse("customer_service:file_status", args=[f.file_number]), {"status": "closed", "version": 2})
        f.refresh_from_db()
        self.assertEqual(f.status, Status.CLOSED)
        self.assertFalse(f.is_open)

    def test_note_resets_follow_up(self):
        f = make_file(last_activity_at=timezone.now() - timedelta(days=3))
        self.assertTrue(f.needs_follow_up)
        self.post(reverse("customer_service:file_note", args=[f.file_number]), {"note": "Left a voicemail."})
        f.refresh_from_db()
        self.assertFalse(f.needs_follow_up)
        self.assertEqual(f.activity.get().note, "Left a voicemail.")

    def test_note_rejects_html_and_empty(self):
        f = make_file()
        self.post(reverse("customer_service:file_note", args=[f.file_number]), {"note": "<b>hi</b>"})
        self.post(reverse("customer_service:file_note", args=[f.file_number]), {"note": ""})
        self.assertEqual(f.activity.count(), 0)


class FollowUpTests(BaseCase):
    def test_rule_per_status(self):
        now = timezone.now()
        ago = lambda **kw: now - timedelta(**kw)  # noqa: E731
        inside = [
            make_file(status=Status.NEW, last_activity_at=ago(days=2, minutes=1)),
            make_file(status=Status.PROCESSING, last_activity_at=ago(days=3, minutes=1)),
            make_file(status=Status.WAITING, waiting_follow_up_days=7, last_activity_at=ago(days=7, minutes=1)),
            make_file(status=Status.WAITING, waiting_follow_up_days=45, last_activity_at=ago(days=45, minutes=1)),
        ]
        outside = [
            make_file(status=Status.NEW, last_activity_at=ago(days=1, hours=23)),
            make_file(status=Status.PROCESSING, last_activity_at=ago(days=2, hours=23)),
            make_file(status=Status.WAITING, waiting_follow_up_days=7, last_activity_at=ago(days=6, hours=23)),
            make_file(status=Status.WAITING, waiting_follow_up_days=45, last_activity_at=ago(days=40)),
            make_file(status=Status.READY, last_activity_at=ago(days=60)),
            make_file(status=Status.RESOLVED, last_activity_at=ago(days=60)),
            make_file(status=Status.CLOSED, last_activity_at=ago(days=60)),
        ]
        self.assertEqual(
            set(ServiceFile.objects.needs_follow_up().values_list("pk", flat=True)),
            {f.pk for f in inside},
        )
        for f in inside:
            self.assertTrue(f.needs_follow_up, f.status)
        for f in outside:
            self.assertFalse(f.needs_follow_up, f.status)
        r = self.client.get(reverse("customer_service:home"))
        self.assertEqual(r.context["stats"]["follow_up"], 4)
        r = self.client.get(reverse("customer_service:file_list") + "?view=follow_up")
        self.assertEqual({f.pk for f in r.context["page"].object_list}, {f.pk for f in inside})


class WaitingDaysTests(BaseCase):
    def status(self, f, **data):
        data.setdefault("version", ServiceFile.objects.get(pk=f.pk).version)
        return self.post(reverse("customer_service:file_status", args=[f.file_number]), data)

    def test_waiting_needs_days(self):
        f = make_file()
        self.status(f, status="waiting")
        self.status(f, status="waiting", waiting_days="0")
        self.status(f, status="waiting", waiting_days="400")
        f.refresh_from_db()
        self.assertEqual(f.status, Status.NEW)

    def test_waiting_with_days_saved_logged_and_used(self):
        f = make_file()
        self.status(f, status="waiting", waiting_days="14")
        f.refresh_from_db()
        self.assertEqual((f.status, f.waiting_follow_up_days), (Status.WAITING, 14))
        self.assertEqual(f.activity.get().new_value, "Waiting (14 days)")
        ServiceFile.objects.filter(pk=f.pk).update(last_activity_at=timezone.now() - timedelta(days=13))
        self.assertFalse(ServiceFile.objects.needs_follow_up().filter(pk=f.pk).exists())
        ServiceFile.objects.filter(pk=f.pk).update(last_activity_at=timezone.now() - timedelta(days=15))
        self.assertTrue(ServiceFile.objects.needs_follow_up().filter(pk=f.pk).exists())

    def test_changing_only_the_days_is_saved(self):
        f = make_file(status=Status.WAITING, waiting_follow_up_days=14)
        self.status(f, status="waiting", waiting_days="30")
        f.refresh_from_db()
        self.assertEqual(f.waiting_follow_up_days, 30)
        self.assertEqual(f.activity.get().new_value, "Waiting (30 days)")

    def test_leaving_waiting_clears_days(self):
        f = make_file(status=Status.WAITING, waiting_follow_up_days=14)
        self.status(f, status="ready", waiting_days="14")
        f.refresh_from_db()
        self.assertEqual((f.status, f.waiting_follow_up_days), (Status.READY, None))

    def test_edit_and_create_forms_require_days_for_waiting(self):
        token = self.client.get(reverse("customer_service:file_create")).context["create_token"]
        r = self.post(reverse("customer_service:file_create"), {**VALID, "status": "waiting", "create_token": token})
        self.assertEqual(r.status_code, 400)
        self.assertIn("waiting_follow_up_days", r.context["form"].errors)
        r = self.post(reverse("customer_service:file_create"),
                      {**VALID, "status": "waiting", "waiting_follow_up_days": "21", "create_token": token})
        f = ServiceFile.objects.get()
        self.assertEqual(f.waiting_follow_up_days, 21)
        r = self.post(reverse("customer_service:file_edit", args=[f.file_number]),
                      {**VALID, "status": "new", "waiting_follow_up_days": "21", "version": f.version})
        f.refresh_from_db()
        self.assertEqual((f.status, f.waiting_follow_up_days), (Status.NEW, None))

    def test_older_waiting_file_without_days_uses_fallback(self):
        f = make_file(status=Status.WAITING, last_activity_at=timezone.now() - timedelta(days=31))
        self.assertEqual(f.follow_up_days, 30)
        self.assertTrue(ServiceFile.objects.needs_follow_up().filter(pk=f.pk).exists())


class ScheduleTests(BaseCase):
    def when(self, **kw):
        return timezone.localtime(timezone.now() + timedelta(**kw)).strftime("%Y-%m-%dT%H:%M")

    def schedule(self, f, kind="call", **kw):
        return self.post(
            reverse("customer_service:schedule_add", args=[f.file_number]),
            {"activity_type": kind, "scheduled_for": kw.pop("at", None) or self.when(days=1), "note": kw.pop("note", "")},
        )

    def test_scheduled_case_stays_in_follow_up_with_green_tag(self):
        old = timezone.now() - timedelta(days=5)
        f = make_file(last_activity_at=old)
        self.schedule(f, note="Ask for photos.")
        item = f.schedule.get()
        self.assertEqual(item.stage, Status.NEW)
        self.assertEqual(item.note, "Ask for photos.")
        f.refresh_from_db()
        self.assertEqual(f.last_activity_at, old)  # planning does not reset the clock
        r = self.client.get(reverse("customer_service:file_list") + "?view=follow_up")
        self.assertContains(r, 'badge-success">Scheduled</span>')
        self.assertContains(r, "Follow up</span>")
        self.assertEqual(f.activity.get().action, ActivityLog.Action.SCHEDULED)

    def test_done_resets_clock_and_clears_tag(self):
        f = make_file(last_activity_at=timezone.now() - timedelta(days=5))
        self.schedule(f)
        item = f.schedule.get()
        self.post(reverse("customer_service:schedule_done", args=[f.file_number, item.pk]))
        item.refresh_from_db()
        self.assertTrue(item.is_done)
        self.assertEqual(item.done_by, self.sales)
        f = ServiceFile.objects.with_schedule().get(pk=f.pk)
        self.assertFalse(f.needs_follow_up)
        self.assertIsNone(f.schedule_state)
        self.assertIn(ActivityLog.Action.SCHEDULE_DONE, f.activity.values_list("action", flat=True))

    def test_cancel_removes_and_logs(self):
        f = make_file()
        self.schedule(f)
        item = f.schedule.get()
        self.post(reverse("customer_service:schedule_cancel", args=[f.file_number, item.pk]))
        self.assertFalse(f.schedule.exists())
        self.assertIn(ActivityLog.Action.SCHEDULE_CANCELLED, f.activity.values_list("action", flat=True))

    def test_overdue_schedule_tag(self):
        f = make_file()
        ScheduledActivity.objects.create(
            service_file=f, activity_type="call", stage=f.status,
            scheduled_for=timezone.now() - timedelta(hours=2),
        )
        f = ServiceFile.objects.with_schedule().get(pk=f.pk)
        self.assertEqual(f.schedule_state, "overdue")
        r = self.client.get(reverse("customer_service:file_detail", args=[f.file_number]))
        self.assertContains(r, "Schedule overdue")

    def test_invalid_schedule_rejected(self):
        f = make_file()
        self.schedule(f, at=self.when(days=-2))
        self.schedule(f, kind="teleport")
        self.schedule(f, note="<b>hi</b>")
        self.schedule(f, at="not a date")
        self.assertFalse(f.schedule.exists())

    def test_suggestions_follow_stage(self):
        f = make_file(status=Status.READY)
        form = self.client.get(reverse("customer_service:file_detail", args=[f.file_number])).context["schedule_form"]
        group, options = form.fields["activity_type"].choices[0]
        self.assertEqual(group, "Suggested for Ready")
        self.assertEqual(options[0][0], "delivery")

    def test_schedule_page_views_and_filters(self):
        a = make_file(customer_name="Ann Upcoming")
        b = make_file(customer_name="Bo Overdue", status=Status.WAITING)
        c = make_file(customer_name="Cy Gone", is_deleted=True)
        now = timezone.now()
        ScheduledActivity.objects.create(service_file=a, activity_type="call", stage="new", scheduled_for=now + timedelta(days=1))
        ScheduledActivity.objects.create(service_file=b, activity_type="factory", stage="waiting", scheduled_for=now - timedelta(days=1))
        ScheduledActivity.objects.create(service_file=a, activity_type="pickup", stage="new", scheduled_for=now - timedelta(days=3), done_at=now)
        ScheduledActivity.objects.create(service_file=c, activity_type="call", stage="new", scheduled_for=now + timedelta(days=1))
        url = reverse("customer_service:schedule_list")

        def names(r):
            return [i.service_file.customer_name for i in r.context["page"].object_list]

        self.assertEqual(names(self.client.get(url)), ["Ann Upcoming"])
        self.assertEqual(names(self.client.get(url + "?view=overdue")), ["Bo Overdue"])
        self.assertEqual(names(self.client.get(url + "?view=done")), ["Ann Upcoming"])
        self.assertEqual(names(self.client.get(url + "?view=overdue&stage=new")), [])
        self.assertEqual(names(self.client.get(url + "?view=overdue&activity_type=factory")), ["Bo Overdue"])
        self.assertEqual(names(self.client.get(url + "?view=hack&stage=zzz")), ["Ann Upcoming"])

    def test_schedule_pagination_is_25(self):
        f = make_file()
        for i in range(30):
            ScheduledActivity.objects.create(service_file=f, activity_type="call", stage="new",
                                             scheduled_for=timezone.now() + timedelta(days=1, minutes=i))
        r = self.client.get(reverse("customer_service:schedule_list"))
        self.assertEqual(len(r.context["page"].object_list), 25)

    def test_item_of_other_file_is_404_and_done_twice_is_404(self):
        a, b = make_file(), make_file()
        self.schedule(b)
        item = b.schedule.get()
        r = self.post(reverse("customer_service:schedule_done", args=[a.file_number, item.pk]))
        self.assertEqual(r.status_code, 404)
        self.post(reverse("customer_service:schedule_done", args=[b.file_number, item.pk]))
        r = self.post(reverse("customer_service:schedule_done", args=[b.file_number, item.pk]))
        self.assertEqual(r.status_code, 404)

    def test_access_and_session_rules(self):
        f = make_file()
        emp = Client()
        emp.force_login(make_user("emp", "Employee"))
        self.assertEqual(emp.get(reverse("customer_service:schedule_list")).status_code, 403)
        self.assertEqual(Client().get(reverse("customer_service:schedule_list")).status_code, 302)
        r = emp.post(reverse("customer_service:schedule_add", args=[f.file_number]),
                     {"activity_type": "call", "scheduled_for": self.when(days=1)})
        self.assertEqual(r.status_code, 403)
        r = self.client.post(reverse("customer_service:schedule_add", args=[f.file_number]),
                             {"activity_type": "call", "scheduled_for": self.when(days=1), "portal_session_state": "x"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.client.get(reverse("customer_service:schedule_add", args=[f.file_number])).status_code, 405)
        self.assertFalse(f.schedule.exists())


class ListTests(BaseCase):
    def test_pagination_is_25(self):
        for i in range(30):
            make_file(customer_name=f"Person {i}")
        r = self.client.get(reverse("customer_service:file_list"))
        self.assertEqual(len(r.context["page"].object_list), 25)
        r2 = self.client.get(reverse("customer_service:file_list") + "?page=2")
        self.assertEqual(len(r2.context["page"].object_list), 5)

    def test_views_and_search(self):
        make_file(customer_name="Zed Open")
        make_file(customer_name="Yan Done", status=Status.RESOLVED)
        make_file(customer_name="Xi Gone", is_deleted=True)
        make_file(customer_name="Wu Closed", status=Status.CLOSED)
        url = reverse("customer_service:file_list")

        def names(r):
            return {f.customer_name for f in r.context["page"].object_list}

        self.assertEqual(names(self.client.get(url)), {"Zed Open"})
        self.assertEqual(names(self.client.get(url + "?view=resolved")), {"Yan Done"})
        self.assertEqual(names(self.client.get(url + "?view=closed")), {"Wu Closed"})
        self.assertEqual(names(self.client.get(url + "?view=all")), {"Zed Open", "Yan Done", "Wu Closed"})
        self.assertEqual(names(self.client.get(url + "?view=all&q=yan")), {"Yan Done"})
        num = ServiceFile.objects.get(customer_name="Zed Open").file_number
        self.assertEqual(names(self.client.get(url + f"?view=all&q={num}")), {"Zed Open"})

    def test_unknown_sort_and_view_fall_back(self):
        make_file()
        r = self.client.get(reverse("customer_service:file_list") + "?sort=password&view=hack&status=zzz")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["sort"], "newest")
        self.assertEqual(r.context["view"], "active")

    def test_return_to_only_inside_module(self):
        f = make_file()
        url = reverse("customer_service:file_detail", args=[f.file_number])
        r = self.client.get(url + "?return_to=https://evil.example/")
        self.assertNotIn("evil", r.context["back"])
        r = self.client.get(url + "?return_to=/customer-service/files/%3Fview%3Dresolved")
        self.assertEqual(r.context["back"], "/customer-service/files/?view=resolved")


class AttachmentTests(BaseCase):
    def test_upload_download_delete(self):
        f = make_file(last_activity_at=timezone.now() - timedelta(days=4))
        img = SimpleUploadedFile("damage.jpg", b"\xff\xd8\xff fake", content_type="image/jpeg")
        self.post(reverse("customer_service:attachment_upload", args=[f.file_number]), {"files": [img]})
        att = f.attachments.get()
        self.assertEqual(att.original_name, "damage.jpg")
        f.refresh_from_db()
        self.assertFalse(f.needs_follow_up)
        r = self.client.get(reverse("customer_service:attachment_download", args=[f.file_number, att.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/jpeg")
        self.post(reverse("customer_service:attachment_delete", args=[f.file_number, att.pk]))
        self.assertEqual(f.attachments.count(), 0)
        actions = list(f.activity.values_list("action", flat=True))
        self.assertIn("attachment_added", actions)
        self.assertIn("attachment_removed", actions)

    def test_bad_extension_and_size_rejected(self):
        f = make_file()
        url = reverse("customer_service:attachment_upload", args=[f.file_number])
        self.post(url, {"files": [SimpleUploadedFile("run.exe", b"MZ")]})
        self.post(url, {"files": [SimpleUploadedFile("x.svg", b"<svg/>", content_type="image/svg+xml")]})
        self.assertEqual(f.attachments.count(), 0)
        from customer_service import forms as f_mod
        original = f_mod.MAX_UPLOAD_BYTES
        f_mod.MAX_UPLOAD_BYTES = 10
        try:
            self.post(url, {"files": [SimpleUploadedFile("big.jpg", b"x" * 11, content_type="image/jpeg")]})
        finally:
            f_mod.MAX_UPLOAD_BYTES = original
        self.assertEqual(f.attachments.count(), 0)


class DeleteTests(BaseCase):
    def test_soft_delete_keeps_history(self):
        f = make_file()
        r = self.post(reverse("customer_service:file_delete", args=[f.file_number]), {"version": 1})
        self.assertRedirects(r, reverse("customer_service:file_list"))
        f = ServiceFile.objects.get(pk=f.pk)
        self.assertTrue(f.is_deleted)
        self.assertEqual(f.deleted_by, self.sales)
        self.assertTrue(f.activity.filter(action="deleted").exists())
        self.assertEqual(self.client.get(reverse("customer_service:file_detail", args=[f.file_number])).status_code, 404)

    def test_delete_stale_version(self):
        f = make_file(version=2)
        self.post(reverse("customer_service:file_delete", args=[f.file_number]), {"version": 1})
        f.refresh_from_db()
        self.assertFalse(f.is_deleted)


class SecurityHeaderTests(BaseCase):
    def test_csp_blocks_inline(self):
        csp = self.client.get(reverse("customer_service:home"))["Content-Security-Policy"]
        self.assertIn("script-src 'self'", csp)
        self.assertIn("style-src 'self'", csp)
        self.assertNotIn("unsafe-inline", csp)

    def test_pages_have_no_inline_code(self):
        f = make_file()
        for url in [
            reverse("customer_service:home"),
            reverse("customer_service:file_list"),
            reverse("customer_service:file_create"),
            reverse("customer_service:file_detail", args=[f.file_number]),
            reverse("customer_service:file_edit", args=[f.file_number]),
            reverse("customer_service:file_delete", args=[f.file_number]),
            reverse("customer_service:schedule_list"),
        ]:
            html = self.client.get(url).content.decode()
            self.assertNotIn(" style=", html, url)
            self.assertNotIn(" onclick=", html, url)
            self.assertNotRegex(html, r"<script(?![^>]*\bsrc=)", url)
