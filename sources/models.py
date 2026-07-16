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
    source_status = models.CharField(
        max_length=16,
        choices=SourceStatus.choices,
        default=SourceStatus.ACTIVE,
    )
    import_status = models.CharField(
        max_length=16,
        choices=ImportStatus.choices,
        default=ImportStatus.PENDING,
    )
    published_at = models.DateTimeField()
    modified_at = models.DateTimeField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    attempt_count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source_type", "external_id"],
                name="unique_source_identity",
            )
        ]

    def mark_removed(self) -> None:
        self.source_status = SourceStatus.REMOVED
        self.import_status = ImportStatus.PROCESSED
        self.last_synced_at = timezone.now()
        self.save(
            update_fields=["source_status", "import_status", "last_synced_at"]
        )
