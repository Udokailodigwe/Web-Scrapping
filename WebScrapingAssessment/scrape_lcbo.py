import argparse
import logging
import sys
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from lcbo_scraper.browser import browser_session
from lcbo_scraper.pipeline import run

DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent / "output"
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape LCBO red wines and their store availability."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="folder for the output files (default: %(default)s)",
    )
    parser.add_argument("--limit", type=int, help="only scrape the first N wines")
    parser.add_argument(
        "--max-pages",
        type=int,
        default=1,
        help="listing pages to load with 'Load More', 48 wines each (default: %(default)s)",
    )
    return parser.parse_args(argv)


def configure_logging(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format=LOG_FORMAT,
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(
                output_dir / "scrape.log", mode="w", encoding="utf-8", delay=True
            ),
        ],
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    configure_logging(args.output_dir)

    try:
        with sync_playwright() as playwright, browser_session(playwright) as page:
            paths = run(
                page, output_dir=args.output_dir, limit=args.limit, max_pages=args.max_pages
            )
    except PlaywrightError as error:
        print(f"STOP: browser error ({error.message})", file=sys.stderr)
        return 1

    for path in paths:
        print(f"Saved {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
