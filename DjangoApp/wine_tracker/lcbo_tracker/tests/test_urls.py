import uuid

import pytest
from django.urls import Resolver404, resolve, reverse

WINE_ID = uuid.uuid4()

ROUTES = [
    ("wines:list", {}, "/wines/"),
    ("wines:detail", {"wine_id": WINE_ID}, f"/wines/{WINE_ID}/"),
    ("stores:new", {}, "/stores/new/"),
    ("inventory:maintain", {}, "/inventory/"),
]


class TestUrls:
    @pytest.mark.parametrize("name, kwargs, path", ROUTES)
    def test_named_route_reverses_to_expected_path(self, name, kwargs, path):
        assert reverse(name, kwargs=kwargs) == path

    @pytest.mark.parametrize("name, kwargs, path", ROUTES)
    def test_path_resolves_to_named_route(self, name, kwargs, path):
        assert resolve(path).view_name == name

    def test_detail_route_passes_wine_id_as_uuid(self):
        match = resolve(f"/wines/{WINE_ID}/")
        assert match.kwargs == {"wine_id": WINE_ID}

    def test_detail_route_rejects_non_uuid(self):
        with pytest.raises(Resolver404):
            resolve("/wines/not-a-uuid/")

    def test_root_redirects_to_wine_list(self, client):
        response = client.get("/")
        assert response.status_code == 302
        assert response.url == "/wines/"
