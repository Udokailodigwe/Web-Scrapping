# Wine Tracker (Django)

A small Django app for tracking wines, LCBO stores, and how many bottles of each wine every store has.

- Add wines and browse them with search, filters and pagination
- View a wine with the stores that carry it
- Create stores and set per-store inventory
- Success/error messages on every form, and models registered in Django admin

## Setup

From the repository root (Python 3.12+):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

cd DjangoApp\wine_tracker
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000/. For the admin at `/admin/`, first run `python manage.py createsuperuser`.

## Run tests

From the repository root:

```powershell
python -m pytest DjangoApp -q
```

## App structure

```
DjangoApp/wine_tracker/
├── manage.py
├── wine_tracker/          # project settings and root URLs
└── lcbo_tracker/          # the app
    ├── models.py          # Wine, Store, StoreWine (inventory)
    ├── forms.py           # wine, store, inventory and filter forms
    ├── views.py           # wine list/detail, store create, inventory
    ├── urls.py
    ├── admin.py
    ├── templates/         # base layout + one template per page
    ├── static/            # style.css
    └── tests/             # pytest-django tests with factory_boy factories
```

| URL | Page |
|---|---|
| `/wines/` | Wine list, add wine, search and filters |
| `/wines/<id>/` | Wine detail with store inventory |
| `/stores/new/` | Create a store |
| `/inventory/` | Set and view inventory |
