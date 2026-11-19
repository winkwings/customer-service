# Shared platform changes (every `TODO-PORTAL`)

Nothing here changes the Portal. These are the placeholders to swap for the Portal's real
pieces once the company shares the integration kit.

| Placeholder in this module | Replace with (from the company) |
|---|---|
| `templates/customer_service/_portal_base_placeholder.html` (header, account menu, theme switch, nav, footer) | The shared base template. Module pages only fill `title`, `page_kind`, `page_navigation`, `page_title`, `page_actions`, `content` – rename to the real block names. |
| `templates/customer_service/_nav.html` | Navigation declared in the module registry (4 destinations: Overview, Service files, Follow-up, Schedule). |
| `static/customer_service/placeholder-levida.css` | `/static/ui/levida.css` (delete the placeholder). |
| `static/customer_service/placeholder-theme.js`, `placeholder-levida.js` | `/static/ui/theme.js`, `/static/ui/levida.js`, `/static/portal/session.js`. |
| `static/customer_service/placeholder-icons.svg` | `/static/ui/icons/lv-sprite.svg` (same symbol names used). |
| `permissions.user_role`, `require_manage` (reads Django groups) | PortalIdentity + the central access decorator/mixin; module registry access policy. |
| `portal_placeholders.portal_session_state`, `session_is_stale`, `stale_session_response` | The Portal's session-state helper and session contract. |
| `portal_placeholders.make_create_token`, `read_create_token` | The Portal's signed one-time `create_token` helper. |
| `middleware.ContentSecurityPolicyMiddleware` | The Portal's own CSP (drop this middleware). |
| `test_project/templates/registration/login.html`, `403.html` | Portal sign-in and error pages. |
| `Attachment.file` stored under `MEDIA_ROOT` | Storage decided by the company backend. |

## Proposed design-system additions

These classes are used by the module but are not in the documented `lv-*` set. Please confirm
an existing equivalent, or consider adding them centrally:

- `lv-table-cards` – tables that become stacked cards under 768px (`data-label` on each cell).
- `lv-detail-grid` / `lv-detail-main` / `lv-detail-side` – record page with a side column.
- `lv-timeline` – activity history list.
- `lv-files`, `lv-file`, `lv-thumb` – evidence list with thumbnails.
- `lv-stat-alert` – stat card highlighting a number that needs attention.
- `lv-badges` – a wrapping row of status badges.
- Solid `badge-success` (not soft) for the green **Scheduled** tag, so it stands apart from status badges.
- `lv-plan`, `lv-plan-item`, `lv-plan-overdue`, `lv-plan-form`, `lv-plan-done` – a file's schedule card.
- `lv-row-actions` – small action buttons in a table row (Done / Cancel).
- `lv-filterbar-fields-3` – a 3-field filter bar.
