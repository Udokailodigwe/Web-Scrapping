from decimal import Decimal

import factory

from lcbo_tracker.models import Store, StoreWine, Wine


class WineFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Wine

    name = factory.Sequence(lambda n: f"Wine {n}")
    manufacturer = "Antinori"
    type = Wine.Type.RED
    sweetness = Wine.Sweetness.DRY
    price = Decimal("22.95")


class StoreFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Store

    name = factory.Sequence(lambda n: f"Store {n}")
    address = "15 Cooper Street, Toronto, ON"


class StoreWineFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = StoreWine

    store = factory.SubFactory(StoreFactory)
    wine = factory.SubFactory(WineFactory)
    quantity = 12


def wine_form_data(**overrides):
    return factory.build(dict, FACTORY_CLASS=WineFactory, **overrides)


def store_form_data(**overrides):
    return factory.build(dict, FACTORY_CLASS=StoreFactory, **overrides)


def inventory_form_data(store=None, wine=None, **overrides):
    data = {
        "store": (store or StoreFactory()).pk,
        "wine": (wine or WineFactory()).pk,
        "quantity": 5,
    }
    data.update(overrides)
    return data
