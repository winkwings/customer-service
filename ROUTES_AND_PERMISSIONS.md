# Routes and permissions

Module identifier: `customer_service` · URL namespace: `customer_service` ·
mounted at `/customer-service/` in the test project (the Portal chooses the real prefix).

## Role matrix (company, 2026-11-08)

| Role | View | Create | Edit | Change status / resolve | Notes & evidence | Delete |
|---|---|---|---|---|---|---|
| Owner | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Admin | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Sales | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Employee | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ (not stated – default deny, see OPEN_QUESTIONS) |
| No role / inactive / signed out | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |

All checks run on the server (`permissions.require_manage` on every view). Hidden buttons are
not relied on: a direct URL or altered POST from a denied user gets 403 (signed out → sign-in).
All allowed staff share all files, so there is no per-owner record restriction; a deleted or
missing file returns **404**, and evidence is only served through its own file (404 otherwise).

## Routes

| Method | Path | Name | Notes |
|---|---|---|---|
| GET | `/` | `home` | Overview: counts, Needs follow-up, recently active |
| GET | `/schedule/` | `schedule_list` | Schedule page. `?view=upcoming\|overdue\|done`, `stage`, `activity_type`, `q`, `page`. 25 per page. |
| POST | `/files/<number>/schedule/` | `schedule_add` | Plan an activity; records the file's current stage. Does not reset the follow-up clock. |
| POST | `/files/<number>/schedule/<id>/done/` | `schedule_done` | Mark done; resets the follow-up clock. Already-done or other file's item → 404. |
| POST | `/files/<number>/schedule/<id>/cancel/` | `schedule_cancel` | Removes a planned (not done) activity; logged. |
| GET | `/files/` | `file_list` | Browse. `?view=active\|follow_up\|resolved\|closed\|all`, `q`, `status`, `service_type`, `scheduled=yes\|no`, `sort`, `page`. 25 per page. Unknown values fall back to defaults. |
| GET, POST | `/files/new/` | `file_create` | Task page. One-time `create_token` prevents duplicates. |
| GET | `/files/<number>/` | `file_detail` | `?return_to=` (module paths only) |
| GET, POST | `/files/<number>/edit/` | `file_edit` | Optimistic lock `version`; stale edit → 409 + message, nothing saved |
| POST | `/files/<number>/status/` | `file_status` | Status + optional note; `version` checked |
| POST | `/files/<number>/notes/` | `file_note` | Adds a note; resets follow-up clock |
| GET, POST | `/files/<number>/delete/` | `file_delete` | Confirm page, then **soft delete** (history kept); `version` checked |
| POST | `/files/<number>/evidence/` | `attachment_upload` | Up to 10 files, 20 MB each; JPG/PNG/WEBP/GIF/HEIC/MP4/MOV/PDF |
| GET | `/files/<number>/evidence/<id>/` | `attachment_download` | Permission-checked; files are never served from a public URL |
| POST | `/files/<number>/evidence/<id>/delete/` | `attachment_delete` | Confirm dialog in the page |

Every POST: CSRF + `portal_session_state` (or `X-Levida-Session` header). A mismatch returns **409**.
Every change writes an `ActivityLog` row: who, when, field, old → new, note.
Scheduling, completing and cancelling scheduled activities follow the same role matrix as editing.
