from django.contrib import admin

from .models import Store, StoreWine, Wine


@admin.register(Wine)
class WineAdmin(admin.ModelAdmin):
    list_display = ["name", "manufacturer", "type", "sweetness", "is_vintage", "price"]
    list_filter = ["type", "sweetness", "is_vintage"]
    search_fields = ["name", "manufacturer"]


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ["name", "address"]
    search_fields = ["name", "address"]


@admin.register(StoreWine)
class StoreWineAdmin(admin.ModelAdmin):
    list_display = ["store", "wine", "quantity"]
    list_select_related = ["store", "wine"]
    list_filter = ["store"]
    search_fields = ["store__name", "wine__name"]
