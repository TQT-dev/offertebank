import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import validate_slug

from .dto import FixtureOffer


FIXTURE_FIELDS = {
    "external_id", "canonical_url", "published_at", "title", "summary",
    "category_slug", "category_name", "total_amount", "currency",
    "amount_confidence", "offer_date", "offer_date_confidence", "country",
    "region", "municipality", "location_confidence",
}
CODE_PATTERN = re.compile(r"^[A-Z]+$")


def _record_context(row: dict, index: int) -> str:
    external_id = row.get("external_id")
    if isinstance(external_id, str) and external_id:
        return f"Fixture {external_id!r}"
    return f"Fixture row {index}"


def _require_string(row, field, context, *, max_length, allow_blank=False):
    value = row[field]
    if not isinstance(value, str):
        raise ValueError(f"{context} field {field!r} must be a string.")
    if not allow_blank and not value:
        raise ValueError(f"{context} field {field!r} must not be empty.")
    if len(value) > max_length:
        raise ValueError(f"{context} field {field!r} must be at most {max_length} characters.")
    return value


def _parse_optional_decimal(row, field, context):
    value = row[field]
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise ValueError(f"{context} field {field!r} must be a valid decimal.")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{context} field {field!r} must be a valid decimal.") from None
    if not parsed.is_finite():
        raise ValueError(f"{context} field {field!r} must be a valid decimal.")
    return parsed


def _parse_confidence(row, field, context):
    parsed = _parse_optional_decimal(row, field, context)
    if parsed is not None and not Decimal("0") <= parsed <= Decimal("1"):
        raise ValueError(f"{context} field {field!r} must be between 0 and 1.")
    return parsed


def _parse_optional_date(row, field, context):
    value = row[field]
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{context} field {field!r} must be a valid ISO date.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{context} field {field!r} must be a valid ISO date.") from None


def _parse_published_at(row, context):
    value = row["published_at"]
    if not isinstance(value, str):
        raise ValueError(f"{context} field 'published_at' must be a valid ISO datetime.")
    try:
        published_at = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{context} field 'published_at' must be a valid ISO datetime.") from None
    if published_at.utcoffset() is None:
        raise ValueError(f"{context} field 'published_at' must include a timezone offset.")
    return published_at


def _validate_fixture_url(value, context):
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError(f"{context} field 'canonical_url' must be a safe fixture URL.")
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError(f"{context} field 'canonical_url' must be a safe fixture URL.") from None
    if (parsed.scheme != "https" or hostname != "example.invalid"
            or parsed.username is not None or parsed.password is not None
            or port is not None or not parsed.path.startswith("/")):
        raise ValueError(f"{context} field 'canonical_url' must be a safe fixture URL.")
    return value


def _validate_combinations(*, context, total_amount, currency, amount_confidence,
                           offer_date, offer_date_confidence, country, region,
                           municipality, location_confidence):
    if ((total_amount is None) != (currency == "")
            or (total_amount is None) != (amount_confidence is None)):
        raise ValueError(f"{context} total_amount, currency and amount_confidence must be provided together.")
    if (offer_date is None) != (offer_date_confidence is None):
        raise ValueError(f"{context} offer_date and offer_date_confidence must be provided together.")
    has_location = bool(country or region or municipality)
    if has_location != (location_confidence is not None) or ((region or municipality) and not country):
        raise ValueError(f"{context} country/location fields and location_confidence must be provided together.")


def _parse_row(row, index):
    context = _record_context(row, index)
    actual_fields = set(row)
    if actual_fields != FIXTURE_FIELDS:
        missing = sorted(FIXTURE_FIELDS - actual_fields)
        unexpected = sorted(actual_fields - FIXTURE_FIELDS)
        details = []
        if missing:
            details.append(f"missing {', '.join(missing)}")
        if unexpected:
            details.append(f"unexpected {', '.join(unexpected)}")
        raise ValueError(f"{context} has invalid fields: {'; '.join(details)}.")

    external_id = _require_string(row, "external_id", context, max_length=128)
    canonical_url = _validate_fixture_url(_require_string(row, "canonical_url", context, max_length=500), context)
    title = _require_string(row, "title", context, max_length=200)
    summary = _require_string(row, "summary", context, max_length=5000)
    category_slug = _require_string(row, "category_slug", context, max_length=50)
    try:
        validate_slug(category_slug)
    except ValidationError:
        raise ValueError(f"{context} field 'category_slug' must be a valid slug.") from None
    category_name = _require_string(row, "category_name", context, max_length=100)
    currency = _require_string(row, "currency", context, max_length=3, allow_blank=True)
    country = _require_string(row, "country", context, max_length=2, allow_blank=True)
    region = _require_string(row, "region", context, max_length=100, allow_blank=True)
    municipality = _require_string(row, "municipality", context, max_length=100, allow_blank=True)
    if currency and (len(currency) != 3 or not CODE_PATTERN.fullmatch(currency)):
        raise ValueError(f"{context} field 'currency' must be a three-letter code.")
    if country and (len(country) != 2 or not CODE_PATTERN.fullmatch(country)):
        raise ValueError(f"{context} field 'country' must be a two-letter code.")

    values = {
        "total_amount": _parse_optional_decimal(row, "total_amount", context),
        "amount_confidence": _parse_confidence(row, "amount_confidence", context),
        "offer_date": _parse_optional_date(row, "offer_date", context),
        "offer_date_confidence": _parse_confidence(row, "offer_date_confidence", context),
        "location_confidence": _parse_confidence(row, "location_confidence", context),
    }
    _validate_combinations(context=context, currency=currency, country=country,
                           region=region, municipality=municipality, **values)
    return FixtureOffer(
        external_id=external_id, canonical_url=canonical_url,
        published_at=_parse_published_at(row, context), title=title, summary=summary,
        category_slug=category_slug, category_name=category_name,
        currency=currency, country=country, region=region,
        municipality=municipality, **values,
    )


def load_fixture_offers(path: Path) -> list[FixtureOffer]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Fixture root must be a list.")
    fixtures = []
    external_ids = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError(f"Fixture row {index} must be an object.")
        fixture = _parse_row(row, index)
        if fixture.external_id in external_ids:
            raise ValueError(f"Fixture row {index} has duplicate external_id {fixture.external_id!r}.")
        external_ids.add(fixture.external_id)
        fixtures.append(fixture)
    return fixtures
