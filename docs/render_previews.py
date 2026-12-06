"""Optional developer tool: test the UI in Chromium and regenerate screenshots."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--chromium", default=None, help="Optional Chromium executable")
    args = parser.parse_args()
    docs = Path(__file__).resolve().parent
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, headless=True, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 1440, "height": 1120}, accept_downloads=True)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(args.url, wait_until="networkidle")
        expect(page.locator("#reviewed")).to_have_text("75")
        expect(page.locator("#precision")).to_have_text("61.3%")
        expect(page.get_by_role("link", name="Download queue CSV")).not_to_have_attribute("aria-disabled", "true")
        page.screenshot(path=docs / "dashboard-desktop.png", full_page=True)
        page.locator("#threshold").focus()
        page.keyboard.press("End")
        expect(page.locator("#reviewed")).to_have_text("0")
        expect(page.locator("#load")).to_contain_text("Manual policy")
        page.locator("#threshold").focus()
        page.keyboard.press("Home")
        page.locator("#budget").focus()
        page.keyboard.press("Home")
        expect(page.locator("#reviewed")).to_have_text("15")
        with page.expect_download() as download:
            page.get_by_role("link", name="Download queue CSV").click()
        assert download.value.suggested_filename == "synthetic_lead_review_queue.csv"
        assert len(download.value.path().read_text().splitlines()) == 16
        page.get_by_role("button", name="Use PSO cutoff").click()
        expect(page.locator("#load")).to_contain_text("PSO policy")
        assert not errors, errors
        mobile = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                                  device_scale_factor=2, has_touch=True)
        mobile.goto(args.url, wait_until="networkidle")
        expect(mobile.locator("#reviewed")).to_have_text("75")
        assert mobile.locator("body").evaluate("(el) => el.scrollWidth === window.innerWidth")
        mobile.screenshot(path=docs / "dashboard-mobile.png", full_page=True)
        print("PASS: desktop and mobile rendering, live control changes, PSO reset, CSV download")

if __name__ == "__main__":
    main()

