import os
from unittest.mock import MagicMock

import pytest
from playwright.sync_api import sync_playwright

from lcbo_scraper.browser import browser_session


@pytest.fixture
def playwright():
    return MagicMock()


def launched_browser(playwright):
    return playwright.chromium.launch.return_value


def created_context(playwright):
    return launched_browser(playwright).new_context.return_value


class TestBrowserSession:
    def test_launches_visible_chrome_by_default(self, playwright):
        with browser_session(playwright):
            pass
        playwright.chromium.launch.assert_called_once_with(channel="chrome", headless=False)

    def test_can_launch_headless(self, playwright):
        with browser_session(playwright, headless=True):
            pass
        playwright.chromium.launch.assert_called_once_with(channel="chrome", headless=True)

    def test_yields_page_from_context(self, playwright):
        with browser_session(playwright) as page:
            assert page is created_context(playwright).new_page.return_value

    def test_sets_default_timeouts(self, playwright):
        with browser_session(playwright):
            pass
        context = created_context(playwright)
        context.set_default_navigation_timeout.assert_called_once_with(30_000)
        context.set_default_timeout.assert_called_once_with(15_000)

    def test_presets_store_before_pages_load(self, playwright):
        with browser_session(playwright):
            pass
        script = created_context(playwright).add_init_script.call_args.args[0]
        assert "lcbo-locator-storage" in script
        assert "217" in script

    def test_closes_browser_on_exit(self, playwright):
        with browser_session(playwright):
            pass
        launched_browser(playwright).close.assert_called_once()

    def test_closes_browser_when_block_raises(self, playwright):
        with pytest.raises(RuntimeError):
            with browser_session(playwright):
                raise RuntimeError("scrape failed")
        launched_browser(playwright).close.assert_called_once()


@pytest.mark.skipif(
    not os.environ.get("LCBO_LIVE"),
    reason="set LCBO_LIVE=1 to run against lcbo.com",
)
def test_live_session_opens_lcbo():
    with sync_playwright() as playwright, browser_session(playwright) as page:
        page.goto("https://www.lcbo.com/en/")
        assert "LCBO" in page.title()
