import json
from collections.abc import Iterator
from contextlib import contextmanager

from playwright.sync_api import Page, Playwright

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


@contextmanager
def browser_session(playwright: Playwright, *, headless: bool = False) -> Iterator[Page]:
    browser = playwright.chromium.launch(channel="chrome", headless=headless)
    try:
        context = browser.new_context()
        context.add_init_script(PRESET_STORE_SCRIPT)
        context.set_default_navigation_timeout(NAVIGATION_TIMEOUT_MS)
        context.set_default_timeout(CONTENT_TIMEOUT_MS)
        yield context.new_page()
    finally:
        browser.close()
