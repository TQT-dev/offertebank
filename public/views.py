import re
from urllib.parse import urlsplit

from django.core.paginator import Paginator
from django.db.models import Q
from django.http import QueryDict
from django.shortcuts import get_object_or_404, render

from offers.models import HIGH_CONFIDENCE, Offer, OfferStatus
from sources.models import SourceType


YEAR_PATTERN = re.compile(r"^[0-9]{4}$")
SAFE_SOURCE_SCHEMES = {"http", "https"}
MAX_SEARCH_LENGTH = 200
HOSTNAME_PATTERN = re.compile(
    r"^(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$",
    re.IGNORECASE,
)


def _safe_source_url(value: str, source_type: str) -> str:
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        return ""
    if "\\" in value:
        return ""
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        parsed.port
    except ValueError:
        return ""
    if parsed.scheme.lower() not in SAFE_SOURCE_SCHEMES:
        return ""
    if parsed.username is not None or parsed.password is not None:
        return ""
    if not hostname or not HOSTNAME_PATTERN.fullmatch(hostname):
        return ""
    if source_type == SourceType.FIXTURE and hostname.lower() != "example.invalid":
        return ""
    return value


def offer_list(request):
    offers = Offer.objects.filter(status=OfferStatus.PUBLISHED).select_related(
        "source", "category"
    )
    query = request.GET.get("q", "").strip()[:MAX_SEARCH_LENGTH]
    query_params = QueryDict(mutable=True)
    if query:
        offers = offers.filter(
            Q(title__icontains=query) | Q(summary__icontains=query)
        )
        query_params["q"] = query
    if category := request.GET.get("category", "").strip():
        offers = offers.filter(category__slug=category)
        query_params["category"] = category
    if country := request.GET.get("country", "").strip().upper():
        offers = offers.filter(
            country=country,
            location_confidence__gte=HIGH_CONFIDENCE,
        )
        query_params["country"] = country
    if year := request.GET.get("year", "").strip():
        if YEAR_PATTERN.fullmatch(year):
            year_value = int(year)
            if 1 <= year_value <= 9999:
                offers = offers.filter(
                    offer_date__year=year_value,
                    offer_date_confidence__gte=HIGH_CONFIDENCE,
                )
                query_params["year"] = year
    page = Paginator(offers.order_by("-source__published_at"), 20).get_page(
        request.GET.get("page")
    )
    return render(
        request,
        "public/offer_list.html",
        {
            "offers": page,
            "query": query,
            "query_params": query_params.urlencode(),
        },
    )


def offer_detail(request, pk: int):
    offer = get_object_or_404(
        Offer.objects.select_related("source", "category"),
        pk=pk,
        status=OfferStatus.PUBLISHED,
    )
    return render(
        request,
        "public/offer_detail.html",
        {
            "offer": offer,
            "source_url": _safe_source_url(
                offer.source.canonical_url,
                offer.source.source_type,
            ),
        },
    )
