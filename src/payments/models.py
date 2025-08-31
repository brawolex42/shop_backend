from django.db import models
from django.conf import settings

class CustomerWallet(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wallet")
    stripe_customer_id = models.CharField(max_length=64, blank=True, default="")

class PaymentMethod(models.Model):
    wallet = models.ForeignKey(CustomerWallet, on_delete=models.CASCADE, related_name="methods")
    stripe_pm_id = models.CharField(max_length=64)
    brand = models.CharField(max_length=32, blank=True, default="")
    last4 = models.CharField(max_length=4, blank=True, default="")
    exp_month = models.IntegerField(default=0)
    exp_year = models.IntegerField(default=0)
    is_default = models.BooleanField(default=False)

class SellerPayout(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payout")
    stripe_account_id = models.CharField(max_length=64, blank=True, default="")
    details_submitted = models.BooleanField(default=False)
    payouts_enabled = models.BooleanField(default=False)
