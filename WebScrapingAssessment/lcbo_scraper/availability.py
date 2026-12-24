from bs4 import BeautifulSoup, Tag
from playwright.sync_api import Page

from lcbo_scraper.records import StoreAvailability

AVAILABILITY_LINK_SELECTOR = "a[href*='storeinventory']"
AVAILABILITY_TABLE_SELECTOR = "#storesTable"
STORE_ROW_SELECTOR = f"{AVAILABILITY_TABLE_SELECTOR} tbody tr"


def find_availability_url(detail_html: str) -> str | None:
    link = BeautifulSoup(detail_html, "html.parser").select_one(AVAILABILITY_LINK_SELECTOR)
    if link is None:
        return None
    href = link.get("href")
    return href if isinstance(href, str) else None


def parse_store_availability(html: str, wine: str) -> list[StoreAvailability]:
    records: list[StoreAvailability] = []
    for row in BeautifulSoup(html, "html.parser").select(STORE_ROW_SELECTOR):
        city = _text(row.select_one(".city_txt"))
        address = ", ".join(
            part
            for part in (_text(row.select_one(".name_txt")), _text(row.select_one(".address_txt")))
            if part
        )
        quantity = _to_int(_text(row.select_one(".quantity_avail_txt")))
        if city and address and quantity is not None:
            records.append(StoreAvailability(wine, city, address, quantity))
    return records


def scrape_store_availability(page: Page, url: str, wine: str) -> list[StoreAvailability]:
    page.goto(url, wait_until="domcontentloaded")
    page.locator(AVAILABILITY_TABLE_SELECTOR).first.wait_for(state="attached")
    return parse_store_availability(page.content(), wine)


def _text(element: Tag | None) -> str | None:
    if element is None:
        return None
    return " ".join(element.get_text(" ").split()) or None


def _to_int(value: str | None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
