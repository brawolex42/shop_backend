import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY

def get_or_create_customer(user):
    from .models import CustomerWallet
    wallet, _ = CustomerWallet.objects.get_or_create(user=user)
    if not wallet.stripe_customer_id:
        customer = stripe.Customer.create(email=getattr(user, "email", None) or None)
        wallet.stripe_customer_id = customer["id"]
        wallet.save(update_fields=["stripe_customer_id"])
    return wallet

def create_setup_intent(user):
    wallet = get_or_create_customer(user)
    intent = stripe.SetupIntent.create(customer=wallet.stripe_customer_id)
    return intent

def create_payment_intent(user, amount_cents: int, currency: str, seller_account_id: str | None = None, application_fee_cents: int = 0):
    # Если используем Connected Account для продавца — включаем on_behalf_of и transfer_data
    params = dict(
        amount=amount_cents,
        currency=currency,
        customer=get_or_create_customer(user).stripe_customer_id,
        automatic_payment_methods={"enabled": True},
    )
    if seller_account_id:
        params.update({
            "application_fee_amount": application_fee_cents,
            "transfer_data": {"destination": seller_account_id},
        })
    return stripe.PaymentIntent.create(**params)

def create_connected_account(user):
    from .models import SellerPayout
    payout, _ = SellerPayout.objects.get_or_create(user=user)
    if not payout.stripe_account_id:
        acct = stripe.Account.create(type="express", email=getattr(user, "email", None) or None)
        payout.stripe_account_id = acct["id"]
        payout.save(update_fields=["stripe_account_id"])
    return payout

def account_link_for_onboarding(payout, refresh_url, return_url):
    link = stripe.AccountLink.create(
        account=payout.stripe_account_id,
        refresh_url=refresh_url,
        return_url=return_url,
        type="account_onboarding",
    )
    return link["url"]
