# Known limitations (honest status)

**Delivery state: prototype – implemented and tested locally. Not integrated, not released.**

Note: the database setup (migration 0001) was regenerated on 2026-11-18 for the new status, warranty
and purchase fields. Fine for a prototype with fake data; delete any old local `db.sqlite3` and run
`migrate` + `seed_customer_service` again.

## Not done because the integration kit isn't available
- Identity, base template, stylesheet, session contract and create-token helpers are
  placeholders (`TODO-PORTAL`, listed in SHARED_PLATFORM_CHANGES.md).
- The look approximates Levida's documented tokens; the real `levida.css` was not used, so
  spacing and components may differ slightly. Manrope isn't bundled (system font fallback).
- The placeholder session script does not re-check sign-in every 15 s or on tab focus; the
  server-side 409 check on every POST is in place.

## Not tested
- **MySQL/Percona 8.4** – only SQLite was used. The code avoids SQLite-only features and uses
  `select_for_update` for edits, but this must be run on MySQL before claiming compatibility.
- The real Portal, cross-app regressions, production settings.
- **Safari / WebKit** was not run directly (not available in the test machine). Safari's table-row
  behaviour is simulated in Chromium for the button-click regression check; please also try the
  main flows in Safari.
- Real phones and tablets (only headless Chromium at 320 / 768 / 1280), screen readers,
  200% zoom (layout reflows at 320px, which is the equivalent width, but not measured directly).
- Very large files near the 20 MB limit, HEIC/MOV previews (they download instead of preview).

## Schedule (new, 2026-11-18)
- Added with migration `0002_scheduled_activity` (adds a table; no data removed).
- List view only (Upcoming / Overdue / Done); no calendar grid, no assignee, no reminders.
- A planned activity can be marked done or cancelled, but not edited – cancel and schedule again.
- The datetime picker is the browser's own; it looks different in Safari and Chrome.

## Under Review / Waiting days (2026-11-18)
- "Processing" is now shown as **Under Review**; the stored value is still `processing`, so no
  data changes. Migration `0003` only adds the Waiting days column.
- The Waiting days box appears only when Waiting is selected (CSS `:has`, Safari 15.4+ / Chrome
  105+). Older browsers always show it; the server checks it either way.

## Simplifications
- Uploaded file type is checked by extension and size, not by inspecting file contents.
- The activity panel shows the latest 50 events.
- Search uses simple "contains" matching.
- No customer notifications, printing layout is basic (light theme, no navigation).
