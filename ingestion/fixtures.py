import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from .dto import FixtureOffer


def load_fixture_offers(path: Path) -> list[FixtureOffer]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [
        FixtureOffer(
            external_id=row["external_id"],
            canonical_url=row["canonical_url"],
            published_at=datetime.fromisoformat(row["published_at"]),
            title=row["title"],
            summary=row["summary"],
            category_slug=row["category_slug"],
            category_name=row["category_name"],
            total_amount=(
                Decimal(row["total_amount"]) if row.get("total_amount") else None
            ),
            currency=row.get("currency", ""),
            amount_confidence=(
                Decimal(row["amount_confidence"])
                if row.get("amount_confidence")
                else None
            ),
            offer_date=(
                date.fromisoformat(row["offer_date"])
                if row.get("offer_date")
                else None
            ),
            offer_date_confidence=(
                Decimal(row["offer_date_confidence"])
                if row.get("offer_date_confidence")
                else None
            ),
            country=row.get("country", ""),
            region=row.get("region", ""),
            municipality=row.get("municipality", ""),
            location_confidence=(
                Decimal(row["location_confidence"])
                if row.get("location_confidence")
                else None
            ),
        )
        for row in rows
    ]
