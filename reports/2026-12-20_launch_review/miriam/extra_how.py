"""Extra pass: How it works + privacy reached by fresh load (hash routes only apply on load)."""
from pathlib import Path
from playwright.sync_api import sync_playwright
OUT = Path(__file__).resolve().parent
MOCK = "file:///D:/sim-bench-117/docs/project/website_mock.html"
with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, opts in {"phone": dict(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2),
                      "laptop": dict(viewport={"width": 1400, "height": 900})}.items():
        for route in ["how", "privacy", "consent"]:
            ctx = b.new_context(**opts); pg = ctx.new_page()
            pg.goto(MOCK + "#" + route); pg.wait_for_timeout(700)
            pg.screenshot(path=str(OUT / f"{tag}_extra_{route}.png"), full_page=True)
            print("=====", tag, route, "avatar=", pg.locator(".avatar").count())
            print(pg.evaluate("() => document.getElementById('app').innerText")[:1500])
            ctx.close()
        # welcome full page to look for footer / privacy / terms links
        ctx = b.new_context(**opts); pg = ctx.new_page(); pg.goto(MOCK); pg.wait_for_timeout(700)
        pg.screenshot(path=str(OUT / f"{tag}_extra_welcome_full.png"), full_page=True)
        print("===== welcome links:", pg.locator("#app a").all_inner_texts())
        ctx.close()
    b.close()
