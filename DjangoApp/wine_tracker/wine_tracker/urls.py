"""
URL configuration for wine_tracker project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from lcbo_tracker.urls import inventory_patterns, store_patterns, wine_patterns

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="wines:list"), name="home"),
    path("admin/", admin.site.urls),
    path("wines/", include(wine_patterns)),
    path("stores/", include(store_patterns)),
    path("inventory/", include(inventory_patterns)),
]
