"""End-to-end journey in a real browser against a running server: python tools/browser_check.py http://localhost:8000 outdir"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

base, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
errors = []


def watch(page, label):
    page.on("pageerror", lambda e: errors.append(f"{label}: {e}"))
    page.on("console", lambda m: m.type == "error" and errors.append(f"{label}: {m.text}"))


def overflow(page):
    return page.evaluate("document.documentElement.scrollWidth - window.innerWidth")


with sync_playwright() as p:
    b = p.chromium.launch()
    for name, vp in (("mobile", {"width": 360, "height": 740}), ("desktop", {"width": 1366, "height": 800})):
        ctx = b.new_context(viewport=vp, accept_downloads=True)
        page = ctx.new_page()
        watch(page, name)
        page.goto(base + "/")
        page.wait_for_timeout(800)
        page.screenshot(path=out / f"{name}-home.png")
        page.locator("#themes").scroll_into_view_if_needed()
        page.wait_for_timeout(600)
        page.screenshot(path=out / f"{name}-themes.png")
        page.locator("[data-preview=cabin]").click()
        page.wait_for_timeout(500)
        assert page.locator("dialog").is_visible()
        page.locator("[data-close]").click()
        print(name, "home overflow", overflow(page))

        page.goto(base + "/create")
        page.evaluate("localStorage.clear()")
        page.reload()
        page.fill("#sender_name", "Rahul")
        page.fill("#recipient_name", "Ananya")
        page.locator("[data-suggest='1']").click()
        page.get_by_role("tab", name="2. Theme").click()
        page.locator("[data-theme-id=romantic]").click()
        page.get_by_role("tab", name="3. Style").click()
        page.select_option("#font", "dancing")
        page.locator("#color").fill("#fff2c0")
        page.get_by_text("Bottom", exact=True).click()
        page.get_by_text("Middle", exact=True).click()
        page.get_by_role("tab", name="4. Magic").click()
        page.locator("#music").check()
        page.locator("#music-test").click()
        page.locator("#music-test").click()
        page.wait_for_timeout(700)
        page.screenshot(path=out / f"{name}-studio.png")
        for mode in ("mobile", "desktop", "card"):
            page.locator(f".modes [data-mode={mode}]").click()
        page.locator("#full").click()
        page.locator("#exit-full").click()
        print(name, "studio overflow", overflow(page))
        page.locator(".create").click()
        page.wait_for_selector("#share:not([hidden])")
        link = page.input_value("#link")
        page.wait_for_timeout(500)
        page.screenshot(path=out / f"{name}-share.png", full_page=True)
        with page.expect_download() as dl:
            page.locator("#download").click()
        dl.value.save_as(out / f"{name}-download.png")
        assert page.get_attribute("#wa", "href").startswith("https://wa.me/?text=")

        other = b.new_context(viewport=vp).new_page()  # a different "browser": the recipient
        watch(other, name + "-recipient")
        other.goto(link)
        other.wait_for_timeout(600)
        other.screenshot(path=out / f"{name}-envelope.png")
        other.locator("#open-btn").click()
        other.wait_for_timeout(3500)
        other.screenshot(path=out / f"{name}-greeting.png")
        assert other.locator("#music-btn").is_visible()
        print(name, "greeting overflow", overflow(other), link)
        other.locator("#cta").click()
        other.wait_for_url("**/create?theme=romantic")
        ctx.close()

    # one picture of every theme with text on it
    page = b.new_page(viewport={"width": 1200, "height": 1200})
    watch(page, "themes")
    page.goto(base + "/create")
    page.evaluate("""() => { const B = window.BOOT; document.body.innerHTML = '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px">' +
      B.themes.map((t, i) => `<canvas data-thumb="${t.id}" data-sample="0" style="width:100%"></canvas>`).join('') + '</div>';
      Xmas.thumbs(document, B.themes, [{recipient_name:'Ananya', sender_name:'Rahul', message:B.suggestions[0], customisation:{}}], B.fonts); }""")
    page.wait_for_timeout(2500)
    page.screenshot(path=out / "all-themes.png", full_page=True)
    b.close()
print("errors:", errors or "none")
