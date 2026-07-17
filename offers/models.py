from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


CONFIDENCE_VALIDATORS = [
    MinValueValidator(Decimal("0")),
    MaxValueValidator(Decimal("1")),
]
HIGH_CONFIDENCE = Decimal("0.90")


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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount_confidence__isnull=True)
                | (
                    models.Q(amount_confidence__gte=0)
                    & models.Q(amount_confidence__lte=1)
                ),
                name="offer_amount_confidence_unit_interval",
            ),
            models.CheckConstraint(
                condition=models.Q(offer_date_confidence__isnull=True)
                | (
                    models.Q(offer_date_confidence__gte=0)
                    & models.Q(offer_date_confidence__lte=1)
                ),
                name="offer_date_confidence_unit_interval",
            ),
            models.CheckConstraint(
                condition=models.Q(location_confidence__isnull=True)
                | (
                    models.Q(location_confidence__gte=0)
                    & models.Q(location_confidence__lte=1)
                ),
                name="offer_location_confidence_unit_interval",
            ),
        ]

    def clean(self) -> None:
        errors = {}
        if self.category_id:
            try:
                if self.category.parent_id is not None:
                    errors["category"] = "De hoofdcategorie moet een rootcategorie zijn."
            except self._meta.get_field("category").remote_field.model.DoesNotExist:
                pass
        if self.subcategory_id:
            try:
                if self.subcategory.parent_id != self.category_id:
                    errors["subcategory"] = (
                        "De subcategorie moet een direct kind van de hoofdcategorie zijn."
                    )
            except self._meta.get_field("subcategory").remote_field.model.DoesNotExist:
                pass
        if self.pk:
            allowed_category_ids = {
                category_id
                for category_id in (self.category_id, self.subcategory_id)
                if category_id is not None
            }
            if ItemAttribute.objects.filter(item__offer_id=self.pk).exclude(
                definition__category_id__in=allowed_category_ids
            ).exists():
                errors["category"] = (
                    "Bestaande eigenschappen horen niet bij de nieuwe taxonomie."
                )
        if (
            (self.total_amount is None) != (self.currency == "")
            or (self.total_amount is None) != (self.amount_confidence is None)
        ):
            errors["total_amount"] = (
                "Totaalbedrag, valuta en confidence moeten samen aanwezig zijn."
            )
        if (self.offer_date is None) != (self.offer_date_confidence is None):
            errors["offer_date"] = (
                "Offertedatum en datumconfidence moeten samen aanwezig zijn."
            )
        has_location = bool(self.country or self.region or self.municipality)
        if has_location != (self.location_confidence is not None) or (
            (self.region or self.municipality) and not self.country
        ):
            errors["country"] = (
                "Locatievelden en locatieconfidence moeten samen aanwezig zijn."
            )
        if errors:
            raise ValidationError(errors)

    def public_price_lines(self):
        return self.price_lines.filter(confidence__gte=HIGH_CONFIDENCE)

    def public_items(self):
        return self.items.filter(confidence__gte=Decimal("0.70"))

    @property
    def public_total_amount(self):
        if (
            self.amount_confidence is not None
            and self.amount_confidence >= HIGH_CONFIDENCE
        ):
            return self.total_amount
        return None

    @property
    def public_offer_date(self):
        if (
            self.offer_date_confidence is not None
            and self.offer_date_confidence >= HIGH_CONFIDENCE
        ):
            return self.offer_date
        return None

    def _public_location_value(self, value: str) -> str:
        if (
            self.location_confidence is not None
            and self.location_confidence >= HIGH_CONFIDENCE
        ):
            return value
        return ""

    @property
    def public_country(self) -> str:
        return self._public_location_value(self.country)

    @property
    def public_region(self) -> str:
        return self._public_location_value(self.region)

    @property
    def public_municipality(self) -> str:
        return self._public_location_value(self.municipality)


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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence__gte=0) & models.Q(confidence__lte=1),
                name="offer_item_confidence_unit_interval",
            )
        ]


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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence__gte=0) & models.Q(confidence__lte=1),
                name="item_attribute_confidence_unit_interval",
            )
        ]

    def clean(self) -> None:
        try:
            offer = self.item.offer
            definition_category_id = self.definition.category_id
        except (OfferItem.DoesNotExist, self._meta.get_field("definition").remote_field.model.DoesNotExist):
            return
        allowed_category_ids = {offer.category_id, offer.subcategory_id}
        if definition_category_id not in allowed_category_ids:
            raise ValidationError(
                {"definition": "De eigenschap hoort niet bij de taxonomie van de offerte."}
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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence__gte=0) & models.Q(confidence__lte=1),
                name="price_line_confidence_unit_interval",
            )
        ]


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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(confidence__gte=0) & models.Q(confidence__lte=1),
                name="extraction_evidence_confidence_unit_interval",
            )
        ]
