import codecs
import csv
import sys

import openpyxl
import pytest

from lcbo_scraper.exporter import export, write_csv, write_excel
from lcbo_scraper.records import StoreAvailability, WineRecord

WINE = WineRecord(
    name="Château Test Rouge",
    price=21.95,
    rating=4.2,
    sweetness=2,
    made_in="France",
)
STORE = StoreAvailability(
    wine="Château Test Rouge",
    city="Toronto",
    address="Queens Quay, 2 Cooper Street",
    quantity=5,
)


def sheet_rows(path, sheet_name):
    workbook = openpyxl.load_workbook(path)
    return list(workbook[sheet_name].iter_rows(values_only=True))


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.reader(file))


@pytest.fixture
def hide_openpyxl(monkeypatch):
    monkeypatch.setitem(sys.modules, "openpyxl", None)


class TestWriteExcel:
    def test_creates_workbook_with_wine_list_and_store_ref_sheets(self, tmp_path):
        path = write_excel([WINE], [STORE], tmp_path)
        assert path == tmp_path / "wine_data.xlsx"
        assert openpyxl.load_workbook(path).sheetnames == ["Wine List", "Store Ref"]

    def test_writes_headers_first(self, tmp_path):
        path = write_excel([WINE], [STORE], tmp_path)
        assert sheet_rows(path, "Wine List")[0] == WineRecord.HEADERS
        assert sheet_rows(path, "Store Ref")[0] == StoreAvailability.HEADERS

    def test_writes_one_row_per_record(self, tmp_path):
        path = write_excel([WINE], [STORE], tmp_path)
        assert sheet_rows(path, "Wine List")[1:] == [tuple(WINE.to_row())]
        assert sheet_rows(path, "Store Ref")[1:] == [tuple(STORE.to_row())]

    def test_writes_only_headers_when_there_are_no_records(self, tmp_path):
        path = write_excel([], [], tmp_path)
        assert sheet_rows(path, "Wine List") == [WineRecord.HEADERS]
        assert sheet_rows(path, "Store Ref") == [StoreAvailability.HEADERS]


class TestWriteCsv:
    def test_creates_wines_and_availability_files(self, tmp_path):
        paths = write_csv([WINE], [STORE], tmp_path)
        assert paths == [tmp_path / "wines.csv", tmp_path / "availability.csv"]

    def test_writes_headers_and_rows(self, tmp_path):
        wines_path, availability_path = write_csv([WINE], [STORE], tmp_path)
        wine_header, wine_row = csv_rows(wines_path)
        assert wine_header == list(WineRecord.HEADERS)
        assert wine_row[:3] == ["Château Test Rouge", "21.95", "4.2"]
        assert csv_rows(availability_path) == [
            list(StoreAvailability.HEADERS),
            ["Château Test Rouge", "Toronto", "Queens Quay, 2 Cooper Street", "5"],
        ]

    def test_marks_files_as_utf8_so_excel_shows_accents(self, tmp_path):
        for path in write_csv([WINE], [STORE], tmp_path):
            assert path.read_bytes().startswith(codecs.BOM_UTF8)


class TestExport:
    def test_writes_excel_when_openpyxl_is_available(self, tmp_path):
        assert export([WINE], [STORE], tmp_path) == [tmp_path / "wine_data.xlsx"]
        assert not list(tmp_path.glob("*.csv"))

    def test_falls_back_to_csv_when_openpyxl_is_missing(self, tmp_path, hide_openpyxl):
        paths = export([WINE], [STORE], tmp_path)
        assert paths == [tmp_path / "wines.csv", tmp_path / "availability.csv"]
        assert not (tmp_path / "wine_data.xlsx").exists()

    def test_creates_missing_output_folder(self, tmp_path):
        output_dir = tmp_path / "output"
        export([WINE], [STORE], output_dir)
        assert (output_dir / "wine_data.xlsx").exists()
