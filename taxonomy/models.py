from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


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
        if self.pk:
            parent_changed_with_children = (
                self.parent_id
                and Category.objects.filter(pk=self.pk, children__isnull=False)
                .exclude(parent_id=self.parent_id)
                .exists()
            )
            if parent_changed_with_children:
                raise ValidationError(
                    {
                        "parent": (
                            "Een categorie met subcategorieën kan zelf geen "
                            "subcategorie worden."
                        )
                    }
                )
            Offer = apps.get_model("offers", "Offer")
            if self.parent_id and Offer.objects.filter(category_id=self.pk).exists():
                raise ValidationError(
                    {
                        "parent": (
                            "Een gebruikte hoofdcategorie kan geen subcategorie worden."
                        )
                    }
                )
            if Offer.objects.filter(subcategory_id=self.pk).exclude(
                category_id=self.parent_id
            ).exists():
                raise ValidationError(
                    {
                        "parent": (
                            "De nieuwe bovenliggende categorie past niet bij "
                            "bestaande offertes."
                        )
                    }
                )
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

    def clean(self) -> None:
        if not self.pk or not self.category_id:
            return

        ItemAttribute = apps.get_model("offers", "ItemAttribute")
        allowed_taxonomy = Q(item__offer__category_id=self.category_id) | Q(
            item__offer__subcategory_id=self.category_id
        )
        if ItemAttribute.objects.filter(definition_id=self.pk).exclude(
            allowed_taxonomy
        ).exists():
            raise ValidationError(
                {
                    "category": (
                        "Bestaande eigenschappen horen niet bij deze categorie."
                    )
                }
            )
