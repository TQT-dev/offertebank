from dataclasses import replace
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
        searchable_text = " ".join(
            [fixture.external_id, fixture.title, fixture.summary, fixture.canonical_url]
        ).lower()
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
