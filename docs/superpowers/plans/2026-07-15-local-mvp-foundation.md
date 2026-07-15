# Local MVP Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a locally runnable Django foundation that stores typed offers, imports privacy-safe fixtures idempotently, and exposes a public list and detail page.

**Architecture:** A modular Django 5.2 LTS project separates source records, taxonomy, offers, fixture ingestion, and public presentation. SQLite provides an immediately runnable fixture-mode fallback on the current Windows machine; PostgreSQL remains the target database through environment-driven settings and the later container phase.

**Tech Stack:** Python 3.14, Django 5.2 LTS, PostgreSQL target/SQLite local fallback, pytest, pytest-django, HTML templates, vanilla CSS.

## Global Constraints

- The application starts non-commercially and locally.
- Do not access Reddit in this phase; use only fictional fixtures.
- Do not store Reddit usernames, raw documents, images, exact addresses, phone numbers, email addresses, customer numbers, exact postcodes, or coordinates.
- One offer has one main category, optional subcategory, zero or more items, and zero or more price lines.
- Unknown classification uses the managed `Overig` category.
- The `(source_type, external_id)` pair is unique and every import is idempotent.
- Public money, date, currency, and location fields require confidence `>= 0.90`.
- Medium-confidence descriptive fields from `0.70` through `0.89` render as estimates; lower-confidence fields do not render.
- Use Dutch interface copy and mobile-first templates.
- Every implementation task follows red-green-refactor TDD and ends in a focused commit.

## Locked File Structure

- `pyproject.toml`: dependency ranges and pytest configuration.
- `.gitignore`: Python, environment, local database, and temporary-file exclusions.
- `.env.example`: documented configuration without secrets.
- `manage.py`: Django command entry point.
- `offerte_site/settings.py`: environment-driven Django settings with SQLite fallback and PostgreSQL target.
- `offerte_site/urls.py`: admin, health, and public routes.
- `offerte_site/wsgi.py`, `offerte_site/asgi.py`: server entry points.
- `sources/models.py`: source identity, synchronization state, and import state.
- `taxonomy/models.py`: managed categories and typed attribute definitions.
- `offers/models.py`: offers, items, price lines, and extraction evidence.
- `ingestion/dto.py`: immutable fixture input contract.
- `ingestion/fixtures.py`: JSON validation and conversion to DTOs.
- `ingestion/services.py`: atomic idempotent fixture import.
- `ingestion/management/commands/import_fixtures.py`: local import command.
- `public/views.py`, `public/urls.py`: public query and presentation boundary.
- `templates/public/offer_list.html`, `templates/public/offer_detail.html`, `templates/base.html`: public HTML.
- `static/css/site.css`: mobile-first styling.
- `fixtures/offers.json`: fictional representative offers.
- `tests/`: tests mirroring each module boundary.

---

### Task 1: Django project bootstrap and health boundary

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `manage.py`
- Create: `offerte_site/__init__.py`
- Create: `offerte_site/settings.py`
- Create: `offerte_site/urls.py`
- Create: `offerte_site/asgi.py`
- Create: `offerte_site/wsgi.py`
- Create: `tests/test_health.py`

**Interfaces:**
- Consumes: Python 3.14.
- Produces: `GET /health/ -> JsonResponse({"status": "ok"})`; environment variables `DJANGO_SECRET_KEY` and `DJANGO_DEBUG`. SQLite is the Phase 1 database; `DATABASE_URL` is reserved for the PostgreSQL infrastructure phase.

- [ ] **Step 1: Write the failing health test**

```python
# tests/test_health.py
import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_endpoint(client):
    response = client.get(reverse("health"))
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

- [ ] **Step 2: Add dependency and pytest configuration**

```toml
# pyproject.toml
[build-system]
requires = ["setuptools>=80"]
build-backend = "setuptools.build_meta"

[project]
name = "offerte-site"
version = "0.1.0"
requires-python = ">=3.14,<3.15"
dependencies = [
  "Django>=5.2.16,<5.3",
  "psycopg[binary]>=3.2,<4",
]

[project.optional-dependencies]
dev = [
  "pytest>=9,<10",
  "pytest-django>=4.12,<5",
]

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "offerte_site.settings"
python_files = ["test_*.py"]
addopts = "-q"
```

- [ ] **Step 3: Create and populate a virtual environment**

Run:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Expected: Django, psycopg, pytest, and pytest-django install successfully.

- [ ] **Step 4: Run the test to verify it fails**

Run: `.\.venv\Scripts\python -m pytest tests/test_health.py -v`

Expected: FAIL because `offerte_site.settings` does not exist.

- [ ] **Step 5: Implement minimal settings, routes, and entry points**

```python
# offerte_site/settings.py
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "unsafe-local-fixture-key")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
ROOT_URLCONF = "offerte_site.urls"
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]
WSGI_APPLICATION = "offerte_site.wsgi.application"
ASGI_APPLICATION = "offerte_site.asgi.application"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
LANGUAGE_CODE = "nl-nl"
TIME_ZONE = "Europe/Amsterdam"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
```

```python
# offerte_site/urls.py
from django.contrib import admin
from django.http import JsonResponse
from django.urls import path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", lambda request: JsonResponse({"status": "ok"}), name="health"),
]
```

```python
# manage.py
#!/usr/bin/env python
import os
import sys

if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "offerte_site.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
```

```python
# offerte_site/wsgi.py
import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "offerte_site.settings")
application = get_wsgi_application()
```

```python
# offerte_site/asgi.py
import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "offerte_site.settings")
application = get_asgi_application()
```

- [ ] **Step 6: Add safe repository defaults**

```gitignore
# .gitignore
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.env
db.sqlite3
tmp/
staticfiles/
```

```dotenv
# .env.example
DJANGO_SECRET_KEY=replace-me
DJANGO_DEBUG=1
DATABASE_URL=sqlite:///db.sqlite3
```

- [ ] **Step 7: Run verification**

Run: `.\.venv\Scripts\python -m pytest tests/test_health.py -v`

Expected: `1 passed`.

- [ ] **Step 8: Commit**

```powershell
git add pyproject.toml .gitignore .env.example manage.py offerte_site tests/test_health.py
git commit -m "build: bootstrap django project"
```

---

### Task 2: Source identity and synchronization state

**Files:**
- Create: `sources/__init__.py`
- Create: `sources/apps.py`
- Create: `sources/models.py`
- Create: `sources/admin.py`
- Create: `sources/migrations/__init__.py`
- Create: `tests/sources/test_models.py`
- Modify: `offerte_site/settings.py`

**Interfaces:**
- Consumes: Django model infrastructure from Task 1.
- Produces: `SourceRecord(source_type, external_id, canonical_url, source_status, import_status, published_at, modified_at, last_synced_at, attempt_count)` and `SourceRecord.mark_removed()`.

- [ ] **Step 1: Write failing model tests**

```python
# tests/sources/test_models.py
import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from sources.models import ImportStatus, SourceRecord, SourceStatus, SourceType


@pytest.mark.django_db
def test_source_identity_is_unique():
    values = {"source_type": SourceType.FIXTURE, "external_id": "solar-001", "canonical_url": "https://example.invalid/solar-001", "published_at": timezone.now()}
    SourceRecord.objects.create(**values)
    with pytest.raises(IntegrityError), transaction.atomic():
        SourceRecord.objects.create(**values)


@pytest.mark.django_db
def test_mark_removed_updates_public_source_state():
    source = SourceRecord.objects.create(source_type=SourceType.FIXTURE, external_id="airco-001", canonical_url="https://example.invalid/airco-001", published_at=timezone.now())
    source.mark_removed()
    source.refresh_from_db()
    assert source.source_status == SourceStatus.REMOVED
    assert source.import_status == ImportStatus.PROCESSED
```

- [ ] **Step 2: Run tests and verify the missing-module failure**

Run: `.\.venv\Scripts\python -m pytest tests/sources/test_models.py -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'sources'`.

- [ ] **Step 3: Implement source enums and model**

```python
# sources/models.py
from django.db import models
from django.utils import timezone


class SourceType(models.TextChoices):
    FIXTURE = "fixture", "Fixture"
    REDDIT = "reddit", "Reddit"


class SourceStatus(models.TextChoices):
    ACTIVE = "active", "Actief"
    CHANGED = "changed", "Gewijzigd"
    REMOVED = "removed", "Verwijderd"
    INACCESSIBLE = "inaccessible", "Ontoegankelijk"


class ImportStatus(models.TextChoices):
    PENDING = "pending", "In afwachting"
    PROCESSING = "processing", "Bezig"
    PROCESSED = "processed", "Verwerkt"
    FAILED = "failed", "Mislukt"


class SourceRecord(models.Model):
    source_type = models.CharField(max_length=16, choices=SourceType.choices)
    external_id = models.CharField(max_length=128)
    canonical_url = models.URLField(max_length=500)
    source_status = models.CharField(max_length=16, choices=SourceStatus.choices, default=SourceStatus.ACTIVE)
    import_status = models.CharField(max_length=16, choices=ImportStatus.choices, default=ImportStatus.PENDING)
    published_at = models.DateTimeField()
    modified_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    attempt_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["source_type", "external_id"], name="unique_source_identity")]

    def mark_removed(self) -> None:
        self.source_status = SourceStatus.REMOVED
        self.import_status = ImportStatus.PROCESSED
        self.last_synced_at = timezone.now()
        self.save(update_fields=["source_status", "import_status", "last_synced_at"])
```

- [ ] **Step 4: Register the app, create migrations, and run tests**

Run:

```powershell
.\.venv\Scripts\python manage.py makemigrations sources
.\.venv\Scripts\python -m pytest tests/sources/test_models.py -v
```

Expected: migration created and `2 passed`.

- [ ] **Step 5: Register source records in Django Admin and commit**

```python
# sources/admin.py
from django.contrib import admin
from .models import SourceRecord


@admin.register(SourceRecord)
class SourceRecordAdmin(admin.ModelAdmin):
    list_display = ("source_type", "external_id", "source_status", "import_status", "last_synced_at")
    list_filter = ("source_type", "source_status", "import_status")
    search_fields = ("external_id", "canonical_url")
```

```powershell
git add sources offerte_site/settings.py tests/sources
git commit -m "feat: model import source state"
```

---

### Task 3: Managed taxonomy

**Files:**
- Create: `taxonomy/__init__.py`
- Create: `taxonomy/apps.py`
- Create: `taxonomy/models.py`
- Create: `taxonomy/admin.py`
- Create: `taxonomy/migrations/__init__.py`
- Create: `tests/taxonomy/test_models.py`
- Modify: `offerte_site/settings.py`

**Interfaces:**
- Consumes: Django models.
- Produces: `Category(name, slug, parent, is_active, is_fallback)` and `AttributeDefinition(category, name, key, data_type, unit)`.

- [ ] **Step 1: Write failing taxonomy tests**

```python
# tests/taxonomy/test_models.py
import pytest
from django.core.exceptions import ValidationError
from taxonomy.models import AttributeDataType, AttributeDefinition, Category


@pytest.mark.django_db
def test_category_supports_one_subcategory_level():
    energy = Category.objects.create(name="Energie", slug="energie")
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen", parent=energy)
    nested = Category(name="Residentieel", slug="residentieel", parent=solar)
    with pytest.raises(ValidationError):
        nested.full_clean()


@pytest.mark.django_db
def test_attribute_key_is_unique_per_category():
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen")
    AttributeDefinition.objects.create(category=solar, name="Vermogen", key="vermogen", data_type=AttributeDataType.DECIMAL, unit="Wp")
    duplicate = AttributeDefinition(category=solar, name="Piekvermogen", key="vermogen", data_type=AttributeDataType.DECIMAL, unit="Wp")
    with pytest.raises(ValidationError):
        duplicate.validate_constraints()
```

- [ ] **Step 2: Run tests and verify failure**

Run: `.\.venv\Scripts\python -m pytest tests/taxonomy/test_models.py -v`

Expected: FAIL because `taxonomy.models` does not exist.

- [ ] **Step 3: Implement category and attribute definitions**

```python
# taxonomy/models.py
from django.core.exceptions import ValidationError
from django.db import models


class AttributeDataType(models.TextChoices):
    TEXT = "text", "Tekst"
    INTEGER = "integer", "Geheel getal"
    DECIMAL = "decimal", "Decimaal getal"
    BOOLEAN = "boolean", "Ja/nee"


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    is_active = models.BooleanField(default=True)
    is_fallback = models.BooleanField(default=False)

    def clean(self) -> None:
        if self.parent_id and self.parent.parent_id:
            raise ValidationError({"parent": "Er is maximaal één subcategorieniveau toegestaan."})

    def __str__(self) -> str:
        return self.name


class AttributeDefinition(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="attribute_definitions")
    name = models.CharField(max_length=100)
    key = models.SlugField()
    data_type = models.CharField(max_length=16, choices=AttributeDataType.choices)
    unit = models.CharField(max_length=24, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["category", "key"], name="unique_attribute_key_per_category")]
```

- [ ] **Step 4: Register app, migrate, test, and commit**

Run:

```powershell
.\.venv\Scripts\python manage.py makemigrations taxonomy
.\.venv\Scripts\python -m pytest tests/taxonomy/test_models.py -v
git add taxonomy offerte_site/settings.py tests/taxonomy
git commit -m "feat: add managed offer taxonomy"
```

Expected: `2 passed` before the commit.

---

### Task 4: Offer, items, prices, and evidence

**Files:**
- Create: `offers/__init__.py`
- Create: `offers/apps.py`
- Create: `offers/models.py`
- Create: `offers/admin.py`
- Create: `offers/migrations/__init__.py`
- Create: `tests/offers/test_models.py`
- Modify: `offerte_site/settings.py`

**Interfaces:**
- Consumes: `sources.SourceRecord`, `taxonomy.Category`, `taxonomy.AttributeDefinition`.
- Produces: `Offer`, `OfferItem`, `ItemAttribute`, `PriceLine`, `ExtractionEvidence`; `Offer.public_items()` and `Offer.public_price_lines()`.

- [ ] **Step 1: Write failing offer tests**

```python
# tests/offers/test_models.py
from datetime import date
from decimal import Decimal
import pytest
from django.utils import timezone
from offers.models import Offer, OfferStatus, PriceLine, PriceLineType
from sources.models import SourceRecord, SourceType
from taxonomy.models import Category


@pytest.fixture
def offer(db):
    source = SourceRecord.objects.create(source_type=SourceType.FIXTURE, external_id="solar-001", canonical_url="https://example.invalid/solar-001", published_at=timezone.now())
    category = Category.objects.create(name="Energie", slug="energie")
    return Offer.objects.create(source=source, title="Zonnepanelen", summary="Twaalf panelen", category=category, status=OfferStatus.PUBLISHED, total_amount=Decimal("7800.00"), currency="EUR", amount_confidence=Decimal("0.95"), offer_date=date(2025, 5, 1), offer_date_confidence=Decimal("0.98"))


def test_offer_uses_source_as_one_to_one_identity(offer):
    assert offer.source.offer == offer


def test_low_confidence_price_line_is_not_public(offer):
    PriceLine.objects.create(offer=offer, line_type=PriceLineType.MATERIAL, description="Panelen", amount=Decimal("5000"), currency="EUR", confidence=Decimal("0.60"))
    assert list(offer.public_price_lines()) == []
```

- [ ] **Step 2: Run tests and verify failure**

Run: `.\.venv\Scripts\python -m pytest tests/offers/test_models.py -v`

Expected: FAIL because `offers.models` does not exist.

- [ ] **Step 3: Implement typed domain models and confidence query boundary**

```python
# offers/models.py
from decimal import Decimal
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

CONFIDENCE_VALIDATORS = [MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))]


class OfferStatus(models.TextChoices):
    PROCESSED = "processed", "Verwerkt"
    PUBLISHED = "published", "Gepubliceerd"
    LIMITED = "limited", "Beperkt"
    PRIVACY_BLOCKED = "privacy_blocked", "Privacy geblokkeerd"
    TECHNICAL_FAILED = "technical_failed", "Technisch mislukt"
    REMOVED = "removed", "Verwijderd"


class Offer(models.Model):
    source = models.OneToOneField("sources.SourceRecord", on_delete=models.PROTECT, related_name="offer")
    title = models.CharField(max_length=200)
    summary = models.TextField()
    category = models.ForeignKey("taxonomy.Category", on_delete=models.PROTECT, related_name="offers")
    subcategory = models.ForeignKey("taxonomy.Category", null=True, blank=True, on_delete=models.PROTECT, related_name="subcategory_offers")
    status = models.CharField(max_length=24, choices=OfferStatus.choices)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    amount_confidence = models.DecimalField(max_digits=4, decimal_places=3, null=True, blank=True, validators=CONFIDENCE_VALIDATORS)
    offer_date = models.DateField(null=True, blank=True)
    offer_date_confidence = models.DecimalField(max_digits=4, decimal_places=3, null=True, blank=True, validators=CONFIDENCE_VALIDATORS)
    country = models.CharField(max_length=2, blank=True)
    region = models.CharField(max_length=100, blank=True)
    municipality = models.CharField(max_length=100, blank=True)
    location_confidence = models.DecimalField(max_digits=4, decimal_places=3, null=True, blank=True, validators=CONFIDENCE_VALIDATORS)
    pipeline_version = models.PositiveIntegerField(default=1)
    processed_at = models.DateTimeField(auto_now=True)

    def public_price_lines(self):
        return self.price_lines.filter(confidence__gte=Decimal("0.90"))

    def public_items(self):
        return self.items.filter(confidence__gte=Decimal("0.70"))

    @property
    def public_total_amount(self):
        if self.amount_confidence is not None and self.amount_confidence >= Decimal("0.90"):
            return self.total_amount
        return None


class OfferItem(models.Model):
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="items")
    item_type = models.CharField(max_length=100)
    description = models.CharField(max_length=300)
    brand = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    unit = models.CharField(max_length=24, blank=True)
    confidence = models.DecimalField(max_digits=4, decimal_places=3, validators=CONFIDENCE_VALIDATORS)


class ItemAttribute(models.Model):
    item = models.ForeignKey(OfferItem, on_delete=models.CASCADE, related_name="attributes")
    definition = models.ForeignKey("taxonomy.AttributeDefinition", on_delete=models.PROTECT)
    value = models.JSONField()
    confidence = models.DecimalField(max_digits=4, decimal_places=3, validators=CONFIDENCE_VALIDATORS)


class PriceLineType(models.TextChoices):
    MATERIAL = "material", "Materiaal"
    LABOUR = "labour", "Arbeid"
    TRAVEL = "travel", "Voorrijkosten"
    DISCOUNT = "discount", "Korting"
    VAT = "vat", "Btw"
    OTHER = "other", "Overig"
    TOTAL = "total", "Eindtotaal"


class PriceLine(models.Model):
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="price_lines")
    line_type = models.CharField(max_length=16, choices=PriceLineType.choices)
    description = models.CharField(max_length=300)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3)
    confidence = models.DecimalField(max_digits=4, decimal_places=3, validators=CONFIDENCE_VALIDATORS)


class ExtractionEvidence(models.Model):
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="evidence")
    field_path = models.CharField(max_length=200)
    normalized_value = models.JSONField(null=True, blank=True)
    confidence = models.DecimalField(max_digits=4, decimal_places=3, validators=CONFIDENCE_VALIDATORS)
    method = models.CharField(max_length=50)
    pipeline_version = models.PositiveIntegerField()
    omission_reason = models.CharField(max_length=200, blank=True)
    extracted_at = models.DateTimeField(auto_now_add=True)
```

- [ ] **Step 4: Register app, migrate, test, and commit**

Run:

```powershell
.\.venv\Scripts\python manage.py makemigrations offers
.\.venv\Scripts\python -m pytest tests/offers/test_models.py -v
git add offers offerte_site/settings.py tests/offers
git commit -m "feat: model structured offers"
```

Expected: `2 passed` before the commit.

---

### Task 5: Idempotent fictional fixture ingestion

**Files:**
- Create: `ingestion/__init__.py`
- Create: `ingestion/apps.py`
- Create: `ingestion/dto.py`
- Create: `ingestion/fixtures.py`
- Create: `ingestion/services.py`
- Create: `ingestion/management/__init__.py`
- Create: `ingestion/management/commands/__init__.py`
- Create: `ingestion/management/commands/import_fixtures.py`
- Create: `fixtures/offers.json`
- Create: `tests/ingestion/test_fixture_import.py`
- Modify: `offerte_site/settings.py`

**Interfaces:**
- Consumes: source, taxonomy, and offer models.
- Produces: `load_fixture_offers(path: Path) -> list[FixtureOffer]`; `import_fixture(offer: FixtureOffer) -> tuple[Offer, bool]`; command `python manage.py import_fixtures fixtures/offers.json`.

- [ ] **Step 1: Write failing idempotency test**

```python
# tests/ingestion/test_fixture_import.py
from pathlib import Path
import pytest
from ingestion.fixtures import load_fixture_offers
from ingestion.services import import_fixture
from offers.models import Offer
from sources.models import SourceRecord


@pytest.mark.django_db
def test_fixture_import_is_idempotent():
    fixture = load_fixture_offers(Path("fixtures/offers.json"))[0]
    first, first_created = import_fixture(fixture)
    second, second_created = import_fixture(fixture)
    assert first.pk == second.pk
    assert first_created is True
    assert second_created is False
    assert Offer.objects.count() == 1
    assert SourceRecord.objects.count() == 1
```

- [ ] **Step 2: Run test and verify failure**

Run: `.\.venv\Scripts\python -m pytest tests/ingestion/test_fixture_import.py -v`

Expected: FAIL because `ingestion.fixtures` does not exist.

- [ ] **Step 3: Define immutable fixture contracts and strict loader**

```python
# ingestion/dto.py
from dataclasses import dataclass
from datetime import datetime, date
from decimal import Decimal


@dataclass(frozen=True)
class FixtureOffer:
    external_id: str
    canonical_url: str
    published_at: datetime
    title: str
    summary: str
    category_slug: str
    category_name: str
    total_amount: Decimal | None
    currency: str
    amount_confidence: Decimal | None
    offer_date: date | None
    offer_date_confidence: Decimal | None
    country: str
    region: str
    municipality: str
    location_confidence: Decimal | None
```

```python
# ingestion/fixtures.py
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from .dto import FixtureOffer


def load_fixture_offers(path: Path) -> list[FixtureOffer]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [FixtureOffer(
        external_id=row["external_id"],
        canonical_url=row["canonical_url"],
        published_at=datetime.fromisoformat(row["published_at"]),
        title=row["title"],
        summary=row["summary"],
        category_slug=row["category_slug"],
        category_name=row["category_name"],
        total_amount=Decimal(row["total_amount"]) if row.get("total_amount") else None,
        currency=row.get("currency", ""),
        amount_confidence=Decimal(row["amount_confidence"]) if row.get("amount_confidence") else None,
        offer_date=date.fromisoformat(row["offer_date"]) if row.get("offer_date") else None,
        offer_date_confidence=Decimal(row["offer_date_confidence"]) if row.get("offer_date_confidence") else None,
        country=row.get("country", ""),
        region=row.get("region", ""),
        municipality=row.get("municipality", ""),
        location_confidence=Decimal(row["location_confidence"]) if row.get("location_confidence") else None,
    ) for row in rows]
```

- [ ] **Step 4: Implement atomic upsert service**

```python
# ingestion/services.py
from django.db import transaction
from django.utils import timezone
from offers.models import Offer, OfferStatus
from sources.models import ImportStatus, SourceRecord, SourceType
from taxonomy.models import Category
from .dto import FixtureOffer


@transaction.atomic
def import_fixture(data: FixtureOffer) -> tuple[Offer, bool]:
    source, _ = SourceRecord.objects.update_or_create(
        source_type=SourceType.FIXTURE,
        external_id=data.external_id,
        defaults={"canonical_url": data.canonical_url, "published_at": data.published_at, "last_synced_at": timezone.now(), "import_status": ImportStatus.PROCESSED},
    )
    category, _ = Category.objects.get_or_create(slug=data.category_slug, defaults={"name": data.category_name})
    defaults = {
        "title": data.title, "summary": data.summary, "category": category,
        "status": OfferStatus.PUBLISHED, "total_amount": data.total_amount,
        "currency": data.currency, "amount_confidence": data.amount_confidence,
        "offer_date": data.offer_date, "offer_date_confidence": data.offer_date_confidence,
        "country": data.country, "region": data.region, "municipality": data.municipality,
        "location_confidence": data.location_confidence,
    }
    return Offer.objects.update_or_create(source=source, defaults=defaults)
```

- [ ] **Step 5: Add three privacy-safe fixtures and the management command**

```json
[
  {
    "external_id": "solar-001",
    "canonical_url": "https://example.invalid/offers/solar-001",
    "published_at": "2025-05-03T10:00:00+02:00",
    "title": "Zonnepanelen met omvormer",
    "summary": "Fictieve offerte voor twaalf zonnepanelen en een omvormer.",
    "category_slug": "zonnepanelen",
    "category_name": "Zonnepanelen",
    "total_amount": "7800.00",
    "currency": "EUR",
    "amount_confidence": "0.96",
    "offer_date": "2025-05-01",
    "offer_date_confidence": "0.98",
    "country": "NL",
    "region": "Utrecht",
    "municipality": "Utrecht",
    "location_confidence": "0.95"
  },
  {
    "external_id": "airco-001",
    "canonical_url": "https://example.invalid/offers/airco-001",
    "published_at": "2024-06-12T09:30:00+02:00",
    "title": "Airco met twee binnenunits",
    "summary": "Fictieve offerte voor een split-airco met twee binnenunits.",
    "category_slug": "airco",
    "category_name": "Airco",
    "total_amount": "4200.00",
    "currency": "EUR",
    "amount_confidence": "0.95",
    "offer_date": "2024-06-10",
    "offer_date_confidence": "0.97",
    "country": "BE",
    "region": "Antwerpen",
    "municipality": "Antwerpen",
    "location_confidence": "0.94"
  },
  {
    "external_id": "other-001",
    "canonical_url": "https://example.invalid/offers/other-001",
    "published_at": "2023-02-20T14:15:00+01:00",
    "title": "Niet-geclassificeerde offerte",
    "summary": "Fictieve offerte waarvan het type niet betrouwbaar is herkend.",
    "category_slug": "overig",
    "category_name": "Overig",
    "total_amount": null,
    "currency": "",
    "amount_confidence": null,
    "offer_date": null,
    "offer_date_confidence": null,
    "country": "NL",
    "region": "",
    "municipality": "",
    "location_confidence": "0.92"
  }
]
```

```python
# ingestion/management/commands/import_fixtures.py
from pathlib import Path
from django.core.management.base import BaseCommand
from ingestion.fixtures import load_fixture_offers
from ingestion.services import import_fixture


class Command(BaseCommand):
    help = "Importeer fictieve, privacyveilige offertes."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)

    def handle(self, *args, **options):
        created = 0
        for fixture in load_fixture_offers(options["path"]):
            _, was_created = import_fixture(fixture)
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(f"{created} nieuwe offertes geïmporteerd."))
```

- [ ] **Step 6: Migrate, run command twice, test, and commit**

Run:

```powershell
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py import_fixtures fixtures/offers.json
.\.venv\Scripts\python manage.py import_fixtures fixtures/offers.json
.\.venv\Scripts\python -m pytest tests/ingestion/test_fixture_import.py -v
git add ingestion fixtures offerte_site/settings.py tests/ingestion
git commit -m "feat: import fictional offers idempotently"
```

Expected: first command reports `3 nieuwe offertes`, second reports `0 nieuwe offertes`, test reports `1 passed`.

---

### Task 6: Public offer list, filters, and detail page

**Files:**
- Create: `public/__init__.py`
- Create: `public/apps.py`
- Create: `public/urls.py`
- Create: `public/views.py`
- Create: `templates/base.html`
- Create: `templates/public/offer_list.html`
- Create: `templates/public/offer_detail.html`
- Create: `static/css/site.css`
- Create: `tests/public/test_views.py`
- Modify: `offerte_site/settings.py`
- Modify: `offerte_site/urls.py`

**Interfaces:**
- Consumes: published `Offer` records and their source/category relations.
- Produces: `GET /`, `GET /?q=&category=&country=&year=`, and `GET /offertes/<pk>/`.

- [ ] **Step 1: Write failing visibility and filter tests**

```python
# tests/public/test_views.py
from datetime import date
from decimal import Decimal
import pytest
from django.utils import timezone
from offers.models import Offer, OfferStatus
from sources.models import SourceRecord, SourceType
from taxonomy.models import Category


@pytest.fixture
def published_offer(db):
    source = SourceRecord.objects.create(source_type=SourceType.FIXTURE, external_id="public-001", canonical_url="https://example.invalid/public-001", published_at=timezone.now())
    category = Category.objects.create(name="Airco", slug="airco")
    return Offer.objects.create(source=source, title="Airco offerte", summary="Twee binnenunits", category=category, status=OfferStatus.PUBLISHED, total_amount=Decimal("4200"), currency="EUR", amount_confidence=Decimal("0.95"), offer_date=date(2025, 6, 1), offer_date_confidence=Decimal("0.98"), country="BE", region="Antwerpen", location_confidence=Decimal("0.96"))


def test_list_shows_published_offer(client, published_offer):
    response = client.get("/")
    assert response.status_code == 200
    assert "Airco offerte" in response.content.decode()


def test_country_filter_excludes_other_country(client, published_offer):
    response = client.get("/", {"country": "NL"})
    assert "Airco offerte" not in response.content.decode()


def test_detail_links_to_original_source(client, published_offer):
    response = client.get(f"/offertes/{published_offer.pk}/")
    assert response.status_code == 200
    assert published_offer.source.canonical_url in response.content.decode()
```

- [ ] **Step 2: Run tests and verify missing-route failures**

Run: `.\.venv\Scripts\python -m pytest tests/public/test_views.py -v`

Expected: all three tests FAIL with route or response mismatches.

- [ ] **Step 3: Implement public query boundary**

```python
# public/views.py
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from offers.models import Offer, OfferStatus


def offer_list(request):
    offers = Offer.objects.filter(status=OfferStatus.PUBLISHED).select_related("source", "category")
    if query := request.GET.get("q", "").strip():
        offers = offers.filter(Q(title__icontains=query) | Q(summary__icontains=query))
    if category := request.GET.get("category", ""):
        offers = offers.filter(category__slug=category)
    if country := request.GET.get("country", ""):
        offers = offers.filter(country=country)
    if year := request.GET.get("year", ""):
        if year.isdigit():
            offers = offers.filter(offer_date__year=int(year))
    return render(request, "public/offer_list.html", {"offers": offers.order_by("-source__published_at")})


def offer_detail(request, pk: int):
    offer = get_object_or_404(Offer.objects.select_related("source", "category"), pk=pk, status=OfferStatus.PUBLISHED)
    return render(request, "public/offer_detail.html", {"offer": offer})
```

```python
# public/urls.py
from django.urls import path
from . import views

app_name = "public"
urlpatterns = [
    path("", views.offer_list, name="offer_list"),
    path("offertes/<int:pk>/", views.offer_detail, name="offer_detail"),
]
```

- [ ] **Step 4: Implement accessible Dutch templates**

```html
<!-- templates/base.html -->
{% load static %}
<!doctype html>
<html lang="nl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}Offertebank{% endblock %}</title>
  <link rel="stylesheet" href="{% static 'css/site.css' %}">
</head>
<body>
  <a class="skip-link" href="#inhoud">Ga naar de inhoud</a>
  <header><a href="/">Offertebank</a></header>
  <main id="inhoud">{% block content %}{% endblock %}</main>
  <footer>Fictieve lokale demonstratie — geen commercieel gebruik.</footer>
</body>
</html>
```

```html
<!-- templates/public/offer_list.html -->
{% extends "base.html" %}
{% block title %}Offertes | Offertebank{% endblock %}
{% block content %}
<h1>Vergelijk offertes</h1>
<p class="disclosure">Deze gegevens zijn automatisch herkend. Controleer de oorspronkelijke offerte via Reddit of de bronlink.</p>
<form method="get" class="filters">
  <label>Zoeken <input name="q" value="{{ request.GET.q }}"></label>
  <label>Categorie <input name="category" value="{{ request.GET.category }}"></label>
  <label>Land <input name="country" maxlength="2" value="{{ request.GET.country }}"></label>
  <label>Jaar <input name="year" inputmode="numeric" value="{{ request.GET.year }}"></label>
  <button type="submit">Filteren</button>
</form>
<div class="offer-grid">
  {% for offer in offers %}
    <article class="offer-card">
      <p>{{ offer.category.name }}</p>
      <h2><a href="{% url 'public:offer_detail' offer.pk %}">{{ offer.title }}</a></h2>
      <p>{{ offer.summary }}</p>
      {% if offer.public_total_amount %}<p class="price">{{ offer.currency }} {{ offer.public_total_amount }}</p>{% endif %}
      {% if offer.offer_date %}<p>Offertedatum: {{ offer.offer_date }} ({{ offer.offer_date|timesince }} geleden)</p>{% endif %}
      {% if offer.country %}<p>Locatie: {{ offer.country }}{% if offer.region %}, {{ offer.region }}{% endif %}</p>{% endif %}
    </article>
  {% empty %}
    <p>Geen offertes gevonden.</p>
  {% endfor %}
</div>
{% endblock %}
```

```html
<!-- templates/public/offer_detail.html -->
{% extends "base.html" %}
{% block title %}{{ offer.title }} | Offertebank{% endblock %}
{% block content %}
<a href="/">← Terug naar alle offertes</a>
<h1>{{ offer.title }}</h1>
<p class="disclosure">Deze gegevens zijn automatisch herkend. Controleer de oorspronkelijke offerte via Reddit of de bronlink.</p>
<p>{{ offer.summary }}</p>
<dl>
  <dt>Categorie</dt><dd>{{ offer.category.name }}</dd>
  {% if offer.public_total_amount %}<dt>Totaal</dt><dd>{{ offer.currency }} {{ offer.public_total_amount }}</dd>{% endif %}
  {% if offer.offer_date %}<dt>Offertedatum</dt><dd>{{ offer.offer_date }}</dd>{% endif %}
  {% if offer.country %}<dt>Land</dt><dd>{{ offer.country }}</dd>{% endif %}
  {% if offer.region %}<dt>Regio</dt><dd>{{ offer.region }}</dd>{% endif %}
</dl>
<a class="source-link" href="{{ offer.source.canonical_url }}" rel="noopener noreferrer">Bekijk de oorspronkelijke bron</a>
{% endblock %}
```

```css
/* static/css/site.css */
:root { color-scheme: light; font-family: system-ui, sans-serif; color: #17202a; background: #f6f7f9; }
body { margin: 0; }
header, main, footer { max-width: 72rem; margin: auto; padding: 1rem; }
header { font-weight: 800; font-size: 1.25rem; }
a { color: #0757a8; }
.skip-link { position: absolute; left: -10000px; }
.skip-link:focus { left: 1rem; top: 1rem; background: white; padding: .5rem; }
.filters { display: grid; gap: .75rem; padding: 1rem; background: white; border-radius: .75rem; }
.filters label { display: grid; gap: .25rem; }
input, button { font: inherit; padding: .65rem; }
.offer-grid { display: grid; gap: 1rem; margin-top: 1rem; }
.offer-card { background: white; border: 1px solid #dde2e8; border-radius: .75rem; padding: 1rem; }
.price { font-size: 1.25rem; font-weight: 750; }
.disclosure { border-left: .25rem solid #d68b00; padding: .75rem; background: #fff8e8; }
dt { font-weight: 700; }
dd { margin: 0 0 .75rem; }
@media (min-width: 48rem) { .filters { grid-template-columns: repeat(5, 1fr); align-items: end; } .offer-grid { grid-template-columns: repeat(2, 1fr); } }
```

- [ ] **Step 5: Register routes, run tests, and commit**

Run:

```powershell
.\.venv\Scripts\python -m pytest tests/public/test_views.py -v
.\.venv\Scripts\python manage.py check
git add public templates static offerte_site/settings.py offerte_site/urls.py tests/public
git commit -m "feat: browse fictional offers locally"
```

Expected: `3 passed` and `System check identified no issues`.

---

### Task 7: Admin integration and clean local acceptance run

**Files:**
- Modify: `offers/admin.py`
- Modify: `taxonomy/admin.py`
- Create: `README.md`
- Create: `tests/test_acceptance.py`

**Interfaces:**
- Consumes: all Phase 1 modules.
- Produces: documented commands for clean setup, fixture import, test run, and local server; searchable technical admin screens.

- [ ] **Step 1: Write the failing acceptance test**

```python
# tests/test_acceptance.py
from pathlib import Path
import pytest
from django.core.management import call_command
from offers.models import Offer, OfferStatus


@pytest.mark.django_db
def test_clean_fixture_import_populates_public_home(client):
    call_command("import_fixtures", Path("fixtures/offers.json"))
    assert Offer.objects.filter(status=OfferStatus.PUBLISHED).count() == 3
    response = client.get("/")
    assert response.status_code == 200
    body = response.content.decode()
    assert "Zonnepanelen" in body
    assert "Airco" in body
    assert "Overig" in body
```

- [ ] **Step 2: Run the acceptance test**

Run: `.\.venv\Scripts\python -m pytest tests/test_acceptance.py -v`

Expected before completing the fixture/template integration: FAIL; after Task 5 and 6 integration: PASS.

- [ ] **Step 3: Register domain models in technical admin**

```python
# offers/admin.py
from django.contrib import admin
from .models import ExtractionEvidence, Offer, OfferItem, PriceLine


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ("title", "status", "category", "currency", "country", "pipeline_version", "processed_at")
    list_filter = ("status", "category", "currency", "country", "pipeline_version")
    search_fields = ("title", "summary", "source__external_id")


admin.site.register(OfferItem)
admin.site.register(PriceLine)
admin.site.register(ExtractionEvidence)
```

```python
# taxonomy/admin.py
from django.contrib import admin
from .models import AttributeDefinition, Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "is_active", "is_fallback")
    list_filter = ("is_active", "is_fallback")
    search_fields = ("name", "slug")


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(admin.ModelAdmin):
    list_display = ("name", "key", "category", "data_type", "unit")
    list_filter = ("category", "data_type")
    search_fields = ("name", "key")
```

- [ ] **Step 4: Document exact local workflow**

`README.md` must contain these commands:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py import_fixtures fixtures/offers.json
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python manage.py runserver
```

Use this exact introductory text above the commands:

```markdown
# Offertebank

Lokale, niet-commerciële MVP voor het structureren en vergelijken van offertes. Open na het starten `http://127.0.0.1:8000/`.

Deze fase gebruikt uitsluitend fictieve fixtures en benadert Reddit niet. SQLite maakt de demonstratie direct uitvoerbaar op deze computer. PostgreSQL en containers volgen in de infrastructuurfase, omdat Docker momenteel niet is geïnstalleerd.

## Lokaal starten
```

- [ ] **Step 5: Execute clean verification**

Run:

```powershell
Remove-Item -LiteralPath db.sqlite3 -ErrorAction SilentlyContinue
.\.venv\Scripts\python manage.py migrate --noinput
.\.venv\Scripts\python manage.py import_fixtures fixtures/offers.json
.\.venv\Scripts\python -m pytest -v
.\.venv\Scripts\python manage.py check
git status --short
```

Expected: three fixtures imported, all tests pass, Django reports no issues, and only intended files are changed.

- [ ] **Step 6: Commit**

```powershell
git add offers/admin.py taxonomy/admin.py README.md tests/test_acceptance.py
git commit -m "docs: verify local fixture workflow"
```

## Phase 1 Completion Gate

Phase 1 is complete only when:

1. The full test suite passes from a clean local database.
2. Re-importing fixtures creates no duplicates.
3. The local list, filter, and detail pages work without Reddit credentials.
4. No real Reddit data or personal data exists in the repository or database.
5. Django's system check reports no issues.
6. The worktree is clean after focused commits.

After this gate, create separate reviewed plans in this order:

1. Privacy detection, redaction, document lifecycle, and OCR.
2. Category classification, typed extraction, confidence evidence, items, and price lines.
3. Advanced filters, four-way comparison, category statistics, and privacy reporting.
4. PostgreSQL, Redis, Celery worker/scheduler, and containerized local operation.
5. Official Reddit adapter, backfill, rate-limit handling, synchronization, and deletion behavior after API approval.
