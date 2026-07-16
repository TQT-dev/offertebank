import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from sources.models import ImportStatus, SourceRecord, SourceStatus, SourceType
from django.contrib import admin


@pytest.mark.django_db
def test_source_identity_is_unique():
    values = {
        "source_type": SourceType.FIXTURE,
        "external_id": "solar-001",
        "canonical_url": "https://example.invalid/solar-001",
        "published_at": timezone.now(),
    }
    SourceRecord.objects.create(**values)
    with pytest.raises(IntegrityError), transaction.atomic():
        SourceRecord.objects.create(**values)


@pytest.mark.django_db
def test_mark_removed_updates_public_source_state():
    source = SourceRecord.objects.create(
        source_type=SourceType.FIXTURE,
        external_id="airco-001",
        canonical_url="https://example.invalid/airco-001",
        published_at=timezone.now(),
    )
    source.mark_removed()
    source.refresh_from_db()
    assert source.source_status == SourceStatus.REMOVED
    assert source.import_status == ImportStatus.PROCESSED


def test_source_admin_exposes_attempt_and_sync_metadata():
    source_admin = admin.site._registry[SourceRecord]

    assert source_admin.list_display == (
        "source_type",
        "external_id",
        "source_status",
        "import_status",
        "attempt_count",
        "published_at",
        "modified_at",
        "last_synced_at",
    )
    assert source_admin.readonly_fields == (
        "attempt_count",
        "published_at",
        "modified_at",
        "last_synced_at",
    )
