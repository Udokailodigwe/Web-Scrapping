import uuid
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction

from lcbo_tracker.models import Store, StoreWine, Wine
from lcbo_tracker.tests.factories import StoreFactory, StoreWineFactory, WineFactory

pytestmark = pytest.mark.django_db


def assert_invalid(instance, field):
    with pytest.raises(ValidationError) as exc:
        instance.full_clean()
    assert field in exc.value.message_dict


class TestWineModel:
    def test_valid_wine_passes_validation_and_saves(self):
        wine = WineFactory.build()
        wine.full_clean()
        wine.save()
        assert Wine.objects.count() == 1

    def test_id_is_auto_generated_uuid4(self):
        wine = WineFactory()
        assert isinstance(wine.id, uuid.UUID)
        assert wine.id.version == 4

    def test_each_wine_gets_a_unique_id(self):
        assert WineFactory().id != WineFactory().id

    @pytest.mark.parametrize("field", ["name", "manufacturer"])
    def test_text_field_is_required(self, field):
        assert_invalid(WineFactory.build(**{field: ""}), field)

    @pytest.mark.parametrize("field", ["name", "manufacturer"])
    def test_text_field_accepts_200_characters(self, field):
        WineFactory.build(**{field: "x" * 200}).full_clean()

    @pytest.mark.parametrize("field", ["name", "manufacturer"])
    def test_text_field_rejects_201_characters(self, field):
        assert_invalid(WineFactory.build(**{field: "x" * 201}), field)

    @pytest.mark.parametrize("value", ["red", "white", "rose", "specialty"])
    def test_type_accepts_allowed_choices(self, value):
        WineFactory.build(type=value).full_clean()

    def test_type_rejects_unknown_choice(self):
        assert_invalid(WineFactory.build(type="blue"), "type")

    @pytest.mark.parametrize("value", ["dry", "off-dry", "sweet", "very-sweet"])
    def test_sweetness_accepts_allowed_choices(self, value):
        WineFactory.build(sweetness=value).full_clean()

    def test_sweetness_rejects_unknown_choice(self):
        assert_invalid(WineFactory.build(sweetness="salty"), "sweetness")

    def test_is_vintage_defaults_to_false(self):
        assert Wine().is_vintage is False

    def test_price_of_zero_is_valid(self):
        WineFactory.build(price=Decimal("0.00")).full_clean()

    def test_negative_price_is_rejected(self):
        assert_invalid(WineFactory.build(price=Decimal("-0.01")), "price")

    def test_price_at_max_precision_is_valid(self):
        WineFactory.build(price=Decimal("999999.99")).full_clean()

    def test_price_with_three_decimal_places_is_rejected(self):
        assert_invalid(WineFactory.build(price=Decimal("1.999")), "price")

    def test_price_with_more_than_eight_digits_is_rejected(self):
        assert_invalid(WineFactory.build(price=Decimal("1234567.00")), "price")


class TestStoreModel:
    def test_valid_store_passes_validation_and_saves(self):
        store = StoreFactory.build()
        store.full_clean()
        store.save()
        assert Store.objects.count() == 1

    def test_pk_is_auto_field(self):
        assert Store._meta.pk.name == "id"
        assert Store._meta.pk.get_internal_type() == "AutoField"

    def test_id_is_auto_assigned_and_unique(self):
        first, second = StoreFactory(), StoreFactory()
        assert isinstance(first.id, int)
        assert first.id != second.id

    def test_name_is_required(self):
        assert_invalid(StoreFactory.build(name=""), "name")

    def test_name_accepts_200_characters(self):
        StoreFactory.build(name="x" * 200).full_clean()

    def test_name_rejects_201_characters(self):
        assert_invalid(StoreFactory.build(name="x" * 201), "name")

    def test_address_is_required(self):
        assert_invalid(StoreFactory.build(address=""), "address")

    def test_address_accepts_300_characters(self):
        StoreFactory.build(address="x" * 300).full_clean()

    def test_address_rejects_301_characters(self):
        assert_invalid(StoreFactory.build(address="x" * 301), "address")


class TestStoreWineModel:
    def test_valid_inventory_passes_validation_and_saves(self):
        inventory = StoreWineFactory.build(store=StoreFactory(), wine=WineFactory())
        inventory.full_clean()
        inventory.save()
        assert StoreWine.objects.count() == 1

    def test_pk_is_auto_field(self):
        assert StoreWine._meta.pk.name == "id"
        assert StoreWine._meta.pk.get_internal_type() == "AutoField"

    @pytest.mark.parametrize(
        "field, related_model",
        [("store", Store), ("wine", Wine)],
    )
    def test_foreign_key_targets_and_cascade(self, field, related_model):
        fk = StoreWine._meta.get_field(field)
        assert fk.related_model is related_model
        assert fk.remote_field.on_delete is models.CASCADE

    def test_store_is_required(self):
        inventory = StoreWineFactory.build(store=None, wine=WineFactory())
        assert_invalid(inventory, "store")

    def test_wine_is_required(self):
        inventory = StoreWineFactory.build(store=StoreFactory(), wine=None)
        assert_invalid(inventory, "wine")

    def test_deleting_wine_deletes_its_inventories(self):
        inventory = StoreWineFactory()
        inventory.wine.delete()
        assert StoreWine.objects.count() == 0

    def test_deleting_store_deletes_its_inventories(self):
        inventory = StoreWineFactory()
        inventory.store.delete()
        assert StoreWine.objects.count() == 0

    def test_wine_inventories_related_name(self):
        inventory = StoreWineFactory()
        assert list(inventory.wine.inventories.all()) == [inventory]

    def test_store_inventories_related_name(self):
        inventory = StoreWineFactory()
        assert list(inventory.store.inventories.all()) == [inventory]

    def test_quantity_is_positive_integer_field(self):
        field = StoreWine._meta.get_field("quantity")
        assert field.get_internal_type() == "PositiveIntegerField"

    def test_quantity_defaults_to_zero(self):
        assert StoreWine().quantity == 0

    def test_quantity_of_zero_is_valid(self):
        StoreWineFactory.build(
            store=StoreFactory(), wine=WineFactory(), quantity=0
        ).full_clean()

    def test_negative_quantity_is_rejected(self):
        inventory = StoreWineFactory.build(
            store=StoreFactory(), wine=WineFactory(), quantity=-1
        )
        assert_invalid(inventory, "quantity")

    def test_duplicate_pair_raises_integrity_error(self):
        existing = StoreWineFactory()
        with pytest.raises(IntegrityError), transaction.atomic():
            StoreWineFactory(store=existing.store, wine=existing.wine)

    def test_duplicate_pair_fails_validation(self):
        existing = StoreWineFactory()
        duplicate = StoreWineFactory.build(store=existing.store, wine=existing.wine)
        with pytest.raises(ValidationError):
            duplicate.full_clean()

    def test_same_wine_in_different_stores_is_allowed(self):
        wine = WineFactory()
        StoreWineFactory(wine=wine)
        StoreWineFactory(wine=wine)
        assert wine.inventories.count() == 2

    def test_same_store_with_different_wines_is_allowed(self):
        store = StoreFactory()
        StoreWineFactory(store=store)
        StoreWineFactory(store=store)
        assert store.inventories.count() == 2
