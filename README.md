# Customer Service Files – Levida Portal module (PROTOTYPE)

Tracks customer service cases from the first call to resolved: customer, purchase, issue,
status, notes, photo/video evidence, scheduled activities and a full activity history.

- **Needs follow-up:** New files after 2 days and Under Review after 3 days without activity.
  For **Waiting**, staff choose the number of days (1–365) each time they set a file to Waiting. A file with a planned activity keeps its place there with a green
  **Scheduled** tag; marking the activity done counts as follow-up and clears it.
- **Schedule:** calls, visits, deliveries etc. per case. Each activity remembers the stage
  (status) it was planned in, and the form suggests activities that fit the current stage.

> **Delivery state: prototype, implemented and tested locally only.**
> The Portal integration kit is not available yet, so identity, the base template,
> the stylesheet and the form-integrity helpers are placeholders marked `TODO-PORTAL`.
> See `SHARED_PLATFORM_CHANGES.md`.

## What's inside

| Folder | Purpose |
|---|---|
| `customer_service/` | **The module.** The only folder that is copied into the Portal. |
| `test_project/` | Minimal Django project so the module can run and be tested. Not shipped. |
| `evidence/` | Test output, browser checks, screenshots (320 / 768 / 1280, light + dark). |

## Run it (Mac)

1. Get the code, either way:
   - **GitHub:** `git clone https://github.com/winkwings/customer-service.git` (needs access to the private repo), or
   - **Zip:** unzip it in **Downloads**. It makes the folder `customer-service`.
2. In Terminal, one command at a time. The first `cd` matters: every other command must run
   inside the project folder.

```bash
cd ~/Downloads/customer-service
```
```bash
python3.13 -m venv .venv
```
```bash
.venv/bin/pip install -r requirements.txt
```
```bash
.venv/bin/python manage.py migrate
```
```bash
.venv/bin/python manage.py seed_customer_service
```
```bash
.venv/bin/python manage.py runserver
```

3. Open <http://127.0.0.1:8000/customer-service/> and sign in with a **fake** test account:
   `owner`, `admin` or `sales` (password `levida-demo`). `employee` has no access, to show the denial.
4. Stop with `Control + C`.

| What you see | Meaning | Fix |
|---|---|---|
| `Could not open requirements file` / `can't open file '.../manage.py'` | Wrong folder (`~` = home). | Run the `cd` line first; `ls` should show `requirements.txt` and `manage.py`. |
| `[notice] A new release of pip…` | Reminder only. | Ignore. |
| `WARNING: This is a development server` | Normal; server started. | Ignore. |
| `That port is already in use` | An old server is running. | `Control + C` in the old window, then start again. |
| Old look after an update | Browser cached CSS. | `Command + Shift + R`. |
| Folder `… 2` | Mac renamed a duplicate. | `cd` into the newest folder. |

## Run the tests

```bash
.venv/bin/python manage.py test customer_service
```

## Stack

Python 3.13 · Django 5.2 · SQLite locally (MySQL/Percona 8.4 target, not yet tested) ·
Toronto time zone · strict CSP (no inline script/style, no CDNs).

More: `ROUTES_AND_PERMISSIONS.md` · `SHARED_PLATFORM_CHANGES.md` · `OPEN_QUESTIONS.md` · `KNOWN_LIMITATIONS.md`.
