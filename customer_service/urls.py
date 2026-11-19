"""Namespaced routes. The Portal mounts this module under its own prefix."""
from django.urls import path

from . import views

app_name = "customer_service"

urlpatterns = [
    path("", views.home, name="home"),
    path("files/", views.file_list, name="file_list"),
    path("schedule/", views.schedule_list, name="schedule_list"),
    path("files/<int:number>/schedule/", views.schedule_add, name="schedule_add"),
    path("files/<int:number>/schedule/<int:item_id>/done/", views.schedule_done, name="schedule_done"),
    path("files/<int:number>/schedule/<int:item_id>/cancel/", views.schedule_cancel, name="schedule_cancel"),
    path("files/new/", views.file_create, name="file_create"),
    path("files/<int:number>/", views.file_detail, name="file_detail"),
    path("files/<int:number>/edit/", views.file_edit, name="file_edit"),
    path("files/<int:number>/status/", views.file_status, name="file_status"),
    path("files/<int:number>/notes/", views.file_note, name="file_note"),
    path("files/<int:number>/delete/", views.file_delete, name="file_delete"),
    path("files/<int:number>/evidence/", views.attachment_upload, name="attachment_upload"),
    path(
        "files/<int:number>/evidence/<int:attachment_id>/",
        views.attachment_download,
        name="attachment_download",
    ),
    path(
        "files/<int:number>/evidence/<int:attachment_id>/delete/",
        views.attachment_delete,
        name="attachment_delete",
    ),
]
