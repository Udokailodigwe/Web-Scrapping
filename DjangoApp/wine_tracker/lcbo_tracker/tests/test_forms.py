from decimal import Decimal

import pytest

from lcbo_tracker.forms import InventoryForm, StoreForm, WineForm
from lcbo_tracker.models import Store, StoreWine, Wine
from lcbo_tracker.tests.factories import (
    StoreFactory,
    StoreWineFactory,
    WineFactory,
    inventory_form_data,
    store_form_data,
    wine_form_data,
)

pytestmark = pytest.mark.django_db


def assert_form_error(form, field):
    assert not form.is_valid()
    assert field in form.errors


class TestWineForm:
    def test_valid_data_is_valid_and_saves(self):
        form = WineForm(data=wine_form_data(price="22.95"))
        assert form.is_valid(), form.errors
        wine = form.save()
        assert Wine.objects.count() == 1
        assert wine.price == Decimal("22.95")
        assert wine.is_vintage is False

    def test_exposes_editable_fields_only(self):
        assert list(WineForm().fields) == [
            "name",
            "manufacturer",
            "type",
            "is_vintage",
            "sweetness",
            "price",
        ]

    @pytest.mark.parametrize(
        "field", ["name", "manufacturer", "type", "sweetness", "price"]
    )
    def test_required_field_missing_is_invalid(self, field):
        data = wine_form_data()
        del data[field]
        assert_form_error(WineForm(data=data), field)

    def test_is_vintage_is_optional(self):
        form = WineForm(data=wine_form_data())
        assert form.is_valid(), form.errors
        assert form.cleaned_data["is_vintage"] is False

    @pytest.mark.parametrize(
        "field, value",
        [("type", "blue"), ("sweetness", "salty"), ("price", "-0.01")],
    )
    def test_model_field_rules_surface_through_form(self, field, value):
        assert_form_error(WineForm(data=wine_form_data(**{field: value})), field)

    def test_price_over_30_without_vintage_is_invalid(self):
        assert_form_error(WineForm(data=wine_form_data(price="30.01")), "is_vintage")
        assert Wine.objects.count() == 0

    def test_price_over_30_with_vintage_is_valid(self):
        form = WineForm(data=wine_form_data(price="30.01", is_vintage="on"))
        assert form.is_valid(), form.errors

    def test_price_of_exactly_30_without_vintage_is_valid(self):
        form = WineForm(data=wine_form_data(price="30.00"))
        assert form.is_valid(), form.errors

    def test_invalid_form_cannot_be_saved(self):
        form = WineForm(data=wine_form_data(price="30.01"))
        with pytest.raises(ValueError):
            form.save()
        assert Wine.objects.count() == 0


class TestStoreForm:
    def test_valid_data_is_valid_and_saves(self):
        form = StoreForm(data=store_form_data(name="Queens Quay"))
        assert form.is_valid(), form.errors
        store = form.save()
        assert Store.objects.count() == 1
        assert store.name == "Queens Quay"

    def test_exposes_editable_fields_only(self):
        assert list(StoreForm().fields) == ["name", "address"]

    @pytest.mark.parametrize("field", ["name", "address"])
    def test_required_field_missing_is_invalid(self, field):
        data = store_form_data()
        del data[field]
        assert_form_error(StoreForm(data=data), field)

    @pytest.mark.parametrize("field, max_length", [("name", 200), ("address", 300)])
    def test_field_at_max_length_is_valid(self, field, max_length):
        form = StoreForm(data=store_form_data(**{field: "x" * max_length}))
        assert form.is_valid(), form.errors

    @pytest.mark.parametrize("field, max_length", [("name", 200), ("address", 300)])
    def test_field_over_max_length_is_invalid(self, field, max_length):
        form = StoreForm(data=store_form_data(**{field: "x" * (max_length + 1)}))
        assert_form_error(form, field)

    def test_invalid_form_cannot_be_saved(self):
        form = StoreForm(data=store_form_data(name=""))
        with pytest.raises(ValueError):
            form.save()
        assert Store.objects.count() == 0


class TestInventoryForm:
    def test_exposes_store_wine_and_quantity(self):
        assert list(InventoryForm().fields) == ["store", "wine", "quantity"]

    def test_store_and_wine_choices_list_existing_records(self):
        store, wine = StoreFactory(), WineFactory()
        form = InventoryForm()
        assert store in form.fields["store"].queryset
        assert wine in form.fields["wine"].queryset

    def test_new_pair_is_created(self):
        store, wine = StoreFactory(), WineFactory()
        form = InventoryForm(data=inventory_form_data(store, wine, quantity=7))
        assert form.is_valid(), form.errors
        inventory = form.save()
        assert StoreWine.objects.count() == 1
        assert (inventory.store, inventory.wine, inventory.quantity) == (store, wine, 7)

    def test_existing_pair_is_updated_not_duplicated(self):
        existing = StoreWineFactory(quantity=12)
        form = InventoryForm(
            data=inventory_form_data(existing.store, existing.wine, quantity=30)
        )
        assert form.is_valid(), form.errors
        inventory = form.save()
        assert StoreWine.objects.count() == 1
        assert inventory.pk == existing.pk
        existing.refresh_from_db()
        assert existing.quantity == 30

    def test_quantity_of_zero_is_valid(self):
        form = InventoryForm(data=inventory_form_data(quantity=0))
        assert form.is_valid(), form.errors

    @pytest.mark.parametrize("quantity", [-1, "abc"])
    def test_invalid_quantity_is_rejected(self, quantity):
        assert_form_error(
            InventoryForm(data=inventory_form_data(quantity=quantity)), "quantity"
        )

    def test_invalid_quantity_does_not_change_existing_record(self):
        existing = StoreWineFactory(quantity=12)
        form = InventoryForm(
            data=inventory_form_data(existing.store, existing.wine, quantity=-1)
        )
        assert not form.is_valid()
        existing.refresh_from_db()
        assert existing.quantity == 12

    @pytest.mark.parametrize("field", ["store", "wine", "quantity"])
    def test_required_field_missing_is_invalid(self, field):
        data = inventory_form_data()
        del data[field]
        assert_form_error(InventoryForm(data=data), field)

    def test_unknown_store_is_rejected(self):
        data = inventory_form_data()
        data["store"] = 999999
        assert_form_error(InventoryForm(data=data), "store")

    def test_invalid_form_cannot_be_saved(self):
        form = InventoryForm(data=inventory_form_data(quantity=-1))
        with pytest.raises(ValueError):
            form.save()
        assert StoreWine.objects.count() == 0
