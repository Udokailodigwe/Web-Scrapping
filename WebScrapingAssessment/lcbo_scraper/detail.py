import re
from contextlib import suppress

from bs4 import BeautifulSoup, Tag
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from lcbo_scraper.records import WineRecord

DOTS_PATTERN = re.compile(r"([0-5]) out of 5")
DETAIL_READY_SELECTOR = "#moredetail"
RATING_SELECTOR = "[itemprop='ratingValue']"
RATING_TIMEOUT_MS = 5_000


class DetailParseError(Exception):
    """A detail page did not contain enough data to build a WineRecord."""


def parse_wine_detail(html: str) -> WineRecord:
    soup = BeautifulSoup(html, "html.parser")
    name = _text(soup.select_one("[itemprop='name']"))
    if not name:
        raise DetailParseError("detail page has no wine name")

    rows = _label_value_rows(soup)
    price = soup.select_one("[data-price-type='finalPrice']")
    return WineRecord(
        name=name,
        price=_to_float(price.get("data-price-amount") if price else None),
        rating=_to_float(_text(soup.select_one(RATING_SELECTOR))),
        description=_text(soup.select_one(".testing_note")),
        flavor=_text(rows.get("Flavours")),
        sweetness=_dots(rows.get("Sweetness")),
        body=_dots(rows.get("Body")),
        intensity=_dots(rows.get("Flavour Intensity")),
        tannins=_dots(rows.get("Tannins")),
        release_date=_text(rows.get("Release Date")),
        alcohol=_text(rows.get("Alcohol/Vol")),
        made_in=_text(rows.get("Made In")),
        made_by=_text(rows.get("By")),
        sugar_content=_text(rows.get("Sugar Content")),
        varietal=_text(rows.get("Varietal")),
    )


def scrape_wine_detail(page: Page, url: str) -> WineRecord:
    page.goto(url, wait_until="domcontentloaded")
    page.locator(DETAIL_READY_SELECTOR).first.wait_for(state="attached")
    # Wines without reviews never render a rating; parse them with rating=None.
    with suppress(PlaywrightTimeoutError):
        page.locator(RATING_SELECTOR).first.wait_for(state="attached", timeout=RATING_TIMEOUT_MS)
    return parse_wine_detail(page.content())


def _label_value_rows(soup: BeautifulSoup) -> dict[str, Tag]:
    rows: dict[str, Tag] = {}
    for label in soup.select(".label"):
        key = _text(label)
        value = label.find_next_sibling(class_="value")
        if key and value is not None:
            rows.setdefault(key, value)
    return rows


def _text(element: Tag | None) -> str | None:
    if element is None:
        return None
    return " ".join(element.get_text(" ").split()) or None


def _dots(element: Tag | None) -> int | None:
    if element is None:
        return None
    match = DOTS_PATTERN.search(element.get("aria-label", ""))
    return int(match.group(1)) if match else None


def _to_float(value: str | None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
