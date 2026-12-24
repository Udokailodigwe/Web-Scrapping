# Utilis Technical Assessment

Two independent Python projects that share one virtual environment and one `requirements.txt`.

| Project | What it does | Docs |
|---|---|---|
| **Wine Tracker** (Django) | Web app to manage wines, stores and per-store inventory | [DjangoApp/README.md](DjangoApp/README.md) |
| **LCBO Red Wine Scraper** (Playwright) | Scrapes LCBO red wines and their store availability into Excel | [WebScrapingAssessment/README.md](WebScrapingAssessment/README.md) |

The original assessment briefs are in [django_readme.md](django_readme.md) and [web_scrape_readme.md](web_scrape_readme.md).

## Quick start

From the repository root (Python 3.12+):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
playwright install chrome      # only needed for the scraper
```

## Run all tests

```powershell
python -m pytest -q
```

Live tests against lcbo.com are skipped unless `LCBO_LIVE=1` is set (see the scraper README).

## Repository layout

```
.
├── DjangoApp/              # Wine Tracker Django project
├── WebScrapingAssessment/  # LCBO scraper
├── pytest.ini              # one test config for both projects
└── requirements.txt
```
