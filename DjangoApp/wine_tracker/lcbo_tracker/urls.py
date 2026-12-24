from django.urls import path

from . import views

wine_patterns = (
    [
        path("", views.wine_list, name="list"),
        path("<uuid:wine_id>/", views.wine_detail, name="detail"),
    ],
    "wines",
)

store_patterns = (
    [path("new/", views.store_create, name="new")],
    "stores",
)

inventory_patterns = (
    [path("", views.inventory_maintain, name="maintain")],
    "inventory",
)
