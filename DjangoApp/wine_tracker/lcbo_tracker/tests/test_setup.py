from django.apps import apps


def test_lcbo_tracker_app_is_installed():
    assert apps.is_installed("lcbo_tracker")
