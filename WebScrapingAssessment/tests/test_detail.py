import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from lcbo_scraper.browser import browser_session
from lcbo_scraper.detail import (
    DETAIL_READY_SELECTOR,
    DetailParseError,
    parse_wine_detail,
    scrape_wine_detail,
)

DETAIL_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "detail.html"
PRODUCT_URL = "https://www.lcbo.com/en/jackson-triggs-cabernet-sauvignon-331025"
NAME_ONLY = '<span itemprop="name">Test Red</span>'


def row(label, value="", aria_label=None):
    aria = f' aria-label="{aria_label}"' if aria_label else ""
    return f'<li><div class="label">{label}</div><div class="value"{aria}>{value}</div></li>'


@pytest.fixture(scope="module")
def fixture_record():
    return parse_wine_detail(DETAIL_FIXTURE.read_text(encoding="utf-8"))


class TestParseWineDetailFixture:
    @pytest.mark.parametrize(
        "field, expected",
        [
            ("name", "Jackson-Triggs Cabernet Sauvignon"),
            ("price", 21.95),
            ("rating", 4.2),
            ("flavor", "Berry, Licorice, Bread"),
            ("sweetness", 2),
            ("body", 2),
            ("intensity", 2),
            ("tannins", 2),
            ("release_date", None),
            ("alcohol", "12.5%"),
            ("made_in", "Ontario, Canada"),
            ("made_by", "Jackson-Triggs"),
            ("sugar_content", "8 g/L"),
            ("varietal", "Cabernet Sauvignon"),
        ],
    )
    def test_reads_field(self, fixture_record, field, expected):
        assert getattr(fixture_record, field) == expected

    def test_reads_tasting_note_as_description(self, fixture_record):
        assert fixture_record.description.startswith("From Jackson-Triggs' popular")


class TestParseWineDetailEdgeCases:
    def test_missing_fields_become_none(self):
        record = parse_wine_detail(NAME_ONLY)
        assert record.name == "Test Red"
        assert record.to_row()[1:] == [None] * 14

    def test_page_without_name_raises(self):
        with pytest.raises(DetailParseError):
            parse_wine_detail("<html><body></body></html>")

    def test_non_numeric_price_becomes_none(self):
        html = NAME_ONLY + '<span data-price-type="finalPrice" data-price-amount="N/A"></span>'
        assert parse_wine_detail(html).price is None

    def test_reads_dot_count_from_aria_label(self):
        html = NAME_ONLY + row("Tannins", aria_label="Tannins - 4 out of 5")
        assert parse_wine_detail(html).tannins == 4

    def test_first_occurrence_of_a_row_wins(self):
        html = NAME_ONLY + row("Made In", "France") + row("Made In", "Italy")
        assert parse_wine_detail(html).made_in == "France"


class TestScrapeWineDetail:
    @pytest.fixture
    def page(self):
        page = MagicMock()
        page.content.return_value = NAME_ONLY
        return page

    def test_opens_product_url(self, page):
        scrape_wine_detail(page, PRODUCT_URL)
        assert page.goto.call_args.args[0] == PRODUCT_URL

    def test_waits_for_details_before_reading_page(self, page):
        scrape_wine_detail(page, PRODUCT_URL)
        assert page.locator.call_args_list[0].args[0] == DETAIL_READY_SELECTOR
        calls = [name for name, _, _ in page.mock_calls]
        assert calls.index("locator().first.wait_for") < calls.index("content")

    def test_returns_record_when_rating_never_appears(self, page):
        page.locator.return_value.first.wait_for.side_effect = [
            None,
            PlaywrightTimeoutError("rating did not load"),
        ]
        record = scrape_wine_detail(page, PRODUCT_URL)
        assert record.name == "Test Red"
        assert record.rating is None


@pytest.mark.skipif(
    not os.environ.get("LCBO_LIVE"),
    reason="set LCBO_LIVE=1 to run against lcbo.com",
)
def test_live_detail_page_parses():
    with sync_playwright() as playwright, browser_session(playwright) as page:
        record = scrape_wine_detail(page, PRODUCT_URL)
    assert record.name
    assert isinstance(record.price, float)
