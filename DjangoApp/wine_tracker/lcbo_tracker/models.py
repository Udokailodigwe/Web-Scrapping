import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class Wine(models.Model):
    class Type(models.TextChoices):
        RED = "red", "Red"
        WHITE = "white", "White"
        ROSE = "rose", "Rose"
        SPECIALTY = "specialty", "Specialty"

    class Sweetness(models.TextChoices):
        DRY = "dry", "Dry"
        OFF_DRY = "off-dry", "Off-dry"
        SWEET = "sweet", "Sweet"
        VERY_SWEET = "very-sweet", "Very sweet"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    manufacturer = models.CharField(max_length=200)
    type = models.CharField(max_length=20, choices=Type.choices)
    is_vintage = models.BooleanField(default=False)
    sweetness = models.CharField(max_length=20, choices=Sweetness.choices)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    def __str__(self):
        return self.name


class Store(models.Model):
    id = models.AutoField(primary_key=True)
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=300)

    def __str__(self):
        return self.name


class StoreWine(models.Model):
    id = models.AutoField(primary_key=True)
    store = models.ForeignKey(
        Store, on_delete=models.CASCADE, related_name="inventories"
    )
    wine = models.ForeignKey(
        Wine, on_delete=models.CASCADE, related_name="inventories"
    )
    quantity = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["store", "wine"], name="unique_store_wine"
            ),
        ]

    def __str__(self):
        return f"{self.store} – {self.wine}"
