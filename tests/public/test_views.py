from datetime import date
from decimal import Decimal

import pytest
from django.utils import timezone

from offers.models import Offer, OfferStatus
from sources.models import SourceRecord, SourceType
from taxonomy.models import Category


DISCLOSURE = (
    "Deze gegevens zijn automatisch herkend. Controleer de oorspronkelijke "
    "offerte via Reddit of de bronlink."
)
NON_PUBLISHED_STATUSES = [
    status
    for status, _label in OfferStatus.choices
    if status != OfferStatus.PUBLISHED
]


@pytest.fixture
def category(db):
    return Category.objects.create(name="Airco", slug="airco")


@pytest.fixture
def published_offer(db, category):
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="public-001",
        canonical_url="https://example.invalid/public-001",
        published_at=timezone.now(),
    )
    return Offer.objects.create(
        source=source,
        title="Airco offerte",
        summary="Twee binnenunits",
        category=category,
        status=OfferStatus.PUBLISHED,
        total_amount=Decimal("4200.00"),
        currency="EUR",
        amount_confidence=Decimal("0.95"),
        offer_date=date(2025, 6, 1),
        offer_date_confidence=Decimal("0.98"),
        country="BE",
        region="Antwerpen",
        location_confidence=Decimal("0.96"),
    )


def make_offer(
    *,
    category,
    external_id,
    title="Warmtepomp offerte",
    summary="Stille buitenunit",
    status=OfferStatus.PUBLISHED,
    country="NL",
    offer_date=date(2024, 3, 2),
    amount_confidence=Decimal("0.95"),
):
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id=external_id,
        canonical_url=f"https://example.invalid/{external_id}",
        published_at=timezone.now(),
    )
    return Offer.objects.create(
        source=source,
        title=title,
        summary=summary,
        category=category,
        status=status,
        total_amount=Decimal("8750.00"),
        currency="EUR",
        amount_confidence=amount_confidence,
        offer_date=offer_date,
        country=country,
    )


def test_list_shows_published_offer(client, published_offer):
    response = client.get("/")

    assert response.status_code == 200
    assert "Airco offerte" in response.content.decode()


@pytest.mark.parametrize("status", NON_PUBLISHED_STATUSES)
def test_list_hides_every_non_published_status(client, published_offer, status):
    published_offer.status = status
    published_offer.save(update_fields=["status"])

    response = client.get("/")

    assert response.status_code == 200
    assert "Airco offerte" not in response.content.decode()


@pytest.mark.parametrize("status", NON_PUBLISHED_STATUSES)
def test_detail_returns_404_for_every_non_published_status(
    client, published_offer, status
):
    published_response = client.get(f"/offertes/{published_offer.pk}/")

    assert published_response.status_code == 200

    published_offer.status = status
    published_offer.save(update_fields=["status"])

    response = client.get(f"/offertes/{published_offer.pk}/")

    assert response.status_code == 404


@pytest.mark.parametrize("query", ["Airco", "binnenunits"])
def test_query_searches_title_and_summary(client, published_offer, query):
    response = client.get("/", {"q": query})

    assert response.status_code == 200
    assert "Airco offerte" in response.content.decode()


def test_query_excludes_non_matching_offer(client, published_offer):
    response = client.get("/", {"q": "zonnepanelen"})

    assert response.status_code == 200
    assert "Airco offerte" not in response.content.decode()


def test_category_filter_uses_slug(client, published_offer):
    response = client.get("/", {"category": "airco"})
    excluded = client.get("/", {"category": "zonnepanelen"})

    assert "Airco offerte" in response.content.decode()
    assert "Airco offerte" not in excluded.content.decode()


def test_country_filter_excludes_other_country(client, published_offer):
    response = client.get("/", {"country": "NL"})

    assert response.status_code == 200
    assert "Airco offerte" not in response.content.decode()


def test_year_filter_uses_offer_date_year(client, published_offer):
    response = client.get("/", {"year": "2025"})
    excluded = client.get("/", {"year": "2024"})

    assert "Airco offerte" in response.content.decode()
    assert "Airco offerte" not in excluded.content.decode()


@pytest.mark.parametrize(
    "invalid_year", ["onbekend", "2025.5", "-1", "", "0", "999999999999"]
)
def test_invalid_year_is_safely_ignored(client, published_offer, invalid_year):
    response = client.get("/", {"year": invalid_year})

    assert response.status_code == 200
    assert "Airco offerte" in response.content.decode()


def test_detail_links_to_original_source_with_safe_rel(client, published_offer):
    response = client.get(f"/offertes/{published_offer.pk}/")
    body = response.content.decode()

    assert response.status_code == 200
    assert f'href="{published_offer.source.canonical_url}"' in body
    assert 'rel="noopener noreferrer"' in body


@pytest.mark.parametrize("path", ["/", "/offertes/{pk}/"])
def test_amount_below_public_confidence_is_hidden(client, published_offer, path):
    published_offer.amount_confidence = Decimal("0.899")
    published_offer.save(update_fields=["amount_confidence"])

    response = client.get(path.format(pk=published_offer.pk))

    assert response.status_code == 200
    assert "4200,00" not in response.content.decode()


@pytest.mark.parametrize("path", ["/", "/offertes/{pk}/"])
def test_amount_at_public_confidence_is_visible(client, published_offer, path):
    published_offer.amount_confidence = Decimal("0.900")
    published_offer.save(update_fields=["amount_confidence"])

    response = client.get(path.format(pk=published_offer.pk))

    assert "EUR 4200,00" in response.content.decode()


def test_disclosure_is_present_on_list_and_detail(client, published_offer):
    list_response = client.get("/")
    detail_response = client.get(f"/offertes/{published_offer.pk}/")

    assert DISCLOSURE in list_response.content.decode()
    assert DISCLOSURE in detail_response.content.decode()


def test_missing_optional_safe_fields_render_without_error(client, category):
    offer = make_offer(
        category=category,
        external_id="public-empty-fields",
        title="Offerte met beperkte gegevens",
        summary="Alleen veilige basisinformatie",
        country="",
        offer_date=None,
        amount_confidence=None,
    )
    offer.total_amount = None
    offer.currency = ""
    offer.region = ""
    offer.offer_date_confidence = None
    offer.location_confidence = None
    offer.save(
        update_fields=[
            "total_amount",
            "currency",
            "region",
            "offer_date_confidence",
            "location_confidence",
        ]
    )

    list_response = client.get("/")
    detail_response = client.get(f"/offertes/{offer.pk}/")

    assert list_response.status_code == 200
    assert detail_response.status_code == 200
    assert "Offerte met beperkte gegevens" in list_response.content.decode()
    assert "Offerte met beperkte gegevens" in detail_response.content.decode()


def test_list_uses_semantic_mobile_friendly_dutch_markup(client, published_offer):
    body = client.get("/").content.decode()

    assert '<html lang="nl">' in body
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in body
    assert '<main id="inhoud">' in body
    assert '<form method="get" class="filters">' in body
    assert "Vergelijk offertes" in body
    assert "Ga naar de inhoud" in body
