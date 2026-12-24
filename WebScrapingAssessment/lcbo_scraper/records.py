from dataclasses import dataclass, fields
from typing import ClassVar


@dataclass(frozen=True)
class WineRecord:
    HEADERS: ClassVar[tuple[str, ...]] = (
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

    name: str
    price: float | None = None
    rating: float | None = None
    description: str | None = None
    flavor: str | None = None
    sweetness: int | None = None
    body: int | None = None
    intensity: int | None = None
    tannins: int | None = None
    release_date: str | None = None
    alcohol: str | None = None
    made_in: str | None = None
    made_by: str | None = None
    sugar_content: str | None = None
    varietal: str | None = None

    def to_row(self) -> list:
        return [getattr(self, field.name) for field in fields(self)]


@dataclass(frozen=True)
class StoreAvailability:
    HEADERS: ClassVar[tuple[str, ...]] = ("Wine", "City", "Address", "Quantity")

    wine: str
    city: str
    address: str
    quantity: int

    def to_row(self) -> list:
        return [getattr(self, field.name) for field in fields(self)]
