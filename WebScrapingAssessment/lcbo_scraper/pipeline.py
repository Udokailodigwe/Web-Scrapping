import logging
import time
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from lcbo_scraper.availability import find_availability_url, scrape_store_availability
from lcbo_scraper.detail import DetailParseError, scrape_wine_detail
from lcbo_scraper.exporter import export
from lcbo_scraper.listing import collect_product_urls
from lcbo_scraper.records import StoreAvailability, WineRecord
from lcbo_scraper.retry import with_retries

logger = logging.getLogger(__name__)

RETRY_DELAY_SECONDS = 2.0


def run(
    page: Page, output_dir: Path, limit: int | None = None, max_pages: int = 1
) -> list[Path]:
    start = time.perf_counter()
    logger.info("Loading listing (%d page(s))", max_pages)
    product_urls = with_retries(
        lambda: collect_product_urls(page, max_pages=max_pages),
        base_delay=RETRY_DELAY_SECONDS,
        description="Listing page",
    )[:limit]
    logger.info("Found %d wines to scrape", len(product_urls))

    wines: list[WineRecord] = []
    stores: list[StoreAvailability] = []
    for index, url in enumerate(product_urls, start=1):
        try:
            wine = with_retries(
                lambda: scrape_wine_detail(page, url),
                base_delay=RETRY_DELAY_SECONDS,
                description=url,
            )
        except (DetailParseError, PlaywrightError) as error:
            logger.warning("Skipping %s: %s", url, error)
            continue
        wines.append(wine)
        wine_stores = _scrape_stores(page, wine)
        stores.extend(wine_stores)
        logger.info(
            "[%d/%d] %s (%d stores)", index, len(product_urls), wine.name, len(wine_stores)
        )

    logger.info(
        "Done: %d wines, %d store rows, %d skipped in %.0fs",
        len(wines),
        len(stores),
        len(product_urls) - len(wines),
        time.perf_counter() - start,
    )
    return export(wines, stores, output_dir)


def _scrape_stores(page: Page, wine: WineRecord) -> list[StoreAvailability]:
    availability_url = find_availability_url(page.content())
    if availability_url is None:
        logger.warning("No store availability link for %s", wine.name)
        return []
    try:
        return with_retries(
            lambda: scrape_store_availability(page, availability_url, wine.name),
            base_delay=RETRY_DELAY_SECONDS,
            description=f"Store availability for {wine.name}",
        )
    except PlaywrightError as error:
        logger.warning("No store availability for %s: %s", wine.name, error)
        return []
