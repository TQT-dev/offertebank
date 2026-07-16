from django.urls import path

from . import views


app_name = "public"
urlpatterns = [
    path("", views.offer_list, name="offer_list"),
    path("offertes/<int:pk>/", views.offer_detail, name="offer_detail"),
]
