from decimal import Decimal

from django import forms
from django.db.models import Q

from .models import Store, StoreWine, Wine

VINTAGE_PRICE_THRESHOLD = Decimal("30.00")


class WineForm(forms.ModelForm):
    class Meta:
        model = Wine
        fields = ["name", "manufacturer", "type", "is_vintage", "sweetness", "price"]

    def clean(self):
        cleaned_data = super().clean()
        price = cleaned_data.get("price")
        is_vintage = cleaned_data.get("is_vintage")

        if price is not None and price > VINTAGE_PRICE_THRESHOLD and not is_vintage:
            self.add_error(
                "is_vintage",
                "Wines priced over $30.00 must be marked as vintage.",
            )

        return cleaned_data


class WineFilterForm(forms.Form):
    ALL = [("", "All")]
    VINTAGE_CHOICES = ALL + [("yes", "Yes"), ("no", "No")]

    q = forms.CharField(required=False, label="Search")
    type = forms.ChoiceField(required=False, choices=ALL + Wine.Type.choices)
    sweetness = forms.ChoiceField(
        required=False, choices=ALL + Wine.Sweetness.choices
    )
    vintage = forms.ChoiceField(required=False, choices=VINTAGE_CHOICES)

    def __init__(self, *args, **kwargs):
        # The wine list page also renders WineForm, which has "type" and
        # "sweetness" fields; a distinct auto_id avoids duplicate HTML ids.
        kwargs.setdefault("auto_id", "filter_%s")
        super().__init__(*args, **kwargs)

    def active_filters(self):
        if not self.is_bound:
            return {}
        self.is_valid()
        return {key: value for key, value in self.cleaned_data.items() if value}

    def filter(self, queryset):
        filters = self.active_filters()
        if "q" in filters:
            queryset = queryset.filter(
                Q(name__icontains=filters["q"])
                | Q(manufacturer__icontains=filters["q"])
            )
        if "type" in filters:
            queryset = queryset.filter(type=filters["type"])
        if "sweetness" in filters:
            queryset = queryset.filter(sweetness=filters["sweetness"])
        if "vintage" in filters:
            queryset = queryset.filter(is_vintage=filters["vintage"] == "yes")
        return queryset


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ["name", "address"]


class InventoryForm(forms.Form):
    store = forms.ModelChoiceField(queryset=Store.objects.all())
    wine = forms.ModelChoiceField(queryset=Wine.objects.all())
    quantity = forms.IntegerField(min_value=0)

    def save(self):
        if not self.is_valid():
            raise ValueError("Cannot save an invalid inventory form.")
        inventory, _ = StoreWine.objects.update_or_create(
            store=self.cleaned_data["store"],
            wine=self.cleaned_data["wine"],
            defaults={"quantity": self.cleaned_data["quantity"]},
        )
        return inventory
