from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from .forms import InventoryForm, StoreForm, WineFilterForm, WineForm
from .models import StoreWine, Wine

WINES_PER_PAGE = 10
FIX_ERRORS = "Please fix the errors below."


def wine_list(request):
    if request.method == "POST":
        form = WineForm(request.POST)
        if form.is_valid():
            wine = form.save()
            messages.success(request, f'Wine "{wine.name}" added.')
            return redirect("wines:list")
        messages.error(request, f"Wine not saved. {FIX_ERRORS}")
    else:
        form = WineForm()

    filter_form = WineFilterForm(request.GET)
    wines = filter_form.filter(Wine.objects.order_by("name"))
    paginator = Paginator(wines, WINES_PER_PAGE)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "wines/list.html",
        {"form": form, "filter_form": filter_form, "page_obj": page_obj},
    )


def wine_detail(request, wine_id):
    wine = get_object_or_404(Wine, id=wine_id)
    inventories = wine.inventories.select_related("store").order_by("store__name")
    return render(
        request, "wines/detail.html", {"wine": wine, "inventories": inventories}
    )


def store_create(request):
    if request.method == "POST":
        form = StoreForm(request.POST)
        if form.is_valid():
            store = form.save()
            messages.success(request, f'Store "{store.name}" created.')
            return redirect("wines:list")
        messages.error(request, f"Store not saved. {FIX_ERRORS}")
    else:
        form = StoreForm()

    return render(request, "stores/new.html", {"form": form})


def inventory_maintain(request):
    if request.method == "POST":
        form = InventoryForm(request.POST)
        if form.is_valid():
            inventory = form.save()
            messages.success(
                request,
                f"Inventory set: {inventory.wine.name} at {inventory.store.name}"
                f" = {inventory.quantity}.",
            )
            return redirect("inventory:maintain")
        messages.error(request, f"Inventory not saved. {FIX_ERRORS}")
    else:
        form = InventoryForm()

    inventories = StoreWine.objects.select_related("store", "wine").order_by(
        "store__name", "wine__name"
    )
    return render(
        request,
        "inventory/maintain.html",
        {"form": form, "inventories": inventories},
    )
