from pathlib import Path

import pytest
from django.contrib import admin
from django.core.management import call_command

from offers.models import ExtractionEvidence, Offer, OfferItem, OfferStatus, PriceLine
from taxonomy.models import AttributeDefinition, Category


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


def test_domain_models_are_registered_in_searchable_admin_screens():
    registry = admin.site._registry

    assert {Offer, OfferItem, PriceLine, ExtractionEvidence}.issubset(registry)
    assert {Category, AttributeDefinition}.issubset(registry)

    offer_admin = registry[Offer]
    assert offer_admin.list_display == (
        "title",
        "status",
        "category",
        "currency",
        "country",
        "pipeline_version",
        "processed_at",
    )
    assert offer_admin.list_filter == (
        "status",
        "category",
        "currency",
        "country",
        "pipeline_version",
    )
    assert offer_admin.search_fields == ("title", "summary", "source__external_id")
    assert not any(
        "publish" in action.lower() or "publiceer" in action.lower()
        for action in (offer_admin.actions or ())
    )

    category_admin = registry[Category]
    assert category_admin.list_display == (
        "name",
        "slug",
        "parent",
        "is_active",
        "is_fallback",
    )
    assert category_admin.list_filter == ("is_active", "is_fallback")
    assert category_admin.search_fields == ("name", "slug")

    attribute_admin = registry[AttributeDefinition]
    assert attribute_admin.list_display == (
        "name",
        "key",
        "category",
        "data_type",
        "unit",
    )
    assert attribute_admin.list_filter == ("category", "data_type")
    assert attribute_admin.search_fields == ("name", "key")
