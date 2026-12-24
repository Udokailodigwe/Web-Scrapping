import argparse
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Response
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

LISTING_URL = (
    "https://www.lcbo.com/en/products/wine/red-wine"
    "#t=clp-products-wine-red_wine&sort=relevancy&layout=card"
)
FIXTURES_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
SCREENSHOTS_DIR = FIXTURES_DIR / "screenshots"

PRODUCT_URL_PATTERN = re.compile(r"https://www\.lcbo\.com/en/[a-z0-9-]+-\d+/?")
BLOCK_MARKERS = (
    "access denied",
    "are you a robot",
    "request blocked",
    "verify you are human",
)

CARD_LINK_SELECTOR = ".CoveoResultList a.CoveoResultLink[href]"
DETAIL_READY_SELECTOR = "#moredetail"
AVAILABILITY_LINK_SELECTOR = "a[href*='storeinventory']"
AVAILABILITY_LINK_TEXT = re.compile("availability in all stores", re.IGNORECASE)
AVAILABILITY_ROW_SELECTOR = "#storesTable tbody .quantity_avail_txt"

NAVIGATION_TIMEOUT_MS = 30_000
CONTENT_TIMEOUT_MS = 15_000


DEFAULT_STORE = {
    "store-identifier": {
        "hasData": True,
        "storeIdentifier": "217",
        "storeEntityId": "217",
        "storeLanguage": "en",
    }
}
PRESET_STORE_SCRIPT = (
    "localStorage.setItem('lcbo-locator-storage', "
    f"{json.dumps(json.dumps(DEFAULT_STORE))});"
)


class CaptureError(Exception):
    """A page could not be captured as a trustworthy fixture."""


def ensure_success(response: Response | None, label: str) -> None:
    if response is None:
        raise CaptureError(f"{label}: no HTTP response")
    if response.status >= 400:
        raise CaptureError(f"{label}: HTTP {response.status}")


def ensure_not_blocked(html: str, label: str) -> None:
    lowered = html.lower()
    found = [marker for marker in BLOCK_MARKERS if marker in lowered]
    if found:
        raise CaptureError(f"{label}: page looks blocked (found {found})")


def navigate(page: Page, url: str, label: str) -> None:
    print(f"{label}: {url}")
    response = page.goto(url, wait_until="domcontentloaded")
    ensure_success(response, label)


def save_fixture(page: Page, name: str) -> None:
    html = page.content()
    ensure_not_blocked(html, name)

    FIXTURES_DIR.mkdir(parents=True, exist_ok=True)
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    (FIXTURES_DIR / f"{name}.html").write_text(html, encoding="utf-8")
    page.screenshot(path=str(SCREENSHOTS_DIR / f"{name}.png"))
    print(f"  saved {name}.html ({len(html):,} chars)")


def collect_product_urls(page: Page) -> list[str]:
    hrefs = page.locator(CARD_LINK_SELECTOR).evaluate_all(
        "links => links.map(link => link.href)"
    )
    urls = []
    seen = set()
    for href in hrefs:
        clean = href.split("?")[0].split("#")[0]
        if PRODUCT_URL_PATTERN.fullmatch(clean) and clean not in seen:
            seen.add(clean)
            urls.append(clean)
    return urls


def capture_listing(page: Page) -> list[str]:
    navigate(page, LISTING_URL, "listing")
    page.locator(CARD_LINK_SELECTOR).first.wait_for(
        state="attached", timeout=CONTENT_TIMEOUT_MS
    )

    product_urls = collect_product_urls(page)
    if not product_urls:
        raise CaptureError("listing: product cards loaded but no product URLs matched")

    save_fixture(page, "listing")
    print(f"  product URLs found: {len(product_urls)}")
    return product_urls


def capture_detail(page: Page, product_url: str) -> str:
    navigate(page, product_url, "detail")
    page.locator(DETAIL_READY_SELECTOR).first.wait_for(
        state="attached", timeout=CONTENT_TIMEOUT_MS
    )
    availability_link = page.locator(
        AVAILABILITY_LINK_SELECTOR, has_text=AVAILABILITY_LINK_TEXT
    ).first
    availability_link.wait_for(state="visible", timeout=CONTENT_TIMEOUT_MS)

    availability_url = availability_link.get_attribute("href")
    if not availability_url:
        raise CaptureError("detail: availability link has no href")

    save_fixture(page, "detail")
    return availability_url


def capture_availability(page: Page, availability_url: str) -> None:
    navigate(page, availability_url, "availability")
    page.locator(AVAILABILITY_ROW_SELECTOR).first.wait_for(
        state="attached", timeout=CONTENT_TIMEOUT_MS
    )
    save_fixture(page, "availability")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture LCBO pages as HTML fixtures.")
    parser.add_argument(
        "--headless", action="store_true", help="run Chrome without a window"
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=args.headless)
        context = browser.new_context(
            viewport={"width": 1366, "height": 900}, locale="en-CA"
        )
        context.add_init_script(PRESET_STORE_SCRIPT)
        context.set_default_navigation_timeout(NAVIGATION_TIMEOUT_MS)
        page = context.new_page()

        try:
            product_urls = capture_listing(page)
            availability_url = capture_detail(page, product_urls[0])
            capture_availability(page, availability_url)
        except CaptureError as error:
            print(f"STOP: {error}", file=sys.stderr)
            return 1
        except PlaywrightTimeoutError as error:
            print(
                f"STOP: timed out waiting for page content ({error.message})",
                file=sys.stderr,
            )
            return 1
        except PlaywrightError as error:
            print(f"STOP: browser error ({error.message})", file=sys.stderr)
            return 1
        finally:
            context.close()
            browser.close()

    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
