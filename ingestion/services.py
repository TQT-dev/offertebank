from django.db import transaction
from django.utils import timezone

from offers.models import Offer, OfferStatus
from sources.models import ImportStatus, SourceRecord, SourceType
from taxonomy.models import Category

from .dto import FixtureOffer


@transaction.atomic
def import_fixture(data: FixtureOffer) -> tuple[Offer, bool]:
    source, _ = SourceRecord.objects.get_or_create(
        source_type=SourceType.FIXTURE,
        external_id=data.external_id,
        defaults={"canonical_url": data.canonical_url, "published_at": data.published_at},
    )
    source.canonical_url = data.canonical_url
    source.published_at = data.published_at
    source.last_synced_at = timezone.now()
    source.import_status = ImportStatus.PROCESSED
    source.full_clean()
    source.save()

    try:
        category = Category.objects.get(slug=data.category_slug)
    except Category.DoesNotExist:
        category = Category(slug=data.category_slug, name=data.category_name)
    if data.category_slug == "overig":
        category.name = data.category_name
        category.parent = None
        category.is_active = True
        category.is_fallback = True
    category.full_clean()
    category.save()
    defaults = {
        "title": data.title,
        "summary": data.summary,
        "category": category,
        "status": OfferStatus.PUBLISHED,
        "total_amount": data.total_amount,
        "currency": data.currency,
        "amount_confidence": data.amount_confidence,
        "offer_date": data.offer_date,
        "offer_date_confidence": data.offer_date_confidence,
        "country": data.country,
        "region": data.region,
        "municipality": data.municipality,
        "location_confidence": data.location_confidence,
    }
    try:
        offer = Offer.objects.get(source=source)
        created = False
    except Offer.DoesNotExist:
        offer = Offer(source=source)
        created = True
    for field, value in defaults.items():
        setattr(offer, field, value)
    offer.full_clean()
    offer.save()
    return offer, created
