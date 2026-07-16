import json
from dataclasses import fields, replace
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from django.core.management import call_command
from django.utils import timezone

from ingestion.fixtures import load_fixture_offers
from ingestion.services import import_fixture
from offers.models import Offer
from sources.models import SourceRecord, SourceType


FIXTURE_PATH = Path("fixtures/offers.json")
VALID_ROW = {
    "external_id": "test-001",
    "canonical_url": "https://example.invalid/offers/test-001",
    "published_at": "2025-05-03T10:00:00+02:00",
    "title": "Fictieve testofferte",
    "summary": "Fictieve offerte voor loadertests.",
    "category_slug": "testcategorie",
    "category_name": "Testcategorie",
    "total_amount": "100.00",
    "currency": "EUR",
    "amount_confidence": "0.90",
    "offer_date": "2025-05-01",
    "offer_date_confidence": "0.90",
    "country": "NL",
    "region": "Testregio",
    "municipality": "Testgemeente",
    "location_confidence": "0.90",
}


@pytest.fixture
def fixture_file():
    path = Path("tests/ingestion/.fixture-input.json")

    def write(payload):
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    yield write
    path.unlink(missing_ok=True)


@pytest.mark.parametrize(
    "field_name",
    [
        "total_amount",
        "amount_confidence",
        "offer_date_confidence",
        "location_confidence",
    ],
)
@pytest.mark.parametrize(
    ("raw_value", "expected"),
    [(0, Decimal("0")), ("0", Decimal("0")), (None, None)],
)
def test_optional_decimal_fields_distinguish_zero_from_null(
    fixture_file,
    field_name,
    raw_value,
    expected,
):
    row = {**VALID_ROW, field_name: raw_value}

    fixture = load_fixture_offers(fixture_file([row]))[0]

    assert getattr(fixture, field_name) == expected


def test_loader_rejects_non_list_json_root(fixture_file):
    with pytest.raises(ValueError, match=r"root.*list"):
        load_fixture_offers(fixture_file(VALID_ROW))


def test_loader_rejects_non_object_record_with_row_index(fixture_file):
    with pytest.raises(ValueError, match=r"row 0.*object"):
        load_fixture_offers(fixture_file(["not-an-object"]))


@pytest.mark.parametrize(
    "missing_field",
    [
        "external_id",
        "canonical_url",
        "published_at",
        "title",
        "summary",
        "category_slug",
        "category_name",
    ],
)
def test_loader_rejects_missing_required_field_with_context(
    fixture_file,
    missing_field,
):
    row = {**VALID_ROW}
    del row[missing_field]

    with pytest.raises(ValueError) as error:
        load_fixture_offers(fixture_file([row]))

    assert missing_field in str(error.value)
    assert ("test-001" if missing_field != "external_id" else "row 0") in str(
        error.value
    )


@pytest.mark.parametrize(
    ("field_name", "invalid_value", "expected_type"),
    [
        ("total_amount", "not-a-decimal", "decimal"),
        ("offer_date", "not-a-date", "date"),
        ("published_at", "not-a-datetime", "datetime"),
    ],
)
def test_loader_rejects_invalid_typed_value_with_field_and_external_id(
    fixture_file,
    field_name,
    invalid_value,
    expected_type,
):
    row = {**VALID_ROW, field_name: invalid_value}

    with pytest.raises(ValueError) as error:
        load_fixture_offers(fixture_file([row]))

    message = str(error.value)
    assert "test-001" in message
    assert field_name in message
    assert expected_type in message.lower()


def test_loader_rejects_naive_published_at_with_field_and_external_id(
    fixture_file,
):
    row = {**VALID_ROW, "published_at": "2025-05-03T10:00:00"}

    with pytest.raises(ValueError) as error:
        load_fixture_offers(fixture_file([row]))

    message = str(error.value)
    assert "test-001" in message
    assert "published_at" in message
    assert "timezone offset" in message.lower()


@pytest.mark.django_db
def test_fixture_import_is_idempotent():
    fixture = load_fixture_offers(FIXTURE_PATH)[0]

    first, first_created = import_fixture(fixture)
    second, second_created = import_fixture(fixture)

    assert first.pk == second.pk
    assert first_created is True
    assert second_created is False
    assert Offer.objects.count() == 1
    assert SourceRecord.objects.count() == 1


@pytest.mark.django_db
def test_changed_fixture_updates_the_same_offer():
    fixture = load_fixture_offers(FIXTURE_PATH)[0]
    original, created = import_fixture(fixture)

    updated, updated_created = import_fixture(
        replace(
            fixture,
            title="Bijgewerkte fictieve zonnepanelenofferte",
            summary="Gewijzigde fictieve samenvatting.",
        )
    )

    original.refresh_from_db()
    assert created is True
    assert updated_created is False
    assert updated.pk == original.pk
    assert original.title == "Bijgewerkte fictieve zonnepanelenofferte"
    assert original.summary == "Gewijzigde fictieve samenvatting."
    assert Offer.objects.count() == 1


@pytest.mark.django_db
def test_changed_source_metadata_preserves_unique_source_identity():
    fixture = load_fixture_offers(FIXTURE_PATH)[0]
    offer, _ = import_fixture(fixture)
    original_source_id = offer.source_id

    updated_offer, _ = import_fixture(
        replace(
            fixture,
            canonical_url="https://example.invalid/offers/solar-001-revised",
        )
    )

    source = SourceRecord.objects.get(
        source_type=SourceType.FIXTURE,
        external_id=fixture.external_id,
    )
    assert updated_offer.source_id == original_source_id == source.pk
    assert source.canonical_url.endswith("solar-001-revised")
    assert SourceRecord.objects.count() == 1


@pytest.mark.django_db
def test_published_dates_remain_timezone_aware():
    fixture = load_fixture_offers(FIXTURE_PATH)[0]
    assert timezone.is_aware(fixture.published_at)

    offer, _ = import_fixture(fixture)
    source = SourceRecord.objects.get(pk=offer.source_id)

    assert timezone.is_aware(source.published_at)
    assert source.published_at == fixture.published_at


def test_all_three_fixture_records_are_fictional_and_privacy_safe():
    fixtures = load_fixture_offers(FIXTURE_PATH)

    assert [fixture.external_id for fixture in fixtures] == [
        "solar-001",
        "airco-001",
        "other-001",
    ]
    assert [fixture.canonical_url for fixture in fixtures] == [
        "https://example.invalid/offers/solar-001",
        "https://example.invalid/offers/airco-001",
        "https://example.invalid/offers/other-001",
    ]
    assert len(fixtures) == 3

    for fixture in fixtures:
        parsed_url = urlsplit(fixture.canonical_url)
        values_by_field = {
            field.name: getattr(fixture, field.name) for field in fields(fixture)
        }
        searchable_text = " ".join(
            str(value) for value in values_by_field.values() if value is not None
        ).lower()
        assert set(values_by_field) == {
            "external_id",
            "canonical_url",
            "published_at",
            "title",
            "summary",
            "category_slug",
            "category_name",
            "total_amount",
            "currency",
            "amount_confidence",
            "offer_date",
            "offer_date_confidence",
            "country",
            "region",
            "municipality",
            "location_confidence",
        }
        assert parsed_url.hostname == "example.invalid"
        assert parsed_url.username is None
        assert parsed_url.password is None
        assert "reddit" not in searchable_text
        assert "@" not in searchable_text
        assert "fictieve" in fixture.summary.lower()


@pytest.mark.django_db
def test_management_command_counts_only_new_offers(capsys):
    call_command("import_fixtures", FIXTURE_PATH)
    first_output = capsys.readouterr().out

    call_command("import_fixtures", FIXTURE_PATH)
    second_output = capsys.readouterr().out

    assert "3 nieuwe offertes geïmporteerd." in first_output
    assert "0 nieuwe offertes geïmporteerd." in second_output
    assert Offer.objects.count() == 3
    assert SourceRecord.objects.count() == 3
