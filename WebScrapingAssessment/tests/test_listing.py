import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from playwright.sync_api import sync_playwright

from lcbo_scraper.browser import browser_session
from lcbo_scraper.listing import (
    CARD_LINK_SELECTOR,
    LISTING_URL,
    LOAD_MORE_SELECTOR,
    collect_product_urls,
    extract_product_urls,
)

LISTING_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "listing.html"
FIRST_PRODUCT_URL = "https://www.lcbo.com/en/jackson-triggs-cabernet-sauvignon-331025"


def card_link(href):
    return f'<a class="CoveoResultLink" href="{href}">Wine</a>'


@pytest.fixture(scope="module")
def fixture_urls():
    return extract_product_urls(LISTING_FIXTURE.read_text(encoding="utf-8"))


class TestExtractProductUrls:
    def test_finds_every_product_on_listing_page(self, fixture_urls):
        assert len(fixture_urls) == 48
        assert len(set(fixture_urls)) == 48

    def test_keeps_page_order(self, fixture_urls):
        assert fixture_urls[0] == FIRST_PRODUCT_URL

    def test_strips_query_and_fragment_and_removes_duplicates(self):
        html = (
            card_link(FIRST_PRODUCT_URL)
            + card_link(f"{FIRST_PRODUCT_URL}#review_section")
            + card_link(f"{FIRST_PRODUCT_URL}?ref=card")
        )
        assert extract_product_urls(html) == [FIRST_PRODUCT_URL]

    def test_ignores_links_that_are_not_products(self):
        html = card_link("https://www.lcbo.com/en/products/wine") + card_link(
            "https://www.example.com/en/some-wine-123"
        )
        assert extract_product_urls(html) == []

    def test_ignores_anchors_without_result_link_class(self):
        html = f'<a class="nav-link" href="{FIRST_PRODUCT_URL}">Wine</a>'
        assert extract_product_urls(html) == []

    def test_returns_empty_list_when_page_has_no_cards(self):
        assert extract_product_urls("<html><body></body></html>") == []


class TestCollectProductUrls:
    @pytest.fixture
    def page(self):
        page = MagicMock()
        page.content.return_value = card_link(FIRST_PRODUCT_URL)
        return page

    def test_opens_listing_page(self, page):
        collect_product_urls(page)
        assert page.goto.call_args.args[0] == LISTING_URL

    def test_waits_for_cards_before_reading_page(self, page):
        collect_product_urls(page)
        page.locator.assert_called_with(CARD_LINK_SELECTOR)
        calls = [name for name, _, _ in page.mock_calls]
        assert calls.index("locator().first.wait_for") < calls.index("content")

    def test_returns_urls_found_in_page(self, page):
        assert collect_product_urls(page) == [FIRST_PRODUCT_URL]


class TestCollectProductUrlsPagination:
    @pytest.fixture
    def page(self):
        page = MagicMock()
        page.content.return_value = card_link(FIRST_PRODUCT_URL)
        page.load_more = MagicMock()
        page.load_more.is_visible.return_value = True
        cards = MagicMock()
        page.locator.side_effect = lambda selector: (
            page.load_more if selector == LOAD_MORE_SELECTOR else cards
        )
        return page

    def test_single_page_never_clicks_load_more(self, page):
        collect_product_urls(page, max_pages=1)
        page.load_more.click.assert_not_called()

    def test_clicks_load_more_once_per_extra_page(self, page):
        collect_product_urls(page, max_pages=3)
        assert page.load_more.click.call_count == 2

    def test_waits_for_new_cards_after_each_click(self, page):
        collect_product_urls(page, max_pages=3)
        assert page.wait_for_function.call_count == 2

    def test_stops_when_load_more_disappears(self, page):
        page.load_more.is_visible.side_effect = [True, False]
        collect_product_urls(page, max_pages=5)
        assert page.load_more.click.call_count == 1


@pytest.mark.skipif(
    not os.environ.get("LCBO_LIVE"),
    reason="set LCBO_LIVE=1 to run against lcbo.com",
)
def test_live_listing_has_product_urls():
    with sync_playwright() as playwright, browser_session(playwright) as page:
        assert collect_product_urls(page)


@pytest.mark.skipif(
    not os.environ.get("LCBO_LIVE"),
    reason="set LCBO_LIVE=1 to run against lcbo.com",
)
def test_live_load_more_adds_products():
    with sync_playwright() as playwright, browser_session(playwright) as page:
        assert len(collect_product_urls(page, max_pages=2)) > 48
