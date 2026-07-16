import re
from urllib.parse import urlsplit

from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from offers.models import Offer, OfferStatus


YEAR_PATTERN = re.compile(r"^[0-9]{4}$")
SAFE_SOURCE_SCHEMES = {"http", "https"}


def _safe_source_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
    except ValueError:
        return ""
    if parsed.scheme.lower() in SAFE_SOURCE_SCHEMES and parsed.netloc:
        return value
    return ""


def offer_list(request):
    offers = Offer.objects.filter(status=OfferStatus.PUBLISHED).select_related(
        "source", "category"
    )
    if query := request.GET.get("q", "").strip():
        offers = offers.filter(
            Q(title__icontains=query) | Q(summary__icontains=query)
        )
    if category := request.GET.get("category", ""):
        offers = offers.filter(category__slug=category)
    if country := request.GET.get("country", ""):
        offers = offers.filter(country=country)
    if year := request.GET.get("year", ""):
        if YEAR_PATTERN.fullmatch(year):
            year_value = int(year)
            if 1 <= year_value <= 9999:
                offers = offers.filter(offer_date__year=year_value)
    return render(
        request,
        "public/offer_list.html",
        {"offers": offers.order_by("-source__published_at")},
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
            "source_url": _safe_source_url(offer.source.canonical_url),
        },
    )
