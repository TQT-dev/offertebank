from django.db import transaction
from django.utils import timezone

from offers.models import Offer, OfferStatus
from sources.models import ImportStatus, SourceRecord, SourceType
from taxonomy.models import Category

from .dto import FixtureOffer


@transaction.atomic
def import_fixture(data: FixtureOffer) -> tuple[Offer, bool]:
    source, _ = SourceRecord.objects.update_or_create(
        source_type=SourceType.FIXTURE,
        external_id=data.external_id,
        defaults={
            "canonical_url": data.canonical_url,
            "published_at": data.published_at,
            "last_synced_at": timezone.now(),
            "import_status": ImportStatus.PROCESSED,
        },
    )
    category, _ = Category.objects.get_or_create(
        slug=data.category_slug,
        defaults={"name": data.category_name},
    )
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
    return Offer.objects.update_or_create(source=source, defaults=defaults)
