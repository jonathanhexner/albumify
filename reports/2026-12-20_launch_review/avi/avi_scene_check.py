from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 1400, "height": 900})
    p.goto("file:///D:/sim-bench-117/docs/project/website_mock.html#albums"); p.wait_for_timeout(500)
    p.click("[data-open=tatras]"); p.wait_for_timeout(300)
    for t in ["10", "30", "all"]:
        p.click(f"[data-tier='{t}']"); p.wait_for_timeout(200)
        print(t, p.locator(".scene").all_inner_texts())
    b.close()
