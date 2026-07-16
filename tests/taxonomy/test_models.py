import pytest
from django.core.exceptions import ValidationError
from taxonomy.models import AttributeDataType, AttributeDefinition, Category


@pytest.mark.django_db
def test_category_supports_one_subcategory_level():
    energy = Category.objects.create(name="Energie", slug="energie")
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen", parent=energy)
    nested = Category(name="Residentieel", slug="residentieel", parent=solar)
    with pytest.raises(ValidationError):
        nested.full_clean()


@pytest.mark.django_db
def test_attribute_key_is_unique_per_category():
    solar = Category.objects.create(name="Zonnepanelen", slug="zonnepanelen")
    AttributeDefinition.objects.create(
        category=solar,
        name="Vermogen",
        key="vermogen",
        data_type=AttributeDataType.DECIMAL,
        unit="Wp",
    )
    duplicate = AttributeDefinition(
        category=solar,
        name="Piekvermogen",
        key="vermogen",
        data_type=AttributeDataType.DECIMAL,
        unit="Wp",
    )
    with pytest.raises(ValidationError):
        duplicate.validate_constraints()
