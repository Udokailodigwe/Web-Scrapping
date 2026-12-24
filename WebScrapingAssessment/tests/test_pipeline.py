import logging
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

import scrape_lcbo
from lcbo_scraper import pipeline
from lcbo_scraper.detail import DetailParseError
from lcbo_scraper.records import StoreAvailability, WineRecord

URLS = [
    "https://www.lcbo.com/en/red-one-1",
    "https://www.lcbo.com/en/red-two-2",
    "https://www.lcbo.com/en/red-three-3",
]


class FakeSite:
    """Stands in for the listing, detail, availability and export steps."""

    def __init__(self, monkeypatch):
        self.calls = []
        self.detail_errors = {}
        self.flaky_details = {}
        self.flaky_availability = {}
        self.failing_availability = set()
        self.missing_links = set()
        self.exported = None
        self.max_pages = None
        self._current_url = None
        for name in (
            "collect_product_urls",
            "scrape_wine_detail",
            "find_availability_url",
            "scrape_store_availability",
            "export",
        ):
            monkeypatch.setattr(pipeline, name, getattr(self, name))
        monkeypatch.setattr(pipeline, "RETRY_DELAY_SECONDS", 0)

    def collect_product_urls(self, page, max_pages):
        self.calls.append("listing")
        self.max_pages = max_pages
        return list(URLS)

    def scrape_wine_detail(self, page, url):
        self.calls.append(f"detail {url}")
        if url in self.detail_errors:
            raise self.detail_errors[url]
        if self.flaky_details.get(url, 0) > 0:
            self.flaky_details[url] -= 1
            raise PlaywrightTimeoutError("details did not load")
        self._current_url = url
        return WineRecord(name=f"Wine {url[-1]}")

    def find_availability_url(self, html):
        if self._current_url in self.missing_links:
            return None
        return f"{self._current_url}/stores"

    def scrape_store_availability(self, page, url, wine):
        self.calls.append(f"availability {wine}")
        if self._current_url in self.failing_availability:
            raise PlaywrightTimeoutError("stores table did not load")
        if self.flaky_availability.get(self._current_url, 0) > 0:
            self.flaky_availability[self._current_url] -= 1
            raise PlaywrightTimeoutError("stores table did not load")
        return [StoreAvailability(wine, "Toronto", "Queens Quay, 2 Cooper Street", 5)]

    def export(self, wines, stores, output_dir):
        self.calls.append("export")
        self.exported = (wines, stores, output_dir)
        return [output_dir / "wine_data.xlsx"]

    @property
    def wine_names(self):
        return [wine.name for wine in self.exported[0]]

    @property
    def store_wines(self):
        return [store.wine for store in self.exported[1]]


@pytest.fixture
def site(monkeypatch):
    return FakeSite(monkeypatch)


class TestRun:
    def test_runs_steps_in_order(self, site, tmp_path):
        pipeline.run(MagicMock(), tmp_path)
        assert site.calls == [
            "listing",
            f"detail {URLS[0]}",
            "availability Wine 1",
            f"detail {URLS[1]}",
            "availability Wine 2",
            f"detail {URLS[2]}",
            "availability Wine 3",
            "export",
        ]

    def test_exports_every_wine_and_its_stores(self, site, tmp_path):
        pipeline.run(MagicMock(), tmp_path)
        assert site.wine_names == ["Wine 1", "Wine 2", "Wine 3"]
        assert site.store_wines == ["Wine 1", "Wine 2", "Wine 3"]
        assert site.exported[2] == tmp_path

    def test_returns_exported_paths(self, site, tmp_path):
        assert pipeline.run(MagicMock(), tmp_path) == [tmp_path / "wine_data.xlsx"]

    @pytest.mark.parametrize(
        "error",
        [DetailParseError("no wine name"), PlaywrightTimeoutError("details did not load")],
    )
    def test_skips_wine_whose_detail_page_fails(self, site, tmp_path, caplog, error):
        site.detail_errors[URLS[0]] = error
        with caplog.at_level(logging.WARNING):
            pipeline.run(MagicMock(), tmp_path)
        assert site.wine_names == ["Wine 2", "Wine 3"]
        assert URLS[0] in caplog.text

    def test_keeps_wine_without_stores_when_availability_fails(self, site, tmp_path, caplog):
        site.failing_availability.add(URLS[0])
        with caplog.at_level(logging.WARNING):
            pipeline.run(MagicMock(), tmp_path)
        assert site.wine_names == ["Wine 1", "Wine 2", "Wine 3"]
        assert site.store_wines == ["Wine 2", "Wine 3"]
        assert "Wine 1" in caplog.text

    def test_keeps_wine_without_stores_when_availability_link_is_missing(
        self, site, tmp_path, caplog
    ):
        site.missing_links.add(URLS[0])
        with caplog.at_level(logging.WARNING):
            pipeline.run(MagicMock(), tmp_path)
        assert site.wine_names == ["Wine 1", "Wine 2", "Wine 3"]
        assert site.store_wines == ["Wine 2", "Wine 3"]
        assert "Wine 1" in caplog.text

    def test_limit_scrapes_only_the_first_wines(self, site, tmp_path):
        pipeline.run(MagicMock(), tmp_path, limit=2)
        assert site.wine_names == ["Wine 1", "Wine 2"]

    def test_retries_detail_page_that_times_out_once(self, site, tmp_path):
        site.flaky_details[URLS[0]] = 1
        pipeline.run(MagicMock(), tmp_path)
        assert site.calls.count(f"detail {URLS[0]}") == 2
        assert site.wine_names == ["Wine 1", "Wine 2", "Wine 3"]

    def test_retries_availability_page_that_times_out_once(self, site, tmp_path):
        site.flaky_availability[URLS[0]] = 1
        pipeline.run(MagicMock(), tmp_path)
        assert site.calls.count("availability Wine 1") == 2
        assert site.store_wines == ["Wine 1", "Wine 2", "Wine 3"]

    def test_gives_up_on_detail_page_after_three_attempts(self, site, tmp_path):
        site.detail_errors[URLS[0]] = PlaywrightTimeoutError("details did not load")
        pipeline.run(MagicMock(), tmp_path)
        assert site.calls.count(f"detail {URLS[0]}") == 3
        assert site.wine_names == ["Wine 2", "Wine 3"]

    def test_does_not_retry_detail_page_without_wine_name(self, site, tmp_path):
        site.detail_errors[URLS[0]] = DetailParseError("no wine name")
        pipeline.run(MagicMock(), tmp_path)
        assert site.calls.count(f"detail {URLS[0]}") == 1

    def test_logs_store_count_for_each_wine(self, site, tmp_path, caplog):
        with caplog.at_level(logging.INFO):
            pipeline.run(MagicMock(), tmp_path)
        assert "[1/3] Wine 1 (1 stores)" in caplog.text

    def test_logs_summary_at_the_end(self, site, tmp_path, caplog):
        site.detail_errors[URLS[0]] = DetailParseError("no wine name")
        with caplog.at_level(logging.INFO):
            pipeline.run(MagicMock(), tmp_path)
        assert "Done: 2 wines, 2 store rows, 1 skipped" in caplog.text

    def test_loads_one_listing_page_by_default(self, site, tmp_path):
        pipeline.run(MagicMock(), tmp_path)
        assert site.max_pages == 1

    def test_passes_max_pages_to_listing(self, site, tmp_path):
        pipeline.run(MagicMock(), tmp_path, max_pages=3)
        assert site.max_pages == 3


class TestMain:
    @pytest.fixture
    def fake_run(self, monkeypatch):
        fake_run = MagicMock(
            side_effect=lambda page, output_dir, limit, max_pages: [output_dir / "wine_data.xlsx"]
        )
        monkeypatch.setattr(scrape_lcbo, "sync_playwright", MagicMock())
        monkeypatch.setattr(scrape_lcbo, "browser_session", MagicMock())
        monkeypatch.setattr(scrape_lcbo, "run", fake_run)
        return fake_run

    def test_passes_options_to_pipeline_and_reports_saved_files(
        self, fake_run, tmp_path, capsys
    ):
        exit_code = scrape_lcbo.main(
            ["--output-dir", str(tmp_path), "--limit", "2", "--max-pages", "3"]
        )
        assert exit_code == 0
        assert fake_run.call_args.kwargs == {"output_dir": tmp_path, "limit": 2, "max_pages": 3}
        assert str(tmp_path / "wine_data.xlsx") in capsys.readouterr().out

    def test_loads_one_listing_page_by_default(self, fake_run, tmp_path):
        scrape_lcbo.main(["--output-dir", str(tmp_path)])
        assert fake_run.call_args.kwargs["max_pages"] == 1

    def test_stops_with_exit_code_1_when_browser_fails(self, fake_run, tmp_path, capsys):
        fake_run.side_effect = PlaywrightError("listing did not load")
        exit_code = scrape_lcbo.main(["--output-dir", str(tmp_path)])
        assert exit_code == 1
        assert "STOP:" in capsys.readouterr().err
