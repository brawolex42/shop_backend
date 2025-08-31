from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.timezone import now as tz_now
from django.views.decorators.csrf import csrf_exempt

import stripe

from .models import PaymentMethod, SellerPayout
from .services import (
    account_link_for_onboarding,
    create_connected_account,
    create_payment_intent,
    create_setup_intent,
    get_or_create_customer,
)
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from orders.models import Order  # только для подсказок типов





stripe.api_key = settings.STRIPE_SECRET_KEY


# --------- helpers ---------
def _eur(cents: int) -> Decimal:
    """Переводит центы в Decimal евро с округлением до 0.01."""
    return (Decimal(int(cents)) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# --------- views ---------
@login_required
def add_card(request):
    """Страница привязки карты покупателя (SetupIntent)."""
    intent = create_setup_intent(request.user)
    context = {
        "stripe_pk": settings.STRIPE_PUBLISHABLE_KEY,
        "client_secret": intent["client_secret"],
    }
    return render(request, "payments/add_card.html", context)


@login_required
def checkout(request, order_id: int):
    """
    Создаём PaymentIntent на сумму заказа.
    Если продавец подключил Stripe Connect и выплаты разрешены — используем destination charge
    с application_fee_amount (комиссия платформы).
    """
    order = get_object_or_404(Order, pk=order_id, buyer=request.user)

    # Предполагаем одного продавца в заказе
    first_item = order.items.select_related("product__seller").first()
    seller = first_item.product.seller if first_item else None

    seller_acct = None
    app_fee = 0
    if seller:
        payout = SellerPayout.objects.filter(user=seller).first()
        seller_acct = payout.stripe_account_id if payout and payout.payouts_enabled else None

        # Комиссия платформы (в центах)
        app_fee = int(order.total * settings.MARKETPLACE_COMMISSION_PERCENT / 100 * 100)

    amount_cents = int(order.total * 100)

    pi = create_payment_intent(
        request.user,
        amount_cents=amount_cents,
        currency=settings.DEFAULT_CURRENCY,
        seller_account_id=seller_acct,
        application_fee_cents=app_fee,
    )

    # Сохраняем связь заказа с платежом
    if not order.payment_intent_id:
        order.payment_intent_id = pi["id"]
        order.save(update_fields=["payment_intent_id"])

    return render(request, "payments/checkout.html", {
        "stripe_pk": settings.STRIPE_PUBLISHABLE_KEY,
        "client_secret": pi["client_secret"],
        "order": order,
    })


@login_required
def payouts_connect(request):
    """
    Онбординг продавца в Stripe Connect (Express).
    Редиректим в хостed-onboarding, по возврату — в кабинет продавца.
    """
    payout = create_connected_account(request.user)
    refresh_url = request.build_absolute_uri(reverse("payments:payouts_connect"))
    return_url = request.build_absolute_uri(reverse("accounts_extras:seller_dashboard"))
    url = account_link_for_onboarding(payout, refresh_url, return_url)
    return redirect(url)


@csrf_exempt
def webhook(request):
    """
    Stripe webhook endpoint.
    Обрабатываем:
      - setup_intent.succeeded — сохраняем платёжный метод в БД (метаданные карты).
      - payment_intent.succeeded — помечаем заказ оплаченным, пишем комиссии и выплаты.
      - account.updated — обновляем статус Connected Account продавца.
    """
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")

    try:
        event = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=sig_header,
            secret=settings.STRIPE_WEBHOOK_SECRET,
        )
    except Exception:
        # подпись не совпала или тело битое
        return HttpResponse(status=400)

    # ---------- setup_intent.succeeded ----------
    if event["type"] == "setup_intent.succeeded":
        si = event["data"]["object"]
        customer = si.get("customer")
        pm = si.get("payment_method")
        if customer and pm:
            # Получим детали карты и сохраним метадату в нашу БД
            pm_obj = stripe.PaymentMethod.retrieve(pm)
            from .models import CustomerWallet  # локальный импорт чтобы избежать циклов
            wallet = CustomerWallet.objects.filter(stripe_customer_id=customer).first()
            if wallet:
                PaymentMethod.objects.create(
                    wallet=wallet,
                    stripe_pm_id=pm_obj["id"],
                    brand=pm_obj["card"]["brand"],
                    last4=pm_obj["card"]["last4"],
                    exp_month=pm_obj["card"]["exp_month"],
                    exp_year=pm_obj["card"]["exp_year"],
                    is_default=(wallet.methods.count() == 0),
                )

    # ---------- payment_intent.succeeded ----------
    elif event["type"] == "payment_intent.succeeded":
        pi_id = event["data"]["object"]["id"]

        # Берём развёрнутый PI, чтобы получить balance transaction (комиссию Stripe)
        pi = stripe.PaymentIntent.retrieve(
            pi_id,
            expand=["latest_charge.balance_transaction"]
        )
        charge = pi.get("latest_charge") or {}
        bt = charge.get("balance_transaction") or {}

        amount_eur = _eur(pi.get("amount") or 0)                            # сумма заказа (gross)
        platform_eur = _eur(pi.get("application_fee_amount") or 0)          # комиссия платформы (application_fee)
        stripe_fee_eur = _eur(bt.get("fee") or 0)                            # комиссия Stripe (факт)
        seller_net_eur = (amount_eur - platform_eur - stripe_fee_eur).quantize(Decimal("0.01"))

        order = Order.objects.filter(payment_intent_id=pi_id).first()
        if order and not order.is_paid:
            # Перестрахуемся: total = фактически оплаченной сумме
            order.total = amount_eur

            # Пишем в твои поля
            order.admin_commission = platform_eur
            order.seller_earnings = (amount_eur - platform_eur).quantize(Decimal("0.01"))  # доход без Stripe fee
            # Дополнительно ведём факт выплаты и комиссию Stripe:
            order.stripe_fee = stripe_fee_eur
            order.seller_payout = seller_net_eur

            order.is_paid = True
            order.status = "paid"
            order.paid_at = tz_now()
            order.save(update_fields=[
                "total", "admin_commission", "seller_earnings",
                "stripe_fee", "seller_payout",
                "is_paid", "status", "paid_at",
            ])

    # ---------- account.updated ----------
    elif event["type"] == "account.updated":
        acct = event["data"]["object"]
        payout = SellerPayout.objects.filter(stripe_account_id=acct["id"]).first()
        if payout:
            payout.details_submitted = acct.get("details_submitted", False)
            payout.payouts_enabled = acct.get("payouts_enabled", False)
            payout.save(update_fields=["details_submitted", "payouts_enabled"])

    return HttpResponse(status=200)
