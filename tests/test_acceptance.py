from pathlib import Path

import pytest
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from offers.models import (
    ExtractionEvidence,
    ItemAttribute,
    Offer,
    OfferItem,
    OfferStatus,
    PriceLine,
)
from sources.models import SourceRecord, SourceType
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

    assert {Offer, OfferItem, ItemAttribute, PriceLine, ExtractionEvidence}.issubset(
        registry
    )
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

    assert registry[ItemAttribute].list_display == (
        "item",
        "definition",
        "confidence",
    )
    assert registry[OfferItem].search_fields == (
        "description",
        "brand",
        "model",
        "offer__title",
        "offer__source__external_id",
    )
    assert registry[PriceLine].search_fields == (
        "description",
        "offer__title",
        "offer__source__external_id",
    )
    assert registry[ExtractionEvidence].list_filter == (
        "method",
        "pipeline_version",
        "confidence",
    )


@pytest.mark.django_db
def test_offer_admin_revalidates_taxonomy_before_saving():
    category = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")
    wrong_subcategory = Category.objects.create(
        name="Dak", slug="dak", parent=other
    )
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="admin-invalid",
        canonical_url="https://example.invalid/admin-invalid",
        published_at=timezone.now(),
    )
    offer = Offer(
        source=source,
        title="Ongeldige offerte",
        summary="Verkeerde taxonomie",
        category=category,
        subcategory=wrong_subcategory,
        status=OfferStatus.PUBLISHED,
    )

    with pytest.raises(ValidationError):
        admin.site._registry[Offer].save_model(None, offer, None, change=False)


@pytest.mark.django_db
def test_offer_admin_rejects_nested_category_as_main_category():
    root = Category.objects.create(name="Energie", slug="energie")
    nested = Category.objects.create(
        name="Zonnepanelen", slug="zonnepanelen", parent=root
    )
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="admin-nested-main",
        canonical_url="https://example.invalid/admin-nested-main",
        published_at=timezone.now(),
    )
    offer = Offer(
        source=source,
        title="Ongeldige hoofdcategorie",
        summary="Geneste categorie",
        category=nested,
        status=OfferStatus.PUBLISHED,
    )

    with pytest.raises(ValidationError):
        admin.site._registry[Offer].save_model(None, offer, None, change=False)


@pytest.mark.django_db
def test_taxonomy_admins_revalidate_cross_table_invariants():
    root = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="admin-taxonomy-mutation",
        canonical_url="https://example.invalid/admin-taxonomy-mutation",
        published_at=timezone.now(),
    )
    offer = Offer.objects.create(
        source=source,
        title="Taxonomie-admin",
        summary="Test",
        category=root,
        status=OfferStatus.PUBLISHED,
    )
    item = OfferItem.objects.create(
        offer=offer,
        item_type="onderdeel",
        description="Onderdeel",
        confidence="0.950",
    )
    definition = AttributeDefinition.objects.create(
        category=root,
        name="Kenmerk",
        key="kenmerk",
        data_type="text",
    )
    ItemAttribute.objects.create(
        item=item,
        definition=definition,
        value="waarde",
        confidence="0.950",
    )

    definition.category = other
    with pytest.raises(ValidationError):
        admin.site._registry[AttributeDefinition].save_model(
            None, definition, None, change=True
        )

    root.parent = other
    with pytest.raises(ValidationError):
        admin.site._registry[Category].save_model(None, root, None, change=True)


@pytest.mark.django_db
def test_category_admin_rejects_moving_root_with_children_and_rolls_back():
    root = Category.objects.create(name="Energie", slug="energie")
    Category.objects.create(
        name="Zonnepanelen", slug="zonnepanelen", parent=root
    )
    other = Category.objects.create(name="Bouw", slug="bouw")

    with pytest.raises(ValidationError), transaction.atomic():
        root.parent = other
        admin.site._registry[Category].save_model(
            None, root, None, change=True
        )

    root.refresh_from_db()
    assert root.parent is None
