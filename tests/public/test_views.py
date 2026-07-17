from datetime import date
from decimal import Decimal

import pytest
from django.conf import settings
from django.test import override_settings
from django.urls import include, path, reverse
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
urlpatterns = [path("catalogus/", include("public.urls"))]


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
    offer_date_confidence=Decimal("0.95"),
    location_confidence=Decimal("0.95"),
    municipality="",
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
        offer_date_confidence=offer_date_confidence,
        country=country,
        municipality=municipality,
        location_confidence=location_confidence,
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


def test_country_filter_keeps_match_and_excludes_other_country(
    client, published_offer, category
):
    nl_offer = make_offer(
        category=category,
        external_id="public-nl",
        title="Nederlandse warmtepomp",
        country="NL",
    )

    nl_response = client.get("/", {"country": "NL"})
    be_response = client.get("/", {"country": "BE"})

    assert nl_response.status_code == 200
    assert nl_offer.title in nl_response.content.decode()
    assert published_offer.title not in nl_response.content.decode()
    assert be_response.status_code == 200
    assert published_offer.title in be_response.content.decode()
    assert nl_offer.title not in be_response.content.decode()


def test_year_filter_uses_offer_date_year(client, published_offer):
    response = client.get("/", {"year": "2025"})
    excluded = client.get("/", {"year": "2024"})

    assert "Airco offerte" in response.content.decode()
    assert "Airco offerte" not in excluded.content.decode()


@pytest.mark.parametrize(
    "invalid_year",
    [
        "onbekend",
        "2025.5",
        "-1",
        "",
        "0",
        "0000",
        "²",
        "025",
        "02024",
        pytest.param("9" * 5000, id="extremely-long-digits"),
    ],
)
def test_invalid_year_is_safely_ignored(client, published_offer, invalid_year):
    response = client.get("/", {"year": invalid_year})

    assert response.status_code == 200
    assert "Airco offerte" in response.content.decode()


def test_four_ascii_digit_year_is_applied(client, published_offer):
    matching = client.get("/", {"year": "2025"})
    non_matching = client.get("/", {"year": "2024"})

    assert published_offer.title in matching.content.decode()
    assert published_offer.title not in non_matching.content.decode()


@pytest.mark.parametrize("year", ["0001", "9999"])
def test_four_ascii_digit_calendar_year_boundaries_are_applied(
    client, published_offer, year
):
    published_offer.offer_date = date(int(year), 1, 1)
    published_offer.save(update_fields=["offer_date"])

    response = client.get("/", {"year": year})

    assert response.status_code == 200
    assert published_offer.title in response.content.decode()


@pytest.mark.parametrize(
    "canonical_url",
    ["http://example.invalid/public-001", "https://example.invalid/public-001"],
)
def test_detail_links_to_safe_http_source_with_safe_rel(
    client, published_offer, canonical_url
):
    published_offer.source.canonical_url = canonical_url
    published_offer.source.save(update_fields=["canonical_url"])

    response = client.get(f"/offertes/{published_offer.pk}/")
    body = response.content.decode()

    assert response.status_code == 200
    assert f'href="{canonical_url}"' in body
    assert 'class="source-link"' in body
    assert 'rel="noopener noreferrer"' in body


@pytest.mark.parametrize(
    "canonical_url",
    [
        "javascript:alert(1)",
        "data:text/html,example",
        "//example.invalid/public-001",
        "https:/missing-netloc",
    ],
)
def test_detail_omits_unsafe_source_link(client, published_offer, canonical_url):
    published_offer.source.canonical_url = canonical_url
    published_offer.source.save(update_fields=["canonical_url"])

    response = client.get(f"/offertes/{published_offer.pk}/")
    body = response.content.decode()

    assert response.status_code == 200
    assert 'class="source-link"' not in body
    assert f'href="{canonical_url}"' not in body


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


@pytest.mark.parametrize("confidence", [None, Decimal("0.899")])
@pytest.mark.parametrize("path", ["/", "/offertes/{pk}/"])
def test_date_and_location_below_public_confidence_are_hidden(
    client, published_offer, path, confidence
):
    published_offer.offer_date_confidence = confidence
    published_offer.location_confidence = confidence
    published_offer.municipality = "Mechelen"
    published_offer.save(
        update_fields=[
            "offer_date_confidence",
            "location_confidence",
            "municipality",
        ]
    )

    body = client.get(path.format(pk=published_offer.pk)).content.decode()

    assert "1 juni 2025" not in body
    assert "BE" not in body
    assert "Antwerpen" not in body
    assert "Mechelen" not in body


@pytest.mark.parametrize("path", ["/", "/offertes/{pk}/"])
def test_date_and_complete_location_at_public_confidence_are_visible(
    client, published_offer, path
):
    published_offer.offer_date_confidence = Decimal("0.900")
    published_offer.location_confidence = Decimal("0.900")
    published_offer.municipality = "Mechelen"
    published_offer.save(
        update_fields=[
            "offer_date_confidence",
            "location_confidence",
            "municipality",
        ]
    )

    body = client.get(path.format(pk=published_offer.pk)).content.decode()

    assert "1 juni 2025" in body
    assert "BE" in body
    assert "Antwerpen" in body
    assert "Mechelen" in body


@pytest.mark.parametrize("confidence", [None, Decimal("0.899")])
def test_country_filter_does_not_reveal_low_confidence_location(
    client, published_offer, confidence
):
    published_offer.location_confidence = confidence
    published_offer.save(update_fields=["location_confidence"])

    body = client.get("/", {"country": "BE"}).content.decode()

    assert published_offer.title not in body


@pytest.mark.parametrize("confidence", [None, Decimal("0.899")])
def test_year_filter_does_not_reveal_low_confidence_date(
    client, published_offer, confidence
):
    published_offer.offer_date_confidence = confidence
    published_offer.save(update_fields=["offer_date_confidence"])

    body = client.get("/", {"year": "2025"}).content.decode()

    assert published_offer.title not in body


def test_zero_total_is_visible_when_confidence_is_high(client, published_offer):
    published_offer.total_amount = Decimal("0.00")
    published_offer.save(update_fields=["total_amount"])

    list_body = client.get("/").content.decode()
    detail_body = client.get(f"/offertes/{published_offer.pk}/").content.decode()

    assert "EUR 0,00" in list_body
    assert "EUR 0,00" in detail_body


@pytest.mark.parametrize(
    "canonical_url",
    [
        "https://user:secret@example.invalid/public-001",
        "https://example.invalid\\@evil.invalid/public-001",
        "https://exa mple.invalid/public-001",
        "https://example.invalid/public-001\nmalicious",
        "https://not-fixture.example/public-001",
    ],
)
def test_detail_omits_credentials_malformed_and_non_fixture_source_links(
    client, published_offer, canonical_url
):
    published_offer.source.canonical_url = canonical_url
    published_offer.source.save(update_fields=["canonical_url"])

    body = client.get(f"/offertes/{published_offer.pk}/").content.decode()

    assert 'class="source-link"' not in body


@pytest.mark.django_db
def test_offer_list_paginates_twenty_and_preserves_filters(
    client, category, django_assert_num_queries
):
    for index in range(21):
        make_offer(
            category=category,
            external_id=f"page-{index:02d}",
            title=f"Zoekterm offerte {index:02d}",
            country="NL",
        )

    with django_assert_num_queries(2):
        response = client.get(
            "/", {"q": "Zoekterm", "country": "NL", "page": "2"}
        )

    body = response.content.decode()
    assert response.status_code == 200
    assert body.count('class="offer-card"') == 1
    assert "q=Zoekterm&amp;country=NL&amp;page=1" in body


def test_search_input_is_limited_to_two_hundred_characters(client, published_offer):
    query = "a" * 250

    response = client.get("/", {"q": query})

    assert response.status_code == 200
    assert response.context["query"] == "a" * 200


@pytest.mark.django_db
def test_pagination_uses_only_normalized_allowed_filters(client, category):
    query = "zoek term " * 25
    bounded_query = query.strip()[:200]
    for index in range(21):
        make_offer(
            category=category,
            external_id=f"bounded-page-{index:02d}",
            title=f"Offerte {index:02d}",
            summary=bounded_query,
            country="NL",
            offer_date=date(2024, 3, 2),
        )

    response = client.get(
        "/",
        {
            "q": query,
            "category": category.slug,
            "country": "NL",
            "year": "2024",
            "ignored": "niet-behouden",
            "page": "2",
        },
    )

    body = response.content.decode()
    encoded_query = bounded_query.replace(" ", "+")
    assert response.status_code == 200
    assert body.count('class="offer-card"') == 1
    assert (
        f"q={encoded_query}&amp;category={category.slug}&amp;country=NL"
        "&amp;year=2024&amp;page=1"
    ) in body
    assert query.replace(" ", "+") not in body
    assert "ignored=" not in body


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


@pytest.mark.parametrize("path", ["/", "/offertes/{pk}/"])
def test_stylesheet_path_is_root_relative(client, published_offer, path):
    response = client.get(path.format(pk=published_offer.pk))

    assert settings.STATIC_URL == "/static/"
    assert 'href="/static/css/site.css"' in response.content.decode()


def test_filter_css_prevents_overflow_and_uses_tablet_breakpoint():
    css = (settings.BASE_DIR / "static" / "css" / "site.css").read_text(
        encoding="utf-8"
    )

    assert "*, *::before, *::after { box-sizing: border-box; }" in css
    assert (
        ".filters > label { display: grid; gap: .25rem; min-width: 0; }" in css
    )
    assert "input, select { min-width: 0; width: 100%; }" in css
    assert (
        "@media (min-width: 48rem) { .filters { grid-template-columns: "
        "repeat(2, 1fr); }" in css
    )
    assert (
        "@media (min-width: 72rem) { .filters { grid-template-columns: "
        "repeat(5, 1fr);" in css
    )


@override_settings(ROOT_URLCONF=__name__)
def test_internal_links_resolve_named_offer_list_route(client, published_offer):
    list_url = reverse("public:offer_list")
    detail_url = reverse("public:offer_detail", args=[published_offer.pk])

    list_body = client.get(list_url).content.decode()
    detail_body = client.get(detail_url).content.decode()

    assert list_url == "/catalogus/"
    assert list_body.count(f'href="{list_url}"') == 1
    assert detail_body.count(f'href="{list_url}"') == 2
