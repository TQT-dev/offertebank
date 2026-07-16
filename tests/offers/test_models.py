from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from offers.models import (
    ExtractionEvidence,
    ItemAttribute,
    Offer,
    OfferItem,
    OfferStatus,
    PriceLine,
    PriceLineType,
)
from sources.models import SourceRecord, SourceType
from taxonomy.models import (
    AttributeDataType,
    AttributeDefinition,
    Category,
)


@pytest.fixture
def category(db):
    return Category.objects.create(name="Energie", slug="energie")


@pytest.fixture
def source(db):
    return SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="solar-001",
        canonical_url="https://example.invalid/solar-001",
        published_at=timezone.now(),
    )


@pytest.fixture
def offer(source, category):
    return Offer.objects.create(
        source=source,
        title="Zonnepanelen",
        summary="Twaalf panelen",
        category=category,
        status=OfferStatus.PUBLISHED,
        total_amount=Decimal("7800.00"),
        currency="EUR",
        amount_confidence=Decimal("0.95"),
        offer_date=date(2025, 5, 1),
        offer_date_confidence=Decimal("0.98"),
    )


def test_offer_uses_source_as_one_to_one_identity(offer):
    assert offer.source.offer == offer

    with pytest.raises(IntegrityError):
        Offer.objects.create(
            source=offer.source,
            title="Dubbele offerte",
            summary="Dezelfde bron",
            category=offer.category,
            status=OfferStatus.PROCESSED,
        )


def test_public_price_lines_uses_decimal_confidence_threshold(offer):
    hidden = PriceLine.objects.create(
        offer=offer,
        line_type=PriceLineType.MATERIAL,
        description="Onzekere panelen",
        amount=Decimal("5000"),
        currency="EUR",
        confidence=Decimal("0.899"),
    )
    public = PriceLine.objects.create(
        offer=offer,
        line_type=PriceLineType.LABOUR,
        description="Montage",
        amount=Decimal("1800"),
        currency="EUR",
        confidence=Decimal("0.900"),
    )

    assert list(offer.public_price_lines()) == [public]
    assert hidden not in offer.public_price_lines()


def test_public_items_uses_decimal_confidence_threshold(offer):
    hidden = OfferItem.objects.create(
        offer=offer,
        item_type="paneel",
        description="Onzeker paneel",
        confidence=Decimal("0.699"),
    )
    public = OfferItem.objects.create(
        offer=offer,
        item_type="omvormer",
        description="Omvormer",
        confidence=Decimal("0.700"),
    )

    assert list(offer.public_items()) == [public]
    assert hidden not in offer.public_items()


@pytest.mark.parametrize(
    ("confidence", "expected"),
    [
        (Decimal("0.899"), None),
        (Decimal("0.900"), Decimal("7800.00")),
        (None, None),
    ],
)
def test_public_total_amount_uses_decimal_confidence_threshold(
    offer, confidence, expected
):
    offer.amount_confidence = confidence

    assert offer.public_total_amount == expected


@pytest.mark.parametrize("invalid_confidence", [Decimal("-0.001"), Decimal("1.001")])
def test_offer_confidence_fields_are_bounded(offer, invalid_confidence):
    for field_name in (
        "amount_confidence",
        "offer_date_confidence",
        "location_confidence",
    ):
        setattr(offer, field_name, invalid_confidence)
        with pytest.raises(ValidationError) as exc_info:
            offer.full_clean()
        assert field_name in exc_info.value.message_dict
        setattr(offer, field_name, None)


@pytest.mark.parametrize("invalid_confidence", [Decimal("-0.001"), Decimal("1.001")])
def test_related_model_confidence_fields_are_bounded(
    offer, category, invalid_confidence
):
    item = OfferItem(
        offer=offer,
        item_type="paneel",
        description="Paneel",
        confidence=invalid_confidence,
    )
    price_line = PriceLine(
        offer=offer,
        line_type=PriceLineType.MATERIAL,
        description="Paneel",
        amount=Decimal("5000"),
        currency="EUR",
        confidence=invalid_confidence,
    )
    evidence = ExtractionEvidence(
        offer=offer,
        field_path="total_amount",
        confidence=invalid_confidence,
        method="fixture",
        pipeline_version=1,
    )
    definition = AttributeDefinition.objects.create(
        category=category,
        name="Vermogen",
        key="vermogen",
        data_type=AttributeDataType.INTEGER,
        unit="Wp",
    )
    attribute = ItemAttribute(
        item=item,
        definition=definition,
        value=400,
        confidence=invalid_confidence,
    )

    for instance in (item, price_line, evidence, attribute):
        with pytest.raises(ValidationError) as exc_info:
            instance.full_clean()
        assert "confidence" in exc_info.value.message_dict


@pytest.mark.parametrize("boundary", [Decimal("0.000"), Decimal("1.000")])
@pytest.mark.parametrize(
    ("model_name", "field_name"),
    [
        ("offer", "amount_confidence"),
        ("offer", "offer_date_confidence"),
        ("offer", "location_confidence"),
        ("item", "confidence"),
        ("attribute", "confidence"),
        ("price_line", "confidence"),
        ("evidence", "confidence"),
    ],
)
def test_confidence_fields_accept_inclusive_boundaries(
    offer, category, model_name, field_name, boundary
):
    if model_name == "offer":
        instance = offer
    elif model_name == "item":
        instance = OfferItem(
            offer=offer,
            item_type="paneel",
            description="Paneel",
            confidence=Decimal("0.500"),
        )
    elif model_name == "attribute":
        item = OfferItem.objects.create(
            offer=offer,
            item_type="paneel",
            description="Paneel",
            confidence=Decimal("0.500"),
        )
        definition = AttributeDefinition.objects.create(
            category=category,
            name="Vermogen",
            key="vermogen",
            data_type=AttributeDataType.INTEGER,
            unit="Wp",
        )
        instance = ItemAttribute(
            item=item,
            definition=definition,
            value=400,
            confidence=Decimal("0.500"),
        )
    elif model_name == "price_line":
        instance = PriceLine(
            offer=offer,
            line_type=PriceLineType.MATERIAL,
            description="Paneel",
            amount=Decimal("5000"),
            currency="EUR",
            confidence=Decimal("0.500"),
        )
    else:
        instance = ExtractionEvidence(
            offer=offer,
            field_path="total_amount",
            confidence=Decimal("0.500"),
            method="fixture",
            pipeline_version=1,
        )

    setattr(instance, field_name, boundary)

    instance.full_clean()


def test_offer_category_is_protected_from_deletion(offer):
    with pytest.raises(ProtectedError) as exc_info:
        offer.category.delete()

    assert offer in exc_info.value.protected_objects


def test_offer_relations_use_protect_and_cascade_delete_behaviour(offer, category):
    subcategory = Category.objects.create(
        name="Zonnepanelen",
        slug="zonnepanelen",
        parent=category,
    )
    offer.subcategory = subcategory
    offer.save(update_fields=["subcategory"])
    item = OfferItem.objects.create(
        offer=offer,
        item_type="paneel",
        description="Paneel",
        confidence=Decimal("0.95"),
    )
    definition = AttributeDefinition.objects.create(
        category=category,
        name="Vermogen",
        key="vermogen",
        data_type=AttributeDataType.INTEGER,
        unit="Wp",
    )
    attribute = ItemAttribute.objects.create(
        item=item,
        definition=definition,
        value=400,
        confidence=Decimal("0.95"),
    )
    PriceLine.objects.create(
        offer=offer,
        line_type=PriceLineType.TOTAL,
        description="Eindtotaal",
        amount=Decimal("7800"),
        currency="EUR",
        confidence=Decimal("0.99"),
    )
    evidence_value = {"amount": "7800.00", "currency": "EUR"}
    evidence = ExtractionEvidence.objects.create(
        offer=offer,
        field_path="total_amount",
        normalized_value=evidence_value,
        confidence=Decimal("0.99"),
        method="fixture",
        pipeline_version=1,
    )

    attribute.refresh_from_db()
    evidence.refresh_from_db()

    assert isinstance(attribute.value, int)
    assert attribute.value == 400
    assert isinstance(evidence.normalized_value, dict)
    assert evidence.normalized_value == evidence_value

    with pytest.raises(ProtectedError):
        offer.source.delete()
    with pytest.raises(ProtectedError):
        subcategory.delete()
    with pytest.raises(ProtectedError):
        definition.delete()

    offer.delete()

    assert not OfferItem.objects.exists()
    assert not ItemAttribute.objects.exists()
    assert not PriceLine.objects.exists()
    assert not ExtractionEvidence.objects.exists()
