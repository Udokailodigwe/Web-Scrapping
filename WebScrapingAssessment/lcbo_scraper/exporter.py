import csv
from collections.abc import Iterable, Sequence
from pathlib import Path

from lcbo_scraper.records import StoreAvailability, WineRecord

EXCEL_FILENAME = "wine_data.xlsx"
WINE_SHEET = "Wine List"
STORE_SHEET = "Store Ref"
WINES_CSV = "wines.csv"
AVAILABILITY_CSV = "availability.csv"

Record = WineRecord | StoreAvailability


def export(
    wines: Sequence[WineRecord], stores: Sequence[StoreAvailability], output_dir: Path
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    # openpyxl is optional: without it the assessment asks for two CSV files instead.
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        return write_csv(wines, stores, output_dir)
    return [write_excel(wines, stores, output_dir)]


def write_excel(
    wines: Sequence[WineRecord], stores: Sequence[StoreAvailability], output_dir: Path
) -> Path:
    from openpyxl import Workbook

    workbook = Workbook()
    wine_sheet = workbook.active
    wine_sheet.title = WINE_SHEET
    _fill_sheet(wine_sheet, WineRecord.HEADERS, wines)
    _fill_sheet(workbook.create_sheet(STORE_SHEET), StoreAvailability.HEADERS, stores)

    path = output_dir / EXCEL_FILENAME
    workbook.save(path)
    return path


def write_csv(
    wines: Sequence[WineRecord], stores: Sequence[StoreAvailability], output_dir: Path
) -> list[Path]:
    wines_path = output_dir / WINES_CSV
    availability_path = output_dir / AVAILABILITY_CSV
    _write_csv_file(wines_path, WineRecord.HEADERS, wines)
    _write_csv_file(availability_path, StoreAvailability.HEADERS, stores)
    return [wines_path, availability_path]


def _fill_sheet(sheet, headers: Sequence[str], records: Iterable[Record]) -> None:
    sheet.append(list(headers))
    for record in records:
        sheet.append(record.to_row())


def _write_csv_file(path: Path, headers: Sequence[str], records: Iterable[Record]) -> None:
    # utf-8-sig adds a byte-order mark so Excel opens accented names correctly.
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(headers)
        writer.writerows(record.to_row() for record in records)
