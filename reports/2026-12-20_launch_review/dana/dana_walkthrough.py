"""Dana persona walkthrough of Albumify mock v7 (phone first, one desktop pass).

Run: D:/sim-bench/.venv/Scripts/python dana_walkthrough.py
Writes PNG screenshots to ./shots and a step log (visible text + layout checks) to ./log.json.
"""
import json
import logging
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "shots"
SHOTS.mkdir(exist_ok=True)
MOCK = "file:///D:/sim-bench-117/docs/project/website_mock.html"
SIGNOFF = "file:///D:/sim-bench-117/reports/2026-12-20_launch_review/signoff_draft.html"
LOG = []
VIEWPORT_JS = """document.addEventListener('readystatechange', () => { if (!document.querySelector('meta[name=viewport]')) { const m = document.createElement('meta'); m.name = 'viewport'; m.content = 'width=device-width, initial-scale=1'; document.head.appendChild(m); } });"""


def nav(page, screen):
    page.goto(MOCK + "#" + screen)
    page.reload()
    page.wait_for_timeout(300)

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("dana")

METRICS_JS = """() => {
  const vw = window.innerWidth;
  const small = [...document.querySelectorAll('button, a, input, [role=button]')]
    .filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && (r.height < 32 || r.width < 32); })
    .slice(0, 12).map(e => { const r = e.getBoundingClientRect(); return (e.innerText || e.getAttribute('aria-label') || e.tagName).trim().slice(0, 30) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height); });
  const wide = [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > vw + 2).slice(0, 6)
    .map(e => e.tagName + '.' + (e.className || '').toString().slice(0, 30));
  return {scrollW: document.documentElement.scrollWidth, vw, hscroll: document.documentElement.scrollWidth > vw + 1,
          text: document.body.innerText.slice(0, 2500), small, wide};
}"""


def shot(page, name, note=""):
    page.wait_for_timeout(350)
    path = SHOTS / f"{len(LOG):02d}_{name}.png"
    page.screenshot(path=str(path), full_page=True)
    m = page.evaluate(METRICS_JS)
    m.update({"step": name, "note": note, "shot": path.name, "hash": page.url.split("#")[-1]})
    LOG.append(m)
    log.info("%-28s hscroll=%s small=%d %s", name, m["hscroll"], len(m["small"]), note)


def tap(page, selector, nth=0, timeout=3000):
    loc = page.locator(selector).locator("visible=true")
    try:
        loc.nth(nth).click(timeout=timeout)
        return True
    except Exception as exc:  # noqa: BLE001 - a failed tap is a finding, not a crash
        LOG.append({"step": "TAP-FAIL", "note": f"{selector} [{nth}]: {str(exc)[:160]}"})
        log.info("TAP FAIL %s", selector)
        return False


def menu_item(page, text):
    return tap(page, f".menu button:has-text('{text}')")


def phone_pass(pw):
    browser = pw.chromium.launch()
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                              device_scale_factor=2,
                              user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 "
                                         "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36")
    raw = ctx.new_page()
    raw.goto(MOCK)
    shot(raw, "p_raw_no_viewport_meta", "file as shipped: no meta viewport, phone lays out at 980px")
    raw.close()
    ctx.add_init_script(VIEWPORT_JS)
    page = ctx.new_page()
    page.goto(MOCK)
    shot(page, "p_welcome", "first thing Dana sees (viewport meta injected)")

    # example album / showcase while signed out
    tap(page, "[data-show='ex1']")
    shot(page, "p_example_album", "See an example album")
    tap(page, "[data-photo]", 0)
    shot(page, "p_example_photo", "tap a photo in the example")
    tap(page, "[data-closelb]")
    tap(page, "[data-hback]")
    shot(page, "p_example_back", "back arrow from example album")
    nav(page, "welcome")

    # sign in
    tap(page, "header [data-go='signin']")
    shot(page, "p_signin")
    tap(page, ".prov[data-signin]")
    shot(page, "p_consent_untouched", "after Continue with Google")
    tap(page, "#cGo")
    shot(page, "p_consent_continue_disabled", "tapped Continue before ticking")
    page.check("#c1")
    page.check("#c2")
    shot(page, "p_consent_ticked")
    tap(page, "#cGo")
    shot(page, "p_upload_empty")

    # upload with file checks: real file picker with mixed files
    tmp = HERE / "_upload_fixtures"
    tmp.mkdir(exist_ok=True)
    files = []
    for i in range(3):
        f = tmp / f"IMG_00{i}.jpg"
        f.write_bytes(b"\xff\xd8\xff" + b"0" * 2000)
        files.append(str(f))
    vid = tmp / "VID_001.mp4"
    vid.write_bytes(b"0" * 3000)
    files.append(str(vid))
    page.set_input_files("#files", files)
    shot(page, "p_upload_own_files", "picked 3 jpg + 1 mp4 via file input")
    tap(page, "[data-sample]")
    shot(page, "p_upload_sample", "sample selection 247 files")
    page.fill("#trip", "Family trip Crete")
    page.dispatch_event("#trip", "change")
    tap(page, "[data-start]")
    shot(page, "p_job_start", "right after Make album")
    page.wait_for_timeout(4000)
    shot(page, "p_job_progress_4s")
    tap(page, ".bnav [data-tab]", 0)
    shot(page, "p_job_tap_disabled_tab", "tapping a disabled tab while it runs")
    tap(page, "[data-hback]")
    shot(page, "p_job_back_arrow", "back arrow from the job page")
    tap(page, ".bnav [data-go='albums']")
    shot(page, "p_albums_while_running", "My albums while the album is made")

    # mock panel: finish the job (Dana cannot wait 2 min in a mock)
    tap(page, "#mFab")
    tap(page, "[data-mt='state']")
    page.select_option("#mJob", "done")
    tap(page, "#mFab")
    shot(page, "p_albums_job_done")
    tap(page, ".acard.proc")
    shot(page, "p_job_done")
    tap(page, "[data-open]")
    shot(page, "p_album_opened", "Open the album")

    # Best N switch
    for n in ["10", "all", "30"]:
        tap(page, f"[data-tier='{n}']")
        shot(page, f"p_album_tier_{n}")
    tap(page, "[data-reasons]")
    shot(page, "p_album_reasons_on", "Reasons toggle")

    # full view
    tap(page, "[data-photo]", 2)
    shot(page, "p_photo_full", "tap third photo")
    tap(page, ".arrow.r")
    shot(page, "p_photo_next")
    tap(page, "[data-info]")
    shot(page, "p_photo_info_off")
    tap(page, "[data-info]")
    tap(page, "[data-closelb]")
    shot(page, "p_after_close_photo")

    # people
    tap(page, ".bnav [data-tab='people']")
    shot(page, "p_people")
    tap(page, ".pcard[data-person]", 1)
    shot(page, "p_person")
    page.fill("#rn", "Grandma")
    tap(page, "#renameForm button[type=submit]")
    shot(page, "p_person_renamed")
    tap(page, ".crumb [data-tab='people']")
    shot(page, "p_people_after_rename", "look for merge / not a person / smaller groups")
    # merge? select? long-press?
    page.locator(".pcard[data-person]").nth(0).click(delay=900)
    shot(page, "p_people_longpress", "long-press a person card to select (Android habit)")
    nav(page, "album")

    # album actions menu
    tap(page, "[data-amenu]")
    shot(page, "p_album_menu")
    menu_item(page, "Choose again")
    shot(page, "p_rerun_attempt", "Choose again on the GPU")
    tap(page, "[data-amenu]")
    menu_item(page, "Download")
    shot(page, "p_download_attempt")
    page.keyboard.press("Escape")
    page.locator(".scrim").evaluate_all("els => els.forEach(e => e.remove())")
    tap(page, "[data-amenu]")
    menu_item(page, "Delete album")
    shot(page, "p_delete_modal")
    page.fill("#typed", "high tatras")
    shot(page, "p_delete_lowercase", "typed the name in lower case as on a phone keyboard")
    title = page.evaluate("() => document.querySelector('.ahdr .tbtn') ? document.querySelector('.ahdr .tbtn').innerText : ''")
    page.fill("#typed", title)
    tap(page, "#okb")
    shot(page, "p_albums_after_delete", "look for Restore")

    # avatar / account / limits / dev view / delete everything / how
    tap(page, "[data-avmenu]")
    shot(page, "p_avatar_menu")
    menu_item(page, "Developer view")
    tap(page, ".acard[data-open]", 0)
    shot(page, "p_album_dev_on", "developer view on")
    tap(page, ".bnav [data-go='account'], [data-avmenu]")
    nav(page, "account")
    shot(page, "p_account")
    tap(page, "[data-delacct]")
    shot(page, "p_delete_account_modal")
    tap(page, ".scrim [data-close]")
    nav(page, "how")
    shot(page, "p_how")
    # left out / scenes: try the screen list Dana cannot see; record what the URL routes give
    for h in ["leftout", "scenes", "devtab"]:
        nav(page, h)
        shot(page, f"p_route_{h}", "direct route (not reachable by tapping)")
    # waitlist path
    nav(page, "signin")
    tap(page, "#mFab")
    tap(page, "[data-mt='state']")
    page.select_option("#mAcct", "wait")
    tap(page, "#mFab")
    tap(page, "button.btn.primary[data-signin]")
    shot(page, "p_waitlist", "email link sign-in, not invited")
    tap(page, "header [data-go='signin']") if False else None
    # failed job
    nav(page, "job")
    tap(page, "#mFab")
    tap(page, "[data-mt='state']")
    page.select_option("#mJob", "fail")
    tap(page, "#mFab")
    shot(page, "p_job_failed")
    # empty state
    nav(page, "albums")
    tap(page, "#mFab")
    tap(page, "[data-mt='state']")
    page.select_option("#mData", "empty")
    tap(page, "#mFab")
    shot(page, "p_albums_empty")
    browser.close()


def desktop_pass(pw):
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1400, "height": 900})
    page.goto(MOCK)
    shot(page, "d_welcome")
    nav(page, "albums")
    shot(page, "d_albums")
    tap(page, ".acard[data-open]", 0)
    shot(page, "d_album")
    tap(page, "[data-photo]", 0)
    shot(page, "d_photo")
    tap(page, "[data-closelb]")
    tap(page, "[data-tab='people']")
    shot(page, "d_people")
    nav(page, "upload")
    tap(page, "[data-sample]")
    shot(page, "d_upload_checks")
    nav(page, "account")
    shot(page, "d_account")
    browser.close()


def signoff_pass(pw):
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    page.goto(SIGNOFF)
    el = page.locator("#mocks")
    el.scroll_into_view_if_needed()
    el.screenshot(path=str(SHOTS / "s_mocks_phone.png"))
    LOG.append({"step": "s_mocks_phone", "text": el.inner_text()[:3000]})
    page.set_viewport_size({"width": 1400, "height": 900})
    page.locator("#mocks").screenshot(path=str(SHOTS / "s_mocks_desktop.png"))
    browser.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        phone_pass(pw)
        desktop_pass(pw)
        signoff_pass(pw)
    (HERE / "log.json").write_text(json.dumps(LOG, indent=1, ensure_ascii=False), encoding="utf-8")
    log.info("done: %d steps", len(LOG))
