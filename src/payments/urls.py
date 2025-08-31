from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("add-card/", views.add_card, name="add_card"),
    path("checkout/<int:order_id>/", views.checkout, name="checkout"),
    path("payouts/connect/", views.payouts_connect, name="payouts_connect"),
    path("webhook/", views.webhook, name="webhook"),
]
