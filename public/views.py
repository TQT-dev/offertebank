from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from offers.models import Offer, OfferStatus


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
        if year.isdigit() and 1 <= int(year) <= 9999:
            offers = offers.filter(offer_date__year=int(year))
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
    return render(request, "public/offer_detail.html", {"offer": offer})
