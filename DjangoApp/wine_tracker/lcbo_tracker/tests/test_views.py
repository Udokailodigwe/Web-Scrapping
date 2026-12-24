import uuid
from decimal import Decimal

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse
from pytest_django.asserts import assertContains, assertNotContains, assertTemplateUsed

from lcbo_tracker.forms import InventoryForm, StoreForm, WineFilterForm, WineForm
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

WINE_LIST_URL = reverse("wines:list")
STORE_CREATE_URL = reverse("stores:new")
INVENTORY_URL = reverse("inventory:maintain")


class TestWineListView:
    def test_get_renders_list_template_with_base(self, client):
        response = client.get(WINE_LIST_URL)
        assert response.status_code == 200
        assertTemplateUsed(response, "wines/list.html")
        assertTemplateUsed(response, "base.html")

    def test_get_provides_empty_wine_form(self, client):
        form = client.get(WINE_LIST_URL).context["form"]
        assert isinstance(form, WineForm)
        assert not form.is_bound

    @pytest.mark.parametrize("page, expected_count", [(1, 10), (2, 10), (3, 5)])
    def test_wines_are_paginated_ten_per_page(self, client, page, expected_count):
        WineFactory.create_batch(25)
        response = client.get(WINE_LIST_URL, {"page": page})
        assert len(response.context["page_obj"]) == expected_count

    def test_out_of_range_page_shows_last_page(self, client):
        WineFactory.create_batch(25)
        page_obj = client.get(WINE_LIST_URL, {"page": 99}).context["page_obj"]
        assert page_obj.number == 3

    def test_non_numeric_page_shows_first_page(self, client):
        WineFactory.create_batch(25)
        page_obj = client.get(WINE_LIST_URL, {"page": "abc"}).context["page_obj"]
        assert page_obj.number == 1

    def test_wines_are_ordered_by_name(self, client):
        for name in ["Merlot", "Cabernet", "Shiraz"]:
            WineFactory(name=name)
        page_obj = client.get(WINE_LIST_URL).context["page_obj"]
        assert [wine.name for wine in page_obj] == ["Cabernet", "Merlot", "Shiraz"]

    def test_each_wine_links_to_its_detail_page(self, client):
        wine = WineFactory()
        response = client.get(WINE_LIST_URL)
        assertContains(response, reverse("wines:detail", kwargs={"wine_id": wine.id}))

    def test_page_has_create_store_button(self, client):
        response = client.get(WINE_LIST_URL)
        assertContains(response, reverse("stores:new"))
        assertContains(response, "Create Store")

    def test_valid_post_creates_wine_and_redirects_to_list(self, client):
        response = client.post(WINE_LIST_URL, wine_form_data())
        assert response.status_code == 302
        assert response.url == WINE_LIST_URL
        assert Wine.objects.count() == 1

    def test_redirect_after_post_shows_clean_form_and_new_wine(self, client):
        response = client.post(
            WINE_LIST_URL, wine_form_data(name="Antinori Peppoli"), follow=True
        )
        assert not response.context["form"].is_bound
        assertContains(response, "Antinori Peppoli")

    def test_invalid_post_rerenders_with_errors_and_saves_nothing(self, client):
        response = client.post(WINE_LIST_URL, wine_form_data(price="30.01"))
        assert response.status_code == 200
        assertTemplateUsed(response, "wines/list.html")
        assert "is_vintage" in response.context["form"].errors
        assert Wine.objects.count() == 0

    def test_invalid_post_still_shows_wine_list(self, client):
        WineFactory(name="Existing Wine")
        response = client.post(WINE_LIST_URL, wine_form_data(price="30.01"))
        assertContains(response, "Existing Wine")


def wine_detail_url(wine_id):
    return reverse("wines:detail", kwargs={"wine_id": wine_id})


class TestWineDetailView:
    def test_get_renders_detail_template_with_base(self, client):
        response = client.get(wine_detail_url(WineFactory().id))
        assert response.status_code == 200
        assertTemplateUsed(response, "wines/detail.html")
        assertTemplateUsed(response, "base.html")

    def test_context_contains_requested_wine(self, client):
        wine = WineFactory()
        response = client.get(wine_detail_url(wine.id))
        assert response.context["wine"] == wine

    def test_shows_wine_fields(self, client):
        wine = WineFactory(
            name="Peppoli Chianti",
            manufacturer="Antinori",
            type=Wine.Type.RED,
            sweetness=Wine.Sweetness.DRY,
            is_vintage=True,
            price=Decimal("22.95"),
        )
        response = client.get(wine_detail_url(wine.id))
        for text in ["Peppoli Chianti", "Antinori", "Red", "Dry", "Yes", "$22.95"]:
            assertContains(response, text)

    def test_shows_stores_carrying_the_wine_with_quantities(self, client):
        wine = WineFactory()
        StoreWineFactory(
            wine=wine,
            store=StoreFactory(name="Queens Quay", address="15 Cooper St"),
            quantity=137,
        )
        StoreWineFactory(
            wine=wine,
            store=StoreFactory(name="Salem Taunton", address="1979 Salem Rd"),
            quantity=248,
        )
        response = client.get(wine_detail_url(wine.id))
        for text in ["Queens Quay", "15 Cooper St", "Salem Taunton", "1979 Salem Rd"]:
            assertContains(response, text)
        assertContains(response, "<td>137</td>", html=True)
        assertContains(response, "<td>248</td>", html=True)

    def test_does_not_show_other_wines_inventories(self, client):
        wine = WineFactory()
        StoreWineFactory(store=StoreFactory(name="Unrelated Store"))
        response = client.get(wine_detail_url(wine.id))
        assertNotContains(response, "Unrelated Store")

    def test_inventories_are_ordered_by_store_name(self, client):
        wine = WineFactory()
        for name in ["Yonge", "Ajax", "Milton"]:
            StoreWineFactory(wine=wine, store=StoreFactory(name=name))
        inventories = client.get(wine_detail_url(wine.id)).context["inventories"]
        assert [inv.store.name for inv in inventories] == ["Ajax", "Milton", "Yonge"]

    def test_shows_message_when_no_store_carries_the_wine(self, client):
        response = client.get(wine_detail_url(WineFactory().id))
        assertContains(response, "No stores carry this wine yet.")

    def test_unknown_wine_returns_404(self, client):
        response = client.get(wine_detail_url(uuid.uuid4()))
        assert response.status_code == 404

    def test_store_data_is_loaded_without_extra_queries(
        self, client, django_assert_max_num_queries
    ):
        wine = WineFactory()
        StoreWineFactory.create_batch(5, wine=wine)
        with django_assert_max_num_queries(2):
            client.get(wine_detail_url(wine.id))


class TestStoreCreateView:
    def test_get_renders_store_template_with_base(self, client):
        response = client.get(STORE_CREATE_URL)
        assert response.status_code == 200
        assertTemplateUsed(response, "stores/new.html")
        assertTemplateUsed(response, "base.html")

    def test_get_provides_empty_store_form(self, client):
        form = client.get(STORE_CREATE_URL).context["form"]
        assert isinstance(form, StoreForm)
        assert not form.is_bound

    def test_get_renders_form_fields_and_submit_button(self, client):
        response = client.get(STORE_CREATE_URL)
        assertContains(response, 'name="name"')
        assertContains(response, 'name="address"')
        assertContains(response, "csrfmiddlewaretoken")
        assertContains(response, "Save store")

    def test_valid_post_creates_store_and_redirects_to_wine_list(self, client):
        response = client.post(
            STORE_CREATE_URL,
            store_form_data(name="Queens Quay", address="15 Cooper St"),
        )
        assert response.status_code == 302
        assert response.url == WINE_LIST_URL
        store = Store.objects.get()
        assert (store.name, store.address) == ("Queens Quay", "15 Cooper St")

    @pytest.mark.parametrize("field", ["name", "address"])
    def test_invalid_post_rerenders_with_errors_and_saves_nothing(self, client, field):
        response = client.post(STORE_CREATE_URL, store_form_data(**{field: ""}))
        assert response.status_code == 200
        assertTemplateUsed(response, "stores/new.html")
        assert field in response.context["form"].errors
        assert Store.objects.count() == 0

    def test_invalid_post_keeps_submitted_values(self, client):
        response = client.post(
            STORE_CREATE_URL, store_form_data(name="Queens Quay", address="")
        )
        assertContains(response, 'value="Queens Quay"')


class TestInventoryMaintainView:
    def test_get_renders_inventory_template_with_base(self, client):
        response = client.get(INVENTORY_URL)
        assert response.status_code == 200
        assertTemplateUsed(response, "inventory/maintain.html")
        assertTemplateUsed(response, "base.html")

    def test_get_provides_empty_inventory_form(self, client):
        form = client.get(INVENTORY_URL).context["form"]
        assert isinstance(form, InventoryForm)
        assert not form.is_bound

    def test_get_renders_form_fields_and_submit_button(self, client):
        response = client.get(INVENTORY_URL)
        assertContains(response, 'name="store"')
        assertContains(response, 'name="wine"')
        assertContains(response, 'name="quantity"')
        assertContains(response, "csrfmiddlewaretoken")
        assertContains(response, "Save inventory")

    def test_lists_current_inventory_with_store_wine_and_quantity(self, client):
        StoreWineFactory(
            store=StoreFactory(name="Queens Quay"),
            wine=WineFactory(name="Peppoli Chianti"),
            quantity=137,
        )
        response = client.get(INVENTORY_URL)
        assertContains(response, "<td>Queens Quay</td>", html=True)
        assertContains(response, "<td>Peppoli Chianti</td>", html=True)
        assertContains(response, "<td>137</td>", html=True)

    def test_inventory_is_ordered_by_store_then_wine_name(self, client):
        ajax, yonge = StoreFactory(name="Ajax"), StoreFactory(name="Yonge")
        merlot, cabernet = WineFactory(name="Merlot"), WineFactory(name="Cabernet")
        StoreWineFactory(store=yonge, wine=cabernet)
        StoreWineFactory(store=ajax, wine=merlot)
        StoreWineFactory(store=ajax, wine=cabernet)
        inventories = client.get(INVENTORY_URL).context["inventories"]
        assert [(inv.store.name, inv.wine.name) for inv in inventories] == [
            ("Ajax", "Cabernet"),
            ("Ajax", "Merlot"),
            ("Yonge", "Cabernet"),
        ]

    def test_shows_message_when_no_inventory_exists(self, client):
        response = client.get(INVENTORY_URL)
        assertContains(response, "No inventory yet.")

    def test_valid_post_creates_inventory_and_redirects(self, client):
        store, wine = StoreFactory(), WineFactory()
        response = client.post(
            INVENTORY_URL, inventory_form_data(store=store, wine=wine, quantity=7)
        )
        assert response.status_code == 302
        assert response.url == INVENTORY_URL
        inventory = StoreWine.objects.get()
        assert (inventory.store, inventory.wine, inventory.quantity) == (store, wine, 7)

    def test_valid_post_for_existing_pair_updates_quantity(self, client):
        existing = StoreWineFactory(quantity=12)
        response = client.post(
            INVENTORY_URL,
            inventory_form_data(store=existing.store, wine=existing.wine, quantity=40),
        )
        assert response.status_code == 302
        assert StoreWine.objects.count() == 1
        existing.refresh_from_db()
        assert existing.quantity == 40

    def test_redirect_after_post_shows_clean_form_and_new_inventory(self, client):
        store = StoreFactory(name="Queens Quay")
        response = client.post(
            INVENTORY_URL, inventory_form_data(store=store), follow=True
        )
        assert not response.context["form"].is_bound
        assertContains(response, "<td>Queens Quay</td>", html=True)

    @pytest.mark.parametrize(
        "overrides, field",
        [
            ({"quantity": -1}, "quantity"),
            ({"quantity": ""}, "quantity"),
            ({"store": ""}, "store"),
            ({"wine": ""}, "wine"),
        ],
    )
    def test_invalid_post_rerenders_with_errors_and_saves_nothing(
        self, client, overrides, field
    ):
        response = client.post(INVENTORY_URL, {**inventory_form_data(), **overrides})
        assert response.status_code == 200
        assertTemplateUsed(response, "inventory/maintain.html")
        assert field in response.context["form"].errors
        assert StoreWine.objects.count() == 0

    def test_invalid_post_still_shows_inventory_list(self, client):
        StoreWineFactory(store=StoreFactory(name="Existing Store"))
        response = client.post(INVENTORY_URL, inventory_form_data(quantity=-1))
        assertContains(response, "<td>Existing Store</td>", html=True)

    def test_inventory_list_is_loaded_without_extra_queries(
        self, client, django_assert_max_num_queries
    ):
        StoreWineFactory.create_batch(5)
        with django_assert_max_num_queries(3):
            client.get(INVENTORY_URL)


def flash_messages(response):
    return [(message.tags, str(message)) for message in get_messages(response.wsgi_request)]


class TestFormMessages:
    def test_adding_a_wine_shows_success_message(self, client):
        response = client.post(
            WINE_LIST_URL, wine_form_data(name="Peppoli Chianti"), follow=True
        )
        assert flash_messages(response) == [("success", 'Wine "Peppoli Chianti" added.')]

    def test_invalid_wine_shows_error_message(self, client):
        response = client.post(WINE_LIST_URL, wine_form_data(price="30.01"))
        assert flash_messages(response) == [
            ("error", "Wine not saved. Please fix the errors below.")
        ]

    def test_creating_a_store_shows_success_message(self, client):
        response = client.post(
            STORE_CREATE_URL, store_form_data(name="Queens Quay"), follow=True
        )
        assert flash_messages(response) == [("success", 'Store "Queens Quay" created.')]

    def test_invalid_store_shows_error_message(self, client):
        response = client.post(STORE_CREATE_URL, store_form_data(name=""))
        assert flash_messages(response) == [
            ("error", "Store not saved. Please fix the errors below.")
        ]

    def test_setting_inventory_shows_success_message(self, client):
        store = StoreFactory(name="Queens Quay")
        wine = WineFactory(name="Peppoli Chianti")
        response = client.post(
            INVENTORY_URL,
            inventory_form_data(store=store, wine=wine, quantity=12),
            follow=True,
        )
        assert flash_messages(response) == [
            ("success", "Inventory set: Peppoli Chianti at Queens Quay = 12.")
        ]

    def test_invalid_inventory_shows_error_message(self, client):
        response = client.post(INVENTORY_URL, inventory_form_data(quantity=-1))
        assert flash_messages(response) == [
            ("error", "Inventory not saved. Please fix the errors below.")
        ]

    def test_messages_are_rendered_on_the_page(self, client):
        response = client.post(
            WINE_LIST_URL, wine_form_data(name="Peppoli Chianti"), follow=True
        )
        assertContains(response, 'class="message success"')
        assertContains(response, "Peppoli Chianti&quot; added.")


def wine_names(response):
    return [wine.name for wine in response.context["page_obj"]]


class TestWineListSearch:
    def test_search_matches_name_case_insensitively(self, client):
        WineFactory(name="Peppoli Chianti")
        WineFactory(name="Merlot")
        response = client.get(WINE_LIST_URL, {"q": "peppoli"})
        assert wine_names(response) == ["Peppoli Chianti"]

    def test_search_matches_manufacturer(self, client):
        WineFactory(name="Tignanello", manufacturer="Antinori")
        WineFactory(name="House Red", manufacturer="Gallo")
        response = client.get(WINE_LIST_URL, {"q": "gallo"})
        assert wine_names(response) == ["House Red"]

    @pytest.mark.parametrize(
        "params, matching, other",
        [
            ({"type": "white"}, {"type": Wine.Type.WHITE}, {"type": Wine.Type.RED}),
            (
                {"sweetness": "sweet"},
                {"sweetness": Wine.Sweetness.SWEET},
                {"sweetness": Wine.Sweetness.DRY},
            ),
            ({"vintage": "yes"}, {"is_vintage": True}, {"is_vintage": False}),
            ({"vintage": "no"}, {"is_vintage": False}, {"is_vintage": True}),
        ],
    )
    def test_each_filter_returns_only_matching_wines(
        self, client, params, matching, other
    ):
        WineFactory(name="Match", **matching)
        WineFactory(name="Other", **other)
        assert wine_names(client.get(WINE_LIST_URL, params)) == ["Match"]

    def test_filters_are_combined(self, client):
        WineFactory(name="Antinori Red", manufacturer="Antinori", type=Wine.Type.RED)
        WineFactory(name="Antinori White", manufacturer="Antinori", type=Wine.Type.WHITE)
        WineFactory(name="Gallo Red", manufacturer="Gallo", type=Wine.Type.RED)
        response = client.get(WINE_LIST_URL, {"q": "antinori", "type": "red"})
        assert wine_names(response) == ["Antinori Red"]

    def test_blank_filters_return_all_wines(self, client):
        WineFactory.create_batch(3)
        response = client.get(
            WINE_LIST_URL, {"q": "", "type": "", "sweetness": "", "vintage": ""}
        )
        assert len(wine_names(response)) == 3

    def test_invalid_choice_is_ignored(self, client):
        WineFactory.create_batch(3)
        response = client.get(WINE_LIST_URL, {"type": "beer"})
        assert response.status_code == 200
        assert len(wine_names(response)) == 3

    def test_pagination_applies_to_filtered_results(self, client):
        WineFactory.create_batch(15, type=Wine.Type.WHITE)
        WineFactory.create_batch(5, type=Wine.Type.RED)
        page_obj = client.get(
            WINE_LIST_URL, {"type": "white", "page": 2}
        ).context["page_obj"]
        assert page_obj.paginator.count == 15
        assert len(page_obj) == 5
        assert all(wine.type == Wine.Type.WHITE for wine in page_obj)

    def test_pagination_links_keep_filters(self, client):
        WineFactory.create_batch(15, type=Wine.Type.WHITE)
        response = client.get(WINE_LIST_URL, {"type": "white"})
        assertContains(response, 'href="?type=white&amp;page=2"')

    def test_no_matches_shows_message(self, client):
        WineFactory(name="Merlot")
        response = client.get(WINE_LIST_URL, {"q": "zzz"})
        assertContains(response, "No wines match your filters.")
        assertNotContains(response, "No wines yet.")

    def test_filter_form_keeps_submitted_values(self, client):
        response = client.get(WINE_LIST_URL, {"q": "antinori", "type": "red"})
        filter_form = response.context["filter_form"]
        assert isinstance(filter_form, WineFilterForm)
        assert filter_form["q"].value() == "antinori"
        assert filter_form["type"].value() == "red"
