import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .dto import FixtureOffer


REQUIRED_FIELDS = (
    "external_id",
    "canonical_url",
    "published_at",
    "title",
    "summary",
    "category_slug",
    "category_name",
)


def _record_context(row: dict, index: int) -> str:
    external_id = row.get("external_id")
    if isinstance(external_id, str) and external_id:
        return f"Fixture {external_id!r}"
    return f"Fixture row {index}"


def _parse_optional_decimal(row: dict, field: str, context: str) -> Decimal | None:
    value = row.get(field)
    if value is None:
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(
            f"{context} field {field!r} must be a valid decimal."
        ) from None
    if not parsed.is_finite():
        raise ValueError(f"{context} field {field!r} must be a valid decimal.")
    return parsed


def _parse_optional_date(row: dict, field: str, context: str) -> date | None:
    value = row.get(field)
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(
            f"{context} field {field!r} must be a valid ISO date."
        ) from None


def _parse_published_at(row: dict, context: str) -> datetime:
    field = "published_at"
    try:
        published_at = datetime.fromisoformat(row[field])
    except (TypeError, ValueError):
        raise ValueError(
            f"{context} field {field!r} must be a valid ISO datetime."
        ) from None
    if published_at.utcoffset() is None:
        raise ValueError(
            f"{context} field {field!r} must include a timezone offset."
        )
    return published_at


def load_fixture_offers(path: Path) -> list[FixtureOffer]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Fixture root must be a list.")

    fixtures: list[FixtureOffer] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Fixture row {index} must be an object.")

        context = _record_context(row, index)
        for field in REQUIRED_FIELDS:
            if field not in row:
                raise ValueError(
                    f"{context} is missing required field {field!r}."
                )

        fixtures.append(
            FixtureOffer(
                external_id=row["external_id"],
                canonical_url=row["canonical_url"],
                published_at=_parse_published_at(row, context),
                title=row["title"],
                summary=row["summary"],
                category_slug=row["category_slug"],
                category_name=row["category_name"],
                total_amount=_parse_optional_decimal(row, "total_amount", context),
                currency=row.get("currency", ""),
                amount_confidence=_parse_optional_decimal(
                    row, "amount_confidence", context
                ),
                offer_date=_parse_optional_date(row, "offer_date", context),
                offer_date_confidence=_parse_optional_decimal(
                    row, "offer_date_confidence", context
                ),
                country=row.get("country", ""),
                region=row.get("region", ""),
                municipality=row.get("municipality", ""),
                location_confidence=_parse_optional_decimal(
                    row, "location_confidence", context
                ),
            )
        )
    return fixtures
