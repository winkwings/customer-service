# Open questions for Levida

## Integration kit (blocks "integration-ready")
1. Base template name and its Django block names.
2. PortalIdentity: how a view gets the user; access decorator/mixin names.
3. Helpers for `portal_session_state`, `version`, `create_token`, and the unsaved-changes guard.
4. Module registry format (identity, entry route, protected routes, navigation, default access).
5. Permission to use `levida.css` / `levida.js` / icons / Manrope locally (never committed).
6. The exact Content-Security-Policy the Portal enforces.
7. Where evidence files are stored (company backend said: later).

## Business rules
8. **Employee role**: no access (current default), view-only, or full access?
9. **Delete**: is a soft delete (hidden, history kept) right, or must files be erased? Should
   deleted files be restorable by an Owner?
10. **Damage type and Cause** are proposed lists – please confirm or edit
    (Warranty type and Status now use the company's lists from 2026-11-18):
    - Damage: Scratch or scuff · Dent or chip · Crack or split · Peeling or finish damage ·
      Stain or discolouration · Tear or puncture · Broken part or frame · Loose, wobbly or
      misaligned · Power or mechanism fault · Missing part · Other
    - Cause: Under investigation · Manufacturing defect · Shipping or transit · Delivery or
      installation · Customer use or accident · Normal wear and tear · Environment · Other
11. **Service type** list now: To be determined, Cleaning, Repair, Replacement part, Exchange,
    Return / refund, Inspection, Other. Add or remove any?
12. Which fields are required? Today only customer name and phone.
13. Follow-up (company rule 2026-11-18): New 2 days, Under Review 3 days, Waiting = days chosen
    each time a file is set to Waiting (1–365; quick picks 7 / 14 / 30 / 60 / 90). Are those quick
    picks right? Older Waiting files without a choice use 30 days.
    **Ready** has no limit yet, so Ready files never show in Needs follow-up – give it a limit?
    Should weekends and holidays count?
17. **Resolved vs Closed**: both end a file today (it leaves Open and Follow-up). What is the
    difference for the team – e.g. Resolved = fixed, Closed = ended without a fix? Should one of
    them need a closing note?
18. **Ready**: what does it mean – ready for pickup/delivery, parts arrived? Who moves it on?

## Schedule
19. **Scheduling does not reset the follow-up clock**: a scheduled case stays in Needs follow-up
    with a green "Scheduled" tag until the activity is marked done (done = follow-up). Is that
    right, or should a future scheduled activity take the case off the follow-up list?
20. **Activity types** are a proposed list: Call the customer, Inspection visit, Technician repair
    visit, Factory / supplier follow-up, Check parts arrival, Delivery to customer, Pickup from
    customer, Other. Which suggestions fit each stage? (Now: New → call, inspection; Under Review →
    technician, parts, call; Waiting → factory, parts, call; Ready → delivery, pickup, call.)
21. Should an activity be **assigned to a person** (e.g. a technician or salesperson)?
22. Reminders: should anyone get an email or message before a scheduled activity?
23. Should scheduling be allowed on Resolved / Closed files (e.g. a courtesy call)? Allowed today.
24. Would a **calendar view** (week / month) help, or is the list enough?
14. Should resolving require a cause or a closing note?
15. Any customer notifications (email/SMS) wanted later?
16. Should invoice numbers follow a fixed format (e.g. `LEOM1497 - A`) and be validated?
