# LCBO Red Wine Scraper

Scrapes red wines from [lcbo.com](https://www.lcbo.com/en/products/wine/red-wine) with Playwright, visits each wine's detail and store availability pages, and saves the results to `output/wine_data.xlsx`:

- **Wine List**: name, price, rating, description, taste profile, alcohol, origin, maker, varietal, etc.
- **Store Ref**: wine, city, store address and quantity for every store that stocks it

If `openpyxl` is not installed, it falls back to `wines.csv` and `availability.csv`.

## Setup

From the repository root (Python 3.12+, Google Chrome installed):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chrome
```

## Run

```powershell
cd WebScrapingAssessment
python scrape_lcbo.py                 # first listing page (48 wines)
python scrape_lcbo.py --limit 5       # only the first 5 wines
python scrape_lcbo.py --max-pages 3   # click "Load More" for 144 wines
python scrape_lcbo.py --help
```

- A Chrome window opens while it runs, because LCBO blocks headless browsers.
- Progress is logged to the terminal and to `output/scrape.log`.
- Failed page loads are retried up to 3 times with backoff. A wine that still fails is skipped.
- A full first page takes about 4–5 minutes.

## Run tests

From the repository root:

```powershell
python -m pytest WebScrapingAssessment -q
```

Tests run offline against saved HTML in `tests/fixtures/`. To also run the live checks against lcbo.com:

```powershell
$env:LCBO_LIVE = "1"; python -m pytest WebScrapingAssessment -q
```

## App structure

```
WebScrapingAssessment/
├── scrape_lcbo.py         # CLI entry point
├── lcbo_scraper/
│   ├── browser.py         # Chrome session with store preset
│   ├── listing.py         # product URLs from the listing (+ Load More)
│   ├── detail.py          # wine detail page -> WineRecord
│   ├── availability.py    # store availability page -> StoreAvailability rows
│   ├── records.py         # WineRecord / StoreAvailability dataclasses
│   ├── retry.py           # retry with exponential backoff
│   ├── exporter.py        # Excel (or CSV) output
│   └── pipeline.py        # ties the steps together
├── tests/                 # pytest tests + HTML fixtures
└── tools/
    └── capture_fixtures.py  # refreshes the HTML fixtures from lcbo.com
```
