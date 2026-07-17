import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from offers.models import ItemAttribute, Offer, OfferItem, OfferStatus
from sources.models import SourceRecord, SourceType
from taxonomy.models import AttributeDataType, AttributeDefinition, Category


def make_offer_with_attribute(*, category, definition_category):
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id=f"taxonomy-{SourceRecord.objects.count()}",
        canonical_url="https://example.invalid/taxonomy",
        published_at=timezone.now(),
    )
    offer = Offer.objects.create(
        source=source,
        title="Taxonomie-offerte",
        summary="Test",
        category=category,
        status=OfferStatus.PUBLISHED,
    )
    item = OfferItem.objects.create(
        offer=offer,
        item_type="onderdeel",
        description="Onderdeel",
        confidence="0.950",
    )
    definition = AttributeDefinition.objects.create(
        category=definition_category,
        name="Kenmerk",
        key="kenmerk",
        data_type=AttributeDataType.TEXT,
    )
    ItemAttribute.objects.create(
        item=item,
        definition=definition,
        value="waarde",
        confidence="0.950",
    )
    return offer, definition


@pytest.mark.django_db
def test_category_supports_one_subcategory_level():
    energy = Category.objects.create(name="Energie", slug="energie")
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen", parent=energy)
    nested = Category(name="Residentieel", slug="residentieel", parent=solar)
    with pytest.raises(ValidationError):
        nested.full_clean()


@pytest.mark.django_db
def test_category_with_missing_parent_id_raises_validation_error():
    category = Category(name="Zonnepanelen", slug="zonnepanelen", parent_id=999_999)

    with pytest.raises(ValidationError) as exc_info:
        category.full_clean()

    assert "parent" in exc_info.value.message_dict


@pytest.mark.django_db
def test_root_category_passes_full_clean():
    category = Category(name="Energie", slug="energie")

    category.full_clean()


@pytest.mark.django_db
def test_direct_subcategory_passes_full_clean():
    energy = Category.objects.create(name="Energie", slug="energie")
    solar = Category(name="Zonnepanelen", slug="zonnepanelen", parent=energy)

    solar.full_clean()


@pytest.mark.django_db
def test_attribute_key_is_unique_per_category():
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen")
    AttributeDefinition.objects.create(
        category=solar,
        name="Vermogen",
        key="vermogen",
        data_type=AttributeDataType.DECIMAL,
        unit="Wp",
    )
    duplicate = AttributeDefinition(
        category=solar,
        name="Piekvermogen",
        key="vermogen",
        data_type=AttributeDataType.DECIMAL,
        unit="Wp",
    )
    with pytest.raises(ValidationError):
        duplicate.validate_constraints()


@pytest.mark.django_db
def test_attribute_key_database_constraint_is_enforced_per_category():
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen")
    values = {
        "category": solar,
        "name": "Vermogen",
        "key": "vermogen",
        "data_type": AttributeDataType.DECIMAL,
        "unit": "Wp",
    }
    AttributeDefinition.objects.create(**values)

    with pytest.raises(IntegrityError), transaction.atomic():
        AttributeDefinition.objects.create(**values)


@pytest.mark.django_db
def test_attribute_key_may_be_reused_in_different_categories():
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen")
    wind = Category.objects.create(name="Windenergie", slug="windenergie")
    values = {
        "name": "Vermogen",
        "key": "vermogen",
        "data_type": AttributeDataType.DECIMAL,
        "unit": "W",
    }

    AttributeDefinition.objects.create(category=solar, **values)
    AttributeDefinition.objects.create(category=wind, **values)


@pytest.mark.parametrize(
    "values",
    [
        {"is_active": False, "is_fallback": True},
        {"parent_slug": "parent", "is_fallback": True},
    ],
)
@pytest.mark.django_db
def test_fallback_category_must_be_active_root(values):
    values = values.copy()
    parent_slug = values.pop("parent_slug", None)
    parent = (
        Category.objects.create(name="Hoofdgroep", slug=parent_slug)
        if parent_slug
        else None
    )
    category = Category(name="Overig", slug="overig", parent=parent, **values)

    with pytest.raises(ValidationError) as exc_info:
        category.full_clean()

    assert "is_fallback" in exc_info.value.message_dict


@pytest.mark.django_db
def test_database_allows_only_one_fallback_category():
    Category.objects.create(
        name="Overig", slug="overig", is_active=True, is_fallback=True
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        Category.objects.create(
            name="Andere fallback",
            slug="andere-fallback",
            is_active=True,
            is_fallback=True,
        )


@pytest.mark.django_db
def test_database_requires_fallback_to_stay_active_and_root():
    fallback = Category.objects.create(
        name="Overig", slug="overig", is_active=True, is_fallback=True
    )
    parent = Category.objects.create(name="Hoofdgroep", slug="hoofdgroep")

    with pytest.raises(IntegrityError), transaction.atomic():
        Category.objects.filter(pk=fallback.pk).update(is_active=False)
    with pytest.raises(IntegrityError), transaction.atomic():
        Category.objects.filter(pk=fallback.pk).update(parent=parent)


@pytest.mark.django_db
def test_attribute_definition_move_rejects_existing_item_attributes_and_rolls_back():
    energy = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")
    _offer, definition = make_offer_with_attribute(
        category=energy, definition_category=energy
    )

    with pytest.raises(ValidationError), transaction.atomic():
        definition.category = other
        definition.full_clean()
        definition.save(update_fields=["category"])

    definition.refresh_from_db()
    assert definition.category == energy


@pytest.mark.django_db
def test_root_category_parent_change_rejects_existing_offer_and_rolls_back():
    energy = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")
    make_offer_with_attribute(category=energy, definition_category=energy)

    with pytest.raises(ValidationError), transaction.atomic():
        energy.parent = other
        energy.full_clean()
        energy.save(update_fields=["parent"])

    energy.refresh_from_db()
    assert energy.parent is None


@pytest.mark.django_db
def test_root_category_with_children_cannot_be_moved_below_another_root():
    energy = Category.objects.create(name="Energie", slug="energie")
    Category.objects.create(
        name="Zonnepanelen", slug="zonnepanelen", parent=energy
    )
    other = Category.objects.create(name="Bouw", slug="bouw")

    with pytest.raises(ValidationError), transaction.atomic():
        energy.parent = other
        energy.full_clean()
        energy.save(update_fields=["parent"])

    energy.refresh_from_db()
    assert energy.parent is None


@pytest.mark.django_db
def test_root_category_without_children_can_be_moved_below_another_root():
    energy = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")

    with transaction.atomic():
        energy.parent = other
        energy.full_clean()
        energy.save(update_fields=["parent"])

    energy.refresh_from_db()
    assert energy.parent == other


@pytest.mark.django_db
def test_subcategory_parent_change_rejects_existing_offer_and_rolls_back():
    energy = Category.objects.create(name="Energie", slug="energie")
    other = Category.objects.create(name="Bouw", slug="bouw")
    solar = Category.objects.create(
        name="Zonnepanelen", slug="zonnepanelen", parent=energy
    )
    offer, _definition = make_offer_with_attribute(
        category=energy, definition_category=solar
    )
    offer.subcategory = solar
    offer.save(update_fields=["subcategory"])

    with pytest.raises(ValidationError), transaction.atomic():
        solar.parent = other
        solar.full_clean()
        solar.save(update_fields=["parent"])

    solar.refresh_from_db()
    assert solar.parent == energy
