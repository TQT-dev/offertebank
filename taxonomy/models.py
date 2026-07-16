from django.core.exceptions import ValidationError
from django.db import models


class AttributeDataType(models.TextChoices):
    TEXT = "text", "Tekst"
    INTEGER = "integer", "Geheel getal"
    DECIMAL = "decimal", "Decimaal getal"
    BOOLEAN = "boolean", "Ja/nee"


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )
    is_active = models.BooleanField(default=True)
    is_fallback = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["is_fallback"],
                condition=models.Q(is_fallback=True),
                name="single_fallback_category",
            ),
            models.CheckConstraint(
                condition=models.Q(is_fallback=False)
                | (models.Q(is_active=True) & models.Q(parent__isnull=True)),
                name="fallback_category_active_root",
            ),
        ]

    def clean(self) -> None:
        if self.is_fallback and (not self.is_active or self.parent_id is not None):
            raise ValidationError(
                {"is_fallback": "De fallbackcategorie moet actief en een hoofdcategorie zijn."}
            )
        if not self.parent_id:
            return

        try:
            parent = self.parent
        except Category.DoesNotExist:
            return

        if parent.parent_id:
            raise ValidationError(
                {"parent": "Er is maximaal één subcategorieniveau toegestaan."}
            )

    def __str__(self) -> str:
        return self.name


class AttributeDefinition(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="attribute_definitions",
    )
    name = models.CharField(max_length=100)
    key = models.SlugField()
    data_type = models.CharField(max_length=16, choices=AttributeDataType.choices)
    unit = models.CharField(max_length=24, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["category", "key"],
                name="unique_attribute_key_per_category",
            )
        ]
