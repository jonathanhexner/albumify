"""Avi usability pass over website_mock.html (mock v7) and signoff_draft.html#mocks.

Run: D:/sim-bench/.venv/Scripts/python avi_walkthrough.py
Writes PNG screenshots + log.json next to this script (on disk only, never commit).
"""
import json
import logging
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
MOCK = "file:///D:/sim-bench-117/docs/project/website_mock.html"
SIGNOFF = "file:///D:/sim-bench-117/reports/2026-12-20_launch_review/signoff_draft.html"
log = logging.getLogger("avi")
LOG: list[dict] = []


def note(page, step: str, shot: str | None = None, extra: dict | None = None) -> None:
    text = page.evaluate("() => document.querySelector('#app') ? document.querySelector('#app').innerText : document.body.innerText")
    rec = {"step": step, "hash": page.evaluate("() => location.hash"), "text": text[:4000]}
    if extra:
        rec.update(extra)
    if shot:
        page.screenshot(path=str(OUT / f"{shot}.png"), full_page=False)
        rec["shot"] = shot + ".png"
    LOG.append(rec)
    log.info("%s", step)


def mock_select(page, sel_id: str, value: str) -> None:
    """Use the mock's own State panel (M button) to switch fake states."""
    if page.locator("#mPanel").is_hidden():
        page.click("#mFab")
    page.click("[data-mt=state]")
    page.select_option(f"#{sel_id}", value)
    page.click("#mFab")


def screen(page, name: str) -> None:
    if page.locator("#mPanel").is_hidden():
        page.click("#mFab")
    page.click("[data-mt=screen]")
    page.select_option("#mScreen", name)
    page.click("#mFab")


def toast_text(page) -> str:
    t = page.locator(".toast")
    return t.first.inner_text() if t.count() else ""


def desktop(pw) -> None:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    page = ctx.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(MOCK)
    page.wait_for_timeout(800)
    note(page, "01 welcome", "d01_welcome")

    # showcase / example album before sign-in
    page.click("[data-show=ex1]")
    page.wait_for_timeout(300)
    note(page, "02 example album Lisbon", "d02_example_album")
    page.locator(".jgrid .ph").first.click()
    page.wait_for_timeout(300)
    note(page, "03 example photo view", "d03_example_photo")
    page.click("[data-closelb]")
    page.wait_for_timeout(200)

    # sign in -> consent
    hdr = page.locator("header").first.inner_text()
    note(page, "03b header after viewing example while signed out", "d03b_example_header", {"header": hdr, "avatar": page.locator("[data-avmenu]").count()})
    screen(page, "signin")
    page.wait_for_timeout(300)
    note(page, "04 sign in", "d04_signin")
    page.locator("[data-signin]").first.click()
    page.wait_for_timeout(200)
    note(page, "05 consent", "d05_consent", {"continue_disabled": page.is_disabled("#cGo")})
    page.check("#c1")
    page.check("#c2")
    page.click("#cGo")
    page.wait_for_timeout(200)
    note(page, "06 upload empty", "d06_upload")

    # real file checks with generated files (small jpg, a txt, a fake mp4)
    tmp = OUT / "_upload_fixture"
    tmp.mkdir(exist_ok=True)
    files = []
    for i in range(3):
        p = tmp / f"img{i}.jpg"
        p.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 2000)
        files.append(str(p))
    (tmp / "notes.txt").write_text("x")
    files.append(str(tmp / "notes.txt"))
    (tmp / "clip.mp4").write_bytes(b"0" * 100)
    files.append(str(tmp / "clip.mp4"))
    page.set_input_files("#files", files)
    page.wait_for_timeout(300)
    note(page, "07 upload my 5 files", "d07_upload_real_files")
    page.click("[data-sample]")
    page.wait_for_timeout(300)
    note(page, "08 upload sample 247", "d08_upload_sample")
    page.click("[data-start]")
    page.wait_for_timeout(3500)
    note(page, "09 job running", "d09_job_running")
    mock_select(page, "mJob", "fail")
    page.wait_for_timeout(200)
    note(page, "10 job failed", "d10_job_failed")
    mock_select(page, "mJob", "done")
    page.wait_for_timeout(200)
    note(page, "11 job done", "d11_job_done")
    page.locator("[data-open]").first.click()
    page.wait_for_timeout(300)
    note(page, "12 job done -> open album lands on", "d12_job_open_album")

    # my albums
    page.locator(".acrumb [data-go=albums]").click()
    page.wait_for_timeout(300)
    note(page, "13 my albums", "d13_albums")

    # open Tatras album
    page.click("[data-open=tatras]")
    page.wait_for_timeout(300)
    seg = page.locator(".seg button").all_inner_texts()
    note(page, "14 tatras best 30", "d14_tatras_best30", {"size_buttons": seg})
    page.click("[data-tier='10']")
    page.wait_for_timeout(200)
    note(page, "15 tatras best 10", "d15_tatras_best10")
    page.click("[data-tier=all]")
    page.wait_for_timeout(200)
    note(page, "16 tatras all", "d16_tatras_all")
    page.click("[data-tier='30']")
    page.click("[data-reasons]")
    page.wait_for_timeout(200)
    reasons = page.locator(".jgrid .ph .why").all_inner_texts()
    note(page, "17 reasons on", "d17_reasons", {"reasons": reasons})
    page.click("[data-reasons]")

    # photo view
    page.locator(".jgrid .ph").nth(2).click()
    page.wait_for_timeout(300)
    img = page.evaluate("() => { const i=document.querySelector('#lbimg'); return i ? [i.naturalWidth, i.naturalHeight] : null }")
    note(page, "18 photo view", "d18_photo_view", {"img_natural": img})
    for _ in range(3):
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(150)
    note(page, "19 photo view after 3x next", "d19_photo_next")
    page.click("[data-info]")
    page.wait_for_timeout(150)
    note(page, "20 photo view info off", "d20_photo_noinfo")
    page.click("[data-info]")
    page.keyboard.press("Escape")
    page.wait_for_timeout(200)
    note(page, "21 after Esc", None)

    # album menu: re-run, delete
    page.click("[data-amenu]")
    page.wait_for_timeout(200)
    menu = page.locator(".menu button").all_inner_texts()
    note(page, "22 album menu", "d22_album_menu", {"menu": menu})
    page.locator(".menu button", has_text="Choose again").click()
    page.wait_for_timeout(300)
    note(page, "23 choose again on GPU -> result", "d23_rerun", {"drawer": page.locator(".drawer").count()})

    # people
    page.click("[data-tab=people]")
    page.wait_for_timeout(300)
    note(page, "24 people", "d24_people", {"has_select": page.locator("[data-selmode]").count()})
    page.locator(".pcard").nth(1).click()
    page.wait_for_timeout(300)
    note(page, "25 person page", "d25_person")
    page.fill("#rn", "Dana")
    page.click("#renameForm button[type=submit]")
    page.wait_for_timeout(200)
    note(page, "26 renamed", "d26_renamed", {"toast": toast_text(page)})
    page.click(".crumb [data-tab=people]")
    page.wait_for_timeout(200)
    note(page, "27 people after rename", "d27_people_after_rename")

    # developer view on via avatar menu
    page.click("[data-avmenu]")
    page.wait_for_timeout(150)
    av = page.locator(".menu button").all_inner_texts()
    page.locator(".menu button", has_text="Developer view").click()
    page.wait_for_timeout(200)
    page.click("[data-tab=photos]")
    page.wait_for_timeout(200)
    note(page, "28 dev view on, album", "d28_dev_album", {"avatar_menu": av, "dev_tab": page.locator("[data-tab=dev]").count(), "score_badges": page.locator(".dv").count()})
    page.locator(".jgrid .ph").first.click()
    page.wait_for_timeout(200)
    note(page, "29 dev view photo", "d29_dev_photo", {"devd": page.locator(".devd").count()})
    page.keyboard.press("Escape")
    screen(page, "devtab")
    page.wait_for_timeout(300)
    note(page, "30 screen list: developer tab", "d30_devtab")
    screen(page, "leftout")
    page.wait_for_timeout(300)
    note(page, "31 screen list: left out", "d31_leftout")
    screen(page, "scenes")
    page.wait_for_timeout(300)
    note(page, "32 screen list: scenes", "d32_scenes")

    # delete album
    page.click("[data-amenu]")
    page.locator(".menu button", has_text="Delete album").click()
    page.wait_for_timeout(200)
    note(page, "33 delete album dialog", "d33_delete_dialog", {"modal": page.locator(".modal").inner_text()})
    page.fill("#typed", page.evaluate("() => document.querySelector('.ahdr .tbtn').innerText"))
    page.click("#okb")
    page.wait_for_timeout(300)
    note(page, "34 after delete", "d34_after_delete", {"toast": toast_text(page)})

    # account
    page.locator("[data-go=account]").first.click()
    page.wait_for_timeout(200)
    note(page, "35 account", "d35_account")
    page.click("[data-delacct]")
    page.wait_for_timeout(200)
    note(page, "36 delete account dialog", "d36_delacct", {"modal": page.locator(".modal").inner_text()})
    page.click(".modal [data-close]")
    page.locator("[data-go=how]").first.click()
    page.wait_for_timeout(200)
    note(page, "37 how it works", "d37_how")
    screen(page, "coverage")
    page.wait_for_timeout(200)
    note(page, "38 API vs mock", "d38_coverage")

    # open questions list (shows the decided items)
    page.click("#mFab")
    page.click("[data-mt=review]")
    page.click("#mQs")
    page.wait_for_timeout(200)
    note(page, "39 open questions", "d39_questions", {"modal": page.locator(".modal").inner_text()})
    page.evaluate("() => document.querySelectorAll('.scrim').forEach(x => x.remove())")

    # waitlist: not invited
    mock_select(page, "mAcct", "wait")
    screen(page, "signin")
    page.wait_for_timeout(300)
    page.locator("[data-signin]").first.click()
    page.wait_for_timeout(200)
    note(page, "40 not invited", "d40_waitlist")
    LOG.append({"step": "page errors desktop", "errors": errors})
    ctx.close()
    b.close()


def phone(pw) -> None:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    # The mock file has no viewport meta (claude.ai adds one when it wraps the page); add it so the phone pass is fair.
    ctx.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const m=document.createElement('meta');m.name='viewport';m.content='width=device-width,initial-scale=1';document.head.prepend(m);});")
    page = ctx.new_page()
    page.goto(MOCK + "#albums")
    page.wait_for_timeout(600)
    sw = page.evaluate("() => document.documentElement.scrollWidth")
    note(page, "P1 phone albums", "p01_albums", {"scrollWidth": sw})
    page.locator("[data-open=tatras]").tap()
    page.wait_for_timeout(300)
    note(page, "P2 phone album", "p02_album", {"scrollWidth": page.evaluate("() => document.documentElement.scrollWidth")})
    page.locator(".jgrid .ph").first.tap()
    page.wait_for_timeout(300)
    note(page, "P3 phone photo view", "p03_photo")
    try:
        page.locator("[data-closelb]").tap(timeout=4000)
        close_ok = "tap ok"
    except Exception as e:  # record what blocks the close button
        close_ok = str(e).splitlines()[0:12]
        page.locator("[data-closelb]").dispatch_event("click")
    LOG.append({"step": "P3b phone close photo", "result": close_ok})
    page.wait_for_timeout(200)
    page.locator(".bnav [data-tab=people]").dispatch_event("click")
    page.wait_for_timeout(300)
    note(page, "P4 phone people", "p04_people")
    page.locator("[data-avmenu]").first.dispatch_event("click")
    page.wait_for_timeout(200)
    note(page, "P5 phone avatar menu", "p05_avatar")
    ctx.close()

    ctx = b.new_context(viewport={"width": 1400, "height": 900})
    page = ctx.new_page()
    page.goto(SIGNOFF + "#mocks")
    page.wait_for_timeout(500)
    page.locator("#mocks").screenshot(path=str(OUT / "s01_signoff_mocks.png"))
    LOG.append({"step": "S1 signoff mocks", "text": page.locator("#mocks").inner_text(), "shot": "s01_signoff_mocks.png"})
    ctx.close()
    b.close()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with sync_playwright() as pw:
        if "--phone-only" not in sys.argv:
            desktop(pw)
        phone(pw)
    (OUT / ("log_phone.json" if "--phone-only" in sys.argv else "log.json")).write_text(json.dumps(LOG, indent=1, ensure_ascii=True), encoding="utf-8")
