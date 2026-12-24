import dataclasses
import subprocess
import sys
from pathlib import Path

import pytest

from lcbo_scraper.records import StoreAvailability, WineRecord

SCRAPER_ROOT = Path(__file__).resolve().parent.parent

WINE_LIST_HEADERS = (
    "Wine Name",
    "Price",
    "Rating",
    "Description",
    "Flavor",
    "Sweetness",
    "Body",
    "Intensity",
    "Tannins",
    "Release Date",
    "Alcohol/Vol",
    "Made In",
    "Made By",
    "Sugar Content",
    "Varietal",
)
STORE_REF_HEADERS = ("Wine", "City", "Address", "Quantity")


class TestWineRecord:
    def test_headers_match_wine_list_sheet(self):
        assert WineRecord.HEADERS == WINE_LIST_HEADERS

    def test_only_name_is_required(self):
        record = WineRecord(name="Jackson-Triggs Cabernet Sauvignon")
        optional_values = record.to_row()[1:]
        assert optional_values == [None] * (len(WINE_LIST_HEADERS) - 1)

    def test_to_row_returns_values_in_header_order(self):
        record = WineRecord(
            name="Jackson-Triggs Cabernet Sauvignon",
            price=21.95,
            rating=4.2,
            description="Fruit-forward Cabernet.",
            flavor="Black currant, cherry",
            sweetness=2,
            body=3,
            intensity=3,
            tannins=2,
            release_date="2024-01-01",
            alcohol="12.5%",
            made_in="Ontario, Canada",
            made_by="Jackson-Triggs",
            sugar_content="6 g/L",
            varietal="Cabernet Sauvignon",
        )
        assert record.to_row() == [
            "Jackson-Triggs Cabernet Sauvignon",
            21.95,
            4.2,
            "Fruit-forward Cabernet.",
            "Black currant, cherry",
            2,
            3,
            3,
            2,
            "2024-01-01",
            "12.5%",
            "Ontario, Canada",
            "Jackson-Triggs",
            "6 g/L",
            "Cabernet Sauvignon",
        ]

    def test_is_immutable(self):
        record = WineRecord(name="Jackson-Triggs Cabernet Sauvignon")
        with pytest.raises(dataclasses.FrozenInstanceError):
            record.price = 9.99


class TestStoreAvailability:
    def test_headers_match_store_ref_sheet(self):
        assert StoreAvailability.HEADERS == STORE_REF_HEADERS

    def test_to_row_returns_values_in_header_order(self):
        availability = StoreAvailability(
            wine="Jackson-Triggs Cabernet Sauvignon",
            city="Burlington",
            address="Fairview & Maple, 1235 Fairview Street",
            quantity=119,
        )
        assert availability.to_row() == [
            "Jackson-Triggs Cabernet Sauvignon",
            "Burlington",
            "Fairview & Maple, 1235 Fairview Street",
            119,
        ]

    def test_is_immutable(self):
        availability = StoreAvailability(
            wine="Jackson-Triggs Cabernet Sauvignon",
            city="Burlington",
            address="1235 Fairview Street",
            quantity=119,
        )
        with pytest.raises(dataclasses.FrozenInstanceError):
            availability.quantity = 0


def test_scrape_lcbo_script_runs():
    result = subprocess.run(
        [sys.executable, str(SCRAPER_ROOT / "scrape_lcbo.py"), "--help"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr
