from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


CONFIDENCE_VALIDATORS = [
    MinValueValidator(Decimal("0")),
    MaxValueValidator(Decimal("1")),
]


class OfferStatus(models.TextChoices):
    PROCESSED = "processed", "Verwerkt"
    PUBLISHED = "published", "Gepubliceerd"
    LIMITED = "limited", "Beperkt"
    PRIVACY_BLOCKED = "privacy_blocked", "Privacy geblokkeerd"
    TECHNICAL_FAILED = "technical_failed", "Technisch mislukt"
    REMOVED = "removed", "Verwijderd"


class Offer(models.Model):
    source = models.OneToOneField(
        "sources.SourceRecord",
        on_delete=models.PROTECT,
        related_name="offer",
    )
    title = models.CharField(max_length=200)
    summary = models.TextField()
    category = models.ForeignKey(
        "taxonomy.Category",
        on_delete=models.PROTECT,
        related_name="offers",
    )
    subcategory = models.ForeignKey(
        "taxonomy.Category",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="subcategory_offers",
    )
    status = models.CharField(max_length=24, choices=OfferStatus.choices)
    total_amount = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
    )
    currency = models.CharField(max_length=3, blank=True)
    amount_confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=CONFIDENCE_VALIDATORS,
    )
    offer_date = models.DateField(null=True, blank=True)
    offer_date_confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=CONFIDENCE_VALIDATORS,
    )
    country = models.CharField(max_length=2, blank=True)
    region = models.CharField(max_length=100, blank=True)
    municipality = models.CharField(max_length=100, blank=True)
    location_confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        null=True,
        blank=True,
        validators=CONFIDENCE_VALIDATORS,
    )
    pipeline_version = models.PositiveIntegerField(default=1)
    processed_at = models.DateTimeField(auto_now=True)

    def public_price_lines(self):
        return self.price_lines.filter(confidence__gte=Decimal("0.90"))

    def public_items(self):
        return self.items.filter(confidence__gte=Decimal("0.70"))

    @property
    def public_total_amount(self):
        if (
            self.amount_confidence is not None
            and self.amount_confidence >= Decimal("0.90")
        ):
            return self.total_amount
        return None


class OfferItem(models.Model):
    offer = models.ForeignKey(
        Offer,
        on_delete=models.CASCADE,
        related_name="items",
    )
    item_type = models.CharField(max_length=100)
    description = models.CharField(max_length=300)
    brand = models.CharField(max_length=100, blank=True)
    model = models.CharField(max_length=100, blank=True)
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
    )
    unit = models.CharField(max_length=24, blank=True)
    confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        validators=CONFIDENCE_VALIDATORS,
    )


class ItemAttribute(models.Model):
    item = models.ForeignKey(
        OfferItem,
        on_delete=models.CASCADE,
        related_name="attributes",
    )
    definition = models.ForeignKey(
        "taxonomy.AttributeDefinition",
        on_delete=models.PROTECT,
    )
    value = models.JSONField()
    confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        validators=CONFIDENCE_VALIDATORS,
    )


class PriceLineType(models.TextChoices):
    MATERIAL = "material", "Materiaal"
    LABOUR = "labour", "Arbeid"
    TRAVEL = "travel", "Voorrijkosten"
    DISCOUNT = "discount", "Korting"
    VAT = "vat", "Btw"
    OTHER = "other", "Overig"
    TOTAL = "total", "Eindtotaal"


class PriceLine(models.Model):
    offer = models.ForeignKey(
        Offer,
        on_delete=models.CASCADE,
        related_name="price_lines",
    )
    line_type = models.CharField(max_length=16, choices=PriceLineType.choices)
    description = models.CharField(max_length=300)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3)
    confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        validators=CONFIDENCE_VALIDATORS,
    )


class ExtractionEvidence(models.Model):
    offer = models.ForeignKey(
        Offer,
        on_delete=models.CASCADE,
        related_name="evidence",
    )
    field_path = models.CharField(max_length=200)
    normalized_value = models.JSONField(null=True, blank=True)
    confidence = models.DecimalField(
        max_digits=4,
        decimal_places=3,
        validators=CONFIDENCE_VALIDATORS,
    )
    method = models.CharField(max_length=50)
    pipeline_version = models.PositiveIntegerField()
    omission_reason = models.CharField(max_length=200, blank=True)
    extracted_at = models.DateTimeField(auto_now_add=True)
