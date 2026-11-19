"""Headless Chromium checks: keyboard flows, CSP negative control, layout at 320/768/1280, light+dark."""
import json, re, sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8000"
EXE = "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots"
report = {"console_errors": [], "checks": []}

def check(name, ok, detail=""):
    report["checks"].append({"check": name, "ok": bool(ok), "detail": detail})

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EXE)
    page = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
    page.on("console", lambda m: m.type == "error" and report["console_errors"].append(m.text))
    page.add_init_script("document.addEventListener('securitypolicyviolation', e => { window.__csp = (window.__csp||[]); window.__csp.push(e.violatedDirective); });")

    page.goto(BASE + "/customer-service/")
    page.keyboard.type("sales"); page.keyboard.press("Tab"); page.keyboard.type("levida-demo")
    page.keyboard.press("Enter")
    page.wait_for_url(BASE + "/customer-service/")
    check("keyboard sign-in lands on overview", "Customer service." in page.content())

    page.goto(BASE + "/customer-service/files/new/")
    page.focus("#id_customer_name"); page.keyboard.type("Keyboard Test Customer")
    page.keyboard.press("Tab"); page.keyboard.type("+1 555 010 4242")
    page.keyboard.press("Tab"); page.keyboard.type("kb@example.com")
    page.keyboard.press("Tab"); page.keyboard.type("1 Test Road, Markham")
    page.keyboard.press("Tab"); page.keyboard.type("test9001 - a")
    page.focus("#id_product_description"); page.keyboard.type("sofa leg")
    page.focus("#id_service_type"); page.keyboard.press("ArrowDown"); page.keyboard.press("ArrowDown")
    page.focus("#id_service_description"); page.keyboard.type("Keyboard-only test: sofa leg wobbles.")
    check("waiting days hidden while New is selected", not page.is_visible("#id_waiting_follow_up_days"))
    page.focus("#id_status_0"); page.keyboard.press("ArrowRight"); page.keyboard.press("ArrowRight")
    check("waiting days shown once Waiting is selected", page.is_visible("#id_waiting_follow_up_days"))
    page.focus("#id_waiting_follow_up_days"); page.keyboard.type("14")
    page.focus(".lv-actionbar button[type=submit]")
    with page.expect_navigation():
        page.keyboard.press("Enter")
    content = page.content()
    check("keyboard create works", "Keyboard Test Customer" in content and "TEST9001 - A" in content and "sofa leg" in content, page.url)
    check("keyboard status radio picked Waiting", "Waiting" in page.inner_text("p.lv-page-subtitle"))
    check("Waiting days saved and shown", "Waiting (14 days)" in page.inner_text("#status-title + p"), page.inner_text("#status-title + p"))
    detail_url = page.url

    page.set_input_files("#id_files", "/tmp/fake-damage.jpg")
    with page.expect_navigation():
        page.click("form.lv-upload button[type=submit]")
    check("evidence upload shows thumbnail", page.locator("img.lv-thumb").count() == 1)
    check("thumbnail image loads", page.evaluate("document.querySelector('img.lv-thumb').naturalWidth") > 0)

    notes = page.locator("textarea[name=note]")
    notes.nth(1).fill("Called the customer; technician booked.")
    notes.nth(1).press("Tab")
    with page.expect_navigation():
        page.keyboard.press("Enter")
    check("note appears in activity", "technician booked" in page.inner_text("#activity"))
    page.locator(".lv-detail-side label.lv-seg:has-text('Under Review')").click()
    check("status card hides days for Under Review", not page.is_visible("#id_waiting_days"))
    page.locator(".lv-detail-side label.lv-seg:has-text('Waiting')").click()
    page.fill("#id_waiting_days", "")
    with page.expect_navigation():
        page.click("text=Update status")
    check("Waiting without days is refused", "Choose how many days" in page.content())
    page.locator(".lv-detail-side label.lv-seg:has-text('Waiting')").click()
    page.fill("#id_waiting_days", "30")
    with page.expect_navigation():
        page.click("text=Update status")
    check("status card changes Waiting days", "Waiting (30 days)" in page.content())
    page.locator(".lv-detail-side label.lv-seg:has-text('Ready')").click()
    with page.expect_navigation():
        page.click("text=Update status")
    check("status updated to Ready", "Ready" in page.inner_text("p.lv-page-subtitle"))

    page.goto(BASE + "/customer-service/files/new/")
    page.fill("#id_customer_name", "<b>bad</b>")
    with page.expect_navigation():
        page.click(".lv-actionbar button[type=submit]")
    check("error summary shown and focused", page.evaluate("document.activeElement && document.activeElement.hasAttribute('data-lv-error-summary')"))
    check("HTML rejected message", "Please remove HTML" in page.content())

    page.goto(detail_url)
    page.click("form[data-lv-confirm] button[type=submit]")
    check("confirm dialog opens", page.is_visible("#lv-confirm"))
    page.keyboard.press("Escape"); page.wait_for_timeout(200)
    check("cancel keeps the file", page.locator("img.lv-thumb").count() == 1)

    page.goto(BASE + "/customer-service/")
    before = page.evaluate("getComputedStyle(document.body).backgroundColor")
    page.evaluate("document.head.insertAdjacentHTML('beforeend','<style>body{background:rgb(255,0,0)!important}</style>')")
    page.wait_for_timeout(300)
    after = page.evaluate("getComputedStyle(document.body).backgroundColor")
    v = page.evaluate("window.__csp || []")
    check("CSP blocks injected inline style (negative control)", before == after and any("style" in x for x in v), f"{before} -> {after}")

    # Schedule flow: a New file that needs follow-up gets an activity; it keeps its place in
    # Needs follow-up with a green "Scheduled" tag; marking it done clears it.
    import datetime
    page.goto(BASE + "/customer-service/files/?view=follow_up&status=new&scheduled=no")
    first = page.locator("a.lv-row-link").first
    num = first.inner_text().strip()
    page.goto(BASE + f"/customer-service/files/{num}/")
    page.select_option("#id_activity_type", "call")
    future = (datetime.datetime.now() + datetime.timedelta(days=2)).strftime("%Y-%m-%dT10:30")
    page.fill("#id_scheduled_for", future)
    page.focus("#schedule input[name=note]"); page.keyboard.type("Browser test call")
    page.focus(".lv-plan-form button[type=submit]")
    with page.expect_navigation():
        page.keyboard.press("Enter")
    check("schedule from case page (keyboard submit)", "Browser test call" in page.inner_text("#schedule"))
    page.goto(BASE + "/customer-service/files/?view=follow_up&q=" + num)
    row = page.locator("tbody tr").first.inner_text()
    check("scheduled case stays in follow-up with Scheduled tag", "Scheduled" in row and "Follow up" in row, row[:120])
    tag_bg = page.evaluate("getComputedStyle(document.querySelector('.badge-success:not(.badge-soft)')).backgroundColor")
    check("Scheduled tag is green", tag_bg == "rgb(22, 112, 74)", tag_bg)
    page.goto(BASE + "/customer-service/schedule/?q=" + num)
    with page.expect_navigation():
        page.locator("tbody tr").first.locator("button:has-text('Done')").click()
    check("mark done from Schedule page", "Marked done" in page.content())
    page.goto(BASE + "/customer-service/files/?view=follow_up&q=" + num)
    check("done activity clears follow-up", "No files match" in page.content())

    # Regression: page buttons must not be covered by table-row links. Rows are forced to
    # position:static to mimic Safari, which ignores position:relative on <tr>.
    for path in ("/customer-service/", "/customer-service/files/", "/customer-service/files/?view=follow_up"):
        page.goto(BASE + path)
        page.evaluate("document.querySelectorAll('tr').forEach(t=>t.style.setProperty('position','static','important'))")
        btn = page.locator(".lv-page-actions a.btn-primary")
        with page.expect_navigation():
            btn.click()
        check(f"'New service file' opens the create page (Safari-like rows) {path}", "/files/new/" in page.url, page.url)

    pages = {"overview": "/customer-service/", "list": "/customer-service/files/",
             "detail": detail_url.replace(BASE, ""), "create": "/customer-service/files/new/",
             "schedule": "/customer-service/schedule/", "followup": "/customer-service/files/?view=follow_up"}
    for theme in ("light", "dark"):
        page.evaluate(f"localStorage.setItem('lv-theme','{theme}')")
        for w, h in ((320, 720), (768, 1000), (1280, 900)):
            page.set_viewport_size({"width": w, "height": h})
            for name, path in pages.items():
                page.goto(BASE + path)
                overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                check(f"no sideways scroll {name} {w}px {theme}", overflow <= 0, f"overflow={overflow}")
                small = page.evaluate("""() => [...document.querySelectorAll('a.btn, button, .lv-nav a, .lv-bottomnav a, .lv-seg, .lv-tabs a')]
                    .filter(e => e.offsetParent && !e.closest('dialog') && !e.closest('details:not([open])'))
                    .map(e => { const r = e.getBoundingClientRect(); return [e.textContent.trim().slice(0,20), Math.round(r.width), Math.round(r.height)]; })
                    .filter(([t, w, h]) => w < 44 || h < 44)""")
                check(f"touch targets >=44px {name} {w}px {theme}", not small, json.dumps(small))
                page.screenshot(path=f"{OUT}/{name}-{w}-{theme}.png", full_page=True)
    browser.close()

print(json.dumps(report, indent=1))
