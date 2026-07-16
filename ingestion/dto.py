from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class FixtureOffer:
    external_id: str
    canonical_url: str
    published_at: datetime
    title: str
    summary: str
    category_slug: str
    category_name: str
    total_amount: Decimal | None
    currency: str
    amount_confidence: Decimal | None
    offer_date: date | None
    offer_date_confidence: Decimal | None
    country: str
    region: str
    municipality: str
    location_confidence: Decimal | None
