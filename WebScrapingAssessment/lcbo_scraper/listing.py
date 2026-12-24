import re
from html.parser import HTMLParser

from playwright.sync_api import Page

LISTING_URL = (
    "https://www.lcbo.com/en/products/wine/red-wine"
    "#t=clp-products-wine-red_wine&sort=relevancy&layout=card"
)
RESULT_LINK_CLASS = "CoveoResultLink"
CARD_LINK_SELECTOR = f".CoveoResultList a.{RESULT_LINK_CLASS}[href]"
LOAD_MORE_SELECTOR = "#loadMore"
MORE_CARDS_SCRIPT = "([selector, count]) => document.querySelectorAll(selector).length > count"
PRODUCT_URL_PATTERN = re.compile(r"https://www\.lcbo\.com/en/[a-z0-9-]+-\d+")


class _ResultLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        href = attributes.get("href")
        if RESULT_LINK_CLASS in classes and href:
            self.hrefs.append(href)


def extract_product_urls(html: str) -> list[str]:
    parser = _ResultLinkParser()
    parser.feed(html)
    parser.close()

    cleaned = (href.split("#")[0].split("?")[0].rstrip("/") for href in parser.hrefs)
    return list(dict.fromkeys(url for url in cleaned if PRODUCT_URL_PATTERN.fullmatch(url)))


def collect_product_urls(page: Page, max_pages: int = 1) -> list[str]:
    page.goto(LISTING_URL, wait_until="domcontentloaded")
    page.locator(CARD_LINK_SELECTOR).first.wait_for(state="attached")

    for _ in range(max_pages - 1):
        load_more = page.locator(LOAD_MORE_SELECTOR)
        if not load_more.is_visible():
            break
        card_count = page.locator(CARD_LINK_SELECTOR).count()
        load_more.click()
        page.wait_for_function(MORE_CARDS_SCRIPT, arg=[CARD_LINK_SELECTOR, card_count])

    return extract_product_urls(page.content())
