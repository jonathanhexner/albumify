"""Usability walk-through of the Albumify mock v7 as persona "Miriam".

Runs a phone pass (390x844, touch) and a laptop pass (1400x900).
Screenshots + a JSON log of every step land next to this script (on disk only).
Run: D:/sim-bench/.venv/Scripts/python miriam_walk.py
"""
import json
import logging
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
MOCK = "file:///D:/sim-bench-117/docs/project/website_mock.html"
SIGNOFF = "file:///D:/sim-bench-117/reports/2026-12-20_launch_review/signoff_draft.html"
logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("miriam")


class Walk:
    def __init__(self, page, tag):
        self.page, self.tag, self.n, self.steps = page, tag, 0, []

    def shot(self, name):
        self.n += 1
        p = OUT / f"{self.tag}_{self.n:02d}_{name}.png"
        self.page.screenshot(path=str(p), full_page=False)
        return p.name

    def text(self):
        return self.page.evaluate("() => document.body.innerText")

    def step(self, name, fn):
        rec = {"step": name}
        try:
            rec["result"] = fn()
            rec["ok"] = True
        except Exception as e:  # keep walking; record what failed
            rec["ok"] = False
            rec["error"] = str(e).splitlines()[0][:300]
        try:
            rec["shot"] = self.shot(name)
            rec["text"] = self.text()[:2500]
        except Exception as e:
            rec["shot_error"] = str(e)[:200]
        self.steps.append(rec)
        log.info("[%s] %s ok=%s %s", self.tag, name, rec["ok"], rec.get("error", ""))
        return rec

    def click(self, sel, timeout=4000):
        self.page.locator(sel).locator("visible=true").first.click(timeout=timeout)
        self.page.wait_for_timeout(300)

    def has(self, sel):
        return self.page.locator(sel).count()


def stranger_pass(w):
    pg = w.page
    w.step("signedout_welcome", lambda: {
        "signin_btn": w.has("button:has-text('Sign in')"),
        "privacy_link": w.has("a:has-text('Privacy'), button:has-text('Privacy')"),
        "terms_link": w.has("a:has-text('Terms'), button:has-text('Terms')"),
        "how_link": w.has("button:has-text('How it works')"),
    })

    def open_example():
        w.click("[data-show='ex1']")
        return {
            "avatar_after_example": w.has(".avatar"),
            "signin_btn_after_example": w.has("button:has-text('Sign in')"),
            "crumb": pg.locator(".acrumb").first.inner_text(),
            "people_tab": w.has("[data-tab='people']"),
            "menu_btn": w.has("[data-amenu]"),
        }
    w.step("signedout_example_album", open_example)

    def example_photo():
        w.click(".ph[data-photo]")
        return {"report_btn": w.has("[data-report]"), "has_2048": "2048" in w.text()}
    w.step("signedout_example_photo", example_photo)

    def report():
        w.click("[data-report]")
        r = {"modal": w.page.locator(".modal").inner_text()}
        w.click("#okb")
        r["toast"] = pg.locator(".toast").first.inner_text() if w.has(".toast") else ""
        return r
    w.step("signedout_report_photo", report)

    def leak_check():
        w.click("[data-closelb]")
        crumb = pg.locator(".acrumb button").locator("visible=true").count()
        if crumb:
            w.click(".acrumb button")
        else:
            w.click("[data-avmenu]")
            w.click(".menu button:has-text('Account')")
        t = w.text()
        return {"crumb_went_to_private": any(x in t for x in ["High Tatras", "Budapest", "Weekend in Brno"]),
                "avatar": w.has(".avatar")}
    w.step("signedout_crumb_leak", leak_check)

    def try_private_hash():
        pg.goto(MOCK + "#albums")
        pg.wait_for_timeout(600)
        t = w.text()
        return {"private_albums_visible_by_url": any(x in t for x in ["High Tatras", "Weekend in Brno"])}
    w.step("signedout_direct_url_albums", try_private_hash)


def miriam_pass(w, tmp):
    pg = w.page
    w.step("welcome", lambda: None)
    w.step("signin", lambda: (w.click("[data-go='signin']"), {
        "google": w.has("text=Continue with Google"), "email_link": w.has("text=Send me a sign-in link"),
        "privacy_link": w.has("a:has-text('Privacy')")})[1])
    w.step("consent", lambda: (w.click("text=Send me a sign-in link"), {
        "continue_disabled": pg.locator("#cGo").is_disabled()})[1])

    def consent_partial():
        pg.locator("#c1").check()
        a = pg.locator("#cGo").is_disabled()
        pg.locator("#c1").uncheck(); pg.locator("#c2").check()
        b = pg.locator("#cGo").is_disabled()
        return {"disabled_with_only_face": a, "disabled_with_only_terms": b,
                "separate_face_optional": not b}
    w.step("consent_partial", consent_partial)

    def consent_go():
        pg.locator("#c1").check(); pg.locator("#c2").check()
        w.click("#cGo")
        return {"screen_has_upload": "Upload a trip" in w.text()}
    w.step("consent_continue", consent_go)

    def upload_files():
        files = []
        for i in range(6):
            p = tmp / f"kid_{i}.jpg"; p.write_bytes(b"\xff\xd8\xff" + b"0" * 2000); files.append(str(p))
        big = tmp / "big_pano.jpg"
        if not big.exists():
            big.write_bytes(b"\xff\xd8\xff" + b"0" * 26_000_000)
        files.append(str(big))
        v = tmp / "clip.mp4"; v.write_bytes(b"0" * 1000); files.append(str(v))
        d = tmp / "notes.pdf"; d.write_bytes(b"%PDF" + b"0" * 1000); files.append(str(d))
        pg.locator("#files").set_input_files(files)
        pg.wait_for_timeout(500)
        return {"checks": pg.locator("[data-label='File checks']").inner_text()}
    w.step("upload_file_checks", upload_files)
    w.step("upload_wait_estimate_scrolled", lambda: (pg.locator("[data-start]").scroll_into_view_if_needed(), None)[1])

    def start():
        w.click("[data-start]")
        pg.wait_for_timeout(3200)
        return {"progress": pg.locator("[data-label='Job status header']").inner_text()}
    w.step("job_progress", start)

    def albums():
        direct = pg.locator("[data-go='albums']").locator("visible=true").count()
        if not direct:  # phone album chrome has no Albums link; use the back arrow
            w.click("[data-hback]")
        w.click("[data-go='albums']")
        return {"albums_link_visible_on_job_page": direct, "private_note": "Private to you" in w.text()}
    w.step("albums_list", albums)

    def open_album():
        w.click("[data-open='tatras']")
        return {"tier_buttons": pg.locator("[data-label='Size switch'] button").all_inner_texts()}
    w.step("album_best_n", open_album)
    w.step("best_10", lambda: (w.click("[data-tier='10']"), None)[1])
    w.step("best_all", lambda: (w.click("[data-tier='all']"), None)[1])
    w.step("reasons_on", lambda: (w.click("[data-tier='30']"), w.click("[data-reasons]"),
                                  {"why_visible": pg.locator(".why").first.is_visible()})[2])
    w.step("scenes_tab", lambda: {"scenes_tab": w.has("[data-tab='scenes']"),
                                  "scene_headers": pg.locator(".scene h3").all_inner_texts()[:5]})

    def full_view():
        w.click(".ph[data-photo]")
        t = w.text()
        return {"2048": "2048" in t, "report": w.has("[data-report]"), "remove": w.has("[data-remove]"),
                "download": "Download" in t}
    w.step("full_view", full_view)

    def people():
        w.click("[data-closelb]")
        w.click("[data-tab='people']")
        t = w.text()
        return {"merge": "Merge" in t, "not_a_person": "Not a person" in t or "not a person" in t,
                "smaller_groups": "Smaller groups" in t or "Needs a look" in t, "select": w.has("[data-selmode]")}
    w.step("people_list", people)

    def rename():
        w.click("[data-person]")
        pg.locator("#rn").fill("Daughter")
        w.click("#renameForm button")
        return {"name_now": pg.locator("#pname").inner_text(), "merge_here": "Merge" in w.text(),
                "pmenu": w.has("[data-pmenu]")}
    w.step("rename_person", rename)

    def dev_view():
        w.click("[data-avmenu]")
        w.click(".menu button:has-text('Developer view')")
        pg.wait_for_timeout(300)
        return {"dev_tab": w.has("[data-tab='dev']"), "left_out_tab": w.has("[data-tab='leftout']")}
    w.step("developer_view", dev_view)

    def album_menu():
        w.click("[data-amenu]")
        items = pg.locator(".menu button").all_inner_texts()
        return {"menu": items}
    w.step("album_menu", album_menu)

    def rerun():
        w.click(".menu button:has-text('Choose again')")
        pg.wait_for_timeout(300)
        return {"drawer": w.has(".drawer"), "text_has_style": "style" in w.text().lower()}
    w.step("rerun_with_style", rerun)

    def delete_album():
        w.click("[data-amenu]")
        w.click(".menu button:has-text('Delete album')")
        return {"modal": pg.locator(".modal").inner_text()}
    w.step("delete_album_modal", delete_album)

    def delete_confirm():
        pg.locator("#typed").fill("High Tatras")
        w.click("#okb")
        pg.wait_for_timeout(400)
        t = w.text()
        return {"tatras_still_listed": "High Tatras" in t, "restore_btn": "Restore" in t,
                "deleted_section": "Deleted" in t or "deleted" in t}
    w.step("delete_album_after", delete_confirm)

    w.step("restore_search", lambda: {"restore_anywhere": w.has("text=Restore"),
                                      "trash": w.has("text=Recently deleted")})

    def account():
        w.click("[data-go='account']") if w.has("[data-go='account']") else (w.click("[data-avmenu]"), w.click(".menu button:has-text('Account')"))
        return {"limits": pg.locator("[data-label=\"This month's limits\"]").inner_text(),
                "keep": pg.locator("[data-label='What we keep']").inner_text()}
    w.step("account_limits", account)
    w.step("account_bottom", lambda: (pg.locator("[data-delacct]").scroll_into_view_if_needed(), None)[1])

    def del_all():
        w.click("[data-delacct]")
        m = pg.locator(".modal").inner_text()
        pg.locator("#typed").fill("delete")
        lower_ok = not pg.locator("#okb").is_disabled()
        pg.locator("#typed").fill("DELETE")
        return {"modal": m, "lowercase_accepted": lower_ok}
    w.step("delete_everything_modal", del_all)
    w.step("delete_everything_done", lambda: (w.click("#okb"), pg.wait_for_timeout(500),
                                              {"after": w.text()[:300]})[2])

    def how():
        pg.goto(MOCK + "#how")
        pg.wait_for_timeout(500)
        return {"privacy_block": "Privacy in four lines" in w.text()}
    w.step("how_it_works", how)
    w.step("how_privacy_scrolled", lambda: (pg.locator("[data-label='Privacy summary']").scroll_into_view_if_needed(), None)[1])

    def privacy_page():
        pg.goto(MOCK + "#privacy")
        pg.wait_for_timeout(500)
        return {"landed_on": w.text()[:120]}
    w.step("privacy_page_url", privacy_page)


def signoff_pass(w):
    pg = w.page
    pg.goto(SIGNOFF)
    pg.wait_for_timeout(800)
    pg.locator("#mocks").scroll_into_view_if_needed()
    w.step("signoff_mocks", lambda: {"text": pg.locator("#mocks").inner_text()})
    figs = pg.locator("#mocks figure")
    for i in range(figs.count()):
        figs.nth(i).screenshot(path=str(OUT / f"{w.tag}_mockfig_{i + 1}.png"))


ONLY = None  # set to a tuple of device tags to run a subset


def main():
    tmp = OUT / "_fake_uploads"
    tmp.mkdir(exist_ok=True)
    report = {}
    with sync_playwright() as p:
        b = p.chromium.launch()
        devices = {
            "phone": dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2),
            "laptop": dict(viewport={"width": 1400, "height": 900}),
            # same phone size without mobile emulation = what the page looks like once it has a viewport meta tag
            "phonefit": dict(viewport={"width": 390, "height": 844}, has_touch=True, device_scale_factor=2),
        }
        for tag, opts in devices.items():
            if ONLY and tag not in ONLY:
                continue
            for kind, fn in [("stranger", stranger_pass), ("miriam", lambda w: miriam_pass(w, tmp)), ("signoff", signoff_pass)]:
                ctx = b.new_context(**opts)
                pg = ctx.new_page()
                errors = []
                pg.on("pageerror", lambda e, errors=errors: errors.append(str(e)[:200]))
                if kind != "signoff":
                    pg.goto(MOCK)
                    pg.wait_for_timeout(800)
                w = Walk(pg, f"{tag}_{kind}")
                fn(w)
                report[f"{tag}_{kind}"] = {"steps": w.steps, "page_errors": errors}
                ctx.close()
        b.close()
    name = "walk_log.json" if not ONLY else "walk_log_" + "_".join(ONLY) + ".json"
    (OUT / name).write_text(json.dumps(report, indent=1, ensure_ascii=True), encoding="utf-8")
    log.info("done -> %s", OUT / "walk_log.json")


if __name__ == "__main__":
    main()
