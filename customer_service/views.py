"""
Views for the customer service module.

Every view: signed in + allowed role (require_manage). Every data change:
POST + CSRF + session check (409 if stale). Edits use the optimistic-lock
`version`; creates use a one-time token so a double submit can't duplicate.
"""
from datetime import timedelta
import mimetypes

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .choices import FOLLOW_UP_RULE, ActivityType, ServiceType, Status
from .forms import AttachmentForm, NoteForm, ScheduleForm, ServiceFileForm, StatusForm
from .models import ActivityLog, Attachment, ScheduledActivity, ServiceFile
from .permissions import require_manage, user_role
from .portal_placeholders import (
    make_create_token,
    portal_session_state,
    read_create_token,
    session_is_stale,
    stale_session_response,
)

PAGE_SIZE = 25

# List "views" (tabs) and the sorts the server allows. Anything else falls back to the default.
LIST_VIEWS = {
    "active": "Open",
    "follow_up": "Needs follow-up",
    "resolved": "Resolved",
    "closed": "Closed",
    "all": "All",
}
LIST_SORTS = {
    "newest": ("Newest file first", ("-file_number",)),
    "oldest": ("Oldest file first", ("file_number",)),
    "activity": ("Most recent activity", ("-last_activity_at", "-file_number")),
    "stale": ("Longest without activity", ("last_activity_at", "file_number")),
    "customer": ("Customer name A–Z", ("customer_name", "file_number")),
}


# ---------------------------------------------------------------- helpers


def _actor_name(user):
    return user.get_full_name() or user.get_username()


def _log(service_file, user, action, **fields):
    ActivityLog.objects.create(
        service_file=service_file,
        actor=user,
        actor_name=_actor_name(user),
        action=action,
        **fields,
    )


def _display(obj, name):
    """Human-readable value of a field, for the activity log."""
    value = getattr(obj, name)
    if value in (None, ""):
        return "—"
    if hasattr(obj, f"get_{name}_display"):
        return getattr(obj, f"get_{name}_display")()
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d")
    return str(value)


def _get_file(number):
    """Visible (not deleted) file by its number, else 404."""
    return get_object_or_404(ServiceFile.objects.visible(), file_number=number)


def _safe_return_to(request, default):
    """Only allow return links back into this module (no open redirects)."""
    target = request.GET.get("return_to") or request.POST.get("return_to") or ""
    prefix = reverse("customer_service:home")
    if (
        target.startswith(prefix)
        and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()})
    ):
        return target
    return default


def _ctx(request, **extra):
    """Context every page needs (placeholder shell + session contract)."""
    ctx = {
        "portal_session_state": portal_session_state(request),
        "user_role": user_role(request.user),
        "follow_up_rule": FOLLOW_UP_RULE,
    }
    ctx.update(extra)
    return ctx


# ---------------------------------------------------------------- pages


@require_GET
@require_manage
def home(request):
    files = ServiceFile.objects.visible().with_schedule()
    now = timezone.now()
    follow_up = files.needs_follow_up(now).order_by("last_activity_at", "file_number")
    stats = {
        "open": files.open().count(),
        "follow_up": follow_up.count(),
        "new": files.filter(status=Status.NEW).count(),
        "resolved_30": files.filter(
            status=Status.RESOLVED, last_activity_at__gte=now - timedelta(days=30)
        ).count(),
    }
    recent = files.open().order_by("-last_activity_at", "-file_number")[:8]
    # Next planned activities, including ones whose time has passed but aren't done yet.
    coming_up = (
        ScheduledActivity.objects.filter(done_at__isnull=True, service_file__is_deleted=False)
        .select_related("service_file")
        .order_by("scheduled_for", "pk")[:6]
    )
    return render(
        request,
        "customer_service/home.html",
        _ctx(
            request,
            nav="home",
            stats=stats,
            follow_up=follow_up[:PAGE_SIZE],
            recent=recent,
            coming_up=coming_up,
        ),
    )


@require_GET
@require_manage
def file_list(request):
    view = request.GET.get("view", "active")
    if view not in LIST_VIEWS:
        view = "active"
    sort = request.GET.get("sort", "stale" if view == "follow_up" else "newest")
    if sort not in LIST_SORTS:
        sort = "newest"
    q = request.GET.get("q", "").strip()[:100]
    service_type = request.GET.get("service_type", "")
    if service_type not in ServiceType.values:
        service_type = ""
    status = request.GET.get("status", "")
    if status not in Status.values:
        status = ""
    scheduled = request.GET.get("scheduled", "")
    if scheduled not in ("yes", "no"):
        scheduled = ""

    files = ServiceFile.objects.visible().with_schedule()
    if view == "active":
        files = files.open()
    elif view == "follow_up":
        files = files.needs_follow_up()
    elif view == "resolved":
        files = files.filter(status=Status.RESOLVED)
    elif view == "closed":
        files = files.filter(status=Status.CLOSED)
    if status:
        files = files.filter(status=status)
    if service_type:
        files = files.filter(service_type=service_type)
    if scheduled:
        files = files.filter(next_scheduled__isnull=(scheduled == "no"))
    if q:
        match = (
            Q(customer_name__icontains=q)
            | Q(invoice_number__icontains=q)
            | Q(phone__icontains=q)
            | Q(email__icontains=q)
            | Q(product__icontains=q)
        )
        if q.isdigit():
            match |= Q(file_number=int(q))
        files = files.filter(match)
    files = files.order_by(*LIST_SORTS[sort][1])

    page = Paginator(files, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "customer_service/file_list.html",
        _ctx(
            request,
            nav="follow_up" if view == "follow_up" else "files",
            page=page,
            view=view,
            views=LIST_VIEWS,
            sort=sort,
            sorts={k: v[0] for k, v in LIST_SORTS.items()},
            q=q,
            service_type=service_type,
            service_types=ServiceType.choices,
            status=status,
            statuses=Status.choices,
            scheduled=scheduled,
            filtered=bool(q or service_type or status or scheduled),
            return_to=request.get_full_path(),
        ),
    )


@require_GET
@require_manage
def file_detail(request, number):
    obj = get_object_or_404(ServiceFile.objects.visible().with_schedule(), file_number=number)
    back = _safe_return_to(request, reverse("customer_service:file_list"))
    return render(
        request,
        "customer_service/file_detail.html",
        _ctx(
            request,
            nav="files",
            file=obj,
            back=back,
            return_to=request.get_full_path(),
            status_form=StatusForm(initial={"status": obj.status, "waiting_days": obj.waiting_follow_up_days}),
            note_form=NoteForm(),
            attachment_form=AttachmentForm(),
            attachments=obj.attachments.all(),
            schedule_open=obj.schedule.filter(done_at__isnull=True),
            schedule_done=obj.schedule.filter(done_at__isnull=False).order_by("-done_at")[:5],
            schedule_form=ScheduleForm(stage=obj.status),
            activity=obj.activity.all()[:50],
        ),
    )


@require_http_methods(["GET", "POST"])
@require_manage
def file_create(request):
    back = _safe_return_to(request, reverse("customer_service:file_list"))
    # On POST the token must come from the form; never mint a fresh one (that would allow duplicates).
    token = request.POST.get("create_token", "") if request.method == "POST" else make_create_token(request.user)
    conflict = None

    if request.method == "POST":
        if session_is_stale(request):
            return stale_session_response()
        nonce = read_create_token(token, request.user)
        if nonce is None:
            token = make_create_token(request.user)
            conflict = "This form expired. Check your entries and save again."
            form = ServiceFileForm(request.POST)
            form.is_valid()
        else:
            existing = ServiceFile.objects.filter(create_nonce=nonce).first()
            if existing:
                # Same form sent twice (double click, refresh, retry): don't duplicate.
                messages.info(request, f"Service file {existing.file_number} was already saved.")
                return redirect("customer_service:file_detail", number=existing.file_number)
            form = ServiceFileForm(request.POST)
            if form.is_valid():
                obj = form.save(commit=False)
                obj.created_by = request.user
                obj.create_nonce = nonce
                obj.last_activity_at = timezone.now()
                try:
                    with transaction.atomic():
                        obj.save()
                        _log(obj, request.user, ActivityLog.Action.CREATED)
                except IntegrityError:
                    existing = ServiceFile.objects.filter(create_nonce=nonce).first()
                    if not existing:
                        raise
                    obj = existing
                messages.success(request, f"Service file {obj.file_number} saved.")
                return redirect("customer_service:file_detail", number=obj.file_number)
        status = 409 if conflict else 400
    else:
        form = ServiceFileForm(initial={"status": Status.NEW})
        status = 200

    return render(
        request,
        "customer_service/file_form.html",
        _ctx(
            request,
            nav="files",
            form=form,
            is_create=True,
            create_token=token,
            back=back,
            conflict=conflict,
        ),
        status=status,
    )


@require_http_methods(["GET", "POST"])
@require_manage
def file_edit(request, number):
    obj = _get_file(number)
    back = _safe_return_to(
        request, reverse("customer_service:file_detail", kwargs={"number": number})
    )
    conflict = None
    status = 200

    if request.method == "POST":
        if session_is_stale(request):
            return stale_session_response()
        with transaction.atomic():
            # Lock the row so two saves can't interleave (MySQL); version check below.
            obj = get_object_or_404(
                ServiceFile.objects.select_for_update().visible(), file_number=number
            )
            sent_version = request.POST.get("version", "")
            form = ServiceFileForm(request.POST, instance=obj)
            if sent_version != str(obj.version):
                conflict = (
                    "Someone else changed this file while you were editing. "
                    "Your changes were not saved. Open the latest version and apply them again."
                )
                status = 409
                form.is_valid()
            elif form.is_valid():
                # is_valid() already copied the cleaned values onto obj; compare with the
                # saved row so cleaning (e.g. upper-casing) isn't counted as a change.
                saved = ServiceFile.objects.get(pk=obj.pk)
                changed = [
                    name for name in form.fields
                    if getattr(saved, name) != getattr(obj, name)
                ]
                if not changed:
                    messages.info(request, "No changes to save.")
                    return redirect(back)
                obj = form.save(commit=False)
                obj.version += 1
                obj.last_activity_at = timezone.now()
                obj.save()
                for name in changed:
                    _log(
                        obj,
                        request.user,
                        ActivityLog.Action.STATUS if name == "status" else ActivityLog.Action.UPDATED,
                        field_label=str(form.fields[name].label),
                        old_value=_display(saved, name),
                        new_value=_display(obj, name),
                    )
                messages.success(request, f"Service file {obj.file_number} updated.")
                return redirect(back)
            else:
                status = 400
    else:
        form = ServiceFileForm(instance=obj)

    return render(
        request,
        "customer_service/file_form.html",
        _ctx(
            request,
            nav="files",
            form=form,
            file=obj,
            is_create=False,
            version=obj.version if not conflict else request.POST.get("version"),
            back=back,
            conflict=conflict,
        ),
        status=status,
    )


@require_POST
@require_manage
def file_status(request, number):
    if session_is_stale(request):
        return stale_session_response()
    detail = reverse("customer_service:file_detail", kwargs={"number": number})
    with transaction.atomic():
        obj = get_object_or_404(
            ServiceFile.objects.select_for_update().visible(), file_number=number
        )
        if request.POST.get("version", "") != str(obj.version):
            messages.error(
                request,
                "This file changed since you opened it. Check the latest status and try again.",
            )
            return redirect(detail)
        form = StatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Choose a valid status. " + " ".join(
                e for errs in form.errors.values() for e in errs))
            return redirect(detail)
        new_status = form.cleaned_data["status"]
        new_days = form.cleaned_data["waiting_days"]
        note = form.cleaned_data["note"].strip()
        if new_status == obj.status and new_days == obj.waiting_follow_up_days and not note:
            messages.info(request, "The status is unchanged.")
            return redirect(detail)
        old_label = obj.status_label
        obj.status = new_status
        obj.waiting_follow_up_days = new_days  # None unless Waiting (form clears it)
        obj.version += 1
        obj.last_activity_at = timezone.now()
        obj.save(update_fields=["status", "waiting_follow_up_days", "version", "last_activity_at", "updated_at"])
        _log(
            obj,
            request.user,
            ActivityLog.Action.STATUS if old_label != obj.status_label else ActivityLog.Action.NOTE,
            field_label="Status",
            old_value=old_label,
            new_value=obj.status_label,
            note=note,
        )
    messages.success(request, f"Status is now {obj.status_label}.")
    return redirect(detail)


@require_POST
@require_manage
def file_note(request, number):
    if session_is_stale(request):
        return stale_session_response()
    obj = _get_file(number)
    detail = reverse("customer_service:file_detail", kwargs={"number": number})
    form = NoteForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Note not saved: " + " ".join(form.errors["note"]))
        return redirect(detail)
    with transaction.atomic():
        _log(obj, request.user, ActivityLog.Action.NOTE, note=form.cleaned_data["note"].strip())
        # A note counts as activity, so it resets the follow-up clock.
        ServiceFile.objects.filter(pk=obj.pk).update(last_activity_at=timezone.now())
    messages.success(request, "Note added.")
    return redirect(detail + "#activity")


@require_POST
@require_manage
def attachment_upload(request, number):
    if session_is_stale(request):
        return stale_session_response()
    obj = _get_file(number)
    detail = reverse("customer_service:file_detail", kwargs={"number": number})
    form = AttachmentForm(request.POST, request.FILES)
    if not form.is_valid():
        messages.error(request, "Upload failed: " + " ".join(form.errors["files"]))
        return redirect(detail + "#evidence")
    with transaction.atomic():
        for upload in form.cleaned_data["files"]:
            Attachment.objects.create(
                service_file=obj,
                file=upload,
                original_name=upload.name[:255],
                size_bytes=upload.size,
                uploaded_by=request.user,
            )
            _log(obj, request.user, ActivityLog.Action.ATTACHMENT_ADDED, new_value=upload.name[:255])
        ServiceFile.objects.filter(pk=obj.pk).update(last_activity_at=timezone.now())
    count = len(form.cleaned_data["files"])
    messages.success(request, f"{count} file{'s' if count != 1 else ''} added.")
    return redirect(detail + "#evidence")


@require_GET
@require_manage
def attachment_download(request, number, attachment_id):
    obj = _get_file(number)
    att = get_object_or_404(Attachment, pk=attachment_id, service_file=obj)
    try:
        handle = att.file.open("rb")
    except FileNotFoundError:
        raise Http404("File not found.")
    content_type = mimetypes.guess_type(att.original_name)[0] or "application/octet-stream"
    inline = content_type.startswith(("image/", "video/")) or content_type == "application/pdf"
    return FileResponse(
        handle,
        content_type=content_type,
        as_attachment=not inline,
        filename=att.original_name,
    )


@require_POST
@require_manage
def attachment_delete(request, number, attachment_id):
    if session_is_stale(request):
        return stale_session_response()
    obj = _get_file(number)
    att = get_object_or_404(Attachment, pk=attachment_id, service_file=obj)
    name = att.original_name
    with transaction.atomic():
        att.file.delete(save=False)
        att.delete()
        _log(obj, request.user, ActivityLog.Action.ATTACHMENT_REMOVED, old_value=name)
        ServiceFile.objects.filter(pk=obj.pk).update(last_activity_at=timezone.now())
    messages.success(request, f"Removed {name}.")
    return redirect(reverse("customer_service:file_detail", kwargs={"number": number}) + "#evidence")


@require_http_methods(["GET", "POST"])
@require_manage
def file_delete(request, number):
    obj = _get_file(number)
    if request.method == "POST":
        if session_is_stale(request):
            return stale_session_response()
        with transaction.atomic():
            obj = get_object_or_404(
                ServiceFile.objects.select_for_update().visible(), file_number=number
            )
            if request.POST.get("version", "") != str(obj.version):
                messages.error(request, "This file changed since you opened it. Review it before deleting.")
                return redirect("customer_service:file_detail", number=number)
            obj.is_deleted = True
            obj.deleted_at = timezone.now()
            obj.deleted_by = request.user
            obj.version += 1
            obj.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "version", "updated_at"])
            _log(obj, request.user, ActivityLog.Action.DELETED)
        messages.success(request, f"Service file {number} deleted.")
        return redirect("customer_service:file_list")
    return render(
        request,
        "customer_service/file_delete.html",
        _ctx(
            request,
            nav="files",
            file=obj,
            back=reverse("customer_service:file_detail", kwargs={"number": number}),
        ),
    )


# ---------------------------------------------------------------- schedule

SCHEDULE_VIEWS = {
    "upcoming": "Upcoming",
    "overdue": "Overdue",
    "done": "Done",
}


def _when(dt):
    return timezone.localtime(dt).strftime("%b %-d, %Y, %-I:%M %p")


@require_GET
@require_manage
def schedule_list(request):
    view = request.GET.get("view", "upcoming")
    if view not in SCHEDULE_VIEWS:
        view = "upcoming"
    stage = request.GET.get("stage", "")
    if stage not in Status.values:
        stage = ""
    activity_type = request.GET.get("activity_type", "")
    if activity_type not in ActivityType.values:
        activity_type = ""
    q = request.GET.get("q", "").strip()[:100]

    now = timezone.now()
    base = ScheduledActivity.objects.filter(service_file__is_deleted=False).select_related("service_file")
    counts = {
        "upcoming": base.filter(done_at__isnull=True, scheduled_for__gte=now).count(),
        "overdue": base.filter(done_at__isnull=True, scheduled_for__lt=now).count(),
    }
    if view == "upcoming":
        items = base.filter(done_at__isnull=True, scheduled_for__gte=now).order_by("scheduled_for", "pk")
    elif view == "overdue":
        items = base.filter(done_at__isnull=True, scheduled_for__lt=now).order_by("scheduled_for", "pk")
    else:
        items = base.filter(done_at__isnull=False).order_by("-done_at", "-pk")
    if stage:
        items = items.filter(stage=stage)
    if activity_type:
        items = items.filter(activity_type=activity_type)
    if q:
        match = Q(service_file__customer_name__icontains=q) | Q(service_file__invoice_number__icontains=q)
        if q.isdigit():
            match |= Q(service_file__file_number=int(q))
        items = items.filter(match)

    page = Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(
        request,
        "customer_service/schedule_list.html",
        _ctx(
            request,
            nav="schedule",
            page=page,
            view=view,
            views=SCHEDULE_VIEWS,
            counts=counts,
            stage=stage,
            stages=Status.choices,
            activity_type=activity_type,
            activity_types=ActivityType.choices,
            q=q,
            filtered=bool(stage or activity_type or q),
            return_to=request.get_full_path(),
            today=timezone.localdate(),
        ),
    )


@require_POST
@require_manage
def schedule_add(request, number):
    if session_is_stale(request):
        return stale_session_response()
    obj = _get_file(number)
    detail = reverse("customer_service:file_detail", kwargs={"number": number}) + "#schedule"
    form = ScheduleForm(request.POST, stage=obj.status)
    if not form.is_valid():
        errors = " ".join(e for errs in form.errors.values() for e in errs)
        messages.error(request, "Not scheduled: " + errors)
        return redirect(detail)
    with transaction.atomic():
        item = ScheduledActivity.objects.create(
            service_file=obj,
            activity_type=form.cleaned_data["activity_type"],
            scheduled_for=form.cleaned_data["scheduled_for"],
            stage=obj.status,
            note=form.cleaned_data["note"].strip(),
            created_by=request.user,
        )
        # Scheduling is planning, not follow-up: it does NOT reset the follow-up clock.
        _log(
            obj,
            request.user,
            ActivityLog.Action.SCHEDULED,
            new_value=f"{item.get_activity_type_display()} · {_when(item.scheduled_for)}",
            note=item.note,
        )
    messages.success(request, f"Scheduled: {item.get_activity_type_display()} on {_when(item.scheduled_for)}.")
    return redirect(detail)


def _get_open_item(number, item_id):
    obj = _get_file(number)
    item = get_object_or_404(ScheduledActivity, pk=item_id, service_file=obj, done_at__isnull=True)
    return obj, item


@require_POST
@require_manage
def schedule_done(request, number, item_id):
    if session_is_stale(request):
        return stale_session_response()
    obj, item = _get_open_item(number, item_id)
    back = _safe_return_to(request, reverse("customer_service:file_detail", kwargs={"number": number}) + "#schedule")
    with transaction.atomic():
        item.done_at = timezone.now()
        item.done_by = request.user
        item.save(update_fields=["done_at", "done_by"])
        _log(
            obj,
            request.user,
            ActivityLog.Action.SCHEDULE_DONE,
            new_value=f"{item.get_activity_type_display()} · {_when(item.scheduled_for)}",
        )
        # Doing the planned activity is follow-up, so it resets the clock.
        ServiceFile.objects.filter(pk=obj.pk).update(last_activity_at=timezone.now())
    messages.success(request, f"Marked done: {item.get_activity_type_display()} for file {obj.file_number}.")
    return redirect(back)


@require_POST
@require_manage
def schedule_cancel(request, number, item_id):
    if session_is_stale(request):
        return stale_session_response()
    obj, item = _get_open_item(number, item_id)
    back = _safe_return_to(request, reverse("customer_service:file_detail", kwargs={"number": number}) + "#schedule")
    label = f"{item.get_activity_type_display()} · {_when(item.scheduled_for)}"
    with transaction.atomic():
        item.delete()
        _log(obj, request.user, ActivityLog.Action.SCHEDULE_CANCELLED, old_value=label)
    messages.success(request, f"Cancelled: {label}.")
    return redirect(back)
