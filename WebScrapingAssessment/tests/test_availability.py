import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from playwright.sync_api import sync_playwright

from lcbo_scraper.availability import (
    AVAILABILITY_TABLE_SELECTOR,
    find_availability_url,
    parse_store_availability,
    scrape_store_availability,
)
from lcbo_scraper.browser import browser_session
from lcbo_scraper.detail import scrape_wine_detail
from lcbo_scraper.records import StoreAvailability

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
WINE = "Jackson-Triggs Cabernet Sauvignon"
PRODUCT_URL = "https://www.lcbo.com/en/jackson-triggs-cabernet-sauvignon-331025"
AVAILABILITY_URL = "https://www.lcbo.com/en/storeinventory/?sku=331025"


def store_row(city="Toronto", name="Queens Quay", street="2 Cooper Street", quantity="5"):
    return (
        f'<tr><td><p class="city_txt">{city}</p></td>'
        f'<td><p class="name_txt">{name}</p><p class="address_txt">{street}</p></td>'
        f'<td><p class="quantity_avail_txt">{quantity}</p></td></tr>'
    )


def stores_table(*rows):
    return f'<table id="storesTable"><tbody>{"".join(rows)}</tbody></table>'


@pytest.fixture(scope="module")
def fixture_records():
    html = (FIXTURES_DIR / "availability.html").read_text(encoding="utf-8")
    return parse_store_availability(html, WINE)


class TestParseStoreAvailabilityFixture:
    def test_reads_every_store_row(self, fixture_records):
        assert len(fixture_records) == 630

    def test_reads_first_store(self, fixture_records):
        assert fixture_records[0] == StoreAvailability(
            wine=WINE,
            city="Kitchener",
            address="King West & Victoria, 340 King Street West",
            quantity=12,
        )

    def test_quantities_are_integers(self, fixture_records):
        assert all(isinstance(record.quantity, int) for record in fixture_records)

    def test_every_row_carries_the_wine_name(self, fixture_records):
        assert {record.wine for record in fixture_records} == {WINE}


class TestParseStoreAvailabilityEdgeCases:
    def test_builds_address_from_store_name_and_street(self):
        records = parse_store_availability(stores_table(store_row()), WINE)
        assert records == [StoreAvailability(WINE, "Toronto", "Queens Quay, 2 Cooper Street", 5)]

    def test_skips_row_with_non_numeric_quantity(self):
        html = stores_table(store_row(quantity="N/A"), store_row(city="Ottawa"))
        assert [record.city for record in parse_store_availability(html, WINE)] == ["Ottawa"]

    def test_returns_empty_list_when_page_has_no_table(self):
        assert parse_store_availability("<html><body></body></html>", WINE) == []


class TestFindAvailabilityUrl:
    def test_finds_link_on_detail_page(self):
        html = (FIXTURES_DIR / "detail.html").read_text(encoding="utf-8")
        assert find_availability_url(html).startswith(AVAILABILITY_URL)

    def test_returns_none_when_page_has_no_link(self):
        assert find_availability_url("<html><body></body></html>") is None


class TestScrapeStoreAvailability:
    @pytest.fixture
    def page(self):
        page = MagicMock()
        page.content.return_value = stores_table(store_row())
        return page

    def test_opens_availability_url(self, page):
        scrape_store_availability(page, AVAILABILITY_URL, WINE)
        assert page.goto.call_args.args[0] == AVAILABILITY_URL

    def test_waits_for_table_before_reading_page(self, page):
        scrape_store_availability(page, AVAILABILITY_URL, WINE)
        page.locator.assert_called_with(AVAILABILITY_TABLE_SELECTOR)
        calls = [name for name, _, _ in page.mock_calls]
        assert calls.index("locator().first.wait_for") < calls.index("content")

    def test_returns_rows_found_in_page(self, page):
        records = scrape_store_availability(page, AVAILABILITY_URL, WINE)
        assert [record.city for record in records] == ["Toronto"]


@pytest.mark.skipif(
    not os.environ.get("LCBO_LIVE"),
    reason="set LCBO_LIVE=1 to run against lcbo.com",
)
def test_live_availability_from_detail_page():
    with sync_playwright() as playwright, browser_session(playwright) as page:
        wine = scrape_wine_detail(page, PRODUCT_URL)
        availability_url = find_availability_url(page.content())
        records = scrape_store_availability(page, availability_url, wine.name)
    assert records
